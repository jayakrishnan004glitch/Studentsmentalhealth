import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mh_companion/api/chat_api.dart';
import 'package:mh_companion/api/me_api.dart';
import 'package:mh_companion/api/support.dart';
import 'package:mh_companion/core/providers.dart';
import 'package:mh_companion/features/chat/chat_screen.dart';

import 'consent_screen_test.dart' show FakeMeApi;

class FakeChatApi implements ChatApi {
  bool consent = true;
  bool crisis = false;
  final sent = <String>[];

  @override
  Future<ChatStatus> status() async =>
      ChatStatus(aiConsent: consent, provider: 'claude', policyVersion: 'v1');

  @override
  Future<List<Conversation>> conversations() async => [];

  @override
  Future<Conversation> create() async =>
      Conversation(7, 'New chat', DateTime.now());

  @override
  Future<void> delete(int conversationId) async {}

  @override
  Future<List<ChatMessage>> messages(int conversationId) async => [];

  @override
  Stream<ChatEvent> send(int conversationId, String text) async* {
    sent.add(text);
    yield ChatMeta(
      ChatMessage(id: 1, role: 'user', content: text, flagged: crisis),
      text,
    );
    if (crisis) {
      yield ChatDelta("You're not alone.");
      yield ChatDone(
        ChatMessage(id: 2, role: 'assistant', content: "You're not alone."),
        const Support(
          level: 'urgent',
          title: "You're not alone",
          message: 'Please reach out.',
        ),
      );
      return;
    }
    yield ChatDelta('Library is open ');
    yield ChatDelta('8:30 to 6:30 [1].');
    yield ChatDone(
      ChatMessage(
        id: 2,
        role: 'assistant',
        content: 'Library is open 8:30 to 6:30 [1].',
        sources: [
          ChatSource(
            1,
            'Library rules',
            'library',
            'https://college.example/lib',
          ),
        ],
      ),
      null,
    );
  }
}

class ConsentingMeApi extends FakeMeApi {
  ConsentingMeApi(this.chat);
  final FakeChatApi chat;

  @override
  Future<Me> giveConsents(String policyVersion, Map<String, bool> items) {
    chat.consent = items['ai_processing'] ?? false;
    return super.giveConsents(policyVersion, items);
  }
}

Future<void> pump(
  WidgetTester tester,
  FakeChatApi chat, {
  MeApi? me,
  List<Uri>? opened,
}) {
  tester.view.physicalSize = const Size(1080, 2400);
  tester.view.devicePixelRatio = 2.0;
  addTearDown(tester.view.reset);
  return tester.pumpWidget(
    ProviderScope(
      overrides: [
        chatApiProvider.overrideWithValue(chat),
        if (me != null) meApiProvider.overrideWithValue(me),
        linkOpenerProvider.overrideWithValue((uri) async {
          opened?.add(uri);
          return true;
        }),
      ],
      child: const MaterialApp(home: ChatScreen()),
    ),
  );
}

void main() {
  test('parseSse handles events split across chunks', () async {
    const body =
        'event: meta\ndata: {"user_message": {"id": 1, "role": "user", '
        '"content": "hi", "sources": [], "flagged": false}, "title": "hi"}\n\n'
        'event: delta\ndata: {"text": "Hel"}\n\n'
        'event: delta\ndata: {"text": "lo"}\n\n'
        'event: done\ndata: {"assistant_message": {"id": 2, "role": '
        '"assistant", "content": "Hello", "sources": [], "flagged": false}, '
        '"support": null}\n\n';
    final bytes = utf8.encode(body);
    // Deliver in awkward 7-byte pieces.
    final chunks = [
      for (var i = 0; i < bytes.length; i += 7)
        bytes.sublist(i, (i + 7).clamp(0, bytes.length)),
    ];
    final events = await parseSse(Stream.fromIterable(chunks)).toList();
    expect(events.map((e) => e.runtimeType.toString()), [
      'ChatMeta',
      'ChatDelta',
      'ChatDelta',
      'ChatDone',
    ]);
    expect((events.last as ChatDone).assistantMessage.content, 'Hello');
  });

  testWidgets('Consent card turns on chat', (tester) async {
    final chat = FakeChatApi()..consent = false;
    final me = ConsentingMeApi(chat);
    await pump(tester, chat, me: me);
    await tester.pumpAndSettle();
    expect(find.text('Turn on chat'), findsWidgets);
    await tester.tap(find.byKey(const ValueKey('ai-consent-on')));
    await tester.pumpAndSettle();
    expect(me.sentItems, {'ai_processing': true});
    expect(find.byKey(const ValueKey('chat-input')), findsOneWidget);
  });

  testWidgets('Suggestion sends; streamed reply shows with a source', (
    tester,
  ) async {
    final chat = FakeChatApi();
    final opened = <Uri>[];
    await pump(tester, chat, opened: opened);
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const ValueKey('suggestion-0')));
    await tester.pumpAndSettle();
    expect(chat.sent, [suggestions[0]]);
    expect(find.text('Library is open 8:30 to 6:30 [1].'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('source-1')));
    await tester.pump();
    expect(opened, [Uri.parse('https://college.example/lib')]);

    await tester.enterText(find.byKey(const ValueKey('chat-input')), 'thanks');
    await tester.tap(find.byKey(const ValueKey('chat-send')));
    await tester.pumpAndSettle();
    expect(chat.sent.last, 'thanks');
  });

  testWidgets('Crisis reply opens the support sheet', (tester) async {
    final chat = FakeChatApi()..crisis = true;
    await pump(tester, chat);
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const ValueKey('chat-input')), 'help');
    await tester.tap(find.byKey(const ValueKey('chat-send')));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('support-sheet')), findsOneWidget);
  });
}
