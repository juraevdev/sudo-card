import 'package:flutter/material.dart';

import '../data/student_card.dart';
import 'brand_logo.dart';
import 'card_style.dart';
import 'qr_code_view.dart';

class CardBack extends StatelessWidget {
  const CardBack({super.key, required this.card});

  final StudentCard card;

  @override
  Widget build(BuildContext context) {
    return CardSurface(
      isBack: true,
      children: [
        Positioned(
          left: 0,
          right: 0,
          top: 0,
          height: 6,
          child: Container(
            decoration: const BoxDecoration(
              gradient: LinearGradient(
                colors: [CardColors.greenDark, CardColors.green],
              ),
            ),
          ),
        ),
        const Positioned(right: 24, top: 22, child: BrandLogo(size: 30, color: Colors.white)),
        Positioned(
          left: 24,
          top: 58,
          child: Container(
            width: 146,
            height: 146,
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(12),
            ),
            child: QrCodeView(data: card.qrPayload, size: 126),
          ),
        ),
        Positioned(
          left: 26,
          top: 220,
          child: AccentCaption(
            'SCAN TO ACCESS',
            style: CardTextStyles.accent.copyWith(fontSize: 10.5, letterSpacing: 2.6),
          ),
        ),
        Positioned(
          left: 200,
          right: 30,
          top: 82,
          child: CardField(label: 'CARD ID', value: card.cardId),
        ),
        Positioned(
          left: 200,
          right: 30,
          top: 144,
          child: CardField(label: 'ISSUE DATE', value: card.issueDateDisplay),
        ),
      ],
    );
  }
}
