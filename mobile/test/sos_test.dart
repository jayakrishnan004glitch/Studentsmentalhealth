import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mh_companion/api/sos_api.dart';
import 'package:mh_companion/api/support.dart';
import 'package:mh_companion/core/providers.dart';
import 'package:mh_companion/shared/help_sheet.dart';

class FakeSosApi implements SosApi {
  int calls = 0;
  bool fail = false;

  @override
  Future<Support> send() async {
    calls++;
    if (fail) throw Exception('offline');
    return const Support(
      level: 'urgent',
      title: 'Your counsellor has been alerted',
      message: 'They will reach out as soon as they can.',
    );
  }
}

Future<void> pump(WidgetTester tester, FakeSosApi api, {bool signedIn = true}) {
  tester.view.physicalSize = const Size(1080, 2400);
  tester.view.devicePixelRatio = 2.0;
  addTearDown(tester.view.reset);
  return tester.pumpWidget(
    ProviderScope(
      overrides: [
        sosApiProvider.overrideWithValue(api),
        signedInProvider.overrideWithValue(signedIn),
        linkOpenerProvider.overrideWithValue((_) async => true),
      ],
      child: const MaterialApp(
        home: Scaffold(floatingActionButton: HelpButton()),
      ),
    ),
  );
}

void main() {
  testWidgets('Contact counsellor asks first, then confirms the alert', (
    tester,
  ) async {
    final api = FakeSosApi();
    await pump(tester, api);
    await tester.tap(find.text('Get help now'));
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const ValueKey('sos-contact')));
    await tester.pumpAndSettle();
    expect(find.text('Contact your counsellor?'), findsOneWidget);
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    expect(api.calls, 0); // nothing sent without confirmation

    await tester.tap(find.byKey(const ValueKey('sos-contact')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('sos-confirm')));
    await tester.pumpAndSettle();

    expect(api.calls, 1);
    expect(find.byKey(const ValueKey('support-sheet')), findsOneWidget);
    expect(find.text('Your counsellor has been alerted'), findsOneWidget);
    expect(find.byKey(const ValueKey('sos-contact')), findsNothing);
  });

  testWidgets('Failure keeps the help sheet open with helplines', (
    tester,
  ) async {
    final api = FakeSosApi()..fail = true;
    await pump(tester, api);
    await tester.tap(find.text('Get help now'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('sos-contact')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('sos-confirm')));
    await tester.pumpAndSettle();

    expect(
      find.textContaining('Could not reach your counsellor'),
      findsOneWidget,
    );
    expect(find.byKey(const ValueKey('call-14416')), findsOneWidget);
  });

  testWidgets('Signed out: help sheet shows helplines but no SOS button', (
    tester,
  ) async {
    await pump(tester, FakeSosApi(), signedIn: false);
    await tester.tap(find.text('Get help now'));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('sos-contact')), findsNothing);
    expect(find.byKey(const ValueKey('call-14416')), findsOneWidget);
  });
}
