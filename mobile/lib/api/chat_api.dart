import 'dart:async';
import 'dart:convert';

import 'package:dio/dio.dart';

import 'support.dart';

/// Client for /api/v1/chat (mirrors backend/app/schemas/chat.py).
/// Replies stream as server-sent events: meta -> delta* -> done.

class ChatStatus {
  ChatStatus({
    required this.aiConsent,
    required this.provider,
    required this.policyVersion,
  });

  factory ChatStatus.fromJson(Map<String, dynamic> j) => ChatStatus(
    aiConsent: j['ai_consent'] as bool,
    provider: j['provider'] as String,
    policyVersion: j['policy_version'] as String,
  );

  final bool aiConsent;

  /// "claude" or "extractive" (no AI configured: answers quote documents).
  final String provider;
  final String policyVersion;

  bool get aiReplies => provider != 'extractive';
}

class Conversation {
  Conversation(this.id, this.title, this.lastMessageAt);

  factory Conversation.fromJson(Map<String, dynamic> j) => Conversation(
    j['id'] as int,
    j['title'] as String,
    DateTime.parse(j['last_message_at'] as String).toLocal(),
  );

  final int id;
  final String title;
  final DateTime lastMessageAt;
}

class ChatSource {
  ChatSource(this.number, this.title, this.category, this.sourceUrl);

  factory ChatSource.fromJson(Map<String, dynamic> j) => ChatSource(
    j['number'] as int,
    j['title'] as String,
    j['category'] as String,
    j['source_url'] as String?,
  );

  final int number;
  final String title;
  final String category;
  final String? sourceUrl;
}

class ChatMessage {
  ChatMessage({
    required this.id,
    required this.role,
    required this.content,
    this.sources = const [],
    this.flagged = false,
  });

  factory ChatMessage.fromJson(Map<String, dynamic> j) => ChatMessage(
    id: j['id'] as int,
    role: j['role'] as String,
    content: j['content'] as String,
    sources: [
      for (final s in j['sources'] as List<dynamic>)
        ChatSource.fromJson(s as Map<String, dynamic>),
    ],
    flagged: j['flagged'] as bool,
  );

  final int id;
  final String role;
  final String content;
  final List<ChatSource> sources;
  final bool flagged;

  bool get isUser => role == 'user';
}

sealed class ChatEvent {}

class ChatMeta extends ChatEvent {
  ChatMeta(this.userMessage, this.title);
  final ChatMessage userMessage;
  final String title;
}

class ChatDelta extends ChatEvent {
  ChatDelta(this.text);
  final String text;
}

class ChatDone extends ChatEvent {
  ChatDone(this.assistantMessage, this.support);
  final ChatMessage assistantMessage;
  final Support? support;
}

/// Thrown for a 403 when the ai_processing consent is missing.
class AiConsentRequired implements Exception {}

/// Thrown for a 429 (too many messages); [message] is safe to show.
class ChatRateLimited implements Exception {
  ChatRateLimited(this.message);
  final String message;
}

/// Parses `event: x\ndata: {...}\n\n` blocks from a byte stream.
Stream<ChatEvent> parseSse(Stream<List<int>> bytes) async* {
  var buffer = '';
  await for (final chunk in bytes.cast<List<int>>().transform(utf8.decoder)) {
    buffer += chunk.replaceAll('\r\n', '\n');
    int end;
    while ((end = buffer.indexOf('\n\n')) >= 0) {
      final block = buffer.substring(0, end);
      buffer = buffer.substring(end + 2);
      final event = _decode(block);
      if (event != null) yield event;
    }
  }
  final tail = _decode(buffer.trim());
  if (tail != null) yield tail;
}

ChatEvent? _decode(String block) {
  if (block.isEmpty) return null;
  String? name;
  final data = StringBuffer();
  for (final line in block.split('\n')) {
    if (line.startsWith('event:')) name = line.substring(6).trim();
    if (line.startsWith('data:')) data.write(line.substring(5).trim());
  }
  if (name == null || data.isEmpty) return null;
  final j = jsonDecode(data.toString()) as Map<String, dynamic>;
  return switch (name) {
    'meta' => ChatMeta(
      ChatMessage.fromJson(j['user_message'] as Map<String, dynamic>),
      j['title'] as String,
    ),
    'delta' => ChatDelta(j['text'] as String),
    'done' => ChatDone(
      ChatMessage.fromJson(j['assistant_message'] as Map<String, dynamic>),
      Support.maybe(j['support']),
    ),
    _ => null,
  };
}

abstract interface class ChatApi {
  Future<ChatStatus> status();
  Future<List<Conversation>> conversations();
  Future<Conversation> create();
  Future<void> delete(int conversationId);
  Future<List<ChatMessage>> messages(int conversationId);
  Stream<ChatEvent> send(int conversationId, String text);
}

class DioChatApi implements ChatApi {
  DioChatApi(this._dio);
  final Dio _dio;

  static const _base = '/api/v1/chat';

  @override
  Future<ChatStatus> status() async {
    final res = await _dio.get<Map<String, dynamic>>('$_base/status');
    return ChatStatus.fromJson(res.data!);
  }

  @override
  Future<List<Conversation>> conversations() async {
    final res = await _dio.get<List<dynamic>>('$_base/conversations');
    return [
      for (final c in res.data!)
        Conversation.fromJson(c as Map<String, dynamic>),
    ];
  }

  @override
  Future<Conversation> create() async {
    final res = await _dio.post<Map<String, dynamic>>('$_base/conversations');
    return Conversation.fromJson(res.data!);
  }

  @override
  Future<void> delete(int conversationId) =>
      _dio.delete<void>('$_base/conversations/$conversationId');

  @override
  Future<List<ChatMessage>> messages(int conversationId) async {
    final res = await _dio.get<List<dynamic>>(
      '$_base/conversations/$conversationId/messages',
    );
    return [
      for (final m in res.data!)
        ChatMessage.fromJson(m as Map<String, dynamic>),
    ];
  }

  @override
  Stream<ChatEvent> send(int conversationId, String text) async* {
    final Response<ResponseBody> res;
    try {
      res = await _dio.post<ResponseBody>(
        '$_base/conversations/$conversationId/messages',
        data: {'content': text},
        options: Options(
          responseType: ResponseType.stream,
          headers: {'Accept': 'text/event-stream'},
          receiveTimeout: const Duration(minutes: 2),
        ),
      );
    } on DioException catch (e) {
      final code = e.response?.statusCode;
      if (code == 403) throw AiConsentRequired();
      if (code == 429) {
        throw ChatRateLimited(
          'You have sent a lot of messages. Please take a short break.',
        );
      }
      rethrow;
    }
    yield* parseSse(res.data!.stream);
  }
}
