import 'dart:async';
import 'package:flutter/material.dart';
import 'package:permission_handler/permission_handler.dart';
import 'theme.dart';
import 'profile.dart';
import 'lyra_device.dart';
import 'ble_lyra_device.dart';
import 'custom_gesture.dart';
import 'gesture_modes.dart';
import 'gesture_guide.dart';
import 'custom_gesture_screen.dart';
import 'recording_screen.dart';

/// Set to false to run on the simulator (no hardware). True talks to the real
/// ESP32 running the calibration-stream firmware (advertised as LYRA-CAL).
const bool kUseRealDevice = true;

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized(); // needed before plugin/prefs calls
  // Restore persisted state before the first frame so the UI opens correct.
  await ProfileStore.instance.load();
  await CustomGestureStore.instance.load();
  runApp(const LyraApp());
}

/// Request the runtime permissions flutter_blue_plus needs to scan/connect.
/// On Android 12+ that's BLUETOOTH_SCAN + BLUETOOTH_CONNECT; on older Android
/// it's location. permission_handler resolves the not-applicable ones to
/// granted per-platform, so checking scan+connect is sufficient and safe.
Future<bool> ensureBlePermissions() async {
  final statuses = await [
    Permission.bluetoothScan,
    Permission.bluetoothConnect,
    Permission.locationWhenInUse,
  ].request();
  final scanOk = statuses[Permission.bluetoothScan]?.isGranted ?? false;
  final connectOk = statuses[Permission.bluetoothConnect]?.isGranted ?? false;
  return scanOk && connectOk;
}

class LyraApp extends StatelessWidget {
  const LyraApp({super.key});
  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'LYRA',
      debugShowCheckedModeBanner: false,
      theme: buildTheme(),
      home: const ConnectScreen(),
    );
  }
}

// ============================================================================
class ConnectScreen extends StatefulWidget {
  const ConnectScreen({super.key});
  @override
  State<ConnectScreen> createState() => _ConnectScreenState();
}

class _ConnectScreenState extends State<ConnectScreen> {
  final LyraDevice device = kUseRealDevice ? BleLyraDevice() : MockLyraDevice();
  LyraConnState state = LyraConnState.disconnected;
  StreamSubscription<LyraConnState>? _sub;
  bool _navigated = false;

  @override
  void initState() {
    super.initState();
    _sub = device.connState.listen((s) {
      setState(() => state = s);
      // Re-allow navigation if the link drops, so a later reconnect re-enters Home.
      if (s == LyraConnState.disconnected) {
        _navigated = false;
        // T7/T8: the real device reports failures via `lastError` instead of
        // throwing (BleLyraDevice A1). Surface it so a failed scan/connect isn't
        // a silent no-op — the user sees WHY (e.g. "LYRA-CAL not found").
        final err = device is BleLyraDevice ? (device as BleLyraDevice).lastError : null;
        if (err != null && mounted) {
          ScaffoldMessenger.of(context)
              .showSnackBar(SnackBar(content: Text(err)));
        }
      }
      if (s == LyraConnState.connected && mounted && !_navigated) {
        _navigated = true;
        Navigator.of(context)
            .push(MaterialPageRoute(builder: (_) => HomeScreen(device: device)))
            // Returning to this (still-mounted) screen re-arms navigation, so
            // tapping Connect again isn't a no-op.
            .then((_) {
          if (mounted) _navigated = false;
        });
      }
    });
  }

  @override
  void dispose() {
    _sub?.cancel();
    if (device is MockLyraDevice) {
      (device as MockLyraDevice).dispose();
    } else if (device is BleLyraDevice) {
      (device as BleLyraDevice).dispose();
    }
    super.dispose();
  }

  // For the real device, get Bluetooth permission first; the scan finds nothing
  // without it on Android 12+. The simulator needs none.
  Future<void> _connect() async {
    if (!device.isSimulated) {
      final granted = await ensureBlePermissions();
      if (!granted) {
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
            content: Text('Bluetooth permission is needed to find LYRA. Enable it in Settings.'),
          ));
        }
        return;
      }
    }
    await device.connect();
  }

  @override
  Widget build(BuildContext context) {
    final connecting = state == LyraConnState.connecting;
    return Scaffold(
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.page),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Spacer(flex: 3),
              Semantics(
                header: true,
                child: const Text('LYRA',
                    style: TextStyle(
                        fontSize: 56, fontWeight: FontWeight.w700, letterSpacing: -1.5, color: AppColors.textPrimary)),
              ),
              const SizedBox(height: 6),
              const Text('Control by gesture.', style: AppText.title2),
              const SizedBox(height: 18),
              const Text(
                'A quick setup teaches LYRA your hand, so the gestures fit you — not whoever set it up.',
                style: AppText.body,
              ),
              const Spacer(flex: 4),
              if (device.isSimulated)
                const Padding(
                  padding: EdgeInsets.only(bottom: 12),
                  child: Center(child: Text('Simulated device — no hardware needed', style: AppText.footnote)),
                ),
              PrimaryButton('Connect', loading: connecting, onPressed: connecting ? null : _connect),
              const SizedBox(height: 8),
            ],
          ),
        ),
      ),
    );
  }
}

// ============================================================================
class HomeScreen extends StatelessWidget {
  final LyraDevice device;
  const HomeScreen({super.key, required this.device});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: ListenableBuilder(
          listenable: ProfileStore.instance,
          builder: (context, _) {
            final p = ProfileStore.instance.profile;
            return ListView(
              padding: const EdgeInsets.symmetric(horizontal: AppSpacing.page),
              children: [
                const SizedBox(height: 12),
                Text(p.name.trim().isEmpty ? 'LYRA' : 'Hi, ${p.displayName}', style: AppText.largeTitle),
                const SizedBox(height: 6),
                Row(children: const [
                  Icon(Icons.circle, size: 9, color: AppColors.success),
                  SizedBox(width: 6),
                  Text('Connected',
                      style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600, color: AppColors.success)),
                ]),
                const SizedBox(height: AppSpacing.gapL),
                _HomeTile(
                  icon: Icons.school_outlined,
                  title: 'How to use the gestures',
                  subtitle: 'Learn the four motions and how to make them land.',
                  onTap: () => Navigator.push(
                      context, MaterialPageRoute(builder: (_) => const GestureGuideScreen())),
                ),
                const SizedBox(height: AppSpacing.gap),
                _HomeTile(
                  icon: Icons.gesture,
                  title: 'Set up your gestures',
                  subtitle: p.calibrated
                      ? 'Calibrated. Tap to run it again.'
                      : 'Teach LYRA your hand — about two minutes.',
                  badge: p.calibrated ? 'Done' : null,
                  onTap: () => Navigator.push(
                      context, MaterialPageRoute(builder: (_) => RecordingScreen(device: device))),
                ),
                const SizedBox(height: AppSpacing.gap),
                _HomeTile(
                  icon: Icons.tune,
                  title: 'Gesture modes',
                  subtitle: 'Currently: ${gestureModes[p.activeModeIndex.clamp(0, gestureModes.length - 1)].name}.',
                  onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ModesScreen())),
                ),
                const SizedBox(height: AppSpacing.gap),
                _HomeTile(
                  icon: Icons.auto_awesome,
                  title: 'Custom gestures',
                  subtitle: 'Record your own motion. Experimental.',
                  onTap: () => Navigator.push(
                      context, MaterialPageRoute(builder: (_) => CustomGestureScreen(device: device))),
                ),
                const SizedBox(height: AppSpacing.gap),
                _HomeTile(
                  icon: Icons.person_outline,
                  title: 'Profile',
                  subtitle: 'Your name, hand, and setup.',
                  onTap: () => Navigator.push(
                      context, MaterialPageRoute(builder: (_) => ProfileScreen(device: device))),
                ),
                const SizedBox(height: AppSpacing.page),
              ],
            );
          },
        ),
      ),
    );
  }
}

class _HomeTile extends StatelessWidget {
  final IconData icon;
  final String title;
  final String subtitle;
  final String? badge;
  final VoidCallback onTap;
  const _HomeTile({required this.icon, required this.title, required this.subtitle, required this.onTap, this.badge});

  @override
  Widget build(BuildContext context) {
    return AppCard(
      onTap: onTap,
      child: Row(
        children: [
          Container(
            height: 44,
            width: 44,
            decoration: const BoxDecoration(color: AppColors.accentSoft, shape: BoxShape.circle),
            child: Icon(icon, color: AppColors.accent),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: AppText.headline),
                const SizedBox(height: 2),
                Text(subtitle, style: AppText.subhead),
              ],
            ),
          ),
          if (badge != null) ...[
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
              decoration: BoxDecoration(
                  color: AppColors.success.withValues(alpha: 0.12), borderRadius: BorderRadius.circular(20)),
              child: Text(badge!,
                  style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: AppColors.success)),
            ),
            const SizedBox(width: 8),
          ],
          const Icon(Icons.chevron_right, color: AppColors.textSecondary),
        ],
      ),
    );
  }
}

// ============================================================================
class ProfileScreen extends StatelessWidget {
  final LyraDevice device;
  const ProfileScreen({super.key, required this.device});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Profile')),
      body: SafeArea(
        child: ListenableBuilder(
          listenable: ProfileStore.instance,
          builder: (context, _) {
            final p = ProfileStore.instance.profile;
            final mode = gestureModes[p.activeModeIndex.clamp(0, gestureModes.length - 1)];
            return ListView(
              padding: const EdgeInsets.symmetric(horizontal: AppSpacing.page),
              children: [
                const SizedBox(height: 8),
                Center(
                  child: Column(children: [
                    Container(
                      height: 76,
                      width: 76,
                      decoration: const BoxDecoration(color: AppColors.accentSoft, shape: BoxShape.circle),
                      child: const Icon(Icons.person, color: AppColors.accent, size: 38),
                    ),
                    const SizedBox(height: 12),
                    Text(p.displayName == 'there' ? 'Your profile' : p.displayName, style: AppText.title),
                  ]),
                ),
                const SizedBox(height: AppSpacing.gapL),

                const Text('YOUR NAME', style: AppText.footnote),
                const SizedBox(height: 8),
                _NameField(initial: p.name, onChanged: ProfileStore.instance.setName),
                const SizedBox(height: AppSpacing.gapL),

                const Text('WRIST YOU WEAR IT ON', style: AppText.footnote),
                const SizedBox(height: 8),
                _HandToggle(hand: p.hand, onChanged: ProfileStore.instance.setHand),
                const SizedBox(height: AppSpacing.gapL),

                const Text('SETUP', style: AppText.footnote),
                const SizedBox(height: 8),
                AppCard(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Row(children: [
                      Icon(p.calibrated ? Icons.check_circle : Icons.radio_button_unchecked,
                          color: p.calibrated ? AppColors.success : AppColors.textSecondary),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Text(p.calibrated ? 'Gestures calibrated to you' : 'Gestures not set up yet',
                            style: AppText.headline),
                      ),
                    ]),
                    const SizedBox(height: 14),
                    PrimaryButton(
                      p.calibrated ? 'Recalibrate' : 'Set up gestures',
                      onPressed: () => Navigator.push(
                          context, MaterialPageRoute(builder: (_) => RecordingScreen(device: device))),
                    ),
                  ]),
                ),
                const SizedBox(height: AppSpacing.gapL),

                const Text('ACTIVE MODE', style: AppText.footnote),
                const SizedBox(height: 8),
                AppCard(
                  onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ModesScreen())),
                  child: Row(children: [
                    Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text(mode.name, style: AppText.title2),
                        const SizedBox(height: 2),
                        Text(mode.summary, style: AppText.subhead),
                      ]),
                    ),
                    const Icon(Icons.chevron_right, color: AppColors.textSecondary),
                  ]),
                ),
                const SizedBox(height: AppSpacing.gapL),

                Center(
                  child: Text('LYRA stays disarmed until you double-flick — nothing fires by accident.',
                      style: AppText.footnote, textAlign: TextAlign.center),
                ),
                const SizedBox(height: AppSpacing.page),
              ],
            );
          },
        ),
      ),
    );
  }
}

class _NameField extends StatefulWidget {
  final String initial;
  final ValueChanged<String> onChanged;
  const _NameField({required this.initial, required this.onChanged});
  @override
  State<_NameField> createState() => _NameFieldState();
}

class _NameFieldState extends State<_NameField> {
  late final TextEditingController _c = TextEditingController(text: widget.initial);

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return TextField(
      controller: _c,
      onChanged: widget.onChanged,
      textCapitalization: TextCapitalization.words,
      style: AppText.body,
      decoration: InputDecoration(
        hintText: 'Add your name',
        filled: true,
        fillColor: AppColors.surface,
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
        enabledBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: AppColors.hairline)),
        focusedBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: AppColors.accent, width: 1.6)),
      ),
    );
  }
}

class _HandToggle extends StatelessWidget {
  final Hand hand;
  final ValueChanged<Hand> onChanged;
  const _HandToggle({required this.hand, required this.onChanged});

  @override
  Widget build(BuildContext context) {
    return Row(children: [
      for (final h in Hand.values) ...[
        Expanded(
          child: GestureDetector(
            onTap: () => onChanged(h),
            behavior: HitTestBehavior.opaque,
            child: Container(
              height: 50,
              alignment: Alignment.center,
              decoration: BoxDecoration(
                color: hand == h ? AppColors.accent : AppColors.surface,
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: hand == h ? AppColors.accent : AppColors.hairline),
              ),
              child: Text(h.label,
                  style: TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.w600,
                      color: hand == h ? Colors.white : AppColors.textPrimary)),
            ),
          ),
        ),
        if (h != Hand.values.last) const SizedBox(width: 12),
      ],
    ]);
  }
}
