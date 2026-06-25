import 'dart:async';
import 'dart:math';
import 'package:flutter/foundation.dart';
import 'lyra_device.dart';
import 'calibration_logic.dart';

/// One thing we ask the wearer to perform, with how-to + the action it controls.
class GestureTarget {
  final GestureKind kind;
  final GestureDir dir;
  final String title; // "Flick right"
  final String howTo; // plain-language instruction
  final String action; // "Next track"
  const GestureTarget(this.kind, this.dir, this.title, this.howTo, this.action);

  bool matches(GestureEvent e) {
    if (e.kind != kind) return false;
    if (dir != GestureDir.none && e.direction != dir) return false;
    return true;
  }
}

const kRepsPerGesture = 10;
const kNoiseSeconds = 15;

const calibrationTargets = <GestureTarget>[
  GestureTarget(GestureKind.flick, GestureDir.positive, 'Flick right',
      'A quick, sharp wrist snap to the right, then relax.', 'Next track'),
  GestureTarget(GestureKind.flick, GestureDir.negative, 'Flick left',
      'A quick, sharp wrist snap to the left, then relax.', 'Previous track'),
  GestureTarget(GestureKind.twist, GestureDir.positive, 'Twist clockwise',
      'Rotate your wrist clockwise, like turning a knob up.', 'Volume up'),
  GestureTarget(GestureKind.twist, GestureDir.negative, 'Twist counter-clockwise',
      'Rotate your wrist counter-clockwise, like turning a knob down.', 'Volume down'),
  GestureTarget(GestureKind.pinch, GestureDir.none, 'Pinch',
      'Grab the air — close your hand into a fist, then open.', 'Play / pause'),
];

enum SessionPhase { intro, recording, noise, done }

class RepFeedback {
  final bool accepted;
  final String message;
  const RepFeedback(this.accepted, this.message);
}

/// Drives the guided onboarding: prompt -> capture -> quality-gate -> re-prompt,
/// 10 clean reps per gesture, then a short noise capture. Produces a labeled
/// dataset (12-col schema) ready for the calibrate.py derivation step.
class CalibrationSession extends ChangeNotifier {
  CalibrationSession(this._device, {this.subject = 'me'}) {
    _sub = _device.gestures.listen(_onGesture);
  }

  final LyraDevice _device;
  final String subject;
  late final StreamSubscription<GestureEvent> _sub;

  SessionPhase phase = SessionPhase.intro;
  int targetIndex = 0;
  final Map<int, List<GestureEvent>> _reps = {}; // targetIndex -> accepted reps
  final List<GestureEvent> _noise = [];
  RepFeedback? lastFeedback;
  int noiseRemaining = kNoiseSeconds;
  Timer? _noiseTimer;

  GestureTarget get currentTarget => calibrationTargets[targetIndex];
  int get currentCount => _reps[targetIndex]?.length ?? 0;
  int get totalTargets => calibrationTargets.length;
  int get totalAccepted => _reps.values.fold(0, (s, l) => s + l.length);
  int get noiseCount => _noise.length;

  void start() {
    phase = SessionPhase.recording;
    notifyListeners();
  }

  void restart() {
    phase = SessionPhase.intro;
    targetIndex = 0;
    _reps.clear();
    _noise.clear();
    lastFeedback = null;
    noiseRemaining = kNoiseSeconds;
    _noiseTimer?.cancel();
    notifyListeners();
  }

  void _onGesture(GestureEvent e) {
    if (phase == SessionPhase.recording) {
      _handleRecordingRep(e);
    } else if (phase == SessionPhase.noise) {
      _noise.add(e); // everything here is incidental motion; no accept/reject
      notifyListeners();
    }
  }

  void _handleRecordingRep(GestureEvent e) {
    final target = currentTarget;
    if (e.kind == GestureKind.none) {
      lastFeedback = const RepFeedback(false, "Didn't catch that one — try again.");
      notifyListeners();
      return;
    }
    if (!target.matches(e)) {
      lastFeedback = RepFeedback(false,
          "That read as ${_describe(e)} — let's try ${target.title.toLowerCase()} again.");
      notifyListeners();
      return;
    }
    final reps = _reps.putIfAbsent(targetIndex, () => []);
    if (_isOutlier(e, reps, target.kind)) {
      lastFeedback = const RepFeedback(
          false, 'That one looked different from your others — try to match your previous reps.');
      notifyListeners();
      return;
    }
    reps.add(e);
    if (reps.length >= kRepsPerGesture) {
      lastFeedback = RepFeedback(true, '\u2713 ${target.title} complete!');
      _advance();
    } else {
      lastFeedback = RepFeedback(true, 'Got it — ${reps.length} of $kRepsPerGesture.');
    }
    notifyListeners();
  }

  void _advance() {
    if (targetIndex < calibrationTargets.length - 1) {
      targetIndex++;
    } else {
      _startNoise();
    }
  }

  void _startNoise() {
    phase = SessionPhase.noise;
    noiseRemaining = kNoiseSeconds;
    _noiseTimer = Timer.periodic(const Duration(seconds: 1), (t) {
      noiseRemaining--;
      if (noiseRemaining <= 0) {
        t.cancel();
        phase = SessionPhase.done;
      }
      notifyListeners();
    });
  }

  double _keyFeature(GestureEvent e, GestureKind k) =>
      k == GestureKind.pinch ? e.accelStd : e.peakGyro;

  // Reject a rep that's a >2 sigma outlier on the gesture's key feature,
  // once there are enough reps to have a stable mean/std (Day 7 A, step 2).
  bool _isOutlier(GestureEvent e, List<GestureEvent> reps, GestureKind k) {
    if (reps.length < 4) return false;
    final vals = reps.map((r) => _keyFeature(r, k)).toList();
    final mean = vals.reduce((a, b) => a + b) / vals.length;
    final variance =
        vals.map((v) => (v - mean) * (v - mean)).reduce((a, b) => a + b) / vals.length;
    final std = variance <= 0 ? 1.0 : sqrt(variance);
    return (_keyFeature(e, k) - mean).abs() > 2 * std;
  }

  String _describe(GestureEvent e) {
    final base = e.kind.csvLabel.toLowerCase();
    if (e.kind == GestureKind.flick || e.kind == GestureKind.twist) {
      final d = e.direction == GestureDir.negative
          ? (e.kind == GestureKind.flick ? 'left' : 'counter-clockwise')
          : (e.kind == GestureKind.flick ? 'right' : 'clockwise');
      return '$base $d';
    }
    return 'a $base';
  }

  /// Accepted reps + noise as CSV rows (12-col schema; feeds calibrate.py).
  List<List<Object>> exportRows() {
    final rows = <List<Object>>[];
    for (var i = 0; i < calibrationTargets.length; i++) {
      for (final e in _reps[i] ?? const <GestureEvent>[]) {
        rows.add(e.csvRow(subject, calibrationTargets[i].kind.csvLabel));
      }
    }
    for (final e in _noise) {
      rows.add(e.csvRow(subject, 'GARBAGE'));
    }
    return rows;
  }

  /// Compute this wearer's personalized thresholds from the reps just collected.
  /// (Provisional — see calibration_logic.dart. The app shows it; trusting/pushing
  /// it to the device is the validated, post-multi-person step.)
  CalibrationProfile computeProfile() {
    List<GestureEvent> forKind(GestureKind k) {
      final out = <GestureEvent>[];
      for (var i = 0; i < calibrationTargets.length; i++) {
        if (calibrationTargets[i].kind == k) out.addAll(_reps[i] ?? const []);
      }
      return out;
    }

    return deriveProfile(
      flick: forKind(GestureKind.flick),
      twist: forKind(GestureKind.twist),
      pinch: forKind(GestureKind.pinch),
      noise: _noise,
    );
  }

  @override
  void dispose() {
    _sub.cancel();
    _noiseTimer?.cancel();
    super.dispose();
  }
}
