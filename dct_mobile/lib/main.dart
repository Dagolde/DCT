import 'dart:async';

import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/material.dart';
import 'screens/login_screen.dart';
import 'services/api_service.dart';
import 'screens/dashboard_screen.dart';
import 'services/fcm_service.dart';
import 'services/permission_service.dart';
import 'services/background_sync.dart';
import 'widgets/dct_app_icon.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  // Register background handler before runApp — required by firebase_messaging.
  // Do NOT call Firebase.initializeApp() here; FCMService.initialize() handles it
  // after the UI is shown to keep the debug service protocol connection alive.
  FirebaseMessaging.onBackgroundMessage(firebaseMessagingBackgroundHandler);
  runApp(const DCTApp());
}

class DCTApp extends StatelessWidget {
  const DCTApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'DCT Agent',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(
          seedColor: const Color(0xFF1E88E5),
          brightness: Brightness.light,
        ),
        useMaterial3: true,
        appBarTheme: const AppBarTheme(
          backgroundColor: Color(0xFF1E88E5),
          foregroundColor: Colors.white,
          elevation: 0,
        ),
        elevatedButtonTheme: ElevatedButtonThemeData(
          style: ElevatedButton.styleFrom(
            backgroundColor: const Color(0xFF1E88E5),
            foregroundColor: Colors.white,
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(8),
            ),
          ),
        ),
      ),
      home: const _AuthGate(),
    );
  }
}

class _AuthGate extends StatefulWidget {
  const _AuthGate();

  @override
  State<_AuthGate> createState() => _AuthGateState();
}

class _AuthGateState extends State<_AuthGate> {
  bool _checking = true;
  bool _loggedIn = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _initialize());
  }

  Future<void> _initialize() async {
    var loggedIn = false;

    try {
      await ApiService().ensureInitialized();
      loggedIn = await ApiService().isLoggedIn();
    } catch (e, st) {
      debugPrint('Token read failed: $e\n$st');
    }

    if (!mounted) return;
    setState(() {
      _loggedIn = loggedIn;
      _checking = false;
    });

    // FCM, Workmanager, permissions — after UI is shown (keeps debugger connected).
    unawaited(_initDeferredServices(loggedIn));
  }

  Future<void> _initDeferredServices(bool loggedIn) async {
    // Small delay to let the debug service protocol connection stabilize
    // before heavy initialization (Firebase, WorkManager, permissions).
    await Future.delayed(const Duration(milliseconds: 500));
    try {
      await FCMService().initialize();
    } catch (e, st) {
      debugPrint('FCM startup failed: $e\n$st');
    }
    try {
      await BackgroundSyncService.initialize();
    } catch (e, st) {
      debugPrint('Workmanager startup failed: $e\n$st');
    }
    try {
      await PermissionService.requestAll();
    } catch (e) {
      debugPrint('Permission request failed: $e');
    }
    if (loggedIn) {
      try {
        await BackgroundSyncService.registerPeriodicSync();
      } catch (e) {
        debugPrint('Background sync registration failed: $e');
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_checking) {
      return const Scaffold(
        body: Center(
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              DctAppIcon(size: 72),
              SizedBox(height: 20),
              CircularProgressIndicator(),
              SizedBox(height: 16),
              Text('Loading DCT...', style: TextStyle(color: Colors.grey)),
            ],
          ),
        ),
      );
    }
    return _loggedIn ? const DashboardScreen() : const LoginScreen();
  }
}
