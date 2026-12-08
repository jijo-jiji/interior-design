import 'package:flutter/material.dart';

/// Static Trace's logo: a cabinet in 3D with its front traced and its corners
/// marked (assets/brand/static-trace-icon.svg), on the teal tile. The same
/// mark as the web pages' top bars, the app icon and the landing page.
class StaticTraceLogo extends StatelessWidget {
  const StaticTraceLogo({super.key, this.size = 36});

  final double size;

  static const teal = Color(0xFF3D6B69);

  @override
  Widget build(BuildContext context) {
    return Semantics(
      label: 'Static Trace',
      image: true,
      child: Container(
        width: size,
        height: size,
        decoration: BoxDecoration(
          color: teal,
          borderRadius: BorderRadius.circular(size * 0.28),
        ),
        alignment: Alignment.center,
        child: CustomPaint(size: Size.square(size * 0.67), painter: _MarkPainter()),
      ),
    );
  }
}

class _MarkPainter extends CustomPainter {
  static const paper = Color(0xFFFAF7F2);

  @override
  void paint(Canvas canvas, Size size) {
    final k = size.width / 64; // the mark is drawn in a 64 x 64 box
    Offset p(double x, double y) => Offset(x * k, y * k);

    final front = Path()
      ..moveTo(32 * k, 32 * k)
      ..lineTo(54 * k, 20 * k)
      ..lineTo(54 * k, 44 * k)
      ..lineTo(32 * k, 56 * k)
      ..close();
    canvas.drawPath(front, Paint()..color = paper.withValues(alpha: 0.22));

    final lines = Path()
      ..moveTo(32 * k, 8 * k)
      ..lineTo(54 * k, 20 * k)
      ..lineTo(54 * k, 44 * k)
      ..lineTo(32 * k, 56 * k)
      ..lineTo(10 * k, 44 * k)
      ..lineTo(10 * k, 20 * k)
      ..close()
      ..moveTo(10 * k, 20 * k)
      ..lineTo(32 * k, 32 * k)
      ..lineTo(54 * k, 20 * k)
      ..moveTo(32 * k, 32 * k)
      ..lineTo(32 * k, 56 * k);
    canvas.drawPath(
      lines,
      Paint()
        ..color = paper
        ..style = PaintingStyle.stroke
        ..strokeWidth = 4.2 * k
        ..strokeJoin = StrokeJoin.round
        ..strokeCap = StrokeCap.round,
    );

    final dot = Paint()..color = paper;
    for (final c in [p(32, 32), p(54, 20), p(54, 44), p(32, 56)]) {
      canvas.drawCircle(c, 5 * k, dot);
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
