import 'dart:math' as math;
import 'dart:ui' show ImageFilter;

import 'package:material_ui/material_ui.dart';

/// "Liquid glass" + spatial-depth design system.
///
/// - [SpatialBackground]: a deep, softly lit backdrop with slowly drifting
///   light orbs. Sits behind every route (MaterialApp.builder), so scaffolds
///   are transparent and cards read as frosted glass over it.
/// - [GlassPanel]: real backdrop blur + specular rim, for surfaces that float
///   over content (sheets, dialogs, hero cards).
/// - [SpatialPageTransitionsBuilder]: routes move along the z-axis: the new
///   page rises toward you, the old one recedes and fades.
///
/// Motion stops when the OS asks for reduced motion.

class Glass {
  static bool isDark(BuildContext context) =>
      Theme.of(context).brightness == Brightness.dark;

  /// Frosted fill: brighter at the top-left, like light hitting a pane.
  static Gradient fill(BuildContext context, {double strength = 1}) {
    final dark = isDark(context);
    return LinearGradient(
      begin: Alignment.topLeft,
      end: Alignment.bottomRight,
      colors: dark
          ? [
              Colors.white.withValues(alpha: 0.13 * strength),
              Colors.white.withValues(alpha: 0.04 * strength),
            ]
          : [
              Colors.white.withValues(alpha: 0.78 * strength),
              Colors.white.withValues(alpha: 0.42 * strength),
            ],
    );
  }

  /// Specular rim: a hairline that is bright on the lit edge.
  static Color rim(BuildContext context) => isDark(context)
      ? Colors.white.withValues(alpha: 0.16)
      : Colors.white.withValues(alpha: 0.85);

  /// Two-layer shadow: a tight contact shadow plus a wide, soft depth shadow.
  static List<BoxShadow> depth(BuildContext context, {double lift = 1}) {
    final dark = isDark(context);
    final ink = dark ? Colors.black : const Color(0xFF1B3A4B);
    return [
      BoxShadow(
        color: ink.withValues(alpha: (dark ? 0.35 : 0.08) * lift),
        blurRadius: 4 * lift,
        offset: Offset(0, 1 * lift),
      ),
      BoxShadow(
        color: ink.withValues(alpha: (dark ? 0.45 : 0.14) * lift),
        blurRadius: 32 * lift,
        spreadRadius: -6,
        offset: Offset(0, 18 * lift),
      ),
    ];
  }
}

/// The deep backdrop behind every screen.
class SpatialBackground extends StatefulWidget {
  const SpatialBackground({super.key, required this.child});
  final Widget child;

  @override
  State<SpatialBackground> createState() => _SpatialBackgroundState();
}

class _SpatialBackgroundState extends State<SpatialBackground>
    with SingleTickerProviderStateMixin {
  late final AnimationController _drift = AnimationController(
    vsync: this,
    duration: const Duration(seconds: 40),
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final reduce = MediaQuery.maybeDisableAnimationsOf(context) ?? false;
    if (reduce) {
      _drift.stop();
    } else if (!_drift.isAnimating) {
      _drift.repeat();
    }
  }

  @override
  void dispose() {
    _drift.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final dark = Glass.isDark(context);
    final base = dark
        ? const [Color(0xFF071318), Color(0xFF0D1F2A), Color(0xFF151530)]
        : const [Color(0xFFEAF4F2), Color(0xFFF3EEF8), Color(0xFFFBF1EA)];
    // Teal, lavender and peach light sources (calm, low-arousal hues).
    final orbs = dark
        ? const [Color(0xFF1F7A70), Color(0xFF4B3C8F), Color(0xFF1B4F7A)]
        : const [Color(0xFF8FD3C8), Color(0xFFC9B8F0), Color(0xFFFFD2B8)];

    return DecoratedBox(
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: base,
        ),
      ),
      child: Stack(
        fit: StackFit.expand,
        children: [
          ExcludeSemantics(
            child: RepaintBoundary(
              child: AnimatedBuilder(
                animation: _drift,
                builder: (context, _) => CustomPaint(
                  painter: _OrbPainter(
                    t: _drift.value,
                    colors: orbs,
                    dark: dark,
                  ),
                ),
              ),
            ),
          ),
          widget.child,
        ],
      ),
    );
  }
}

class _OrbPainter extends CustomPainter {
  _OrbPainter({required this.t, required this.colors, required this.dark});
  final double t;
  final List<Color> colors;
  final bool dark;

  @override
  void paint(Canvas canvas, Size size) {
    final a = t * 2 * math.pi;
    final s = size.shortestSide;
    // (centre x, centre y, radius) per orb, drifting on slow loops; the far
    // orb is larger and dimmer, which reads as depth.
    final specs = [
      (0.15 + 0.08 * math.sin(a), 0.12 + 0.05 * math.cos(a), 0.75),
      (0.92 + 0.06 * math.cos(a + 2), 0.45 + 0.07 * math.sin(a + 2), 0.65),
      (0.30 + 0.10 * math.sin(a + 4), 0.95 + 0.04 * math.cos(a + 4), 0.85),
    ];
    for (var i = 0; i < specs.length; i++) {
      final (x, y, r) = specs[i];
      final centre = Offset(x * size.width, y * size.height);
      final radius = r * s;
      final paint = Paint()
        ..shader = RadialGradient(
          colors: [
            colors[i].withValues(alpha: dark ? 0.55 : 0.75),
            colors[i].withValues(alpha: 0),
          ],
        ).createShader(Rect.fromCircle(center: centre, radius: radius));
      canvas.drawCircle(centre, radius, paint);
    }
  }

  @override
  bool shouldRepaint(_OrbPainter old) =>
      old.t != t || old.dark != dark || old.colors != colors;
}

/// A floating pane of frosted glass with real backdrop blur.
class GlassPanel extends StatelessWidget {
  const GlassPanel({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(16),
    this.radius = 24,
    this.blur = 24,
    this.lift = 1,
    this.strength = 1,
  });

  final Widget child;
  final EdgeInsetsGeometry padding;
  final double radius;
  final double blur;
  final double lift;
  final double strength;

  @override
  Widget build(BuildContext context) {
    final shape = BorderRadius.circular(radius);
    return DecoratedBox(
      decoration: BoxDecoration(
        borderRadius: shape,
        boxShadow: Glass.depth(context, lift: lift),
      ),
      child: ClipRRect(
        borderRadius: shape,
        child: BackdropFilter(
          filter: ImageFilter.blur(sigmaX: blur, sigmaY: blur),
          child: DecoratedBox(
            decoration: BoxDecoration(
              borderRadius: shape,
              gradient: Glass.fill(context, strength: strength),
              border: Border.all(color: Glass.rim(context)),
            ),
            child: Padding(padding: padding, child: child),
          ),
        ),
      ),
    );
  }
}

/// Bottom-sheet body as glass. Use with a transparent sheet background.
class GlassSheet extends StatelessWidget {
  const GlassSheet({super.key, required this.child});
  final Widget child;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.fromLTRB(8, 0, 8, 8),
    child: GlassPanel(
      radius: 32,
      blur: 30,
      lift: 1.4,
      strength: 1.15,
      padding: EdgeInsets.zero,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const SizedBox(height: 10),
          Container(
            width: 40,
            height: 5,
            decoration: BoxDecoration(
              color: Theme.of(context).colorScheme.onSurface
                  .withValues(alpha: 0.25),
              borderRadius: BorderRadius.circular(3),
            ),
          ),
          const SizedBox(height: 12),
          Flexible(child: child),
        ],
      ),
    ),
  );
}

/// Routes move in depth: incoming rises from slightly behind the glass,
/// outgoing recedes and fades so transparent pages never overlap.
class SpatialPageTransitionsBuilder extends PageTransitionsBuilder {
  const SpatialPageTransitionsBuilder();

  @override
  Widget buildTransitions<T>(
    PageRoute<T> route,
    BuildContext context,
    Animation<double> animation,
    Animation<double> secondaryAnimation,
    Widget child,
  ) {
    final reduce = MediaQuery.maybeDisableAnimationsOf(context) ?? false;
    final inCurve = CurvedAnimation(
      parent: animation,
      curve: Curves.easeOutCubic,
      reverseCurve: Curves.easeInCubic,
    );
    final outCurve = CurvedAnimation(
      parent: secondaryAnimation,
      curve: Curves.easeOutCubic,
    );
    if (reduce) {
      return FadeTransition(
        opacity: inCurve,
        child: FadeTransition(
          opacity: ReverseAnimation(outCurve),
          child: child,
        ),
      );
    }
    return AnimatedBuilder(
      animation: Listenable.merge([inCurve, outCurve]),
      child: child,
      builder: (context, child) {
        final enter = inCurve.value; // 0 -> 1 when this route is pushed
        final leave = outCurve.value; // 0 -> 1 when a route covers this one
        final scale = (0.92 + 0.08 * enter) * (1 - 0.06 * leave);
        final opacity = (enter * (1 - leave)).clamp(0.0, 1.0);
        final dy = 24 * (1 - enter);
        return Opacity(
          opacity: opacity,
          child: Transform(
            alignment: Alignment.center,
            transform: Matrix4.identity()
              ..setEntry(3, 2, 0.0012) // perspective
              ..translateByDouble(0, dy, 0, 1)
              ..rotateX(0.06 * (1 - enter))
              ..scaleByDouble(scale, scale, 1, 1),
            child: child,
          ),
        );
      },
    );
  }
}
