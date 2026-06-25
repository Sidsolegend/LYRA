import 'package:flutter/material.dart';
import 'theme.dart';
import 'profile.dart';

/// A mapping of gestures to actions for a given context. The same wrist motions
/// mean different things per mode. (Pushing the active mode onto the device is
/// the firmware write-back step — see the note on the screen.)
class GestureMode {
  final String name;
  final String summary;
  final List<MapEntry<String, String>> mappings; // gesture -> action
  const GestureMode(this.name, this.summary, this.mappings);
}

const gestureModes = <GestureMode>[
  GestureMode('Media', 'Music and video', [
    MapEntry('Flick right', 'Next track'),
    MapEntry('Flick left', 'Previous track'),
    MapEntry('Twist up', 'Volume up'),
    MapEntry('Twist down', 'Volume down'),
    MapEntry('Pinch', 'Play / pause'),
  ]),
  GestureMode('Presentation', 'Slides and talks', [
    MapEntry('Flick right', 'Next slide'),
    MapEntry('Flick left', 'Previous slide'),
    MapEntry('Twist up', 'Start presenting'),
    MapEntry('Twist down', 'End presenting'),
    MapEntry('Pinch', 'Black the screen'),
  ]),
  GestureMode('Reading', 'Docs and the web', [
    MapEntry('Flick right', 'Page down'),
    MapEntry('Flick left', 'Page up'),
    MapEntry('Twist up', 'Scroll up'),
    MapEntry('Twist down', 'Scroll down'),
    MapEntry('Pinch', 'Add a bookmark'),
  ]),
];

class ModesScreen extends StatefulWidget {
  const ModesScreen({super.key});
  @override
  State<ModesScreen> createState() => _ModesScreenState();
}

class _ModesScreenState extends State<ModesScreen> {
  // Seed from the saved profile so reopening the screen reflects the real
  // active mode instead of always snapping back to 0.
  late int active =
      ProfileStore.instance.profile.activeModeIndex.clamp(0, gestureModes.length - 1);

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.page),
          children: [
            const Text('What your gestures do', style: AppText.largeTitle),
            const SizedBox(height: 8),
            const Text('The same motions can mean different things. Pick a mode for what you’re doing.',
                style: AppText.subhead),
            const SizedBox(height: AppSpacing.gapL),
            for (var i = 0; i < gestureModes.length; i++) ...[
              _ModeCard(
                mode: gestureModes[i],
                selected: i == active,
                onTap: () {
                  ProfileStore.instance.setActiveMode(i); // persist the choice
                  setState(() => active = i);
                },
              ),
              const SizedBox(height: AppSpacing.gap),
            ],
            const SizedBox(height: 4),
            const Text(
                'Saved as your preference. On LYRA itself the built-in gestures always use the Media mapping today — other modes (slides, scrolling) need a firmware update that can send non-media keys.',
                style: AppText.footnote),
            const SizedBox(height: AppSpacing.page),
          ],
        ),
      ),
    );
  }
}

class _ModeCard extends StatelessWidget {
  final GestureMode mode;
  final bool selected;
  final VoidCallback onTap;
  const _ModeCard({required this.mode, required this.selected, required this.onTap});

  @override
  Widget build(BuildContext context) {
    return AppCard(
      onTap: onTap,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(mode.name, style: AppText.title2),
                    const SizedBox(height: 2),
                    Text(mode.summary, style: AppText.subhead),
                  ],
                ),
              ),
              Icon(
                selected ? Icons.check_circle : Icons.circle_outlined,
                color: selected ? AppColors.accent : AppColors.hairline,
              ),
            ],
          ),
          const SizedBox(height: 14),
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
    );
  }
}
