import 'dart:async';
import 'dart:convert';
import 'package:flutter_blue_plus/flutter_blue_plus.dart';
import 'lyra_device.dart';

// Must match lyra_calibration_stream.ino.
const _svcUuid = '6e400001-b5a3-f393-e0a9-e50e24dcca9e';
const _txUuid = '6e400003-b5a3-f393-e0a9-e50e24dcca9e';
const _rxUuid = '6e400002-b5a3-f393-e0a9-e50e24dcca9e'; // write: app -> device

/// Real device over BLE. Connects to the calibration-stream firmware (LYRA-CAL),
/// subscribes to its feature notify characteristic, and parses each CSV row into
/// a GestureEvent — so it drops into the same onboarding flow as the mock.
///
/// Written against flutter_blue_plus ~1.32. API surface most likely to drift on
/// other versions: scanResults / advertisementData.serviceUuids (List<Guid>),
/// platformName, onValueReceived. Adjust if your version differs.
class BleLyraDevice implements LyraDevice {
  final _connCtrl = StreamController<LyraConnState>.broadcast();
  final _gestureCtrl = StreamController<GestureEvent>.broadcast();
  LyraConnState _state = LyraConnState.disconnected;

  BluetoothDevice? _device;
  StreamSubscription<List<ScanResult>>? _scanSub;
  StreamSubscription<BluetoothConnectionState>? _connSub;
  StreamSubscription<List<int>>? _notifySub;
  BluetoothCharacteristic? _rx; // write target (app -> device)
  String _partial = '';

  @override
  Stream<LyraConnState> get connState => _connCtrl.stream;
  @override
  Stream<GestureEvent> get gestures => _gestureCtrl.stream;
  @override
  LyraConnState get state => _state;
  @override
  bool get isSimulated => false;
  @override
  void simulateRep(GestureKind target, GestureDir dir, {bool forceWrong = false}) {}

  void _set(LyraConnState s) {
    _state = s;
    _connCtrl.add(s);
  }

  @override
  Future<void> connect() async {
    _set(LyraConnState.connecting);

    final found = Completer<BluetoothDevice?>();
    _scanSub = FlutterBluePlus.scanResults.listen((results) {
      for (final r in results) {
        final advUuids =
            r.advertisementData.serviceUuids.map((g) => g.str.toLowerCase());
        if (advUuids.contains(_svcUuid) || r.device.platformName.startsWith('LYRA')) {
          if (!found.isCompleted) found.complete(r.device);
        }
      }
    });

    // Fire the scan; the listener above resolves `found` on first match.
    FlutterBluePlus.startScan(
      withServices: [Guid(_svcUuid)],
      timeout: const Duration(seconds: 12),
    );
    final dev = await found.future
        .timeout(const Duration(seconds: 12), onTimeout: () => null);
    await FlutterBluePlus.stopScan();
    await _scanSub?.cancel();
    _scanSub = null;

    if (dev == null) {
      _set(LyraConnState.disconnected);
      throw Exception('LYRA-CAL not found — is the calibration firmware flashed and advertising?');
    }

    _device = dev;
    _connSub = dev.connectionState.listen((s) {
      if (s == BluetoothConnectionState.disconnected) _set(LyraConnState.disconnected);
    });

    await dev.connect(timeout: const Duration(seconds: 10));
    try {
      await dev.requestMtu(185); // so a full CSV row fits in one notification
    } catch (_) {/* iOS negotiates automatically; ignore failures */}

    final services = await dev.discoverServices();
    BluetoothCharacteristic? tx;
    for (final s in services) {
      if (s.uuid.str.toLowerCase() == _svcUuid) {
        for (final c in s.characteristics) {
          if (c.uuid.str.toLowerCase() == _txUuid) tx = c;
          if (c.uuid.str.toLowerCase() == _rxUuid) _rx = c;
        }
      }
    }
    if (tx == null) {
      _set(LyraConnState.disconnected);
      throw Exception('feature characteristic not found on device');
    }

    await tx.setNotifyValue(true);
    _notifySub = tx.onValueReceived.listen(_onBytes);
    _set(LyraConnState.connected);
  }

  void _onBytes(List<int> bytes) {
    _partial += utf8.decode(bytes, allowMalformed: true);
    int idx;
    while ((idx = _partial.indexOf('\n')) >= 0) {
      final line = _partial.substring(0, idx).trim();
      _partial = _partial.substring(idx + 1);
      _handleLine(line);
    }
    // Safety net: firmware that sends one full row per notify without a newline.
    if (!_partial.contains('\n') && _partial.split(',').length >= 12) {
      _handleLine(_partial.trim());
      _partial = '';
    }
  }

  void _handleLine(String line) {
    if (line.isEmpty || line.startsWith('#') || line.startsWith('subject,')) return;
    final p = line.split(',');
    if (p.length < 12) return;
    final e = _parse(p);
    if (e != null) _gestureCtrl.add(e);
  }

  // schema: subject,label,peakGyro,ratio,durationCount,gySigned,gzSigned,
  //         peakAccel,accelMean,accelStd,spikeCount,classified
  GestureEvent? _parse(List<String> p) {
    try {
      double d(int i) => double.parse(p[i]);
      int n(int i) => int.parse(p[i]);
      final gySigned = d(5), gzSigned = d(6);
      final classified = p[11].trim().toUpperCase();

      GestureKind kind;
      switch (classified) {
        case 'FLICK':
          kind = GestureKind.flick;
          break;
        case 'TWIST':
          kind = GestureKind.twist;
          break;
        case 'PINCH':
          kind = GestureKind.pinch;
          break;
        default:
          kind = GestureKind.none;
      }

      var dir = GestureDir.none;
      if (kind == GestureKind.flick) {
        dir = gySigned >= 0 ? GestureDir.positive : GestureDir.negative;
      } else if (kind == GestureKind.twist) {
        dir = gzSigned >= 0 ? GestureDir.positive : GestureDir.negative;
      }

      return GestureEvent(
        kind: kind,
        direction: dir,
        peakGyro: d(2),
        ratio: d(3),
        durationCount: n(4),
        gySigned: gySigned,
        gzSigned: gzSigned,
        peakAccel: d(7),
        accelMean: d(8),
        accelStd: d(9),
        spikeCount: n(10),
      );
    } catch (_) {
      return null;
    }
  }

  @override
  Future<void> disconnect() async {
    await _notifySub?.cancel();
    await _connSub?.cancel();
    await _device?.disconnect();
    _set(LyraConnState.disconnected);
  }

  // ---- write-back: app -> device (RX characteristic) -------------------------
  String _f(double v) => v.toStringAsFixed(3);

  Future<bool> _writeLine(String line) async {
    final rx = _rx;
    if (rx == null) return false;
    try {
      final payload = line.endsWith('\n') ? line : '$line\n';
      await rx.write(utf8.encode(payload),
          withoutResponse: rx.properties.writeWithoutResponse);
      return true;
    } catch (_) {
      return false;
    }
  }

  @override
  Future<bool> sendProfile(double gyroFloor, double ratioCutoff, double pinchGate) {
    return _writeLine('P,${gyroFloor.toStringAsFixed(0)},'
        '${ratioCutoff.toStringAsFixed(2)},${pinchGate.toStringAsFixed(2)}');
  }

  @override
  Future<bool> sendCustomGesture(
      String name, String actionCode, List<double> mean, List<double> std, double thresh) {
    final safe = name.replaceAll(RegExp(r'[,\n]'), ' ').trim();
    final clipped = safe.length > 15 ? safe.substring(0, 15) : safe;
    final m = mean.map(_f).join(',');
    final s = std.map(_f).join(',');
    return _writeLine('G,$clipped,$actionCode,$m,$s,${thresh.toStringAsFixed(3)}');
  }

  @override
  Future<bool> clearCustomGestures() => _writeLine('C');

  /// Final teardown: cancel every subscription, drop the link, and close the
  /// stream controllers. Mirrors MockLyraDevice.dispose() so the real device
  /// doesn't leak its two controllers when the owning screen is disposed.
  void dispose() {
    _scanSub?.cancel();
    _connSub?.cancel();
    _notifySub?.cancel();
    _device?.disconnect(); // fire-and-forget; we're tearing down anyway
    _connCtrl.close();
    _gestureCtrl.close();
  }
}
