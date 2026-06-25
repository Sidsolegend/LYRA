import 'package:flutter/material.dart';
import 'theme.dart';
import 'profile.dart';
import 'gesture_modes.dart';

/// One gesture's how-to. The tips are the real conclusions from the
/// multi-subject study, phrased for a user (twist-firmness, flick reliability,
/// the arm/disarm safety, the wrist-rotation accessibility note).
class _Guide {
  final IconData icon;
  final String name;
  final String role;
  final String how;
  final String tip;
  final bool warn;
  const _Guide(this.icon, this.name, this.role, this.how, this.tip, {this.warn = false});
}

const _guides = <_Guide>[
  _Guide(
    Icons.swipe,
    'Flick',
    'Skip forward / back',
    'A quick, sharp snap of the wrist — like flicking a drop of water off your fingertip. Flick right, or flick left.',
    'The most reliable gesture: recognised in 100% of our testing across everyone who tried it. Keep it crisp and it just works.',
  ),
  _Guide(
    Icons.rotate_right,
    'Twist',
    'Volume up / down',
    'Rotate your forearm firmly — like turning a doorknob or a key. One way for up, the other for down.',
    'Be deliberate here. In testing, gentle or half-twists were the single most-missed gesture — a small rotation reads as nothing. If a full wrist rotation is hard for you, remap volume onto flicks in Gesture Modes.',
    warn: true,
  ),
  _Guide(
    Icons.pinch,
    'Pinch',
    'Play / pause',
    'A firm, quick squeeze of your fingers — crisp, not slow.',
    'Make it sharp. A soft, drawn-out pinch may not register; a quick grab does.',
  ),
  _Guide(
    Icons.touch_app,
    'Double-flick',
    'Arm / disarm LYRA',
    'Two quick flicks in a row, within about a second of each other.',
    'LYRA ignores every gesture until you arm it — so scratching your head or reaching for something never triggers anything. Double-flick again to switch it off.',
  ),
];

class GestureGuideScreen extends StatelessWidget {
  const GestureGuideScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final modeIndex = ProfileStore.instance.profile.activeModeIndex
        .clamp(0, gestureModes.length - 1);
    final mode = gestureModes[modeIndex];

    return Scaffold(
      appBar: AppBar(title: const Text('How to gesture')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.page),
          children: [
            const SizedBox(height: 4),
            const Text('Four motions', style: AppText.largeTitle),
            const SizedBox(height: 8),
            const Text(
              'Wear LYRA snug on your wrist. Every motion is meant to be deliberate — a clear, confident move, not a tiny twitch.',
              style: AppText.subhead,
            ),
            const SizedBox(height: AppSpacing.gapL),
            for (final g in _guides) ...[
              _GuideCard(g),
              const SizedBox(height: AppSpacing.gap),
            ],
            const SizedBox(height: 4),
            AppCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Right now, in ${mode.name} mode', style: AppText.title2),
                  const SizedBox(height: 4),
                  const Text('What each motion does depends on your mode — change it in Gesture Modes.',
                      style: AppText.subhead),
                  const SizedBox(height: 12),
                  const Divider(height: 1, color: AppColors.hairline),
                  const SizedBox(height: 10),
                  for (final m in mode.mappings)
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 5),
                      child: Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Text(m.key, style: AppText.subhead),
                          Text(m.value, style: AppText.headline),
                        ],
                      ),
                    ),
                ],
              ),
            ),
            const SizedBox(height: AppSpacing.gapL),
          ],
        ),
      ),
    );
  }
}

class _GuideCard extends StatelessWidget {
  final _Guide g;
  const _GuideCard(this.g);

  @override
  Widget build(BuildContext context) {
    return AppCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                height: 44,
                width: 44,
                decoration: const BoxDecoration(color: AppColors.accentSoft, shape: BoxShape.circle),
                child: Icon(g.icon, color: AppColors.accent),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(g.name, style: AppText.title2),
                    const SizedBox(height: 2),
                    Text(g.role, style: AppText.subhead),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 14),
          Text(g.how, style: AppText.body),
          const SizedBox(height: 12),
          Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: g.warn ? const Color(0xFFFFF4EA) : AppColors.accentSoft,
              borderRadius: BorderRadius.circular(12),
            ),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Icon(g.warn ? Icons.priority_high : Icons.lightbulb_outline,
                    size: 18, color: g.warn ? AppColors.warn : AppColors.accent),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    g.tip,
                    style: TextStyle(
                        fontSize: 14,
                        height: 1.4,
                        fontWeight: FontWeight.w500,
                        color: g.warn ? AppColors.warn : AppColors.textPrimary),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
