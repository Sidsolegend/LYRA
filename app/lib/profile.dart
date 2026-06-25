import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Dominant hand. LYRA's gesture *directions* are read off fixed axes, so the
/// wearer's hand mostly matters for how we phrase setup, not the classifier.
enum Hand { right, left }

extension HandLabel on Hand {
  String get label => this == Hand.right ? 'Right hand' : 'Left hand';
}

/// The user's setup. Immutable; mutated through [ProfileStore].
@immutable
class UserProfile {
  final String name;
  final Hand hand;
  final int activeModeIndex; // index into gestureModes (see gesture_modes.dart)
  final bool calibrated;

  const UserProfile({
    this.name = '',
    this.hand = Hand.right,
    this.activeModeIndex = 0,
    this.calibrated = false,
  });

  UserProfile copyWith({String? name, Hand? hand, int? activeModeIndex, bool? calibrated}) =>
      UserProfile(
        name: name ?? this.name,
        hand: hand ?? this.hand,
        activeModeIndex: activeModeIndex ?? this.activeModeIndex,
        calibrated: calibrated ?? this.calibrated,
      );

  String get displayName => name.trim().isEmpty ? 'there' : name.trim();
}

/// App-wide profile state. Plain [ChangeNotifier] (built into Flutter — no
/// provider/riverpod needed). Singleton so any screen can read/update it;
/// wrap UI in a `ListenableBuilder(listenable: ProfileStore.instance, ...)`.
///
/// PERSISTED via shared_preferences: call [load] once in main() before
/// runApp(); every mutation saves in the background, so name / hand / mode /
/// calibrated survive an app kill.
class ProfileStore extends ChangeNotifier {
  ProfileStore._();
  static final ProfileStore instance = ProfileStore._();

  static const _kName = 'profile_name';
  static const _kHand = 'profile_hand';
  static const _kMode = 'profile_mode';
  static const _kCalibrated = 'profile_calibrated';

  UserProfile _p = const UserProfile();
  UserProfile get profile => _p;

  /// Restore the saved profile. Call once in main() before runApp().
  Future<void> load() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final handIndex =
          (prefs.getInt(_kHand) ?? 0).clamp(0, Hand.values.length - 1);
      _p = UserProfile(
        name: prefs.getString(_kName) ?? '',
        hand: Hand.values[handIndex],
        activeModeIndex: prefs.getInt(_kMode) ?? 0,
        calibrated: prefs.getBool(_kCalibrated) ?? false,
      );
      notifyListeners();
    } catch (_) {
      // First run / unreadable store: keep the in-memory defaults.
    }
  }

  Future<void> _save() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_kName, _p.name);
      await prefs.setInt(_kHand, _p.hand.index);
      await prefs.setInt(_kMode, _p.activeModeIndex);
      await prefs.setBool(_kCalibrated, _p.calibrated);
    } catch (_) {/* best-effort; UI state already updated */}
  }

  void _set(UserProfile p) {
    _p = p;
    notifyListeners();
    _save(); // fire-and-forget; persistence shouldn't block the UI
  }

  void setName(String n) => _set(_p.copyWith(name: n));
  void setHand(Hand h) => _set(_p.copyWith(hand: h));
  void setActiveMode(int i) => _set(_p.copyWith(activeModeIndex: i));
  void markCalibrated() => _set(_p.copyWith(calibrated: true));
}
