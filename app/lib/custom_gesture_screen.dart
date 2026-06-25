import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'theme.dart';
import 'lyra_device.dart';
import 'custom_gesture.dart';

// ============================================================================
class CustomGestureScreen extends StatelessWidget {
  final LyraDevice device;
  const CustomGestureScreen({super.key, required this.device});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Custom gestures')),
      body: SafeArea(
        child: ListenableBuilder(
          listenable: CustomGestureStore.instance,
          builder: (context, _) {
            final items = CustomGestureStore.instance.items;
            return ListView(
              padding: const EdgeInsets.symmetric(horizontal: AppSpacing.page),
              children: [
                const SizedBox(height: 4),
                const Text('Your own gestures', style: AppText.largeTitle),
                const SizedBox(height: 12),
                const _Disclaimer(),
                const SizedBox(height: AppSpacing.gapL),
                if (items.isEmpty)
                  const Padding(
                    padding: EdgeInsets.symmetric(vertical: 8),
                    child: Text('No custom gestures yet. Record one below.', style: AppText.subhead),
                  )
                else
                  for (var i = 0; i < items.length; i++) ...[
                    _CustomTile(
                      g: items[i],
                      onDelete: () {
                        CustomGestureStore.instance.removeAt(i);
                        // Keep the device in step: re-push the remaining set.
                        if (!device.isSimulated) CustomGestureStore.instance.syncTo(device);
                      },
                    ),
                    const SizedBox(height: AppSpacing.gap),
                  ],
                const SizedBox(height: 4),
                PrimaryButton(
                  items.length >= kMaxCustomGestures
                      ? 'Limit reached ($kMaxCustomGestures max)'
                      : 'Record a new gesture',
                  onPressed: items.length >= kMaxCustomGestures
                      ? null
                      : () => Navigator.push(context,
                          MaterialPageRoute(builder: (_) => _CustomCaptureScreen(device: device))),
                ),
                if (items.isNotEmpty && !device.isSimulated)
                  SecondaryButton(
                    'Sync ${items.length} to LYRA',
                    onPressed: () async {
                      final ok = await CustomGestureStore.instance.syncTo(device);
                      if (!context.mounted) return;
                      ScaffoldMessenger.of(context).showSnackBar(SnackBar(
                        content: Text(ok
                            ? 'Synced to LYRA. Flash the daily-use firmware to use them hands-free.'
                            : 'Couldn’t reach LYRA — make sure it’s connected, then try again.'),
                      ));
                    },
                  ),
                if (items.isNotEmpty)
                  SecondaryButton(
                    'Test recognition',
                    onPressed: () => Navigator.push(
                        context, MaterialPageRoute(builder: (_) => _CustomTestScreen(device: device))),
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

class _Disclaimer extends StatelessWidget {
  const _Disclaimer();
  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(color: const Color(0xFFFFF4EA), borderRadius: BorderRadius.circular(14)),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Icon(Icons.priority_high, size: 18, color: AppColors.warn),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              'Experimental — expect it to be less accurate than the built-in four, since each is learned from only a handful of examples in a signal space tuned for the originals. Tested live here while connected. For hands-free daily use, sync it to LYRA (up to $kMaxCustomGestures) and flash the daily-use firmware — it then fires only when no built-in gesture matches and LYRA is armed.',
              style: TextStyle(fontSize: 13.5, height: 1.42, fontWeight: FontWeight.w500, color: AppColors.warn),
            ),
          ),
        ],
      ),
    );
  }
}

class _CustomTile extends StatelessWidget {
  final CustomGesture g;
  final VoidCallback onDelete;
  const _CustomTile({required this.g, required this.onDelete});
  @override
  Widget build(BuildContext context) {
    return AppCard(
      child: Row(
        children: [
          Container(
            height: 44,
            width: 44,
            decoration: const BoxDecoration(color: AppColors.accentSoft, shape: BoxShape.circle),
            child: const Icon(Icons.auto_awesome, color: AppColors.accent),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(g.name, style: AppText.headline),
                const SizedBox(height: 2),
                Text('${g.action} · learned from ${g.sampleCount} reps', style: AppText.subhead),
              ],
            ),
          ),
          IconButton(
            onPressed: onDelete,
            icon: const Icon(Icons.delete_outline, color: AppColors.textSecondary),
          ),
        ],
      ),
    );
  }
}

// ============================================================================
enum _Phase { define, record, review }

class _CustomCaptureScreen extends StatefulWidget {
  final LyraDevice device;
  const _CustomCaptureScreen({required this.device});
  @override
  State<_CustomCaptureScreen> createState() => _CustomCaptureScreenState();
}

class _CustomCaptureScreenState extends State<_CustomCaptureScreen> {
  _Phase _phase = _Phase.define;
  final _nameC = TextEditingController();
  CustomAction? _action; // chosen on-device action (replaces free-text field)
  final List<List<double>> _reps = [];
  StreamSubscription<GestureEvent>? _sub;
  CustomGesture? _built;

  @override
  void initState() {
    super.initState();
    _sub = widget.device.gestures.listen((e) {
      if (_phase != _Phase.record || _reps.length >= kCustomCaptureTarget) return;
      HapticFeedback.mediumImpact();
      _reps.add(featuresOf(e));
      if (_reps.length >= kCustomCaptureTarget) {
        final a = _action!; // guaranteed: recording only starts once an action is picked
        _built = CustomGesture.fromReps(_nameC.text.trim(), a.label, a.code, List.of(_reps));
        _phase = _Phase.review;
      }
      if (mounted) setState(() {});
    });
  }

  @override
  void dispose() {
    _sub?.cancel();
    _nameC.dispose();
    super.dispose();
  }

  void _startRecording() {
    _reps.clear();
    setState(() => _phase = _Phase.record);
  }

  void _save() {
    final g = _built;
    if (g != null) {
      final added = CustomGestureStore.instance.add(g);
      // Push to the device so it can fire hands-free once the daily firmware is flashed.
      if (added && !widget.device.isSimulated) {
        CustomGestureStore.instance.syncTo(widget.device);
      }
    }
    Navigator.pop(context);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.page),
          child: switch (_phase) {
            _Phase.define => _buildDefine(),
            _Phase.record => _buildRecord(),
            _Phase.review => _buildReview(),
          },
        ),
      ),
    );
  }

  Widget _buildDefine() {
    final ready = _nameC.text.trim().isNotEmpty && _action != null;
    return ListView(
      children: [
        const SizedBox(height: 4),
        const Text('Name your gesture', style: AppText.largeTitle),
        const SizedBox(height: 8),
        const Text('Pick a clear, distinct motion — the more it looks like a flick or a twist, the more they’ll be confused.',
            style: AppText.subhead),
        const SizedBox(height: AppSpacing.gapL),
        _Field(controller: _nameC, hint: 'Gesture name (e.g. Shake)', onChanged: (_) => setState(() {})),
        const SizedBox(height: AppSpacing.gapL),
        const Text('WHAT IT SHOULD DO', style: AppText.footnote),
        const SizedBox(height: 10),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final a in kCustomActions)
              ChoiceChip(
                label: Text(a.label),
                selected: _action?.code == a.code,
                onSelected: (_) => setState(() => _action = a),
                selectedColor: AppColors.accentSoft,
                labelStyle: TextStyle(
                  fontWeight: FontWeight.w600,
                  color: _action?.code == a.code ? AppColors.accent : AppColors.textPrimary,
                ),
              ),
          ],
        ),
        const SizedBox(height: AppSpacing.gapL),
        PrimaryButton('Start recording', onPressed: ready ? _startRecording : null),
      ],
    );
  }

  Widget _buildRecord() {
    final n = _reps.length;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SizedBox(height: 8),
        Text('Do “${_nameC.text.trim()}” $kCustomCaptureTarget times', style: AppText.title),
        const SizedBox(height: 8),
        const Text('Perform the same motion the same way each time. Keep it deliberate.', style: AppText.subhead),
        const Spacer(),
        Center(
          child: Column(children: [
            Text('$n', style: const TextStyle(fontSize: 72, fontWeight: FontWeight.w700, color: AppColors.accent)),
            Text('of $kCustomCaptureTarget recorded', style: AppText.subhead),
          ]),
        ),
        const SizedBox(height: 18),
        ClipRRect(
          borderRadius: BorderRadius.circular(8),
          child: LinearProgressIndicator(
            value: n / kCustomCaptureTarget,
            minHeight: 8,
            backgroundColor: AppColors.hairline,
            color: AppColors.accent,
          ),
        ),
        const Spacer(),
        if (widget.device.isSimulated)
          PrimaryButton('Simulate a rep',
              onPressed: () => widget.device.simulateRep(GestureKind.twist, GestureDir.positive))
        else
          const Center(child: Text('Perform the motion on your wrist.', style: AppText.footnote)),
        const SizedBox(height: AppSpacing.page),
      ],
    );
  }

  Widget _buildReview() {
    final g = _built!;
    return ListView(
      children: [
        const SizedBox(height: 8),
        const Text('Got it', style: AppText.largeTitle),
        const SizedBox(height: 8),
        Text('Learned “${g.name}” from ${g.sampleCount} reps. It will trigger: ${g.action}.', style: AppText.subhead),
        const SizedBox(height: AppSpacing.gapL),
        AppCard(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Text('Template (average of your reps)', style: AppText.footnote),
            const SizedBox(height: 10),
            for (var j = 0; j < kFeatureNames.length; j++)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 3),
                child: Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
                  Text(kFeatureNames[j], style: AppText.subhead),
                  Text('${g.mean[j].toStringAsFixed(1)} ± ${g.std[j].toStringAsFixed(1)}', style: AppText.footnote),
                ]),
              ),
          ]),
        ),
        const SizedBox(height: AppSpacing.gap),
        const _Disclaimer(),
        const SizedBox(height: AppSpacing.gapL),
        PrimaryButton('Save this gesture', onPressed: _save),
        SecondaryButton('Record again', onPressed: _startRecording),
        const SizedBox(height: AppSpacing.page),
      ],
    );
  }
}

class _Field extends StatelessWidget {
  final TextEditingController controller;
  final String hint;
  final ValueChanged<String> onChanged;
  const _Field({required this.controller, required this.hint, required this.onChanged});
  @override
  Widget build(BuildContext context) {
    return TextField(
      controller: controller,
      onChanged: onChanged,
      textCapitalization: TextCapitalization.words,
      style: AppText.body,
      decoration: InputDecoration(
        hintText: hint,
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

// ============================================================================
class _CustomTestScreen extends StatefulWidget {
  final LyraDevice device;
  const _CustomTestScreen({required this.device});
  @override
  State<_CustomTestScreen> createState() => _CustomTestScreenState();
}

class _CustomTestScreenState extends State<_CustomTestScreen> {
  StreamSubscription<GestureEvent>? _sub;
  CustomGesture? _match;
  double _conf = 0;
  bool _sawAny = false;

  @override
  void initState() {
    super.initState();
    _sub = widget.device.gestures.listen((e) {
      final m = CustomGestureStore.instance.bestMatch(e);
      setState(() {
        _sawAny = true;
        _match = m;
        _conf = m?.confidence(e) ?? 0;
      });
      if (m != null) HapticFeedback.mediumImpact();
    });
  }

  @override
  void dispose() {
    _sub?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final matched = _match != null;
    return Scaffold(
      appBar: AppBar(title: const Text('Test recognition')),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.page),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const SizedBox(height: 8),
              const Text('Perform a motion and see what LYRA thinks it is.', style: AppText.subhead),
              const Spacer(),
              Center(
                child: Column(children: [
                  Icon(matched ? Icons.check_circle : Icons.help_outline,
                      size: 64, color: matched ? AppColors.success : AppColors.textSecondary),
                  const SizedBox(height: 16),
                  Text(
                    !_sawAny ? 'Waiting…' : (matched ? _match!.name : 'No custom match'),
                    style: AppText.title,
                  ),
                  const SizedBox(height: 4),
                  Text(
                    !_sawAny
                        ? ''
                        : (matched ? '→ ${_match!.action}  ·  ${(_conf * 100).round()}% confidence' : 'closest was still too far off'),
                    style: AppText.subhead,
                  ),
                ]),
              ),
              const Spacer(),
              if (widget.device.isSimulated)
                Row(children: [
                  Expanded(child: SecondaryButton('Twist', onPressed: () => widget.device.simulateRep(GestureKind.twist, GestureDir.positive))),
                  Expanded(child: SecondaryButton('Flick', onPressed: () => widget.device.simulateRep(GestureKind.flick, GestureDir.positive))),
                  Expanded(child: SecondaryButton('Pinch', onPressed: () => widget.device.simulateRep(GestureKind.pinch, GestureDir.none))),
                ])
              else
                const Center(child: Text('Perform a motion on your wrist.', style: AppText.footnote)),
              const SizedBox(height: AppSpacing.page),
            ],
          ),
        ),
      ),
    );
  }
}
