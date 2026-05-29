import 'package:geolocator/geolocator.dart';
import 'permission_service.dart';

/// GPS coordinates for form fields and submissions.
class GeoPoint {
  const GeoPoint({required this.latitude, required this.longitude});

  final double latitude;
  final double longitude;

  Map<String, double> toJson() => {
        'latitude': latitude,
        'longitude': longitude,
        'lat': latitude,
        'lon': longitude,
      };

  @override
  String toString() =>
      '${latitude.toStringAsFixed(6)}, ${longitude.toStringAsFixed(6)}';
}

/// Wraps Geolocator — only used when a form needs GPS (not at app startup).
class LocationService {
  /// Returns current lat/lon, or null if permission or GPS is unavailable.
  static Future<GeoPoint?> getCurrentPosition() async {
    final granted = await PermissionService.requestLocation();
    if (!granted) return null;

    if (!await Geolocator.isLocationServiceEnabled()) {
      return null;
    }

    final permission = await Geolocator.checkPermission();
    if (permission == LocationPermission.denied ||
        permission == LocationPermission.deniedForever) {
      return null;
    }

    final position = await Geolocator.getCurrentPosition(
      desiredAccuracy: LocationAccuracy.high,
      timeLimit: const Duration(seconds: 20),
    );

    return GeoPoint(
      latitude: position.latitude,
      longitude: position.longitude,
    );
  }
}
