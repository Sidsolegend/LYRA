import 'dart:async';
import 'dart:math';

/// LYRA core domain types — the contract every other file in the app is written
/// against. Two implementations of [LyraDevice] exist:
///
///   * [BleLyraDevice]  (ble_lyra_device.dart) — talks to the real ESP32 over
///     the Nordic-UART-style GATT service exposed by the CALIBRATION-STREAM
///     firmware (advertised as "LYRA-CAL").
///   * [MockLyraDevice] (below) — a hardware-free stand-in that fabricates
///     plausible gesture events, so the whole onboarding flow runs in a
///     simulator with no device attached.
///
/// The feature schema and value conventions here are taken straight from
/// `lyra_calibration_stream_new.ino`, which NOTIFIES one CSV row per detected
/// gesture window:
///
///   subject,label,peakGyro,ratio,durationCount,gySigned,gzSigned,
///   peakAccel,accelMean,accelStd,spikeCount,classified
///
/// Keeping these in lock-step with the firmware matters more than just keeping
/// the Dart compiler happy: the rows [GestureEvent] produces feed calibrate.py,
/// and the thresholds derived from them get written back to the device.

// ===========================================================================
// Connection state
// ===========================================================================

/// Lifecycle of the link to a LYRA device. Drives the connect screen and gates
/// navigation into the rest of the app (see main.dart).
enum LyraConnState { disconnected, connecting, connected }

// ===========================================================================
// Gesture taxonomy
// ===========================================================================

/// The validated gesture set. Order matters: the first three are the "real"
/// gestures the device can emit, and [none] (rejected / garbage window) is last
/// — recording_screen.dart relies on this by picking a random real gesture with
/// `GestureKind.values[rng.nextInt(3)]`, and the firmware classifier likewise
/// only ever returns FLICK / TWIST / PINCH / NONE.
enum GestureKind { flick, twist, pinch, none }

extension GestureKindCsv on GestureKind {
  /// The uppercase token used in the `label` / `classified` CSV columns and in
  /// the firmware's `classifyFastGesture` output. Round-trips with the parser
  /// in ble_lyra_device.dart.
  String get csvLabel {
    switch (this) {
      case GestureKind.flick:
        return 'FLICK';
      case GestureKind.twist:
        return 'TWIST';
      case GestureKind.pinch:
        return 'PINCH';
      case GestureKind.none:
        return 'NONE';
    }
  }
}

/// Direction of a directional gesture.
///
/// Sign convention is the firmware's (see `flickRight = peakGYSigned > 0` and
/// `twistCW = peakGZSigned > 0` in the HID build, mirrored by the direction
/// derivation in ble_lyra_device.dart):
///   * Flick — [positive] = right,        [negative] = left.
///   * Twist — [positive] = clockwise,    [negative] = counter-clockwise.
///   * Pinch — [none] (pinch has no direction).
enum GestureDir { none, positive, negative }

// ===========================================================================
// Gesture event
// ===========================================================================

/// One classified gesture window: the device's decision ([kind] / [direction])
/// plus the nine numeric features it was decided from. Every field is
/// non-nullable — the device streams a concrete number in every column for
/// every window, and the rest of the app (featuresOf, the calibrate derivation,
/// the custom-gesture template matcher) treats them as plain doubles/ints.
class GestureEvent {
  final GestureKind kind;
  final GestureDir direction;

  // --- the 9-feature schema (same set the on-device classifier uses) ---
  final double peakGyro; // max |gyro| over the window, dps
  final double ratio; // largest gyro axis / (sum of the other two)
  final int durationCount; // samples in-window above the gyro floor
  final double gySigned; // signed peak of the Y gyro axis (flick direction)
  final double gzSigned; // signed peak of the Z gyro axis (twist direction)
  final double peakAccel; // max |accel| magnitude over the window, g
  final double accelMean; // mean |accel| magnitude over the window, g
  final double accelStd; // std of |accel| magnitude (the pinch gate feature)
  final int spikeCount; // accel bursts crossing the trigger threshold

  const GestureEvent({
    required this.kind,
    required this.direction,
    required this.peakGyro,
    required this.ratio,
    required this.durationCount,
    required this.gySigned,
    required this.gzSigned,
    required this.peakAccel,
    required this.accelMean,
    required this.accelStd,
    required this.spikeCount,
  });

  /// This event as a 12-column CSV row, matching the firmware's column order
  /// and per-field precision exactly. [subject] and [label] are the ground-truth
  /// columns supplied by the calibration session; the trailing `classified`
  /// column is the device's own decision ([kind]).
  List<Object> csvRow(String subject, String label) => [
        subject,
        label,
        peakGyro.toStringAsFixed(1),
        ratio.toStringAsFixed(3),
        durationCount,
        gySigned.toStringAsFixed(1),
        gzSigned.toStringAsFixed(1),
        peakAccel.toStringAsFixed(3),
        accelMean.toStringAsFixed(3),
        accelStd.toStringAsFixed(3),
        spikeCount,
        kind.csvLabel,
      ];
}

// ===========================================================================
// Device interface
// ===========================================================================

/// What every screen in the app talks to, real hardware or not. The signatures
/// here are the contract [BleLyraDevice] implements; [MockLyraDevice] implements
/// the same surface against fabricated data.
abstract class LyraDevice {
  /// Connection-state changes (also exposed synchronously via [state]).
  Stream<LyraConnState> get connState;

  /// One [GestureEvent] per detected/simulated gesture window.
  Stream<GestureEvent> get gestures;

  /// Current connection state.
  LyraConnState get state;

  /// True for the simulator. Screens use this to show "Simulate …" controls
  /// instead of "perform the motion on your wrist" prompts.
  bool get isSimulated;

  /// Begin scanning/connecting. Implementations drive [connState] through
  /// connecting → connected (or back to disconnected on failure).
  Future<void> connect();

  /// Tear down the link.
  Future<void> disconnect();

  /// Simulator hook: emit a fabricated rep of [target]/[dir] on [gestures].
  /// A no-op on real hardware. When [forceWrong] is set the simulator emits a
  /// deliberately mismatched gesture, to exercise the rejection path.
  void simulateRep(GestureKind target, GestureDir dir, {bool forceWrong = false});

  // --- config write-back (app -> device); see the firmware's RX protocol ---

  /// Push the calibrated profile (`P,<gyroFloor>,<ratioCut>,<pinchGate>`).
  Future<bool> sendProfile(double gyroFloor, double ratioCutoff, double pinchGate);

  /// Push one custom-gesture template
  /// (`G,<name>,<action>,<m0..m8>,<s0..s8>,<thresh>`).
  Future<bool> sendCustomGesture(
      String name, String actionCode, List<double> mean, List<double> std, double thresh);

  /// Clear every stored custom gesture on the device (`C`).
  Future<bool> clearCustomGestures();
}

// ===========================================================================
// Mock device (simulator mode)
// ===========================================================================

/// Hardware-free [LyraDevice]. Connecting "succeeds" after a short beat, and
/// gestures only ever arrive through [simulateRep] (wired to the on-screen
/// "Simulate …" buttons). The fabricated feature values sit in the same ranges
/// the firmware would report for each gesture, so calibrate's derivation and the
/// custom-gesture matcher behave sensibly end-to-end.
///
/// Config write-backs simply report success — there is nothing on the other end.
class MockLyraDevice implements LyraDevice {
  final _connCtrl = StreamController<LyraConnState>.broadcast();
  final _gestureCtrl = StreamController<GestureEvent>.broadcast();
  final _rng = Random();
  LyraConnState _state = LyraConnState.disconnected;

  @override
  Stream<LyraConnState> get connState => _connCtrl.stream;
  @override
  Stream<GestureEvent> get gestures => _gestureCtrl.stream;
  @override
  LyraConnState get state => _state;
  @override
  bool get isSimulated => true;

  void _set(LyraConnState s) {
    _state = s;
    if (!_connCtrl.isClosed) _connCtrl.add(s);
  }

  @override
  Future<void> connect() async {
    _set(LyraConnState.connecting);
    await Future<void>.delayed(const Duration(milliseconds: 1100));
    _set(LyraConnState.connected);
  }

  @override
  Future<void> disconnect() async {
    _set(LyraConnState.disconnected);
  }

  @override
  void simulateRep(GestureKind target, GestureDir dir, {bool forceWrong = false}) {
    if (_gestureCtrl.isClosed) return;
    final kind = forceWrong ? _wrongKind(target) : target;
    // Pinch carries no direction; everything else honours the requested one.
    final d = kind == GestureKind.pinch ? GestureDir.none : dir;
    _gestureCtrl.add(_fabricate(kind, d));
  }

  GestureKind _wrongKind(GestureKind target) =>
      target == GestureKind.flick ? GestureKind.twist : GestureKind.flick;

  // Uniform jitter of +/- (|base| * frac). Bounded, so a fresh rep never lands
  // beyond ~1.15 sigma of a run of reps — the session's >2 sigma outlier gate
  // (calibration_session.dart) won't spuriously reject simulated reps.
  double _j(double base, double frac) =>
      base + (_rng.nextDouble() * 2 - 1) * base.abs() * frac;
  int _ji(int base, double frac, {int lo = 0, int hi = 60}) {
    final v = _j(base.toDouble(), frac).round();
    return v < lo ? lo : (v > hi ? hi : v);
  }

  /// Build a believable [GestureEvent] for [kind]/[dir]. Thresholds referenced:
  /// gyro floor 220, pinch/twist boundary 700, flick/twist ratio cut 1.2, pinch
  /// accelStd gate 0.40 — all from the calibration-stream firmware.
  GestureEvent _fabricate(GestureKind kind, GestureDir dir) {
    switch (kind) {
      case GestureKind.flick:
        // Y-dominant, well above the twist boundary, ratio comfortably > cut.
        final peak = _j(1080, 0.05);
        final sign = dir == GestureDir.negative ? -1.0 : 1.0;
        return GestureEvent(
          kind: GestureKind.flick,
          direction: dir == GestureDir.none ? GestureDir.positive : dir,
          peakGyro: peak,
          ratio: _j(2.4, 0.08),
          durationCount: _ji(12, 0.20),
          gySigned: sign * peak,
          gzSigned: _j(40, 0.6),
          peakAccel: _j(1.8, 0.10),
          accelMean: _j(1.05, 0.04),
          accelStd: _j(0.30, 0.12),
          spikeCount: _ji(2, 0.5, hi: 8),
        );
      case GestureKind.twist:
        // Z-dominant, above the boundary, ratio at/under the cut (axes balanced).
        final peak = _j(940, 0.05);
        final sign = dir == GestureDir.negative ? -1.0 : 1.0;
        return GestureEvent(
          kind: GestureKind.twist,
          direction: dir == GestureDir.none ? GestureDir.positive : dir,
          peakGyro: peak,
          ratio: _j(0.85, 0.10),
          durationCount: _ji(14, 0.20),
          gySigned: _j(45, 0.6),
          gzSigned: sign * peak,
          peakAccel: _j(1.55, 0.10),
          accelMean: _j(1.05, 0.04),
          accelStd: _j(0.24, 0.12),
          spikeCount: _ji(2, 0.5, hi: 8),
        );
      case GestureKind.pinch:
        // Between floor and boundary, with accelStd above the pinch gate.
        return GestureEvent(
          kind: GestureKind.pinch,
          direction: GestureDir.none,
          peakGyro: _j(380, 0.10),
          ratio: _j(1.0, 0.15),
          durationCount: _ji(6, 0.30),
          gySigned: _j(60, 0.6),
          gzSigned: _j(60, 0.6),
          peakAccel: _j(2.2, 0.12),
          accelMean: _j(1.10, 0.05),
          accelStd: _j(0.62, 0.10),
          spikeCount: _ji(3, 0.40, hi: 8),
        );
      case GestureKind.none:
        // Idle / stray motion: below the gyro floor, low accel variance.
        return GestureEvent(
          kind: GestureKind.none,
          direction: GestureDir.none,
          peakGyro: _j(90, 0.5),
          ratio: _j(0.6, 0.30),
          durationCount: _ji(1, 1.0, hi: 4),
          gySigned: _j(30, 0.8),
          gzSigned: _j(30, 0.8),
          peakAccel: _j(1.2, 0.15),
          accelMean: _j(1.0, 0.03),
          accelStd: _j(0.12, 0.30),
          spikeCount: _ji(1, 1.0, hi: 3),
        );
    }
  }

  @override
  Future<bool> sendProfile(double gyroFloor, double ratioCutoff, double pinchGate) async => true;

  @override
  Future<bool> sendCustomGesture(
          String name, String actionCode, List<double> mean, List<double> std, double thresh) async =>
      true;

  @override
  Future<bool> clearCustomGestures() async => true;

  /// Release stream controllers. Called from the connect screen's dispose().
  void dispose() {
    _connCtrl.close();
    _gestureCtrl.close();
  }
}
