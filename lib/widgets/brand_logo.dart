import 'package:flutter/material.dart';

/// MID IT TEAM lockup.
/// [size] is the logo height.
class BrandLogo extends StatelessWidget {
  const BrandLogo({super.key, this.size = 24, this.color});

  final double size;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    return Image.asset(
      'assets/brand/mid_it_team.png',
      height: size,
      color: color,
      colorBlendMode: color == null ? null : BlendMode.srcIn,
      filterQuality: FilterQuality.high,
      fit: BoxFit.contain,
    );
  }
}
