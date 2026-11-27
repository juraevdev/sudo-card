import 'dart:io' show Platform;

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../services/ecard_api.dart';
import '../services/session_store.dart';
import '../widgets/card_style.dart';
import 'card_screen.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key, this.api, this.store});

  final EcardApi? api;
  final SessionStore? store;

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> with SingleTickerProviderStateMixin {
  late final _tabs = TabController(length: 2, vsync: this);
  final _studentId = TextEditingController();
  final _password = TextEditingController();
  final _code = TextEditingController();
  late final EcardApi _api = widget.api ?? EcardApi();
  late final SessionStore _store = widget.store ?? SessionStore();

  bool _loading = false;
  String? _error;

  @override
  void dispose() {
    _tabs.dispose();
    _studentId.dispose();
    _password.dispose();
    _code.dispose();
    super.dispose();
  }

  Future<void> _login() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final token = await _api.login(
        studentId: _studentId.text,
        password: _password.text,
      );
      await _store.saveToken(token);
      final card = await _api.fetchMyCard(token);
      if (!mounted) return;
      Navigator.of(context).pushReplacement(
        MaterialPageRoute(builder: (_) => CardScreen(card: card, store: _store, api: _api)),
      );
    } on ApiException catch (e) {
      setState(() => _error = e.message);
    } catch (_) {
      setState(() => _error = 'Serverga ulanib bo‘lmadi. Backend ishlayaptimi?');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _activate() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final platform = !kIsWeb && Platform.isIOS ? 'ios' : 'android';
      final result = await _api.activate(
        code: _code.text,
        deviceName: 'Sudo E-Card',
        platform: platform,
      );
      await _store.saveToken(result.accessToken);
      if (!mounted) return;
      Navigator.of(context).pushReplacement(
        MaterialPageRoute(
          builder: (_) => CardScreen(card: result.card, store: _store, api: _api),
        ),
      );
    } on ApiException catch (e) {
      setState(() => _error = e.message);
    } catch (_) {
      setState(() => _error = 'Serverga ulanib bo‘lmadi. Backend ishlayaptimi?');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 360),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 28),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    'UzNext',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      fontSize: 34,
                      fontWeight: FontWeight.w800,
                      color: CardColors.greenDark,
                      letterSpacing: -0.5,
                    ),
                  ),
                  const SizedBox(height: 8),
                  const Text(
                    'Access e-card',
                    textAlign: TextAlign.center,
                    style: TextStyle(color: Color(0xFF8A9099), fontSize: 14),
                  ),
                  const SizedBox(height: 28),
                  TabBar(
                    controller: _tabs,
                    labelColor: CardColors.greenDark,
                    unselectedLabelColor: const Color(0xFF8A9099),
                    indicatorColor: CardColors.greenDark,
                    tabs: const [
                      Tab(text: 'Kod bilan'),
                      Tab(text: 'Parol'),
                    ],
                  ),
                  const SizedBox(height: 22),
                  SizedBox(
                    height: 220,
                    child: TabBarView(
                      controller: _tabs,
                      children: [
                        Column(
                          children: [
                            TextField(
                              controller: _code,
                              textCapitalization: TextCapitalization.characters,
                              inputFormatters: [
                                FilteringTextInputFormatter.allow(RegExp(r'[A-Za-z0-9-]')),
                                LengthLimitingTextInputFormatter(9),
                              ],
                              decoration: const InputDecoration(
                                labelText: 'Faollashtirish kodi',
                                hintText: 'AB12-CD34',
                                border: OutlineInputBorder(),
                              ),
                              onSubmitted: (_) => _loading ? null : _activate(),
                            ),
                            const SizedBox(height: 10),
                            const Text(
                              'Skanerda ro‘yxatdan o‘tgach berilgan kodni kiriting',
                              style: TextStyle(color: Color(0xFF8A9099), fontSize: 12),
                            ),
                            const Spacer(),
                            SizedBox(
                              width: double.infinity,
                              child: FilledButton(
                                onPressed: _loading ? null : _activate,
                                style: FilledButton.styleFrom(
                                  backgroundColor: CardColors.greenDark,
                                  padding: const EdgeInsets.symmetric(vertical: 14),
                                ),
                                child: _loading
                                    ? const SizedBox(
                                        width: 20,
                                        height: 20,
                                        child: CircularProgressIndicator(
                                          strokeWidth: 2,
                                          color: Colors.white,
                                        ),
                                      )
                                    : const Text('Kartani olish'),
                              ),
                            ),
                          ],
                        ),
                        Column(
                          children: [
                            TextField(
                              controller: _studentId,
                              textInputAction: TextInputAction.next,
                              decoration: const InputDecoration(
                                labelText: 'ID',
                                border: OutlineInputBorder(),
                              ),
                            ),
                            const SizedBox(height: 14),
                            TextField(
                              controller: _password,
                              obscureText: true,
                              onSubmitted: (_) => _loading ? null : _login(),
                              decoration: const InputDecoration(
                                labelText: 'Parol',
                                border: OutlineInputBorder(),
                              ),
                            ),
                            const Spacer(),
                            SizedBox(
                              width: double.infinity,
                              child: FilledButton(
                                onPressed: _loading ? null : _login,
                                style: FilledButton.styleFrom(
                                  backgroundColor: CardColors.greenDark,
                                  padding: const EdgeInsets.symmetric(vertical: 14),
                                ),
                                child: _loading
                                    ? const SizedBox(
                                        width: 20,
                                        height: 20,
                                        child: CircularProgressIndicator(
                                          strokeWidth: 2,
                                          color: Colors.white,
                                        ),
                                      )
                                    : const Text('Kirish'),
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                  if (_error != null) ...[
                    const SizedBox(height: 14),
                    Text(
                      _error!,
                      style: const TextStyle(color: Color(0xFFC62828), fontSize: 13),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
