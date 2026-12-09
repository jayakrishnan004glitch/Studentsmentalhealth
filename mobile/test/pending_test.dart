import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mh_companion/api/me_api.dart';
import 'package:mh_companion/core/providers.dart';
import 'package:mh_companion/features/auth/pending_approval_screen.dart';

Me me(String approval) => Me(
  profile: Profile(id: 'u', role: 'student', pseudonym: 'P', displayName: 'Jk'),
  consents: const {},
  currentPolicyVersion: 'v1',
  needsConsent: true,
  approval: approval,
);

void main() {
  test('Me parses approval, defaulting to approved', () {
    final base = {
      'profile': {'id': 'u', 'role': 'student', 'pseudonym': 'P'},
      'consents': <dynamic>[],
      'current_policy_version': 'v1',
      'needs_consent': false,
    };
    expect(Me.fromJson(base).approval, 'approved');
    expect(Me.fromJson({...base, 'approval': 'pending'}).approval, 'pending');
  });

  testWidgets('Pending screen greets the student and polls', (tester) async {
    var loads = 0;
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          meProvider.overrideWith((ref) async {
            loads++;
            return me('pending');
          }),
          signedInProvider.overrideWithValue(true),
        ],
        child: const MaterialApp(home: PendingApprovalScreen()),
      ),
    );
    await tester.pump();
    expect(find.text('Request pending'), findsOneWidget);
    expect(find.textContaining('Thanks, Jk!'), findsOneWidget);
    final before = loads;
    await tester.pump(const Duration(seconds: 11));
    expect(loads, greaterThan(before)); // checked again automatically
  });

  testWidgets('Rejected screen explains and does not poll', (tester) async {
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          meProvider.overrideWith((ref) async => me('rejected')),
          signedInProvider.overrideWithValue(true),
        ],
        child: const MaterialApp(home: PendingApprovalScreen(rejected: true)),
      ),
    );
    await tester.pump();
    expect(find.text('Request not approved'), findsOneWidget);
    expect(find.byKey(const ValueKey('pending-refresh')), findsNothing);
  });
}
