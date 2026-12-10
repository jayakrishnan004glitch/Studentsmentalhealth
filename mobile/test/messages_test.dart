import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mh_companion/api/messages_api.dart';
import 'package:mh_companion/api/support.dart';
import 'package:mh_companion/core/providers.dart';
import 'package:mh_companion/features/messages/messages_screen.dart';

class FakeMessagesApi implements MessagesApi {
  final msgs = <DirectMessage>[];
  bool crisis = false;

  DirectMessage _m(bool staff, String body) => DirectMessage(
    id: msgs.length + 1,
    fromStaff: staff,
    senderName: staff ? 'Ms Coord' : 'Asha',
    body: body,
    flagged: false,
    createdAt: DateTime(2026, 12, 10, 10),
  );

  void reply(String body) => msgs.add(_m(true, body));

  @override
  Future<List<DirectMessage>> list() async => List.of(msgs);

  @override
  Future<SentMessage> send(String body) async {
    final m = _m(false, body);
    msgs.add(m);
    return SentMessage(
      m,
      crisis
          ? const Support(
              level: 'urgent',
              title: "You're not alone",
              message: 'Reach out.',
            )
          : null,
    );
  }

  @override
  Future<int> unread() async => 0;
}

Future<void> pump(WidgetTester tester, FakeMessagesApi api) {
  tester.view.physicalSize = const Size(1080, 2400);
  tester.view.devicePixelRatio = 2.0;
  addTearDown(tester.view.reset);
  return tester.pumpWidget(
    ProviderScope(
      overrides: [
        messagesApiProvider.overrideWithValue(api),
        signedInProvider.overrideWithValue(true),
        linkOpenerProvider.overrideWithValue((_) async => true),
      ],
      child: const MaterialApp(
        home: MessagesScreen(pollEvery: Duration(seconds: 2)),
      ),
    ),
  );
}

void main() {
  testWidgets('Send a message; a coordinator reply appears by polling', (
    tester,
  ) async {
    final api = FakeMessagesApi();
    await pump(tester, api);
    await tester.pump();
    expect(
      find.textContaining('Write to your college coordinators'),
      findsOneWidget,
    );

    await tester.enterText(
      find.byKey(const ValueKey('dm-input')),
      'Can I get leave?',
    );
    await tester.tap(find.byKey(const ValueKey('dm-send')));
    await tester.pump();
    expect(find.text('Can I get leave?'), findsOneWidget);

    api.reply('Yes, apply by Friday.');
    await tester.pump(const Duration(seconds: 3));
    await tester.pump();
    expect(find.text('Yes, apply by Friday.'), findsOneWidget);
    expect(find.text('Ms Coord'), findsOneWidget);
  });

  testWidgets('A flagged message opens the crisis card', (tester) async {
    final api = FakeMessagesApi()..crisis = true;
    await pump(tester, api);
    await tester.pump();
    await tester.enterText(find.byKey(const ValueKey('dm-input')), 'help');
    await tester.tap(find.byKey(const ValueKey('dm-send')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.byKey(const ValueKey('support-sheet')), findsOneWidget);
  });
}
