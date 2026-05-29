// Firebase options for com.nodestech.dct (from android/app/google-services.json).
import 'package:firebase_core/firebase_core.dart' show FirebaseOptions;
import 'package:flutter/foundation.dart'
    show defaultTargetPlatform, kIsWeb, TargetPlatform;

class DefaultFirebaseOptions {
  static FirebaseOptions get currentPlatform {
    if (kIsWeb) {
      throw UnsupportedError('DCT mobile does not support web.');
    }
    switch (defaultTargetPlatform) {
      case TargetPlatform.android:
        return android;
      default:
        throw UnsupportedError(
          'DefaultFirebaseOptions are not configured for $defaultTargetPlatform.',
        );
    }
  }

  static const FirebaseOptions android = FirebaseOptions(
    apiKey: 'AIzaSyCeF60-g_MOw5-FSkk61nW3sYXLPom_1DM',
    appId: '1:575124275907:android:3bd95c44b92fc500a0d876',
    messagingSenderId: '575124275907',
    projectId: 'nodeskoonet',
    storageBucket: 'nodeskoonet.firebasestorage.app',
  );
}
