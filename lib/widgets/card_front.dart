import 'package:flutter/material.dart';

import '../data/student_card.dart';
import 'brand_logo.dart';
import 'card_style.dart';

class CardFront extends StatelessWidget {
  const CardFront({super.key, required this.card});

  final StudentCard card;

  @override
  Widget build(BuildContext context) {
    return CardSurface(
      isBack: false,
      children: [
        const Positioned(left: 24, top: 24, child: BrandLogo(size: 34, color: Colors.white)),
        Positioned(
          right: 26,
          top: 29,
          child: _OrgTitle(name: card.organization, fontSize: 15),
        ),
        Positioned(
          left: 28,
          top: 104,
          child: AccentCaption(card.accessCaption),
        ),
        Positioned(
          left: 28,
          bottom: 30,
          width: 200,
          child: CardField(label: 'FULL NAME', value: card.fullName),
        ),
        Positioned(
          left: 256,
          bottom: 30,
          width: 112,
          child: CardField(label: card.idLabel, value: card.studentId),
        ),
      ],
    );
  }
}

class _OrgTitle extends StatelessWidget {
  const _OrgTitle({required this.name, required this.fontSize});

  final String name;
  final double fontSize;

  @override
  Widget build(BuildContext context) {
    final parts = name.trim().split(RegExp(r'\s+'));
    if (parts.length < 2) {
      return Text(
        name,
        style: TextStyle(
          color: CardColors.green,
          fontSize: fontSize,
          fontWeight: FontWeight.w800,
        ),
      );
    }
    final head = parts.sublist(0, parts.length - 1).join(' ');
    final tail = parts.last;
    return Text.rich(
      TextSpan(
        children: [
          TextSpan(text: '$head ', style: const TextStyle(color: Colors.white)),
          TextSpan(text: tail, style: const TextStyle(color: CardColors.green)),
        ],
      ),
      style: TextStyle(
        fontSize: fontSize,
        fontWeight: FontWeight.w800,
        letterSpacing: 0.2,
      ),
    );
  }
}
