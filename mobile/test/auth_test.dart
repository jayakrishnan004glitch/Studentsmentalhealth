import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mh_companion/core/providers.dart';
import 'package:mh_companion/features/auth/auth_screen.dart';

Future<void> pump(WidgetTester tester) {
  tester.view.physicalSize = const Size(1080, 2600);
  tester.view.devicePixelRatio = 2.0;
  addTearDown(tester.view.reset);
  return tester.pumpWidget(
    ProviderScope(
      overrides: [signedInProvider.overrideWithValue(false)],
      child: const MaterialApp(home: AuthScreen()),
    ),
  );
}

void main() {
  test('friendlyAuthError explains common Supabase errors', () {
    expect(
      friendlyAuthError(
        'email_address_invalid',
        'Email address "jk@gmail.com" is invalid',
      ),
      contains('6 letters before the @'),
    );
    expect(
      friendlyAuthError('user_already_exists', 'x'),
      contains('Sign in instead'),
    );
    expect(friendlyAuthError(null, 'Network down'), 'Network down');
  });

  testWidgets('Sign in needs no length rule; sign up asks for more', (
    tester,
  ) async {
    await pump(tester);
    expect(find.text('Full name'), findsNothing);

    await tester.tap(find.text('New here? Create an account'));
    await tester.pumpAndSettle();
    for (final label in [
      'Full name',
      'Department',
      'Year',
      'Confirm password',
    ]) {
      expect(find.text(label), findsOneWidget, reason: label);
    }

    await tester.enterText(
      find.widgetWithText(TextFormField, 'Password'),
      'short',
    );
    await tester.enterText(
      find.widgetWithText(TextFormField, 'Confirm password'),
      'different',
    );
    await tester.tap(find.text('Sign up'));
    await tester.pumpAndSettle();
    expect(find.text('Enter your name'), findsOneWidget);
    expect(find.text('At least 8 characters'), findsOneWidget);
    expect(find.text('The passwords do not match'), findsOneWidget);
    expect(find.text('Required'), findsNWidgets(2)); // department + year

    // Back to sign in: the extra fields and the length rule go away.
    await tester.tap(find.text('Already have an account? Sign in'));
    await tester.pumpAndSettle();
    expect(find.text('Full name'), findsNothing);
    await tester.tap(find.text('Sign in'));
    await tester.pumpAndSettle();
    expect(find.text('At least 8 characters'), findsNothing);
  });
}
