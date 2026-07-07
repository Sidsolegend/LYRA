# iOS `Info.plist` additions for BLE — draft only

Addresses `NOTES.md` §10 item 4. This is a **draft of the keys/values to
paste**; actually adding an `ios/` platform target to the Flutter project,
pasting the keys, and code-signing/provisioning is left to the human, per the
task's scope (drafting only, no build-system changes made here).

## Why this is needed

`app/pubspec.yaml` depends on `flutter_blue_plus: ^1.32.0` and
`permission_handler` (`>=11.0.0 <13.0.0`), and
`app/android/app/src/main/AndroidManifest.xml` already declares
`BLUETOOTH_SCAN`, `BLUETOOTH_CONNECT`, and (pre-Android 12)
`ACCESS_FINE_LOCATION` + legacy `BLUETOOTH`/`BLUETOOTH_ADMIN`. iOS has no
Android-style manifest — Bluetooth permission is declared entirely through
`Info.plist` usage-description strings, and the app **will crash at first BLE
call** (`CBCentralManager` init) if the relevant key is missing, rather than
just being denied at runtime. There is currently no `app/ios/` directory in
this repo (only `app/android/` and `app/lib/` exist), so this doc also notes
where that directory needs to come from.

## Keys to add

Add these inside the top-level `<dict>` of `app/ios/Runner/Info.plist`,
alongside the existing `CFBundleName`/`UILaunchStoryboard...` keys:

```xml
<key>NSBluetoothAlwaysUsageDescription</key>
<string>LYRA uses Bluetooth to connect to your wrist wearable for gesture calibration, custom gesture recording, and live gesture demos.</string>

<key>NSBluetoothPeripheralUsageDescription</key>
<string>LYRA uses Bluetooth to connect to your wrist wearable for gesture calibration, custom gesture recording, and live gesture demos.</string>
```

**Notes on which keys and why:**

- `NSBluetoothAlwaysUsageDescription` is the modern (iOS 13+) key and is the
  one that actually gates `CBCentralManager` — this is the required key for
  any app targeting iOS 13 or later, which a fresh `flutter create` project
  will be.
- `NSBluetoothPeripheralUsageDescription` is the legacy (pre-iOS-13) key.
  `flutter_blue_plus`'s own iOS integration notes recommend including both
  for backward compatibility / App Store review consistency, since some
  review tooling and older linked frameworks still look for it. It is
  harmless to include even if the deployment target is iOS 13+.
- Unlike Android, **no location permission key is needed** — iOS does not tie
  BLE scanning to location permission the way Android < 12 did, so there is
  no iOS analogue to `ACCESS_FINE_LOCATION` needed here.

## Optional: background BLE (only if a future build needs it)

Not currently needed by anything in `app/lib/` (the app is foreground-only
today — connect happens from `ConnectScreen`, per
`optimized/app/lib/ble_lyra_device.dart`'s header comment). If a future
feature needs the app to keep a BLE connection alive while backgrounded
(e.g. logging gestures with the app minimized), two more things are required
together, not just a plist key:

```xml
<key>UIBackgroundModes</key>
<array>
  <string>bluetooth-central</string>
</array>
```

...plus setting the "Uses Bluetooth LE accessories" background capability
in Xcode's Signing & Capabilities tab (the plist array alone is not
sufficient — Xcode writes a matching capability into the entitlements/
project file). Flagged here for completeness; **do not add this key now**
unless background BLE is actually being built, since an unused background
mode is exactly the kind of overclaim `REPO_POLISH.md` #11 is about, and App
Store review scrutinizes background-mode justifications.

## Where to paste it — and the prerequisite step

There is currently **no `app/ios/` directory in this repo** (`find app -maxdepth 1 -type d` returns only `app/android` and `app/lib`). Before these keys can be
pasted anywhere, the human needs to generate the iOS platform scaffold first:

```bash
cd app
flutter create --platforms=ios .
```

This generates `app/ios/Runner/Info.plist` (among other Xcode project files).
**Only then** paste the two required keys above into that generated
`Info.plist`, inside the existing `<dict>...</dict>` block — do not create a
new plist from scratch, since `flutter create` also wires up bundle ID,
`CFBundleVersion`, launch screen, etc. that this doc does not attempt to
draft.

## What is explicitly out of scope here (the human's part)

- Running `flutter create --platforms=ios .` itself (a build-system change,
  not a doc edit — this repo's `optimized/` pass is docs/duplicates only).
- Xcode signing team / provisioning profile / bundle identifier setup.
- Actually building and running on a physical iPhone or simulator to confirm
  the permission prompt fires correctly.
- Deciding the final bundle identifier / App Store Connect record, if this
  ever ships beyond ad-hoc/TestFlight installs.
