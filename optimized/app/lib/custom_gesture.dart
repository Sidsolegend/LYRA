import 'dart:convert';
import 'dart:math';
import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'lyra_device.dart';

// OPTIMIZED DUPLICATE of app/lib/custom_gesture.dart.
// Only change (#6): distance() now floors each std[j] at match time, mirroring
// the firmware's `t.std[j] > 1e-3f ? t.std[j] : 1e-3f` guard (customDistance,
// newlyra_final.ino:289). The original app floored std only at TEMPLATE BUILD
// time (fromReps, lines 107-111); a template loaded from JSON, or any zero-std
// feature, made distance() divide by zero -> NaN -> the gesture silently never
// matched. Flooring inside distance() makes the app's matcher numerically
// identical to the device's and crash-proof on any stored template.

/// The 9 features pulled from a GestureEvent, fixed order, signed gyro folded to
/// magnitude — identical to the on-device feature set the built-in classifier uses.
List<double> featuresOf(GestureEvent e) => [
      e.peakGyro,
      e.ratio,
      e.durationCount.toDouble(),
      e.gySigned.abs(),
      e.gzSigned.abs(),
      e.peakAccel,
      e.accelMean,
      e.accelStd,
      e.spikeCount.toDouble(),
    ];

const List<String> kFeatureNames = [
  'peakGyro', 'ratio', 'durationCount', 'absGy', 'absGz',
  'peakAccel', 'accelMean', 'accelStd', 'spikeCount',
];

/// Lower bound on a feature's spread used in [CustomGesture.distance], matching
/// the firmware's 1e-3f std floor so app-side and device-side matching agree.
const double kStdFloor = 1e-3;

/// RMS z-score (averaged over features) at or below this counts as a match.
/// ~2 sigma of average wiggle. Deliberately not loose.
const double kCustomMatchThreshold = 2.2;

/// Recommended number of reps to record. Few examples by design — this is the
/// honest limit, and the reason custom gestures are less reliable.
const int kCustomCaptureTarget = 8;

/// Hard cap on stored custom gestures, matching the firmware's `MAX_CUSTOM 4`.
/// The device silently drops a 5th, so we never let the app create one.
const int kMaxCustomGestures = 4;

/// The actions the device firmware can fire (one ASCII code per action — see the
/// RX `G,<name>,<action>,…` protocol). A custom gesture must map to one of these
/// for hands-free use, so the UI picks from this fixed set rather than free text.
class CustomAction {
  final String code; // 'P' 'N' 'B' 'U' 'D' 'M'
  final String label;
  const CustomAction(this.code, this.label);
}

const List<CustomAction> kCustomActions = [
  CustomAction('P', 'Play / pause'),
  CustomAction('N', 'Next track'),
  CustomAction('B', 'Previous track'),
  CustomAction('U', 'Volume up'),
  CustomAction('D', 'Volume down'),
  CustomAction('M', 'Mute'),
];

CustomAction _actionForCode(String code) =>
    kCustomActions.firstWhere((a) => a.code == code, orElse: () => kCustomActions.first);

/// A user-defined gesture stored as a per-feature mean + spread (a diagonal
/// Gaussian template). Recognition is a standardized distance to that mean —
/// classic nearest-centroid / template matching.
///
/// HONEST LIMITS (surfaced in the UI):
///  - Built from ~8 examples in a feature space tuned for the original 5
///    gestures, so it is less reliable than the built-in four.
///  - For hands-free daily use it must be synced to the device ([CustomGestureStore.syncTo])
///    and the daily-use firmware flashed; the device then matches it the same way,
///    but only fires when the built-in classifier returns NONE and LYRA is armed.
@immutable
class CustomGesture {
  final String name;
  final String action; // human label, e.g. "Mute"
  final String actionCode; // device action code, e.g. "M" (one of kCustomActions)
  final List<double> mean;
  final List<double> std;
  final int sampleCount;

  const CustomGesture({
    required this.name,
    required this.action,
    required this.actionCode,
    required this.mean,
    required this.std,
    required this.sampleCount,
  });

  /// Build a template from recorded feature rows. Each feature's spread is
  /// floored so a near-constant feature can't dominate the distance (and to
  /// avoid divide-by-zero from too few, too-similar reps).
  factory CustomGesture.fromReps(
      String name, String action, String actionCode, List<List<double>> reps) {
    final d = kFeatureNames.length;
    final n = reps.length;
    final mean = List<double>.filled(d, 0);
    for (final r in reps) {
      for (var j = 0; j < d; j++) mean[j] += r[j];
    }
    for (var j = 0; j < d; j++) mean[j] /= n;

    final std = List<double>.filled(d, 0);
    for (final r in reps) {
      for (var j = 0; j < d; j++) {
        final dv = r[j] - mean[j];
        std[j] += dv * dv;
      }
    }
    for (var j = 0; j < d; j++) {
      std[j] = sqrt(std[j] / n);
      final floor = max(mean[j].abs() * 0.15, 0.05);
      if (std[j] < floor) std[j] = floor;
    }
    return CustomGesture(
        name: name, action: action, actionCode: actionCode, mean: mean, std: std, sampleCount: n);
  }

  Map<String, dynamic> toJson() => {
        'name': name,
        'action': action,
        'actionCode': actionCode,
        'mean': mean,
        'std': std,
        'sampleCount': sampleCount,
      };

  factory CustomGesture.fromJson(Map<String, dynamic> j) {
    final mean = (j['mean'] as List).map((e) => (e as num).toDouble()).toList();
    final code = (j['actionCode'] as String?) ?? 'P';
    return CustomGesture(
      name: j['name'] as String? ?? 'Gesture',
      // Older saves had no actionCode; fall back to the label for the code's action.
      action: j['action'] as String? ?? _actionForCode(code).label,
      actionCode: code,
      mean: mean,
      std: (j['std'] as List).map((e) => (e as num).toDouble()).toList(),
      sampleCount: (j['sampleCount'] as num?)?.toInt() ?? mean.length,
    );
  }

  /// Standardized distance of an event to this template (RMS z-score; lower = closer).
  ///
  /// FIX #6: each std is floored to [kStdFloor] here (not only at build time), so
  /// a zero-std feature — from a JSON-loaded template or degenerate reps — can no
  /// longer produce a divide-by-zero / NaN that silently kills the match. This is
  /// exactly the guard the firmware applies (`sd = std>1e-3f ? std : 1e-3f`).
  double distance(GestureEvent e) {
    final x = featuresOf(e);
    double s = 0;
    for (var j = 0; j < mean.length; j++) {
      final sd = std[j] > kStdFloor ? std[j] : kStdFloor;
      final z = (x[j] - mean[j]) / sd;
      s += z * z;
    }
    return sqrt(s / mean.length);
  }

  /// 0..1 confidence for display (1 at the centroid, 0 at the match threshold).
  double confidence(GestureEvent e) =>
      (1 - distance(e) / kCustomMatchThreshold).clamp(0.0, 1.0);
}

/// Persisted list of custom gestures + the live matcher. Stored as a single
/// JSON blob in shared_preferences; call [load] once in main() before runApp().
class CustomGestureStore extends ChangeNotifier {
  CustomGestureStore._();
  static final CustomGestureStore instance = CustomGestureStore._();

  static const _prefsKey = 'custom_gestures_v1';

  final List<CustomGesture> _items = [];
  List<CustomGesture> get items => List.unmodifiable(_items);
  bool get isFull => _items.length >= kMaxCustomGestures;

  /// Restore saved gestures. Call once in main() before runApp().
  Future<void> load() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final raw = prefs.getString(_prefsKey);
      if (raw == null) return;
      final decoded = (jsonDecode(raw) as List)
          .map((e) => CustomGesture.fromJson(e as Map<String, dynamic>))
          .toList();
      _items
        ..clear()
        ..addAll(decoded.take(kMaxCustomGestures));
      notifyListeners();
    } catch (_) {
      // Corrupt / first run: start empty rather than crash.
    }
  }

  Future<void> _save() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_prefsKey, jsonEncode(_items.map((g) => g.toJson()).toList()));
    } catch (_) {/* best-effort */}
  }

  /// Returns false (no-op) if already at the firmware cap.
  bool add(CustomGesture g) {
    if (isFull) return false;
    _items.add(g);
    notifyListeners();
    _save();
    return true;
  }

  void removeAt(int i) {
    _items.removeAt(i);
    notifyListeners();
    _save();
  }

  /// Push the whole set to the device: clear what's stored, then send each
  /// (capped at the firmware's 4). No-op success on the simulator. Returns
  /// false if any BLE write fails (e.g. not connected).
  Future<bool> syncTo(LyraDevice device) async {
    if (!await device.clearCustomGestures()) return false;
    for (final g in _items.take(kMaxCustomGestures)) {
      final ok = await device.sendCustomGesture(
          g.name, g.actionCode, g.mean, g.std, kCustomMatchThreshold);
      if (!ok) return false;
    }
    return true;
  }

  /// Closest custom gesture within threshold, or null if none is a confident match.
  CustomGesture? bestMatch(GestureEvent e) {
    CustomGesture? best;
    var bestDist = kCustomMatchThreshold;
    for (final g in _items) {
      final dist = g.distance(e);
      if (dist < bestDist) {
        bestDist = dist;
        best = g;
      }
    }
    return best;
  }
}
