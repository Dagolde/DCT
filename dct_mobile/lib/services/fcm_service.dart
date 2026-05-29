import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/material.dart';
import '../firebase_options.dart';
import 'api_service.dart';

/// Background message handler — must be a top-level function.
/// Register with [FirebaseMessaging.onBackgroundMessage] in `main()` **before** [runApp].
@pragma('vm:entry-point')
Future<void> firebaseMessagingBackgroundHandler(RemoteMessage message) async {
  await Firebase.initializeApp(options: DefaultFirebaseOptions.currentPlatform);
  debugPrint('FCM background message: ${message.notification?.title}');
}

class FCMService {
  static final FCMService _instance = FCMService._internal();
  factory FCMService() => _instance;
  FCMService._internal();

  final _messaging = FirebaseMessaging.instance;
  final _api = ApiService();

  /// Initialize Firebase, request permissions, register token (Task 29.3).
  /// Failures are logged but do not block app launch.
  Future<void> initialize() async {
    try {
      await Firebase.initializeApp(
        options: DefaultFirebaseOptions.currentPlatform,
      );
    } catch (e, st) {
      debugPrint('Firebase.initializeApp failed: $e\n$st');
      return;
    }

    try {
      await _messaging.requestPermission(
        alert: true,
        badge: true,
        sound: true,
      );
    } catch (e) {
      debugPrint('FCM permission request failed: $e');
    }

    try {
      final token = await _messaging.getToken();
      if (token != null) {
        await _registerToken(token);
      }
      _messaging.onTokenRefresh.listen(_registerToken);
    } catch (e) {
      debugPrint('FCM token setup failed: $e');
    }
  }

  Future<void> _registerToken(String token) async {
    try {
      await _api.ensureInitialized();
      if (!await _api.isLoggedIn()) return;
      await _api.dio.patch('/profile/', data: {'device_token': token});
    } catch (_) {
      // Silently fail — will retry on next launch
    }
  }

  /// Handle foreground messages — show in-app banner (Task 29.3)
  void setupForegroundHandler(BuildContext context) {
    FirebaseMessaging.onMessage.listen((RemoteMessage message) {
      final notification = message.notification;
      if (notification == null) return;

      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                notification.title ?? '',
                style: const TextStyle(fontWeight: FontWeight.bold),
              ),
              if (notification.body != null)
                Text(notification.body!, style: const TextStyle(fontSize: 12)),
            ],
          ),
          duration: const Duration(seconds: 4),
          behavior: SnackBarBehavior.floating,
        ),
      );
    });
  }
}
