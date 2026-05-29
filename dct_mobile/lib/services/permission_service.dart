import 'package:permission_handler/permission_handler.dart';

/// Requests all permissions the DCT app needs at runtime.
class PermissionService {
  /// Request all required permissions on first launch.
  /// Core permissions on first launch. Location is requested only when a GPS field is used.
  static Future<void> requestAll() async {
    try {
      await Permission.notification.request();
    } catch (_) {}
    try {
      await Permission.camera.request();
    } catch (_) {}
    try {
      await Permission.photos.request();
    } catch (_) {}
  }

  /// Location permission — call from [LocationService] when capturing GPS.
  static Future<bool> requestLocation() async {
    var status = await Permission.locationWhenInUse.status;
    if (status.isDenied) {
      status = await Permission.locationWhenInUse.request();
    }
    return status.isGranted;
  }

  static Future<bool> hasNotification() async =>
      await Permission.notification.isGranted;

  static Future<bool> hasCamera() async =>
      await Permission.camera.isGranted;

  static Future<bool> hasLocation() async =>
      await Permission.locationWhenInUse.isGranted;

  static Future<bool> hasStorage() async =>
      await Permission.storage.isGranted ||
      await Permission.photos.isGranted;

  /// Open app settings if permission permanently denied.
  static Future<void> openSettings() async => openAppSettings();
}
