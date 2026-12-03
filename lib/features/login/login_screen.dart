import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../shared/config.dart';
import '../../shared/platform/api_client.dart';
import '../../shared/theme.dart';

/// Logging in to the office server, when its login covers everything: the same
/// email and password as the visualizer and the Studio. In a browser the login
/// is the browser's own cookie; on a tablet the app keeps the session it gets.
class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key, this.onLoggedIn});

  /// What happens once logged in; normally back to the home screen.
  final VoidCallback? onLoggedIn;

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _logIn() async {
    final email = _email.text.trim();
    final password = _password.text;
    if (email.isEmpty || password.isEmpty) {
      setState(() => _error = 'Type your email and password.');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    final reply = await ApiClient.postJson(
      Uri.parse(AppConfig.loginEndpoint),
      {'email': email, 'password': password, if (!kIsWeb) 'app': true},
      timeout: const Duration(seconds: 10),
      isLogin: true,
    );
    if (!mounted) return;
    final json = reply?.json;
    final detail = json is Map ? json['detail'] : null;
    final session = kIsWeb
        ? ApiClient.browserCookie
        : (json is Map ? json['session'] as String? : null);
    if (reply == null) {
      _fail("Can't reach the office. Check the connection and try again.");
    } else if (!reply.ok) {
      _fail(detail is String ? detail : "That didn't work. Try again.");
    } else if (session == null || session.isEmpty) {
      _fail("The office didn't send a login back. Try again.");
    } else {
      await ApiClient.setSession(session);
      // The company's name for the home screen.
      await ApiClient.checkLogin(Uri.parse(AppConfig.meEndpoint));
      if (!mounted) return;
      setState(() => _busy = false);
      final done = widget.onLoggedIn;
      if (done != null) {
        done();
      } else {
        context.go('/');
      }
    }
  }

  void _fail(String message) => setState(() {
        _busy = false;
        _error = message;
      });

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppTheme.bg,
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              // The same card as the shared login page (visualize/login.html).
              child: Container(
                padding: const EdgeInsets.all(24),
                decoration: BoxDecoration(
                  color: AppTheme.surface,
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: AppTheme.border),
                ),
                child: AutofillGroup(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Row(children: [
                        Container(
                          width: 36,
                          height: 36,
                          decoration: BoxDecoration(
                            color: AppTheme.textPrimary,
                            borderRadius: BorderRadius.circular(10),
                          ),
                          alignment: Alignment.center,
                          child: Text('ST',
                              style: Theme.of(context).textTheme.labelLarge?.copyWith(
                                  color: AppTheme.bg, fontWeight: FontWeight.w800)),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text('Static Trace',
                                  style: Theme.of(context).textTheme.titleSmall?.copyWith(
                                      fontWeight: FontWeight.w800,
                                      color: AppTheme.textPrimary)),
                              Text('Measure, design, quote and picture kitchens',
                                  style: Theme.of(context).textTheme.bodySmall?.copyWith(
                                      color: AppTheme.textSecondary)),
                            ],
                          ),
                        ),
                      ]),
                      const SizedBox(height: 20),
                      Text('Log in',
                          style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                              fontWeight: FontWeight.w800,
                              color: AppTheme.textPrimary)),
                      const SizedBox(height: 16),
                      TextField(
                        key: const Key('login-email'),
                        controller: _email,
                        keyboardType: TextInputType.emailAddress,
                        autofillHints: const [AutofillHints.email],
                        textInputAction: TextInputAction.next,
                        enabled: !_busy,
                        decoration: const InputDecoration(labelText: 'Email'),
                      ),
                      const SizedBox(height: 12),
                      TextField(
                        key: const Key('login-password'),
                        controller: _password,
                        obscureText: true,
                        autofillHints: const [AutofillHints.password],
                        textInputAction: TextInputAction.done,
                        enabled: !_busy,
                        onSubmitted: (_) => _logIn(),
                        decoration: const InputDecoration(labelText: 'Password'),
                      ),
                      if (_error != null) ...[
                        const SizedBox(height: 12),
                        Text(_error!,
                            key: const Key('login-error'),
                            style: Theme.of(context)
                                .textTheme
                                .bodyMedium
                                ?.copyWith(color: AppTheme.danger)),
                      ],
                      const SizedBox(height: 20),
                      FilledButton(
                        key: const Key('login-go'),
                        onPressed: _busy ? null : _logIn,
                        child: Padding(
                          padding: const EdgeInsets.symmetric(vertical: 12),
                          child: _busy
                              ? const SizedBox(
                                  width: 18,
                                  height: 18,
                                  child: CircularProgressIndicator(strokeWidth: 2))
                              : const Text('Log in'),
                        ),
                      ),
                      const SizedBox(height: 12),
                      Text("No login yet? Ask your company's admin.",
                          style: Theme.of(context).textTheme.bodySmall?.copyWith(
                              color: AppTheme.textSecondary)),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
