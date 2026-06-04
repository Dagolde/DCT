import 'dart:io' show Platform;

import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// HTTP client for the DCT backend (`/api` prefix).
class ApiService {
  static final ApiService _instance = ApiService._internal();
  factory ApiService() => _instance;
  ApiService._internal();

  static const _storageKeyUrl = 'api_base_url';
  static const _storageKeyAccess = 'access_token';
  static const _storageKeyRefresh = 'refresh_token';

  static const String _envBaseUrl = String.fromEnvironment('API_BASE_URL');

  /// `encryptedSharedPreferences: true` crashes on some Xiaomi / MIUI builds when reading keys.
  static final FlutterSecureStorage _storage = const FlutterSecureStorage(
    aOptions: AndroidOptions(encryptedSharedPreferences: false),
  );

  late Dio _dio;
  String _baseUrl = '';
  bool _initialized = false;

  /// Default API root per platform (includes `/api` suffix).
  static String platformDefaultBaseUrl() {
    if (_envBaseUrl.isNotEmpty) return _normalizeBaseUrl(_envBaseUrl);
    if (kIsWeb) return 'http://localhost:8000/api';
    try {
      if (Platform.isAndroid) return 'https://dcts.nodestech.cloud/api';
      if (Platform.isIOS) return 'https://dcts.nodestech.cloud/api';
    } catch (_) {}
    return 'https://dcts.nodestech.cloud/api';
  }

  static String _normalizeBaseUrl(String url) {
    var u = url.trim();
    while (u.endsWith('/')) {
      u = u.substring(0, u.length - 1);
    }
    if (!u.endsWith('/api')) {
      u = u.endsWith('/') ? '${u}api' : '$u/api';
    }
    return u;
  }

  Future<void> ensureInitialized() async {
    if (_initialized) return;
    final stored = await _storage.read(key: _storageKeyUrl);
    _baseUrl = _normalizeBaseUrl(stored ?? platformDefaultBaseUrl());
    _dio = Dio(BaseOptions(
      baseUrl: _baseUrl,
      connectTimeout: const Duration(seconds: 30),
      receiveTimeout: const Duration(seconds: 30),
      headers: {'Content-Type': 'application/json', 'Accept': 'application/json'},
    ));
    _setupInterceptors();
    _initialized = true;
  }

  String get baseUrl => _baseUrl;

  Future<String> getBaseUrl() async {
    await ensureInitialized();
    return _baseUrl;
  }

  Future<void> setBaseUrl(String url) async {
    final normalized = _normalizeBaseUrl(url);
    await _storage.write(key: _storageKeyUrl, value: normalized);
    _baseUrl = normalized;
    if (_initialized) {
      _dio.options.baseUrl = normalized;
    } else {
      await ensureInitialized();
    }
  }

  Future<void> resetBaseUrl() async {
    await _storage.delete(key: _storageKeyUrl);
    _baseUrl = platformDefaultBaseUrl();
    if (_initialized) _dio.options.baseUrl = _baseUrl;
  }

  Dio get dio {
    if (!_initialized) {
      throw StateError('ApiService not initialized. Call ensureInitialized() first.');
    }
    return _dio;
  }

  /// Unauthenticated health check (public landing endpoint).
  Future<void> ping() async {
    await ensureInitialized();
    await _dio.get('/public/landing/');
  }

  static String formatError(Object error) {
    if (error is DioException) {
      if (error.type == DioExceptionType.connectionError ||
          error.type == DioExceptionType.connectionTimeout) {
        return 'Cannot reach the server. Check API URL, Wi‑Fi, and that Docker/backend is running on port 8000.';
      }
      final data = error.response?.data;
      if (data is Map) {
        final err = data['error'];
        if (err is Map && err['message'] != null) {
          return err['message'].toString();
        }
        if (data['detail'] != null) return data['detail'].toString();
      }
      if (error.response?.statusCode != null) {
        return 'Request failed (${error.response!.statusCode}).';
      }
    }
    return error.toString();
  }

  void _setupInterceptors() {
    _dio.interceptors.add(InterceptorsWrapper(
      onRequest: (options, handler) async {
        final token = await _storage.read(key: _storageKeyAccess);
        if (token != null) {
          options.headers['Authorization'] = 'Bearer $token';
        }
        handler.next(options);
      },
      onError: (error, handler) async {
        if (error.response?.statusCode == 401) {
          final refreshToken = await _storage.read(key: _storageKeyRefresh);
          if (refreshToken == null) {
            handler.next(error);
            return;
          }
          try {
            final response = await Dio().post(
              '$_baseUrl/auth/token/refresh/',
              data: {'refresh': refreshToken},
            );
            final newAccess = response.data['access'] as String;
            await _storage.write(key: _storageKeyAccess, value: newAccess);
            error.requestOptions.headers['Authorization'] = 'Bearer $newAccess';
            final retryResponse = await _dio.fetch(error.requestOptions);
            handler.resolve(retryResponse);
            return;
          } catch (_) {
            await clearTokens();
          }
        }
        handler.next(error);
      },
    ));
  }

  Future<void> saveTokens(String access, String refresh) async {
    await _storage.write(key: _storageKeyAccess, value: access);
    await _storage.write(key: _storageKeyRefresh, value: refresh);
  }

  Future<void> clearTokens() async {
    await _storage.delete(key: _storageKeyAccess);
    await _storage.delete(key: _storageKeyRefresh);
  }

  Future<bool> isLoggedIn() async {
    final token = await _storage.read(key: _storageKeyAccess);
    return token != null;
  }

  Future<String?> readRefreshToken() async {
    return _storage.read(key: _storageKeyRefresh);
  }
}
