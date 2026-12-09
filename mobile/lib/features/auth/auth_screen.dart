import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import '../../core/providers.dart';
import '../../shared/glass.dart';
import '../../shared/help_sheet.dart';

/// Turns Supabase Auth errors into messages a student can act on.
String friendlyAuthError(String? code, String message) => switch (code) {
  'email_address_invalid' =>
    'That email address does not look real. Use an email you can receive '
        'mail at (Gmail addresses need at least 6 letters before the @).',
  'email_address_not_authorized' || 'over_email_send_rate_limit' =>
    'We could not send the confirmation email right now. Please try again '
        'later, or ask your college admin to check the email settings.',
  'user_already_exists' || 'email_exists' =>
    'An account with this email already exists. Sign in instead.',
  'weak_password' =>
    'Choose a stronger password: at least 8 characters, not a common word.',
  'invalid_credentials' => 'Email or password is incorrect.',
  'email_not_confirmed' =>
    'Please confirm your email first: open the link we sent you.',
  _ => message,
};

/// Sign in / sign up with email and password (Supabase Auth).
class AuthScreen extends ConsumerStatefulWidget {
  const AuthScreen({super.key});

  @override
  ConsumerState<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends ConsumerState<AuthScreen> {
  final _formKey = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _password = TextEditingController();
  final _confirm = TextEditingController();
  final _name = TextEditingController();
  final _department = TextEditingController();
  int? _year;
  bool _signUp = false;
  bool _busy = false;
  String? _message;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    _confirm.dispose();
    _name.dispose();
    _department.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _busy = true;
      _message = null;
    });
    final auth = ref.read(supabaseProvider).auth;
    try {
      if (_signUp) {
        final res = await auth.signUp(
          email: _email.text.trim(),
          password: _password.text,
          // Read by the database sign-up trigger into the profile.
          data: {
            'display_name': _name.text.trim(),
            'department': _department.text.trim(),
            if (_year != null) 'year': '$_year',
          },
        );
        if (res.session == null) {
          _message = 'Check your email to confirm your account, then sign in.';
        }
      } else {
        await auth.signInWithPassword(
          email: _email.text.trim(),
          password: _password.text,
        );
      }
      // On success the router reacts to the auth state change.
    } on AuthException catch (e) {
      _message = friendlyAuthError(e.code, e.message);
    } catch (_) {
      _message = 'Something went wrong. Check your connection and try again.';
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Scaffold(
      floatingActionButton: const HelpButton(),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: GlassPanel(
                lift: 1.5,
                strength: 1.1,
                radius: 32,
                padding: const EdgeInsets.fromLTRB(24, 28, 24, 20),
                child: Form(
                  key: _formKey,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Text('MH Companion', style: text.headlineMedium),
                      const SizedBox(height: 4),
                      Text(
                        _signUp ? 'Create your account' : 'Welcome back',
                        style: text.titleMedium,
                      ),
                      const SizedBox(height: 24),
                      if (_signUp) ...[
                        TextFormField(
                          controller: _name,
                          textCapitalization: TextCapitalization.words,
                          autofillHints: const [AutofillHints.name],
                          maxLength: 50,
                          decoration: const InputDecoration(
                            labelText: 'Full name',
                            counterText: '',
                          ),
                          validator: (v) => (v == null || v.trim().isEmpty)
                              ? 'Enter your name'
                              : null,
                        ),
                        const SizedBox(height: 12),
                        Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Expanded(
                              flex: 3,
                              child: TextFormField(
                                controller: _department,
                                textCapitalization:
                                    TextCapitalization.characters,
                                maxLength: 80,
                                decoration: const InputDecoration(
                                  labelText: 'Department',
                                  hintText: 'e.g. CSE',
                                  counterText: '',
                                ),
                                validator: (v) =>
                                    (v == null || v.trim().isEmpty)
                                    ? 'Required'
                                    : null,
                              ),
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              flex: 2,
                              child: DropdownButtonFormField<int>(
                                key: const ValueKey('signup-year'),
                                initialValue: _year,
                                decoration: const InputDecoration(
                                  labelText: 'Year',
                                ),
                                items: [
                                  for (var y = 1; y <= 4; y++)
                                    DropdownMenuItem(
                                      value: y,
                                      child: Text('Year $y'),
                                    ),
                                ],
                                onChanged: (v) => setState(() => _year = v),
                                validator: (v) => v == null ? 'Required' : null,
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 12),
                      ],
                      TextFormField(
                        controller: _email,
                        keyboardType: TextInputType.emailAddress,
                        autofillHints: const [AutofillHints.email],
                        decoration: const InputDecoration(
                          labelText: 'College email',
                        ),
                        validator: (v) => (v == null || !v.contains('@'))
                            ? 'Enter a valid email'
                            : null,
                      ),
                      const SizedBox(height: 12),
                      TextFormField(
                        controller: _password,
                        obscureText: true,
                        decoration: const InputDecoration(
                          labelText: 'Password',
                        ),
                        // Length rule only when choosing a new password;
                        // signing in accepts whatever the account has.
                        validator: (v) {
                          if (v == null || v.isEmpty) {
                            return 'Enter your password';
                          }
                          if (_signUp && v.length < 8) {
                            return 'At least 8 characters';
                          }
                          return null;
                        },
                      ),
                      if (_signUp) ...[
                        const SizedBox(height: 12),
                        TextFormField(
                          controller: _confirm,
                          obscureText: true,
                          decoration: const InputDecoration(
                            labelText: 'Confirm password',
                          ),
                          validator: (v) => v != _password.text
                              ? 'The passwords do not match'
                              : null,
                        ),
                        const SizedBox(height: 8),
                        Text(
                          'Next you will be asked for consent before anything '
                          'about your wellbeing is stored.',
                          style: text.bodySmall,
                        ),
                      ],
                      const SizedBox(height: 20),
                      FilledButton(
                        onPressed: _busy ? null : _submit,
                        child: Text(_signUp ? 'Sign up' : 'Sign in'),
                      ),
                      TextButton(
                        onPressed: _busy
                            ? null
                            : () => setState(() {
                                _signUp = !_signUp;
                                _message = null;
                              }),
                        child: Text(
                          _signUp
                              ? 'Already have an account? Sign in'
                              : 'New here? Create an account',
                        ),
                      ),
                      if (_message != null) ...[
                        const SizedBox(height: 8),
                        Text(_message!, textAlign: TextAlign.center),
                      ],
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
