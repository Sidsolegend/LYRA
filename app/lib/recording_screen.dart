import 'dart:math';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter/semantics.dart';
import 'theme.dart';
import 'profile.dart';
import 'lyra_device.dart';
import 'calibration_session.dart';

class RecordingScreen extends StatefulWidget {
  final LyraDevice device;
  const RecordingScreen({super.key, required this.device});
  @override
  State<RecordingScreen> createState() => _RecordingScreenState();
}

class _RecordingScreenState extends State<RecordingScreen> {
  late final CalibrationSession session;
  final _rng = Random();
  RepFeedback? _lastSeen;
  SessionPhase _lastPhase = SessionPhase.intro;

  @override
  void initState() {
    super.initState();
    session = CalibrationSession(widget.device);
    session.addListener(_onChange);
  }

  // Side effects on change: haptics + screen-reader announcements (eyes-free).
  void _onChange() {
    final fb = session.lastFeedback;
    if (fb != null && fb != _lastSeen) {
      _lastSeen = fb;
      fb.accepted ? HapticFeedback.mediumImpact() : HapticFeedback.heavyImpact();
      _announce(fb.message);
    }
    if (session.phase != _lastPhase) {
      _lastPhase = session.phase;
      if (session.phase == SessionPhase.noise) {
        _announce('Almost done. Hold still for $kNoiseSeconds seconds.');
      } else if (session.phase == SessionPhase.done) {
        // Calibration finished: commit the calibrated flag so HomeScreen /
        // ProfileScreen reflect it. (Fires exactly once — guarded by phase change.)
        ProfileStore.instance.markCalibrated();
        _announce('You are set up.');
      }
    }
    if (mounted) setState(() {});
  }

  // Screen-reader announcement. SemanticsService.announce was deprecated after
  // Flutter 3.35 in favour of sendAnnouncement(view, ...); guard on `mounted`
  // so View.of(context) always has a live element to resolve against.
  void _announce(String message) {
    if (!mounted) return;
    SemanticsService.sendAnnouncement(View.of(context), message, TextDirection.ltr);
  }

  @override
  void dispose() {
    session.removeListener(_onChange);
    session.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    switch (session.phase) {
      case SessionPhase.intro:
        return _IntroView(onStart: session.start);
      case SessionPhase.recording:
        return _RecordingView(session: session, device: widget.device);
      case SessionPhase.noise:
        return _NoiseView(
          session: session,
          device: widget.device,
          onSimulateStray: () =>
              widget.device.simulateRep(GestureKind.values[_rng.nextInt(3)], GestureDir.none),
        );
      case SessionPhase.done:
        return _DoneView(session: session, device: widget.device);
    }
  }
}

// Scrollable content with a pinned bottom action.
class _Page extends StatelessWidget {
  final Widget child;
  final Widget? action;
  final bool showBack;
  const _Page({required this.child, this.action, this.showBack = true});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(automaticallyImplyLeading: showBack, toolbarHeight: showBack ? kToolbarHeight : 12),
      body: SafeArea(
        top: false,
        child: Column(
          children: [
            Expanded(
              child: SingleChildScrollView(
                padding: const EdgeInsets.fromLTRB(AppSpacing.page, 8, AppSpacing.page, 8),
                child: child,
              ),
            ),
            if (action != null)
              Padding(padding: const EdgeInsets.fromLTRB(AppSpacing.page, 4, AppSpacing.page, 16), child: action),
          ],
        ),
      ),
    );
  }
}

IconData _glyph(GestureKind k, GestureDir d) {
  switch (k) {
    case GestureKind.flick:
      return d == GestureDir.negative ? Icons.west : Icons.east;
    case GestureKind.twist:
      return d == GestureDir.negative ? Icons.rotate_left : Icons.rotate_right;
    case GestureKind.pinch:
      return Icons.back_hand;
    case GestureKind.none:
      return Icons.gesture;
  }
}

// --- intro ------------------------------------------------------------------
class _IntroView extends StatelessWidget {
  final VoidCallback onStart;
  const _IntroView({required this.onStart});
  @override
  Widget build(BuildContext context) {
    return _Page(
      action: PrimaryButton('Start', onPressed: onStart),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const SizedBox(height: 8),
          const Text('Set up your gestures', style: AppText.largeTitle),
          const SizedBox(height: 12),
          Text('Five gestures, $kRepsPerGesture times each, then a short still moment.',
              style: AppText.body),
          const SizedBox(height: AppSpacing.gapL),
          const _Step('Do each gesture the way that feels natural.'),
          const _Step('Keep it consistent — that’s all that matters.'),
          const _Step('A buzz means it counted. A prompt means try again.'),
        ],
      ),
    );
  }
}

class _Step extends StatelessWidget {
  final String text;
  const _Step(this.text);
  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 14),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Padding(
            padding: EdgeInsets.only(top: 3),
            child: Icon(Icons.check_circle, size: 20, color: AppColors.accent),
          ),
          const SizedBox(width: 12),
          Expanded(child: Text(text, style: AppText.body)),
        ],
      ),
    );
  }
}

// --- recording (the signature moment) --------------------------------------
class _RecordingView extends StatelessWidget {
  final CalibrationSession session;
  final LyraDevice device;
  const _RecordingView({required this.session, required this.device});

  @override
  Widget build(BuildContext context) {
    final t = session.currentTarget;
    final fb = session.lastFeedback;

    return _Page(
      action: device.isSimulated
          ? PrimaryButton('Simulate a rep', onPressed: () => device.simulateRep(t.kind, t.dir))
          : const Center(
              child: Padding(
                padding: EdgeInsets.only(bottom: 12),
                child: Text('Do the gesture now', style: AppText.headline),
              ),
            ),
      child: Column(
        children: [
          const SizedBox(height: 4),
          Text('Gesture ${session.targetIndex + 1} of ${session.totalTargets}', style: AppText.footnote),
          const SizedBox(height: AppSpacing.gapL),
          // signature: the gesture glyph, ringed by rep progress
          Semantics(
            label: '${t.title}. ${session.currentCount} of $kRepsPerGesture recorded.',
            child: SizedBox(
              width: 188,
              height: 188,
              child: Stack(
                alignment: Alignment.center,
                children: [
                  SizedBox(
                    width: 188,
                    height: 188,
                    child: CircularProgressIndicator(
                      value: session.currentCount / kRepsPerGesture,
                      strokeWidth: 6,
                      backgroundColor: AppColors.hairline,
                      valueColor: const AlwaysStoppedAnimation(AppColors.accent),
                    ),
                  ),
                  Container(
                    width: 148,
                    height: 148,
                    decoration: const BoxDecoration(color: AppColors.accentSoft, shape: BoxShape.circle),
                    child: Icon(_glyph(t.kind, t.dir), size: 60, color: AppColors.accent),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: AppSpacing.gapL),
          Text(t.title, style: AppText.title),
          const SizedBox(height: 8),
          _Tag(t.action),
          const SizedBox(height: 16),
          Text(t.howTo, style: AppText.subhead, textAlign: TextAlign.center),
          const SizedBox(height: 20),
          Text('${session.currentCount} of $kRepsPerGesture', style: AppText.headline),
          const SizedBox(height: 16),
          SizedBox(height: 28, child: fb == null ? null : _Feedback(fb)),
        ],
      ),
    );
  }
}

class _Tag extends StatelessWidget {
  final String label;
  const _Tag(this.label);
  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
      decoration: BoxDecoration(color: AppColors.bg, borderRadius: BorderRadius.circular(20), border: Border.all(color: AppColors.hairline)),
      child: Text(label, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: AppColors.textSecondary)),
    );
  }
}

class _Feedback extends StatelessWidget {
  final RepFeedback fb;
  const _Feedback(this.fb);
  @override
  Widget build(BuildContext context) {
    final color = fb.accepted ? AppColors.success : AppColors.warn;
    return Row(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        Icon(fb.accepted ? Icons.check_circle : Icons.refresh, size: 18, color: color),
        const SizedBox(width: 6),
        Flexible(
          child: Text(fb.message,
              style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600, color: color), textAlign: TextAlign.center),
        ),
      ],
    );
  }
}

// --- noise capture ----------------------------------------------------------
class _NoiseView extends StatelessWidget {
  final CalibrationSession session;
  final LyraDevice device;
  final VoidCallback onSimulateStray;
  const _NoiseView({required this.session, required this.device, required this.onSimulateStray});

  @override
  Widget build(BuildContext context) {
    final done = (kNoiseSeconds - session.noiseRemaining) / kNoiseSeconds;
    return _Page(
      action: device.isSimulated ? SecondaryButton('Simulate stray motion', onPressed: onSimulateStray) : null,
      child: Column(
        children: [
          const SizedBox(height: 8),
          const Text('Almost done', style: AppText.largeTitle),
          const SizedBox(height: 12),
          const Text('Hold mostly still and make small, idle movements — the way you normally would. This teaches LYRA what to ignore.',
              style: AppText.body, textAlign: TextAlign.center),
          const SizedBox(height: AppSpacing.gapL + 8),
          Semantics(
            label: '${session.noiseRemaining} seconds left',
            child: SizedBox(
              width: 170,
              height: 170,
              child: Stack(
                alignment: Alignment.center,
                children: [
                  SizedBox(
                    width: 170,
                    height: 170,
                    child: CircularProgressIndicator(
                      value: done,
                      strokeWidth: 6,
                      backgroundColor: AppColors.hairline,
                      valueColor: const AlwaysStoppedAnimation(AppColors.accent),
                    ),
                  ),
                  Text('${session.noiseRemaining}',
                      style: const TextStyle(fontSize: 52, fontWeight: FontWeight.w700, color: AppColors.textPrimary)),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),
          const Text('seconds left', style: AppText.subhead),
        ],
      ),
    );
  }
}

// --- completion -------------------------------------------------------------
class _DoneView extends StatelessWidget {
  final CalibrationSession session;
  final LyraDevice device;
  const _DoneView({required this.session, required this.device});

  @override
  Widget build(BuildContext context) {
    final profile = session.computeProfile();
    return _Page(
      showBack: false,
      action: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          PrimaryButton('Done', onPressed: () {
            // Push the tuned thresholds to the device (P,<floor>,<ratio>,<gate>).
            // Fire-and-forget: the phone-side profile is already committed, and
            // on the simulator this is a no-op. The firmware persists it to NVS.
            device.sendProfile(profile.gyroFloor, profile.ratioCutoff, profile.pinchAccelStd);
            Navigator.of(context).pop();
          }),
          SecondaryButton('Set up again', onPressed: session.restart),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const SizedBox(height: 12),
          const Icon(Icons.check_circle, color: AppColors.success, size: 64),
          const SizedBox(height: 16),
          const Text('You’re set up', style: AppText.largeTitle),
          const SizedBox(height: 8),
          Text('LYRA is tuned to your hand — ${session.totalAccepted} gesture reps and ${session.noiseCount} idle samples.',
              style: AppText.body),
          const SizedBox(height: AppSpacing.gapL),
          AppCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('What LYRA learned', style: AppText.title2),
                const SizedBox(height: 12),
                if (profile.notes.isEmpty)
                  const Text('Your gestures matched the defaults — nothing to adjust.', style: AppText.subhead)
                else
                  for (final n in profile.notes)
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 5),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Padding(
                            padding: EdgeInsets.only(top: 3),
                            child: Icon(Icons.check, size: 18, color: AppColors.accent),
                          ),
                          const SizedBox(width: 10),
                          Expanded(child: Text(n, style: AppText.body)),
                        ],
                      ),
                    ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          const Text('Provisional — confirmed once we’ve tested a few different people.', style: AppText.footnote),
          const SizedBox(height: AppSpacing.gap),
          Theme(
            data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
            child: ExpansionTile(
              tilePadding: EdgeInsets.zero,
              childrenPadding: EdgeInsets.zero,
              title: const Text('Developer details', style: AppText.headline),
              children: [
                _Mono('profile  ${profile.toJson()}'),
                const SizedBox(height: 10),
                _Mono(_csvString(session)),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _Mono extends StatelessWidget {
  final String text;
  const _Mono(this.text);
  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(color: AppColors.bg, borderRadius: BorderRadius.circular(10), border: Border.all(color: AppColors.hairline)),
      child: SelectableText(text, style: const TextStyle(fontFamily: 'monospace', fontSize: 11, color: AppColors.textPrimary)),
    );
  }
}

String _csvString(CalibrationSession s) {
  const header = 'subject,label,peakGyro,ratio,durationCount,gySigned,gzSigned,'
      'peakAccel,accelMean,accelStd,spikeCount,classified';
  final rows = s.exportRows();
  final preview = rows.take(16).map((r) => r.join(',')).toList();
  final extra = rows.length > 16 ? ['... (${rows.length - 16} more rows)'] : <String>[];
  return [header, ...preview, ...extra].join('\n');
}
