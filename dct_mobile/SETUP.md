# DCT Mobile App — Setup Guide

## Prerequisites

- Flutter SDK 3.19+ installed
- Android Studio or VS Code with Flutter extension
- Android SDK (API 21+)
- Java 17+
- Firebase project (for FCM push notifications)

---

## Step 1 — Flutter SDK Setup

```bash
# Verify Flutter installation
flutter doctor

# All items should show ✓ except iOS (if not on Mac)
```

---

## Step 2 — Firebase Setup (Required for Push Notifications)

1. Go to [Firebase Console](https://console.firebase.google.com)
2. Create a new project (e.g. "DCT Agent")
3. Add Android app:
   - Package name: `com.dct.agent`
   - App nickname: DCT Agent
4. Download `google-services.json`
5. Place it at: `dct_mobile/android/app/google-services.json`
6. In Firebase Console → Project Settings → Cloud Messaging:
   - Copy the **Server Key**
   - Add to your backend `.env` as `FIREBASE_CREDENTIALS_PATH` (path to service account JSON)

---

## Step 3 — Android Local Properties

Create `dct_mobile/android/local.properties`:

```properties
# Windows
sdk.dir=C\:\\Users\\YourName\\AppData\\Local\\Android\\Sdk
flutter.sdk=C\:\\flutter

# Linux/Mac
# sdk.dir=/home/username/Android/Sdk
# flutter.sdk=/home/username/flutter
```

---

## Step 4 — Start backend & seed test agent

```bash
# From project root (Docker)
docker compose up -d
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py seed_mobile_test
```

Default mobile login after seeding:

| Field | Value |
|-------|-------|
| Organization slug | `demo` |
| Username | `agent1` |
| Password | `agent123` |

## Step 5 — Configure API URL (in app)

On the login screen, expand **Server connection**:

| Device | API base URL |
|--------|----------------|
| Android emulator | `http://10.0.2.2:8000/api` |
| Physical phone (same Wi‑Fi) | `http://<your-pc-ip>:8000/api` |
| iOS simulator | `http://127.0.0.1:8000/api` |

Tap **Test connection** — it should say `Connected to …`.

Or pass at build time:

```bash
flutter run --dart-define=API_BASE_URL=http://192.168.1.50:8000
```

---

## Step 5 — Install Dependencies & Generate Code

```bash
cd dct_mobile

# Install Flutter packages
flutter pub get

# Generate Drift database code (REQUIRED before building)
flutter pub run build_runner build --delete-conflicting-outputs
```

This generates `lib/database/database.g.dart` which is required for SQLite to work.

---

## Step 7 — Run the App

```bash
# List available devices
flutter devices

# Run on Android emulator
flutter run

# Run on specific device
flutter run -d <device-id>

# Run in release mode
flutter run --release
```

---

## Step 7 — Build APK for Distribution

```bash
# Debug APK (for testing)
flutter build apk --debug

# Release APK (for distribution)
flutter build apk --release

# App Bundle (for Google Play Store)
flutter build appbundle --release

# Output location:
# APK:    build/app/outputs/flutter-apk/app-release.apk
# Bundle: build/app/outputs/bundle/release/app-release.aab
```

---

## Step 8 — Signing for Release (Production)

1. Generate a keystore:
```bash
keytool -genkey -v -keystore dct-release.jks \
  -keyalg RSA -keysize 2048 -validity 10000 \
  -alias dct-key
```

2. Create `dct_mobile/android/key.properties`:
```properties
storePassword=your_store_password
keyPassword=your_key_password
keyAlias=dct-key
storeFile=../dct-release.jks
```

3. Update `android/app/build.gradle` to use the keystore:
```gradle
def keystoreProperties = new Properties()
def keystorePropertiesFile = rootProject.file('key.properties')
if (keystorePropertiesFile.exists()) {
    keystoreProperties.load(new FileInputStream(keystorePropertiesFile))
}

android {
    signingConfigs {
        release {
            keyAlias keystoreProperties['keyAlias']
            keyPassword keystoreProperties['keyPassword']
            storeFile keystoreProperties['storeFile'] ? file(keystoreProperties['storeFile']) : null
            storePassword keystoreProperties['storePassword']
        }
    }
    buildTypes {
        release {
            signingConfig signingConfigs.release
        }
    }
}
```

---

## Permissions Requested at Runtime

| Permission | Purpose |
|---|---|
| INTERNET | API calls and sync |
| ACCESS_NETWORK_STATE | Offline detection |
| ACCESS_FINE_LOCATION | GPS field type in forms |
| CAMERA | Photo capture in forms |
| READ/WRITE_EXTERNAL_STORAGE | File attachments |
| POST_NOTIFICATIONS | FCM push notifications |
| FOREGROUND_SERVICE | Background sync |

---

## Troubleshooting

### "No google-services.json found"
→ Download from Firebase Console and place at `android/app/google-services.json`

### "database.g.dart not found"
→ Run: `flutter pub run build_runner build --delete-conflicting-outputs`

### App opens then immediately closes on Xiaomi / physical Android

Often **EncryptedSharedPreferences** or **FCM background handler registration order**.

This project registers `FirebaseMessaging.onBackgroundMessage` before `runApp`, disables encrypted shared prefs in Dart + `AndroidManifest.xml`, and wraps permission requests so a plugin error cannot kill the process.

If it still dies, capture the **Dart** error:

```powershell
adb logcat *:E flutter:V AndroidRuntime:E -d | Select-String -Pattern "flutter|AndroidRuntime|FATAL" | Select-Object -Last 80
```

### "Failed to start DDS" / "Error connecting to the service protocol" (Windows)

The Dart Development Service sometimes cannot open its local WebSocket (firewall, VPN, or port noise).

**Terminal:** `flutter run --disable-dds`

**Cursor / VS Code:** this repo’s `.vscode/settings.json` already passes `--disable-dds` for run and test. Reload the window after pulling changes, or run from a terminal with the flag above.

### "Cannot connect to backend"
→ Check `api_service.dart` baseUrl matches your server
→ For emulator: use `10.0.2.2` not `localhost`
→ Ensure backend is running: `daphne -b 0.0.0.0 -p 8000 config.asgi:application`

### "FCM token not registering"
→ Ensure `google-services.json` is correct
→ Check Firebase project has Cloud Messaging enabled
→ Verify backend `FIREBASE_CREDENTIALS_PATH` points to service account JSON

### Build fails with Kotlin/Gradle errors
→ Run: `flutter clean && flutter pub get`
→ Check `android/local.properties` has correct Flutter SDK path
→ Ensure Android SDK is installed via Android Studio

---

## App Architecture

```
dct_mobile/
├── android/                    # Android native project
│   ├── app/
│   │   ├── src/main/
│   │   │   ├── AndroidManifest.xml    # Permissions + components
│   │   │   ├── kotlin/com/dct/agent/
│   │   │   │   ├── MainActivity.kt    # Entry point + notification channels
│   │   │   │   ├── BootReceiver.kt    # Restart sync after reboot
│   │   │   │   └── SyncForegroundService.kt
│   │   │   └── res/
│   │   │       ├── xml/network_security_config.xml
│   │   │       ├── xml/file_paths.xml
│   │   │       └── values/styles.xml
│   │   ├── google-services.json       # Firebase config (add manually)
│   │   └── proguard-rules.pro
│   └── build.gradle
├── lib/
│   ├── main.dart                      # App entry + auth gate
│   ├── database/
│   │   └── database.dart              # Drift SQLite schema
│   ├── screens/
│   │   ├── login_screen.dart          # Login with lockout
│   │   ├── dashboard_screen.dart      # Bottom nav + logout
│   │   ├── forms_screen.dart          # Form discovery + collection
│   │   ├── submitted_forms_screen.dart # Status + resubmit
│   │   └── report_issue_screen.dart   # Issue reporting
│   └── services/
│       ├── api_service.dart           # Dio + JWT interceptor
│       ├── sync_service.dart          # Offline sync + backoff
│       ├── fcm_service.dart           # Firebase push notifications
│       ├── background_sync.dart       # WorkManager periodic sync
│       └── permission_service.dart    # Runtime permissions
└── pubspec.yaml
```
