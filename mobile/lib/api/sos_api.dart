import 'package:dio/dio.dart';

import 'support.dart';

/// "Contact counsellor" (POST /api/v1/sos). Returns the confirmation text.
abstract interface class SosApi {
  Future<Support> send();
}

class DioSosApi implements SosApi {
  DioSosApi(this._dio);
  final Dio _dio;

  @override
  Future<Support> send() async {
    final res = await _dio.post<Map<String, dynamic>>('/api/v1/sos');
    return Support.fromJson(res.data!['support'] as Map<String, dynamic>);
  }
}
