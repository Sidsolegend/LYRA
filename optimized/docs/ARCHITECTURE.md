# LYRA — System Architecture

All diagrams reflect the code as committed (originals under `firmware/`, `app/`,
`bridge/`, `ev3/`; hardened duplicates under `optimized/`). Line references point
at the originals unless noted.

---

## 1. System block diagram

One sensing/DSP core, four interchangeable output stages (that is the whole
firmware architecture: the builds differ *only* after classification).

```mermaid
flowchart LR
    subgraph WRIST["Wrist unit — ESP32-C3 SuperMini"]
        IMU["MPU-6050 clone<br/>(WHO_AM_I 0x70)<br/>±4 g / ±2000 dps"]
        -- "I2C @100 kHz<br/>SDA=GPIO6 SCL=GPIO7" -->
        SAMPLE["Sampler<br/>10 ms grid<br/>(SampleClock)"]
        SAMPLE --> ZUPT["ZUPT gyro-bias<br/>boot zero + rest re-zero<br/>(clamped ±120 LSB)"]
        ZUPT --> TRIG{"accelMag<br/>> 1.35 g?"}
        TRIG -- yes --> WIN["Capture window<br/>60 samples ≈ 600 ms"]
        WIN --> FEAT["9 features<br/>peakGyro · ratio · durationCount<br/>|gy| · |gz| · peakAccel<br/>accelMean · accelStd · spikeCount"]
        FEAT --> CLF["2-stage hybrid classifier<br/>stage 1: rules (NONE / FLICK)<br/>stage 2: CART tree (TWIST / PINCH / NONE)"]
        CLF --> CUSTOM["custom-gesture matcher<br/>RMS z-score vs ≤4 NVS templates<br/>(only when armed ∧ result = NONE)"]
        CUSTOM --> ARM["arm/disarm gate<br/>double-flick, 1400 ms window"]
        NVS[("NVS 'lyracfg'<br/>gf · rc · ps · t* · gn · g0–g3")] -.-> CLF
        NVS -.-> CUSTOM
    end

    ARM --> HID["lyra_daily_hid<br/>BLE-HID 'LYRA'<br/>media keys"]
    ARM --> EV3FW["lyra_ev3_bridge<br/>BLE-UART 'LYRA-ARM'<br/>event strings"]
    FEAT --> CAL["lyra_calibration_stream<br/>BLE-UART 'LYRA-CAL'<br/>CSV rows + write-back"]
    FEAT --> COLLECT["lyra_collect_serial<br/>USB serial CSV"]

    HID --> HOST["any BLE host<br/>(phone / laptop media keys)"]
    CAL <--> APP["Flutter app (app/)<br/>calibration · custom gestures"]
    APP -- "P / T / G / C write-back" --> NVS
    EV3FW --> BRIDGE["bridge/lyra_to_ev3.py<br/>(Mac)"]
    BRIDGE -- "ssh → ssh → stdin" --> ARM3["ev3/lyra_arm.py<br/>(Pybricks on EV3)"]
    ARM3 --> MOTORS["base / lift / grip motors"]
    COLLECT --> CSVDATA[("optimized/research/data_anon/<br/>lyra_multisubject_anon.csv")]
    CSVDATA --> ML["research/lyra_ml.py<br/>LOSO harness → emits stage-2 tree as C++"]
    ML -. "trained splits<br/>transcribed into firmware" .-> CLF
```

Key invariant: **the features fed to the tree are extracted by the same code that
produced the training CSV** (`optimized/firmware/lib/lyra_features.h` is shared by
all four builds), so the learned thresholds mean the same thing at train and run
time. The research loop closes: `lyra_ml.py` regenerates the tree that is hard-coded
in `stage2()` from the committed CSV.

---

## 2. Classifier decision flow

Exactly the deployed logic (`newlyra_final.ino:219-243` / shared
`optimized/firmware/lib/lyra_classifier.h`). Stage-1 thresholds `gf`/`rc` and all
six stage-2 splits are NVS-overridable in the optimized build; deployed defaults
shown.

```mermaid
flowchart TD
    F["9-feature vector<br/>(60-sample window)"] --> S1A{"peakGyro < 220<br/>(gyro floor, NVS 'gf')"}
    S1A -- yes --> NONE1["NONE<br/>(noise floor)"]
    S1A -- no --> S1B{"peakGyro ≥ 700<br/>AND ratio > 1.20"}
    S1B -- yes --> FLICK["FLICK<br/>direction = sign(peak gy)"]
    S1B -- no --> T1{"durationCount ≤ 18.5"}

    subgraph STAGE2["stage 2 — CART tree (trained LOSO, emitted by lyra_ml.py)"]
        T1 -- yes --> T2{"accelMean ≤ 1.159"}
        T2 -- yes --> T3{"peakGyro ≤ 354.8"}
        T3 -- yes --> NONE2["NONE"]
        T3 -- no --> T4{"spikeCount ≤ 2.5"}
        T4 -- yes --> TWIST1["TWIST"]
        T4 -- no --> NONE3["NONE<br/>(spiky garbage)"]
        T2 -- no --> T5{"accelStd ≤ 0.692"}
        T5 -- yes --> PINCH["PINCH"]
        T5 -- no --> NONE4["NONE<br/>(scratch: high accel variance)"]
        T1 -- no --> T6{"peakGyro ≤ 422.05"}
        T6 -- yes --> NONE5["NONE"]
        T6 -- no --> TWIST2["TWIST<br/>direction = sign(peak gz)"]
    end

    FLICK --> DF{"2nd flick within<br/>1400 ms?"}
    DF -- yes --> TOGGLE["toggle ARM / DISARM"]
    DF -- no --> SINGLE["single flick<br/>(fires after window closes,<br/>only when ARMED)"]

    NONE1 --> CM{"armed ∧ custom<br/>templates in NVS?"}
    NONE2 --> CM
    NONE3 --> CM
    NONE4 --> CM
    NONE5 --> CM
    CM -- "RMS z-score < thresh" --> CUSTOMFIRE["fire custom action<br/>(P/N/B/U/D/M)"]
    CM -- no match --> DISCARD["discard window"]
```

Design rationale (validated in the paper): flicks separate cleanly across every
subject, so they stay under fixed rules — a tree that also learns flick *overfits at
N=3* (its LOSO flick score collapses to 74%). The learned component is confined to
the twist/pinch residual where fixed thresholds genuinely fail.

---

## 3. Calibration sequence

App ↔ `lyra_calibration_stream` (`LYRA-CAL`), then hand-off to the daily build.
Protocol verified against `app/lib/ble_lyra_device.dart` and
`lyra_calibration_stream_new.ino` (`handleConfigLine`, :169-208).

```mermaid
sequenceDiagram
    participant U as Wearer
    participant A as Flutter app
    participant C as LYRA-CAL firmware
    participant N as NVS "lyracfg"
    participant H as lyra_daily_hid (flashed later)

    Note over C: boot: mpuBringUp → gyro zero (hold still) → load NVS → advertise
    A->>C: scan (svc 6E400001…) → connect → MTU 185 → subscribe TX
    C-->>A: "# …" boot lines (ignored by parser)

    loop 5 targets × 10 reps (flick R/L, twist CW/CCW, pinch)
        U->>C: performs gesture (accelMag > 1.35 g)
        C-->>A: notify TX: one 12-col CSV row (features + on-device call)
        A->>A: gate rep (right kind? >2σ outlier?) → accept/reject
    end
    U->>C: 15 s idle wear ("noise phase")
    C-->>A: noise windows (accidental triggers)

    A->>A: deriveProfile(): percentile-gap thresholds<br/>pinchGate ∈ [0.15,0.80] · gyroFloor ∈ [120,300] · ratioCut ∈ [0.8,2.0]
    A->>C: write RX: "P,<gyroFloor>,<ratioCut>,<pinchGate>\n"
    C->>N: putFloat gf, rc, ps · putBool hasP=true
    opt optimized build only (change #5)
        A->>C: write RX: "T,<dur>,<aMean>,<pgLo>,<spike>,<aStd>,<pgHi>\n"
        C->>N: putFloat tDur…tPgHi (stage-2 splits)
    end
    opt custom gestures (≤4)
        A->>C: "C\n" then "G,<name>,<action>,<m0..m8>,<s0..s8>,<thresh>\n" ×n
        C->>N: putInt gn · putBytes g0..g3 (96-byte GTemplate blobs)
    end

    Note over U,H: re-flash to the daily build — WITHOUT "Erase All Flash Contents"
    H->>N: read gf/rc (+ t* in optimized) + gn/g0..g3
    Note over H: calibrated, app-free daily use (BLE-HID "LYRA")
```

Boot-time gyro calibration (all builds): 200 still samples average → trusted zero;
at rest thereafter, every 40 still samples re-estimate the zero, clamped to ±120 LSB
(≈7 dps) of the trusted value so motion can never corrupt it (`newlyra_final.ino:470-491`).

---

## 4. BLE GATT layout

Three distinct BLE personalities — one per firmware build (flash one at a time):

```mermaid
classDiagram
    class LYRA_CAL["'LYRA-CAL' — lyra_calibration_stream"] {
        Service 6E400001-B5A3-F393-E0A9-E50E24DCCA9E (Nordic-UART style)
        TX 6E400003… : NOTIFY — 12-col CSV row per gesture window
        RX 6E400002… : WRITE | WRITE_NR — config lines P / T / G / C
        MTU 185 (one CSV row per notification)
        re-advertises on disconnect
    }
    class LYRA_ARM["'LYRA-ARM' — lyra_ev3_bridge"] {
        Service 6E400001-B5A3-F393-E0A9-E50E24DCCA9E (same UUID, different name)
        TX 6E400003… : NOTIFY — event strings, newline-terminated
        events: FLICK,R · FLICK,L · TWIST,CW · TWIST,CCW · PINCH · CUSTOM,name · ARMED · DISARMED
        no RX characteristic (one-way; no ack channel)
    }
    class LYRA_HID["'LYRA' — lyra_daily_hid"] {
        Standard BLE-HID keyboard (NimBleKeyboard library)
        HID Service 0x1812 + report map (consumer/media page)
        keys: PLAY_PAUSE · NEXT · PREV · VOL+ · VOL- · MUTE
        works with any OS host, no companion software
    }
```

Notes:

- `LYRA-CAL` and `LYRA-ARM` reuse the **same service UUID** and are distinguished
  by advertised name only. Clients that filter by service UUID alone (the app does:
  `withServices:[Guid(_svcUuid)]`, `ble_lyra_device.dart:63`) will also surface an
  `LYRA-ARM` device; the name fallback `startsWith('LYRA')` makes this benign today
  but it is a latent cross-connect (see ENGINEERING_REVIEW §B4).
- The HID build's GATT is owned by the NimBleKeyboard library (battery service +
  device-info + HID); the sketch only calls `begin()` / `isConnected()` / `write()`.

---

## 5. EV3 command path (bonus build)

```mermaid
sequenceDiagram
    participant W as Wrist (LYRA-ARM fw)
    participant B as bridge/lyra_to_ev3.py (Mac)
    participant P as Raspberry Pi (ssh hub)
    participant E as EV3 lyra_arm.py (Pybricks)

    Note over B: launch: ssh pi → ssh ev3 → brickrun lyra_arm.py
    E-->>B: "READY" (optimized bridge waits for it; original discarded stdout)
    W-->>B: BLE notify / serial "-> FLICK,R"
    B->>B: MAPPING: FLICK,R→BASE+ · TWIST,CW→LIFT+ · PINCH→GRIP
    B->>E: stdin line "BASE+"
    E->>E: clamp target · auto-raise lift before base swing · run_target
    Note over B,E: optimized bridge: PING/PONG heartbeat + graceful close (waits for park())
```
