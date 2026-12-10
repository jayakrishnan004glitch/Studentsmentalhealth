import 'package:dio/dio.dart';

import 'support.dart';

/// Messages with the college coordinator team (/api/v1/me/messages).

class DirectMessage {
  DirectMessage({
    required this.id,
    required this.fromStaff,
    required this.senderName,
    required this.body,
    required this.flagged,
    required this.createdAt,
  });

  factory DirectMessage.fromJson(Map<String, dynamic> j) => DirectMessage(
    id: j['id'] as int,
    fromStaff: j['from_staff'] as bool,
    senderName: j['sender_name'] as String?,
    body: j['body'] as String,
    flagged: j['flagged'] as bool,
    createdAt: DateTime.parse(j['created_at'] as String).toLocal(),
  );

  final int id;
  final bool fromStaff;
  final String? senderName;
  final String body;
  final bool flagged;
  final DateTime createdAt;
}

class SentMessage {
  SentMessage(this.message, this.support);
  final DirectMessage message;

  /// Crisis card to show when the message matched the safety rules.
  final Support? support;
}

abstract interface class MessagesApi {
  Future<List<DirectMessage>> list();
  Future<SentMessage> send(String body);
  Future<int> unread();
}

class DioMessagesApi implements MessagesApi {
  DioMessagesApi(this._dio);
  final Dio _dio;

  @override
  Future<List<DirectMessage>> list() async {
    final res = await _dio.get<List<dynamic>>('/api/v1/me/messages');
    return [
      for (final m in res.data!)
        DirectMessage.fromJson(m as Map<String, dynamic>),
    ];
  }

  @override
  Future<SentMessage> send(String body) async {
    final res = await _dio.post<Map<String, dynamic>>(
      '/api/v1/me/messages',
      data: {'body': body},
    );
    return SentMessage(
      DirectMessage.fromJson(res.data!['message'] as Map<String, dynamic>),
      Support.maybe(res.data!['support']),
    );
  }

  @override
  Future<int> unread() async {
    final res = await _dio.get<Map<String, dynamic>>(
      '/api/v1/me/messages/unread',
    );
    return res.data!['unread'] as int;
  }
}
