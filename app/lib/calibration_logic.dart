import 'dart:math';
import 'lyra_device.dart';

/// A wearer's personalized thresholds. Defaults mirror calibrate.py / firmware.
class CalibrationProfile {
  final double gyroFloor;
  final double ratioCutoff;
  final double pinchAccelStd;
  final List<String> notes;
  const CalibrationProfile({
    required this.gyroFloor,
    required this.ratioCutoff,
    required this.pinchAccelStd,
    this.notes = const [],
  });

  static const defaults =
      CalibrationProfile(gyroFloor: 220, ratioCutoff: 1.2, pinchAccelStd: 0.40);

  Map<String, dynamic> toJson() => {
        'MIN_GYRO_FLOOR': gyroFloor.round(),
        'RATIO_CUTOFF': double.parse(ratioCutoff.toStringAsFixed(2)),
        'MIN_PINCH_ACCEL_STD': double.parse(pinchAccelStd.toStringAsFixed(2)),
      };

  bool get isDefault =>
      gyroFloor == defaults.gyroFloor &&
      ratioCutoff == defaults.ratioCutoff &&
      pinchAccelStd == defaults.pinchAccelStd;
}

double _pctl(List<double> v, double p) {
  if (v.isEmpty) return double.nan;
  final s = [...v]..sort();
  if (s.length == 1) return s.first;
  final k = (s.length - 1) * (p / 100.0);
  final lo = k.floor(), hi = k.ceil();
  if (lo == hi) return s[lo];
  return s[lo] + (s[hi] - s[lo]) * (k - lo);
}

double _clamp(double v, double lo, double hi) => v < lo ? lo : (v > hi ? hi : v);

/// Dart port of calibrate.py's derive(). Sets each threshold in the gap between
/// the wearer's gesture distribution and their resting/noise distribution.
///
/// PROVISIONAL: the percentile points and clamps mirror calibrate.py's current,
/// single-person-derived values. Confirm/tune them against multi-person data
/// before trusting this in production — that validation is calibrate.py's job.
/// (The app also can't hold out and validate on ~10 reps; calibrate.py does.)
CalibrationProfile deriveProfile({
  required List<GestureEvent> flick,
  required List<GestureEvent> twist,
  required List<GestureEvent> pinch,
  required List<GestureEvent> noise,
}) {
  final notes = <String>[];
  var gyroFloor = CalibrationProfile.defaults.gyroFloor;
  var ratioCutoff = CalibrationProfile.defaults.ratioCutoff;
  var pinchGate = CalibrationProfile.defaults.pinchAccelStd;

  // Pinch sensitivity (accelStd gate): gap between pinch (low) and noise (high).
  final pinchStd = pinch.map((e) => e.accelStd).toList();
  final noiseStd = noise.map((e) => e.accelStd).toList();
  if (pinchStd.length >= 4 && noiseStd.length >= 4) {
    final pinchLow = _pctl(pinchStd, 10); // keep ~90% of real pinches
    final noiseHigh = _pctl(noiseStd, 90); // reject ~90% of incidental motion
    double gate;
    if (pinchLow > noiseHigh) {
      gate = (pinchLow + noiseHigh) / 2;
      notes.add('Pinch sensitivity placed in a clean gap.');
    } else {
      gate = pinchLow; // overlap — stay conservative (full rigor: calibrate.py)
      notes.add('Pinch and idle motion overlap — kept conservative.');
    }
    pinchGate = _clamp(gate, 0.15, 0.80);
  } else {
    notes.add('Not enough pinch/idle samples — kept default sensitivity.');
  }

  // Motion threshold (gyro floor): only ever lowered, so no real gesture is dropped.
  final realGyro = [...flick, ...twist, ...pinch].map((e) => e.peakGyro).toList();
  if (realGyro.length >= 6) {
    final low = _pctl(realGyro, 5);
    gyroFloor = _clamp(min(CalibrationProfile.defaults.gyroFloor, low * 0.85), 120, 300);
    notes.add('Motion threshold tuned to your gesture strength.');
  }

  // Flick/twist split (ratio cutoff): gap between flick (low) and twist (high).
  final flickR = flick.map((e) => e.ratio).toList();
  final twistR = twist.map((e) => e.ratio).toList();
  if (flickR.length >= 4 && twistR.length >= 4) {
    final fLow = _pctl(flickR, 10), tHigh = _pctl(twistR, 90);
    if (fLow > tHigh) {
      ratioCutoff = _clamp((fLow + tHigh) / 2, 0.8, 2.0);
      notes.add('Flick/twist boundary tuned to how you move.');
    }
  }

  return CalibrationProfile(
    gyroFloor: gyroFloor,
    ratioCutoff: ratioCutoff,
    pinchAccelStd: pinchGate,
    notes: notes,
  );
}
