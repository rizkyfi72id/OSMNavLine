import 'package:location/location.dart';

class LocationService {
  final Location _location = Location();

  /// Cek apakah GPS aktif & izin lokasi diberikan
  Future<bool> _checkPermissions() async {
    bool serviceEnabled;
    PermissionStatus permissionGranted;

    // Cek apakah GPS aktif
    serviceEnabled = await _location.serviceEnabled();
    if (!serviceEnabled) {
      serviceEnabled = await _location.requestService();
      if (!serviceEnabled) return false;
    }

    // Cek izin lokasi
    permissionGranted = await _location.hasPermission();
    if (permissionGranted == PermissionStatus.denied) {
      permissionGranted = await _location.requestPermission();
      if (permissionGranted != PermissionStatus.granted) return false;
    }

    return true;
  }

  /// Dapatkan lokasi saat ini
  Future<LocationData?> getCurrentLocation() async {
    if (!await _checkPermissions()) {
      print("Location permission denied or GPS disabled");
      return null;
    }

    try {
      return await _location.getLocation();
    } catch (e) {
      print("Error getting location: $e");
      return null;
    }
  }

  /// Stream untuk memantau perubahan lokasi (real-time)
  Stream<LocationData?> get locationStream {
    return _location.onLocationChanged.map((location) => location);
  }

  /// Hentikan pemantauan lokasi (jika menggunakan stream)
  void stopLocationUpdates() {
    // Jika menggunakan location.changeNotifier, bisa disable di sini
    // _location.changeNotifier.disable();
  }
}
