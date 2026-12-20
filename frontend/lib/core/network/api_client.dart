// Handles HTTP requests to the backend API.
import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../constants/api_endpoints.dart';
import '../storage/secure_storage.dart';
import 'api_exceptions.dart';

final apiClientProvider = Provider<ApiClient>((ref) => ApiClient.instance);

class ApiClient {
  ApiClient._()
      : _dio = Dio(
          BaseOptions(
            baseUrl: ApiEndpoints.baseUrl,
            connectTimeout: const Duration(seconds: 15),
            receiveTimeout: const Duration(seconds: 30),
            headers: {'Accept': 'application/json'},
          ),
        ) {
    _dio.interceptors.add(_AuthInterceptor());
    _dio.interceptors.add(_LoggingInterceptor());
  }

  static final ApiClient instance = ApiClient._();

  final Dio _dio;

  // ── Public API ─────────────────────────────────────────────────────────────

  /// GET request. Returns the decoded response body.
  Future<Map<String, dynamic>> get(String path) async {
    try {
      final response = await _dio.get<Map<String, dynamic>>(path);
      return response.data ?? {};
    } on DioException catch (e) {
      throw _mapError(e);
    }
  }

  Future<List<Map<String, dynamic>>> getList(String path) async {
    try {
      final response = await _dio.get<List<dynamic>>(path);
      return (response.data ?? const []).cast<Map<String, dynamic>>();
    } on DioException catch (e) {
      throw _mapError(e);
    }
  }

  /// POST request with JSON body. Returns the decoded response body.
  Future<Map<String, dynamic>> post(String path,
      {Map<String, dynamic>? data, Duration? receiveTimeout}) async {
    try {
      final response = await _dio.post<Map<String, dynamic>>(
        path,
        data: data,
        options: Options(
          headers: {'Content-Type': 'application/json'},
          receiveTimeout: receiveTimeout,
        ),
      );
      return response.data ?? {};
    } on DioException catch (e) {
      throw _mapError(e);
    }
  }

  /// PATCH request with JSON body. Returns the decoded response body.
  Future<Map<String, dynamic>> patch(String path,
      {Map<String, dynamic>? data}) async {
    try {
      final response = await _dio.patch<Map<String, dynamic>>(
        path,
        data: data,
        options: Options(headers: {'Content-Type': 'application/json'}),
      );
      return response.data ?? {};
    } on DioException catch (e) {
      throw _mapError(e);
    }
  }

  Future<void> delete(String path, {Map<String, dynamic>? data}) async {
    try {
      await _dio.delete<void>(path, data: data);
    } on DioException catch (e) {
      throw _mapError(e);
    }
  }

  /// Multipart POST for file uploads.
  /// [fields] is a map of non-file form fields (e.g. {'password': '...'}).
  Future<Map<String, dynamic>> postMultipart(
    String path,
    MultipartFile file, {
    Map<String, String?> fields = const {},
    String fileFieldName = 'file',
  }) async {
    try {
      final formData = FormData.fromMap({
        fileFieldName: file,
        // Filter out null values (optional fields like password)
        for (final e in fields.entries)
          if (e.value != null) e.key: e.value!,
      });

      final response = await _dio.post<Map<String, dynamic>>(
        path,
        data: formData,
        options: Options(
          headers: {'Content-Type': 'multipart/form-data'},
        ),
      );
      return response.data ?? {};
    } on DioException catch (e) {
      throw _mapError(e);
    }
  }

  // ── Error mapping ──────────────────────────────────────────────────────────

  ApiException _mapError(DioException e) {
    switch (e.type) {
      case DioExceptionType.connectionTimeout:
      case DioExceptionType.sendTimeout:
      case DioExceptionType.receiveTimeout:
        return const RequestTimeoutException();
      case DioExceptionType.connectionError:
        // On Flutter web, CORS failures surface as connectionError.
        final msg = e.message ?? '';
        if (msg.contains('CORS') || msg.contains('XMLHttpRequest')) {
          return const ServerException(
            'Unable to reach the server. Please try again.',
            statusCode: 0,
          );
        }
        return const NetworkException();
      case DioExceptionType.badResponse:
        final status = e.response?.statusCode;
        final detail = _extractDetail(e.response?.data);
        if (status == 401) {
          return ServerException(
              detail ?? 'Invalid credentials. Please try again.',
              statusCode: status);
        }
        if (status == 403) {
          return ServerException(detail ?? 'Access denied.',
              statusCode: status);
        }
        if (status == 413) {
          return ServerException('The file is too large to upload.',
              statusCode: status);
        }
        if (status == 400) {
          return ServerException(
              detail ?? 'Invalid request. Please check the file and try again.',
              statusCode: status);
        }
        if (status == 409) {
          return ServerException(
              detail ?? 'Request conflict. Please try again.',
              statusCode: status);
        }
        if (status != null && status >= 500) {
          return ServerException('Server error. Please try again later.',
              statusCode: status);
        }
        return ServerException(detail ?? 'An unexpected error occurred.',
            statusCode: status);
      default:
        return ApiException(e.message ?? 'An unexpected error occurred.');
    }
  }

  String? _extractDetail(dynamic data) {
    if (data is Map<String, dynamic>) {
      return data['detail']?.toString();
    }
    return null;
  }
}

// ── Logging interceptor (dev-only style) ─────────────────────────────────────

class _LoggingInterceptor extends Interceptor {
  @override
  void onError(DioException err, ErrorInterceptorHandler handler) {
    // In a production build this would send to a crash reporter.
    // ignore: avoid_print
    print(
        '[ApiClient] ${err.requestOptions.method} ${err.requestOptions.uri} → ${err.type}: ${err.message}');
    handler.next(err);
  }
}

// ── Auth interceptor ─────────────────────────────────────────────────────────

class _AuthInterceptor extends Interceptor {
  @override
  Future<void> onRequest(
      RequestOptions options, RequestInterceptorHandler handler) async {
    final token = await SecureStorage.getToken();
    if (token != null && token.isNotEmpty) {
      options.headers['Authorization'] = 'Bearer $token';
    }
    handler.next(options);
  }
}
