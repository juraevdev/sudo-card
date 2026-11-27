import 'package:flutter/foundation.dart';

@immutable
class StudentCard {
  const StudentCard({
    required this.fullName,
    required this.studentId,
    required this.cardId,
    required this.organization,
    required this.access,
    required this.issueDate,
    required this.validUntil,
    required this.qrPayload,
    this.organizationSlug = '',
    this.holderType = 'member',
    this.qrTtlSeconds = 30,
    this.revoked = false,
    this.photoUrl,
    this.attributes = const {},
  });

  final String fullName;
  final String studentId;
  final String cardId;
  final String organization;
  final String organizationSlug;
  final String holderType;
  final String access;
  final DateTime issueDate;
  final DateTime validUntil;
  final String qrPayload;
  final int qrTtlSeconds;
  final bool revoked;
  final String? photoUrl;
  final Map<String, dynamic> attributes;

  String get issueDateDisplay => formatDisplayDate(issueDate);
  String get validUntilDisplay => formatDisplayDate(validUntil);

  String get accessCaption => switch (holderType) {
        'student' => 'STUDENT ACCESS',
        'teacher' => 'TEACHER ACCESS',
        'staff' => 'STAFF ACCESS',
        'reader' => 'READER ACCESS',
        'guest' => 'GUEST ACCESS',
        _ => 'MEMBER ACCESS',
      };

  String get idLabel => switch (holderType) {
        'student' => 'STUDENT ID',
        'reader' => 'READER ID',
        'staff' || 'teacher' => 'EMPLOYEE ID',
        _ => 'MEMBER ID',
      };

  StudentCard copyWith({String? qrPayload}) => StudentCard(
        fullName: fullName,
        studentId: studentId,
        cardId: cardId,
        organization: organization,
        organizationSlug: organizationSlug,
        holderType: holderType,
        access: access,
        issueDate: issueDate,
        validUntil: validUntil,
        qrPayload: qrPayload ?? this.qrPayload,
        qrTtlSeconds: qrTtlSeconds,
        revoked: revoked,
        photoUrl: photoUrl,
        attributes: attributes,
      );

  factory StudentCard.fromJson(Map<String, dynamic> json) {
    return StudentCard(
      fullName: json['fullName'] as String,
      studentId: json['studentId'] as String,
      cardId: json['cardId'] as String,
      organization: json['organization'] as String,
      organizationSlug: json['organizationSlug'] as String? ?? '',
      holderType: json['holderType'] as String? ?? 'member',
      access: json['access'] as String,
      issueDate: DateTime.parse(json['issueDate'] as String),
      validUntil: DateTime.parse(json['validUntil'] as String),
      qrPayload: json['qrPayload'] as String,
      qrTtlSeconds: json['qrTtlSeconds'] as int? ?? 30,
      revoked: json['revoked'] as bool? ?? false,
      photoUrl: json['photoUrl'] as String?,
      attributes: Map<String, dynamic>.from(json['attributes'] as Map? ?? const {}),
    );
  }

  static String formatDisplayDate(DateTime d) {
    String two(int v) => v.toString().padLeft(2, '0');
    return '${two(d.day)} / ${two(d.month)} / ${d.year}';
  }
}
