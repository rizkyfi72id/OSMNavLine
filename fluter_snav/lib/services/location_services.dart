import 'package:location/location.dart';

class LocationService {
  final Location _location = Location();
  bool _serviceEnabled = false;
  PermissionStatus _permissionGranted = PermissionStatus.denied;
  LocationData? _currentLocation;

  /// Fungsi untuk memeriksa apakah GPS aktif & izin lokasi diberikan
  Future<bool> checkLocationPermission() async {
    try {
      // Cek apakah GPS aktif
      _serviceEnabled = await _location.serviceEnabled();
      if (!_serviceEnabled) {
        _serviceEnabled = await _location.requestService();
        if (!_serviceEnabled) return false;
      }

      // Cek izin lokasi
      _permissionGranted = await _location.hasPermission();
      if (_permissionGranted == PermissionStatus.denied) {
        _permissionGranted = await _location.requestPermission();
        if (_permissionGranted != PermissionStatus.granted) return false;
      }

      return true;
    } catch (e) {
      print("Error checking location permission: $e");
      return false;
    }
  }

  /// Fungsi untuk mendapatkan lokasi saat ini
  Future<LocationData?> getCurrentLocation() async {
    if (!await checkLocationPermission()) {
      print("Location permission denied or GPS disabled");
      return null;
    }

    try {
      _currentLocation = await _location.getLocation();
      return _currentLocation;
    } catch (e) {
      print("Error getting current location: $e");
      return null;
    }
  }

  /// Fungsi untuk memantau perubahan lokasi (stream)
  Stream<LocationData?> get locationStream {
    return _location.onLocationChanged.map((event) {
      _currentLocation = event;
      return _currentLocation;
    });
  }

  /// Fungsi untuk menghentikan pemantauan lokasi
  void stopLocationUpdates() {
    // Jika menggunakan location.changeNotifier, bisa disable di sini
    // _location.changeNotifier.disable();
  }
}
