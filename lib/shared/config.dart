import 'package:flutter/foundation.dart';

// ─── Backend Configuration ──────────────────────────────────────────────────
//
// DEMO DAY CHECKLIST (do this before leaving the office):
//
// 1. Connect your laptop AND the tablet to the SAME Wi-Fi / mobile hotspot
// 2. On your laptop, open PowerShell and run:  ipconfig
// 3. Find "IPv4 Address" under your active adapter (e.g. 192.168.1.42)
// 4. Paste that IP into [backendHost] below
// 5. Start the backend with:  python main.py
//    (it already binds to 0.0.0.0 so the tablet can reach it)
//
// ────────────────────────────────────────────────────────────────────────────

// In the browser: the office server also serves the web app (at /sales), so
// the app talks to whichever server it was opened from. When running it
// separately (`flutter run -d chrome`), point it at the server with
//   --dart-define=BACKEND_URL=http://localhost:8000
// ────────────────────────────────────────────────────────────────────────────

class AppConfig {
  AppConfig._();

  /// Set with `--dart-define=BACKEND_URL=...`; wins on every platform.
  static const String backendUrlOverride =
      String.fromEnvironment('BACKEND_URL');

  // ── Change this to your laptop's LAN IP before the demo ──────────────────
  // Android Emulator  → use '10.0.2.2'
  // Physical device   → use your laptop's IPv4 from `ipconfig`, e.g. '192.168.1.42'
  static const String backendHost = '10.0.2.2'; // ← UPDATE BEFORE DEMO

  static const int backendPort = 8000;

  static String get backendBaseUrl {
    if (backendUrlOverride.isNotEmpty) return backendUrlOverride;
    if (kIsWeb) return Uri.base.origin;
    return 'http://$backendHost:$backendPort';
  }

  static String get quoteEndpoint => '$backendBaseUrl/quote';

  /// Signed proposal PDF for a finalised quote.
  static String pdfEndpoint(String quoteId) => '$backendBaseUrl/pdf/$quoteId';

  /// Where a design's pictures are posted before its quote is sent.
  static String picturesUploadEndpoint(String quoteId) =>
      '$backendBaseUrl/api/projects/$quoteId/pictures';

  /// The page the client opens to see (and save) the pictures of their
  /// design. Like [portalUrl], reachable only from the office network.
  static String picturesPageUrl(String quoteId) =>
      '$backendBaseUrl/pictures/$quoteId';

  /// Client-facing 3D proposal the customer can open on their own phone.
  /// Reachable only from the same network as the backend.
  static String portalUrl(String quoteId) => '$backendBaseUrl/view/$quoteId';

  /// Logging in to the office server (when its login covers everything).
  static String get loginEndpoint => '$backendBaseUrl/api/visualize/auth/login';
  static String get logoutEndpoint => '$backendBaseUrl/api/visualize/auth/logout';
  static String get meEndpoint => '$backendBaseUrl/api/visualize/auth/me';
  static String get handoffEndpoint => '$backendBaseUrl/api/visualize/auth/handoff';

  /// The shared login page of the office server (in a browser), coming back to
  /// [next] afterwards; without it, to the front page.
  static String sharedLoginUrl([String? next]) => '$backendBaseUrl/visualize/login.html'
      '${next == null ? '' : '?next=${Uri.encodeQueryComponent(next)}'}';

  /// A page of the office server (the menu's Front page, AI pictures, Studio...).
  static String pageUrl(String path) => '$backendBaseUrl$path';

  /// The client's file in the visualizer: AI pictures of their room that follow
  /// the quote's cabinets (inside the owner's picture limits and the client's consent).
  static String visualizerUrl(String clientId) =>
      '$backendBaseUrl/visualize/?p=${Uri.encodeQueryComponent(clientId)}';

  /// A design's client file for its AI picture, made before the quote is sent
  /// if need be (POST the design; the reply has its client_id).
  static String clientFileEndpoint(String quoteId) =>
      '$backendBaseUrl/api/projects/${Uri.encodeComponent(quoteId)}/client-file';

  /// The same page, opened in a browser that isn't logged in: [code] (from
  /// ApiClient.browserLoginCode) logs it in once, then it goes to [next].
  static String browserLoginUrl(String code, String next) =>
      '$backendBaseUrl/api/visualize/auth/handoff/${Uri.encodeComponent(code)}'
      '?next=${Uri.encodeQueryComponent(next)}';

  /// [path] from the server ("/c/…") as a full address.
  static String absolute(String path) =>
      path.startsWith('http') ? path : '$backendBaseUrl$path';

  /// The client's own pictures page, from their link ("/c/<token>"): like
  /// that link, it opens without a login.
  static String clientPicturesUrl(String clientUrl) =>
      '${absolute(clientUrl.replaceFirst('/c/', '/api/client/'))}/pictures';
}
