# LYRA ring v1.5 - electrical + energy simulation (time-stepped models, no SPICE needed).
#   python3 sim_power.py        -> prints PASS / WARN / FAIL per block
# Every datasheet number used is in A below: change one there and re-run. Values marked (est.) are typical
# numbers for that kind of part, not from the exact part's datasheet: they are the first thing to check on
# the first board (multimeter / scope).
import numpy as np

A = dict(
    # cell: 301012 30 mAh LiPo with protection board
    CAP_mAh=30.0, R_CELL=2.5, R_CELL_WORST=4.0, R_PCM=0.1,       # internal resistance, ohm (est.; small cells are 1.5-4)
    OCV_mV=[3300, 3500, 3600, 3700, 3750, 3800, 3850, 3900, 4000, 4100, 4200],   # same curve as lyra_power.h
    OCV_PCT=[0, 5, 10, 20, 30, 40, 50, 60, 75, 90, 100],
    # TPS7A2033PDQNR (TI datasheet): dropout 175 mV at 300 mA -> ~0.58 ohm in dropout, IQ 6.5 uA, start-up ~0.5 ms
    LDO_V=3.3, LDO_RDO=0.175 / 0.3, LDO_IQ_uA=6.5, LDO_TSTART_ms=0.5,
    C_3V3_EFF_uF=22 * 0.45 + 10 * 0.5 + 6 * 0.1 + 3 * 1.0 * 0.7,   # C8 22u + C1 10u (0603 DC-bias derated) + 100n x6 + 1u x3
    C_VBAT_EFF_uF=10 * 0.5 + 1.0,                                  # C31 10u 0805 + C32 1u
    # ESP32-C3 (Espressif datasheet): VDD 3.0-3.6 V; brown-out detector default ~2.7-2.8 V (est.)
    VDD_MIN=3.0, BOD=2.75,
    I_ACTIVE_mA=25.0,            # CPU 160 MHz busy loop + BLE connected, average (est. from the C3 datasheet's 20-25 mA CPU figures)
    I_RADIO_PEAK_mA=130.0, T_RADIO_ms=2.0,      # BLE TX/RX event (est.)
    I_BOOT_CAL_mA=300.0, T_BOOT_CAL_ms=5.0,     # RF calibration at boot (worst case, est.)
    I_DEEP_uA=5.0,
    # other always-on loads in deep sleep
    I_IMU_LP_uA=25.0,            # LSM6DSV accel low-power, 120 Hz, tap detection on (est.)
    I_IMU_RUN_mA=0.65,           # accel + gyro high-performance
    I_TTP223_uA=3.5,             # TTP223 fast mode at 3 V (TDSEMIC datasheet)
    R_DIVIDER=2e6, I_PCM_uA=3.0, I_TP4054_BAT_uA=1.0,
    # motor LCM04084521-B1 (est.: 3 V brick ERM): ~85 mA running at 3 V, ~120 mA stall/start, 0.5 mH
    MOTOR_R=3.0 / 0.12, MOTOR_L=0.5e-3, HAPTIC_DUTY=190 / 255, I_MOTOR_RUN_mA=80.0,   # running (back-EMF) vs 120 mA start
    # TP4054 (datasheet): I = 1000 V / R_PROG, CV 4.2 V, end of charge at I/10, recharge at 4.05 V,
    # CHRG weak pull-down 8-35 uA after the end of charge; B5819WS ~0.3 V at 20 mA
    R_PROG=47e3, V_CV=4.2, V_RECHG=4.05, VCHG_IN=5.0, VF_D2=0.30, CHRG_WEAK_uA=(8, 35), R31=10e3,
    VIH=0.75 * 3.3, VIL=0.25 * 3.3,
    # LED KT-0805G (LCSC page: Vf 2.6-3.1 V), R50 33R, GPIO output ~25 ohm at 20 mA drive (est.)
    LED_VF=(2.6, 3.1), R50=33.0, R_GPIO=25.0,
    # EN RC: R1 10k, C11 1 uF
    R_EN=10e3, C_EN=1e-6,
    # touch: pad 22.5 mm2 under 3.3 mm of PLA (er ~3); TTP223 needs roughly 0.3-0.5 pF of finger change to trip
    # reliably with no Cs (est. from typical module behaviour: ~100 mm2 pads work through 3 mm)
    PAD_mm2=22.5, PLASTIC_mm=3.3, ER_PLA=3.0, TTP_MIN_pF=0.3,
    # firmware timings (lyra_ring.ino / lyra_power.h)
    IDLE_SLEEP_S=300, DOCK_IDLE_S=60, DOCK_SLEEP_S=120, DOCK_AWAKE_S=6.0, RESERVE_PCT=5,
)
OUT = []
def report(level, block, msg): OUT.append((level, block, msg)); print('  %-4s %-22s %s' % (level, block, msg))
ocv = lambda pct: np.interp(pct, A['OCV_PCT'], A['OCV_mV']) / 1000.0
pct_of = lambda v: np.interp(v * 1000, A['OCV_mV'], A['OCV_PCT'])

def ldo_out(vin, i):
    """3V3 rail (steady state): regulated, or in dropout follows VIN - I*R_do"""
    return min(A['LDO_V'], vin - i * A['LDO_RDO'])

def sag_3v3(ocv_v, i_pulse_mA, t_ms, r_cell, base_mA=A['I_ACTIVE_mA'], dt=1e-5):
    """time-step: cell (OCV, R) -> VBAT caps -> LDO -> 3V3 caps -> load pulse. Returns min 3V3 and min VBAT."""
    r = r_cell + A['R_PCM']; cb = A['C_VBAT_EFF_uF'] * 1e-6; co = A['C_3V3_EFF_uF'] * 1e-6
    vb = ocv_v - base_mA / 1000 * r; vo = ldo_out(vb, base_mA / 1000); vmin, vbmin = vo, vb
    for k in range(int((t_ms + 2) / 1000 / dt)):
        t = k * dt * 1000
        il = (i_pulse_mA if 1.0 <= t < 1.0 + t_ms else base_mA) / 1000
        # LDO pass element: in regulation it supplies il (output cap holds 3.3); in dropout it conducts (vb - vo)/R_do
        i_ldo = il if vb - il * A['LDO_RDO'] >= A['LDO_V'] else max(0.0, (vb - vo) / A['LDO_RDO'])
        vo += (i_ldo - il) / co * dt; vo = min(vo, A['LDO_V'])
        vt = ocv_v - i_ldo * r; vb = vt + (vb - vt) * np.exp(-dt / (r * cb))   # exact RC step: stable for any cell R
        vmin, vbmin = min(vmin, vo), min(vbmin, vb)
    return vmin, vbmin

print('LYRA ring v1.5 electrical / energy simulation')
# ------------------------------------------------------------------ 1. power-up: EN RC vs 3V3 ramp
t = np.linspace(0, 40e-3, 40001)
v3 = np.clip((t - 0.2e-3) / (A['LDO_TSTART_ms'] * 1e-3), 0, 1) * 3.3
ven = np.zeros_like(t); tau = A['R_EN'] * A['C_EN']
for k in range(1, len(t)): ven[k] = ven[k - 1] + (v3[k - 1] - ven[k - 1]) / tau * (t[k] - t[k - 1])
t_rail = t[np.argmax(v3 >= 3.0)]; t_en = t[np.argmax(ven >= A['VIH'])]
report('PASS' if t_en - t_rail > 1e-3 else 'FAIL', 'power-up EN delay',
       '3V3 good at %.2f ms, EN high at %.1f ms -> chip starts %.1f ms after the rail (Espressif: EN after VDD is stable)' % (t_rail * 1e3, t_en * 1e3, (t_en - t_rail) * 1e3))

# ------------------------------------------------------------------ 2. BLE bursts, boot calibration, motor: 3V3 sag vs charge
def threshold(i_mA, t_ms, r_cell, base=A['I_ACTIVE_mA'], vmin=A['VDD_MIN']):
    for p in np.arange(100, -0.5, -0.5):
        if sag_3v3(ocv(p), i_mA, t_ms, r_cell, base)[0] < vmin: return p + 0.5
    return 0.0
def max_r(i_mA, t_ms, base, pct, vmin):
    """highest cell resistance that keeps 3V3 >= vmin for this event at this charge"""
    lo, hi = 0.0, 10.0
    for _ in range(25):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if sag_3v3(ocv(pct), i_mA, t_ms, mid, base)[0] >= vmin else (lo, mid)
    return lo
motor_mA = A['I_MOTOR_RUN_mA']
cases = [('BLE radio event', A['I_RADIO_PEAK_mA'], A['T_RADIO_ms'], A['I_ACTIVE_mA']),
         ('BLE + motor buzz', A['I_RADIO_PEAK_mA'] + motor_mA, A['T_RADIO_ms'], A['I_ACTIVE_mA'] + motor_mA),
         ('boot RF cal (full)', A['I_BOOT_CAL_mA'], A['T_BOOT_CAL_ms'], 20.0)]
for name, i, tm, base in cases:
    rb = max_r(i, tm, base, A['RESERVE_PCT'] + 5, A['BOD']); rs = max_r(i, tm, base, 30, A['VDD_MIN'])
    pb = threshold(i, tm, A['R_CELL'], base, A['BOD'])
    lvl = 'PASS' if rb >= A['R_CELL_WORST'] else ('WARN' if rb >= A['R_CELL'] * 0.6 else 'FAIL')
    report(lvl, name, '%.0f mA for %.0f ms: no brown-out down to 10 %% charge if the cell is under %.1f ohm; in spec (3.0 V) at 30 %% '
           'under %.1f ohm. With a %.1f ohm cell it browns out below %.0f %%' % (i, tm, rb, rs, A['R_CELL'], pb))
vmin, _ = sag_3v3(ocv(A['RESERVE_PCT']), A['I_RADIO_PEAK_mA'] + motor_mA, 50.0, A['R_CELL_WORST'], A['I_ACTIVE_mA'] + motor_mA)
report('INFO', 'motor at reserve', 'worst case at %d %%: 3V3 dips to %.2f V while the motor runs (firmware skips haptics in reserve)' % (A['RESERVE_PCT'], vmin))

# ------------------------------------------------------------------ 3. motor switch-off spike (flyback D1)
i0 = min(4.2 * A['HAPTIC_DUTY'] / A['MOTOR_R'], 4.2 / A['MOTOR_R']); vd = 0.85 + 0.03 * np.log(max(i0, 1e-3) / 1e-3)
report('PASS' if 4.2 + vd < 30 * 0.8 else 'FAIL', 'motor flyback',
       'switch-off at %.0f mA: drain peaks at %.1f V (AO3400A rated 30 V); current decays in %.2f ms through D1'
       % (i0 * 1e3, 4.2 + vd, 3 * A['MOTOR_L'] / A['MOTOR_R'] * 1e3))

# ------------------------------------------------------------------ 4. LED current
for vf in A['LED_VF']:
    i = max(0.0, 3.3 - vf) / (A['R50'] + A['R_GPIO'])
    report('PASS' if i < 0.025 else 'WARN', 'LED current', 'Vf %.1f V: %.1f mA (GPIO limit 40 mA abs., KT-0805G 20 mA)' % (vf, i * 1e3))

# ------------------------------------------------------------------ 5. charger status line (CHRG_N, GPIO1)
r_par = 1 / (1 / A['R31'] + 1 / 45e3)        # + ESP32 internal pull-up enabled by the firmware
v_done = [3.3 - i * 1e-6 * r_par for i in A['CHRG_WEAK_uA']]
report('PASS' if min(v_done) > A['VIH'] else 'FAIL', 'CHRG_N levels',
       'charge done: %.2f-%.2f V (VIH %.2f) -> reads "not charging"; charging: open-drain on -> ~0 V; no charger: 3.30 V' % (min(v_done), max(v_done), A['VIH']))

# ------------------------------------------------------------------ 6. battery reading (1M/1M + 100 nF on GPIO4)
tau = 0.5e6 * 100e-9; droop = 2.0 * 10e-12 / 100e-9
report('PASS', 'VBAT ADC', 'filter tau %.0f ms (reading every 1 s); 8-sample burst droops the cap by %.2f mV (ADC sample cap ~10 pF); divider costs %.1f uA'
       % (tau * 1e3, droop * 1e3, 4.2 / A['R_DIVIDER'] * 1e6))

# ------------------------------------------------------------------ 7. touch signal through the plastic
c_f = 8.854e-12 * A['ER_PLA'] * A['PAD_mm2'] * 1e-6 / (A['PLASTIC_mm'] * 1e-3) * 1e12
need_mm = 8.854e-12 * A['ER_PLA'] * A['PAD_mm2'] * 1e-6 / (A['TTP_MIN_pF'] * 1e-12) * 1e3
report('PASS' if c_f >= A['TTP_MIN_pF'] else 'WARN', 'touch signal',
       'finger over the %.1f mm2 pad through %.1f mm PLA: ~%.2f pF (parallel-plate, ignores fringing); ~%.1f mm of plastic would give %.1f pF. '
       'Test the 3.3 mm coupon first' % (A['PAD_mm2'], A['PLASTIC_mm'], c_f, need_mm, A['TTP_MIN_pF']))

# ------------------------------------------------------------------ 8. energy budget / battery life
sleep_uA = (A['I_DEEP_uA'] + A['I_IMU_LP_uA'] + A['I_TTP223_uA'] + 4.0 / A['R_DIVIDER'] * 1e6 + A['LDO_IQ_uA']
            + A['I_PCM_uA'] + A['I_TP4054_BAT_uA'])
awake_mA = A['I_ACTIVE_mA'] + A['I_IMU_RUN_mA'] + A['I_TTP223_uA'] / 1000
usable = A['CAP_mAh'] * (1 - A['RESERVE_PCT'] / 100)
report('INFO', 'sleep current', '%.0f uA in deep sleep -> %.0f days on a full charge doing nothing' % (sleep_uA, usable / (sleep_uA / 1000) / 24))
report('INFO', 'awake current', '%.1f mA awake -> %.0f min of continuous use per charge' % (awake_mA, usable / awake_mA * 60))
for wakes in (5, 10, 20):
    for idle_s in (A['IDLE_SLEEP_S'], 60):
        use_s = 30
        mah = wakes * (idle_s + use_s) / 3600 * awake_mA + 24 * sleep_uA / 1000
        lvl = 'WARN' if (idle_s == A['IDLE_SLEEP_S'] and usable / mah < 2) else 'INFO'
        report(lvl, 'battery life', '%2d wake-ups/day, %3d s idle timeout: %.1f mAh/day -> %.1f days%s'
               % (wakes, idle_s, mah, usable / mah, '  (firmware now)' if idle_s == A['IDLE_SLEEP_S'] else '  (if IDLE_SLEEP_MS = 60 s)'))

# ------------------------------------------------------------------ 9. charging on the dock (TP4054 + firmware dock cycle)
def charge(start_pct, dock_firmware=True, dt=1.0):
    """CC/CV charger + cell (OCV + R) + ring load following the firmware's dock behaviour. Returns events."""
    i_set = 1000 / A['R_PROG'] * 1000; soc = start_pct; t = 0.0; done = False; t_full = None      # i_set in mA
    awake_until = A['DOCK_IDLE_S']; next_wake = None; v_hist = []
    while t < 6 * 3600:
        awake = t < awake_until if dock_firmware else True
        if dock_firmware and not awake:
            if next_wake is None: next_wake = t + A['DOCK_SLEEP_S']
            if t >= next_wake: awake_until = t + A['DOCK_AWAKE_S']; next_wake = None; awake = True
        i_sys = (awake_mA if awake else sleep_uA / 1000) / 1000
        r = A['R_CELL'] + A['R_PCM']; v_ocv = ocv(soc)
        headroom = A['VCHG_IN'] - A['VF_D2'] > A['V_CV'] + 0.1
        if done:
            i_ch = 0.0
            if v_ocv < A['V_RECHG']: done = False
        else:
            i_bat_cv = (A['V_CV'] - v_ocv) / r                      # current the cell takes at 4.2 V
            i_ch = min(i_set / 1000, i_bat_cv + i_sys) if headroom else 0.0
            if v_ocv > 4.0 and i_ch < i_set / 1000 / 10:
                done = True; t_full = t_full or t
        soc += (i_ch - i_sys) * dt / 3.6 / A['CAP_mAh'] * 100
        soc = min(max(soc, 0.0), 100.0); t += dt; v_hist.append(v_ocv)
    return t_full, soc
for fw, tag in ((True, 'firmware dock cycle (sleeps, checks in every 2 min)'), (False, 'if the ring stayed awake on the dock')):
    tf, soc = charge(5.0, fw)
    if tf: report('PASS' if fw else 'INFO', 'dock charging', '%s: 5 %% -> end of charge after %.0f min (%.0f %% at 6 h)' % (tag, tf / 60, soc))
    else: report('FAIL' if fw else 'INFO', 'dock charging', '%s: never reaches end of charge (%.0f %% at 6 h: awake draw %.1f mA > charge %.1f mA)' % (tag, soc, awake_mA, 1000 / A['R_PROG'] * 1000))
report('PASS' if A['VCHG_IN'] - A['VF_D2'] >= 4.5 else 'WARN', 'charger headroom',
       'pogo 5.0 V - D2 %.2f V = %.2f V at the TP4054 (needs > 4.2 V + dropout); TP4054 heat %.0f mW max'
       % (A['VF_D2'], A['VCHG_IN'] - A['VF_D2'], (A['VCHG_IN'] - A['VF_D2'] - 3.0) * 1000 / A['R_PROG'] * 1000))

n = {k: sum(1 for o in OUT if o[0] == k) for k in ('PASS', 'WARN', 'FAIL', 'INFO')}
print('RESULT: %(PASS)d pass, %(WARN)d warn, %(FAIL)d fail, %(INFO)d info' % n)
raise SystemExit(1 if n['FAIL'] else 0)
