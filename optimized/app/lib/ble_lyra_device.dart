import 'dart:async';
import 'dart:convert';
import 'package:flutter/foundation.dart' show debugPrint;
import 'package:flutter_blue_plus/flutter_blue_plus.dart';
import 'lyra_device.dart';

// =============================================================================
// Hardened duplicate of app/lib/ble_lyra_device.dart (see reviews/
// ENGINEERING_REVIEW.md, App section). Original is untouched; to adopt this,
// copy it over app/lib/ble_lyra_device.dart. Changes vs the original, each
// citing the original file:line:
//
//  A1  connect() no longer leaks exceptions to an uncaught async context
//      (original threw at :74 and :99 while its caller main.dart:112 had no
//      try/catch). It now completes normally, publishes the failure through
//      `connState` + `lastError`, and returns; the UI can show lastError.
//  A2  Re-entrancy guard: a second connect() while scanning/connecting is a
//      no-op (original :51-:62 double-subscribed scanResults and could call
//      startScan twice, leaking the first _scanSub).
//  A3  Bounded auto-reconnect: an UNEXPECTED drop while connected retries
//      scan+connect up to 3 times with backoff (original :78-:80 only set
//      state; a mid-calibration drop silently stalled the session -- the
//      "connected but dead" gotcha in app/NOTES.md §9).
//  A4  Framing fix: the original's "safety net" (:116) force-flushed any
//      partial with >= 12 commas even mid-row. The firmware ALWAYS newline-
//      terminates (streamRow), so the net is gone; the partial buffer is
//      instead bounded so a pathological peer can't grow it forever.
//  A5  _parse failures are logged (original :174 swallowed them silently),
//      and writes are serialized with a small gap so a clear + 4-template
//      syncTo burst can't outrun a WRITE_NR queue (original :190-:200).
// =============================================================================

// Must match lyra_calibration_stream.ino.
const _svcUuid = '6e400001-b5a3-f393-e0a9-e50e24dcca9e';
const _txUuid = '6e400003-b5a3-f393-e0a9-e50e24dcca9e';
const _rxUuid = '6e400002-b5a3-f393-e0a9-e50e24dcca9e'; // write: app -> device

const _kScanTimeout = Duration(seconds: 12);
const _kConnectTimeout = Duration(seconds: 10);
const _kMaxReconnectAttempts = 3;
const _kMaxPartial = 4096; // bound on the reassembly buffer (A4)
const _kWriteGap = Duration(milliseconds: 25); // pacing for WRITE_NR (A5)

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

  bool _busy = false; // A2: re-entrancy guard
  bool _wantConnection = false; // A3: user intent (cleared by disconnect())
  int _reconnectAttempts = 0;
  Future<void> _writeChain = Future.value(); // A5: serialized writes

  /// Human-readable reason for the most recent failure (A1). UI can surface
  /// this in a SnackBar when connState lands back on `disconnected`.
  String? lastError;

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
    if (!_connCtrl.isClosed) _connCtrl.add(s);
  }

  @override
  Future<void> connect() async {
    if (_busy || _state == LyraConnState.connected) return; // A2
    _wantConnection = true;
    _reconnectAttempts = 0;
    await _attemptConnect();
  }

  Future<void> _attemptConnect() async {
    _busy = true;
    _set(LyraConnState.connecting);
    lastError = null;
    try {
      final dev = await _scanForDevice();
      if (dev == null) {
        lastError =
            'LYRA-CAL not found — is the calibration firmware flashed and advertising?';
        _set(LyraConnState.disconnected);
        return; // A1: no throw; state + lastError carry the outcome
      }
      await _establish(dev);
      _reconnectAttempts = 0;
      _set(LyraConnState.connected);
    } catch (e) {
      lastError = 'connect failed: $e';
      debugPrint('[BleLyraDevice] $lastError');
      await _teardownLink();
      _set(LyraConnState.disconnected);
    } finally {
      _busy = false;
    }
  }

  Future<BluetoothDevice?> _scanForDevice() async {
    final found = Completer<BluetoothDevice?>();
    await _scanSub?.cancel(); // A2: never stack scan listeners
    _scanSub = FlutterBluePlus.scanResults.listen((results) {
      for (final r in results) {
        final advUuids =
            r.advertisementData.serviceUuids.map((g) => g.str.toLowerCase());
        if (advUuids.contains(_svcUuid) ||
            r.device.platformName.startsWith('LYRA')) {
          if (!found.isCompleted) found.complete(r.device);
        }
      }
    });
    try {
      await FlutterBluePlus.startScan(
        withServices: [Guid(_svcUuid)],
        timeout: _kScanTimeout,
      );
      return await found.future.timeout(_kScanTimeout, onTimeout: () => null);
    } finally {
      try {
        await FlutterBluePlus.stopScan();
      } catch (_) {}
      await _scanSub?.cancel();
      _scanSub = null;
    }
  }

  Future<void> _establish(BluetoothDevice dev) async {
    _device = dev;
    await _connSub?.cancel();
    _connSub = dev.connectionState.listen((s) {
      if (s == BluetoothConnectionState.disconnected) _onUnexpectedDrop();
    });

    await dev.connect(timeout: _kConnectTimeout);
    try {
      await dev.requestMtu(185); // so a full CSV row fits one notification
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
      throw Exception('feature characteristic not found on device');
    }
    await tx.setNotifyValue(true);
    _notifySub = tx.onValueReceived.listen(_onBytes);
    _partial = '';
  }

  // A3: unexpected drop -> bounded background reconnect while the user still
  // wants a connection. Every attempt is visible via connState (connecting ->
  // connected | disconnected), so screens can show a banner instead of dying.
  void _onUnexpectedDrop() {
    if (!_wantConnection) {
      _set(LyraConnState.disconnected);
      return;
    }
    _set(LyraConnState.disconnected);
    if (_busy || _reconnectAttempts >= _kMaxReconnectAttempts) {
      if (_reconnectAttempts >= _kMaxReconnectAttempts) {
        lastError = 'link lost; auto-reconnect gave up '
            'after $_kMaxReconnectAttempts attempts';
        debugPrint('[BleLyraDevice] $lastError');
      }
      return;
    }
    _reconnectAttempts++;
    final delay = Duration(seconds: 2 * _reconnectAttempts);
    debugPrint('[BleLyraDevice] link dropped -- reconnect '
        '$_reconnectAttempts/$_kMaxReconnectAttempts in ${delay.inSeconds}s');
    Future.delayed(delay, () {
      if (_wantConnection && _state == LyraConnState.disconnected && !_busy) {
        _attemptConnect();
      }
    });
  }

  void _onBytes(List<int> bytes) {
    _partial += utf8.decode(bytes, allowMalformed: true);
    int idx;
    while ((idx = _partial.indexOf('\n')) >= 0) {
      final line = _partial.substring(0, idx).trim();
      _partial = _partial.substring(idx + 1);
      _handleLine(line);
    }
    // A4: the firmware always newline-terminates (streamRow), so no forced
    // flush of a partial row; just keep the buffer bounded.
    if (_partial.length > _kMaxPartial) {
      debugPrint('[BleLyraDevice] dropping ${_partial.length} unframed bytes');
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
    } catch (e) {
      debugPrint('[BleLyraDevice] dropped malformed row: $e'); // A5
      return null;
    }
  }

  @override
  Future<void> disconnect() async {
    _wantConnection = false; // A3: user intent -- no auto-reconnect
    await _teardownLink();
    _set(LyraConnState.disconnected);
  }

  Future<void> _teardownLink() async {
    await _notifySub?.cancel();
    _notifySub = null;
    await _connSub?.cancel();
    _connSub = null;
    try {
      await _device?.disconnect();
    } catch (_) {}
    _rx = null;
    _partial = '';
  }

  // ---- write-back: app -> device (RX characteristic) -------------------------
  String _f(double v) => v.toStringAsFixed(3);

  // A5: every write joins a chain with a small gap, so bursts (clear + up to 4
  // templates from CustomGestureStore.syncTo) are paced instead of racing a
  // WRITE_NR queue that offers no backpressure.
  Future<bool> _writeLine(String line) {
    final result = _writeChain.then((_) async {
      final rx = _rx;
      if (rx == null) return false;
      try {
        final payload = line.endsWith('\n') ? line : '$line\n';
        await rx.write(utf8.encode(payload),
            withoutResponse: rx.properties.writeWithoutResponse);
        await Future.delayed(_kWriteGap);
        return true;
      } catch (e) {
        debugPrint('[BleLyraDevice] write failed: $e');
        return false;
      }
    });
    _writeChain = result.then((_) {});
    return result;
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
  /// stream controllers.
  void dispose() {
    _wantConnection = false;
    _scanSub?.cancel();
    _connSub?.cancel();
    _notifySub?.cancel();
    _device?.disconnect(); // fire-and-forget; we're tearing down anyway
    _connCtrl.close();
    _gestureCtrl.close();
  }
}
