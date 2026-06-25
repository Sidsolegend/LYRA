import 'package:flutter/material.dart';

/// Restrained, Apple-minimalist palette. Boldness is spent on [accent] and the
/// gesture glyph; everything else stays quiet neutral.
class AppColors {
  static const bg = Color(0xFFF5F5F7); // Apple light gray
  static const surface = Color(0xFFFFFFFF);
  static const textPrimary = Color(0xFF1D1D1F);
  static const textSecondary = Color(0xFF6E6E73);
  static const accent = Color(0xFF0071E3);
  static const accentSoft = Color(0xFFEAF3FE);
  static const success = Color(0xFF248A3D);
  static const warn = Color(0xFFB25000);
  static const hairline = Color(0xFFE3E3E8);
}

/// System font (SF on iOS, Roboto on Android) with a deliberate type scale.
class AppText {
  static const largeTitle = TextStyle(
      fontSize: 34, fontWeight: FontWeight.w700, letterSpacing: -0.6, height: 1.08, color: AppColors.textPrimary);
  static const title = TextStyle(
      fontSize: 26, fontWeight: FontWeight.w700, letterSpacing: -0.4, height: 1.15, color: AppColors.textPrimary);
  static const title2 = TextStyle(
      fontSize: 21, fontWeight: FontWeight.w600, letterSpacing: -0.2, color: AppColors.textPrimary);
  static const headline = TextStyle(fontSize: 17, fontWeight: FontWeight.w600, color: AppColors.textPrimary);
  static const body = TextStyle(fontSize: 17, fontWeight: FontWeight.w400, height: 1.42, color: AppColors.textPrimary);
  static const subhead = TextStyle(fontSize: 15, fontWeight: FontWeight.w400, height: 1.4, color: AppColors.textSecondary);
  static const footnote = TextStyle(fontSize: 13, fontWeight: FontWeight.w500, letterSpacing: 0.1, color: AppColors.textSecondary);
}

class AppSpacing {
  static const page = 24.0;
  static const gap = 16.0;
  static const gapL = 28.0;
}

ThemeData buildTheme() {
  return ThemeData(
    useMaterial3: true,
    scaffoldBackgroundColor: AppColors.bg,
    colorScheme: ColorScheme.fromSeed(seedColor: AppColors.accent, brightness: Brightness.light),
    splashFactory: NoSplash.splashFactory, // quiet, iOS-like taps
    highlightColor: Colors.transparent,
    appBarTheme: const AppBarTheme(
      backgroundColor: AppColors.bg,
      foregroundColor: AppColors.textPrimary,
      elevation: 0,
      scrolledUnderElevation: 0,
      centerTitle: false,
      titleTextStyle: AppText.headline,
    ),
  );
}

/// Full-width primary action. Says exactly what it does.
class PrimaryButton extends StatelessWidget {
  final String label;
  final VoidCallback? onPressed;
  final bool loading;
  const PrimaryButton(this.label, {super.key, this.onPressed, this.loading = false});

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: double.infinity,
      height: 54,
      child: FilledButton(
        style: FilledButton.styleFrom(
          backgroundColor: AppColors.accent,
          foregroundColor: Colors.white,
          disabledBackgroundColor: AppColors.accent.withValues(alpha: 0.35),
          elevation: 0,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
          textStyle: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600),
        ),
        onPressed: loading ? null : onPressed,
        child: loading
            ? const SizedBox(
                height: 22, width: 22, child: CircularProgressIndicator(strokeWidth: 2.4, color: Colors.white))
            : Text(label),
      ),
    );
  }
}

class SecondaryButton extends StatelessWidget {
  final String label;
  final VoidCallback? onPressed;
  const SecondaryButton(this.label, {super.key, this.onPressed});

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: double.infinity,
      height: 50,
      child: TextButton(
        style: TextButton.styleFrom(
          foregroundColor: AppColors.accent,
          textStyle: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600),
        ),
        onPressed: onPressed,
        child: Text(label),
      ),
    );
  }
}

/// Quiet grouped surface — hairline border, no heavy shadow.
class AppCard extends StatelessWidget {
  final Widget child;
  final EdgeInsets? padding;
  final VoidCallback? onTap;
  const AppCard({super.key, required this.child, this.padding, this.onTap});

  @override
  Widget build(BuildContext context) {
    final card = Container(
      width: double.infinity,
      padding: padding ?? const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: AppColors.hairline),
      ),
      child: child,
    );
    if (onTap == null) return card;
    return GestureDetector(onTap: onTap, behavior: HitTestBehavior.opaque, child: card);
  }
}
