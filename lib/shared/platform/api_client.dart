import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

import 'local_store.dart';

/// The office server's answer to a request.
class ApiReply {
  const ApiReply(this.statusCode, this.body, [this.bytes]);

  final int statusCode;
  final String body;

  /// The raw body, for a file (a PDF); null for the JSON requests.
  final Uint8List? bytes;

  /// The server accepted it (200 OK or 201 Created).
  bool get ok => statusCode == 200 || statusCode == 201;

  /// The server wants a login first (only when its login covers everything).
  bool get needsLogin => statusCode == 401;

  /// The body as JSON, or null if it isn't JSON.
  Object? get json {
    try {
      return jsonDecode(body);
    } on FormatException {
      return null;
    }
  }
}

/// Requests to the office server, on Android and in the browser alike.
/// Each returns null when the server can't be reached in time, so callers
/// treat "offline" and "server down" the same way: keep the work on the
/// device and try again later.
///
/// When the server's login covers everything, the app logs in once and keeps
/// the session it gets (a tablet app has no browser cookies), sending it with
/// every request. A "please log in" answer calls [onLoginNeeded].
class ApiClient {
  const ApiClient._();

  static const String _sessionKey = 'session.txt';

  /// In a browser the login is the browser's own cookie (the app never holds
  /// it); this only says that there is one.
  static const String browserCookie = '(browser cookie)';
  static String? _session;

  /// Called when the server answers "please log in" (the app opens its login
  /// screen). Set by the app at start.
  static void Function()? onLoginNeeded;

  /// Whether the app is logged in to the office server.
  static bool get hasSession => _session != null && _session!.isNotEmpty;

  /// The logged-in company's name, for the home screen (null: the office's own).
  static String? companyName;

  /// The logged-in person's name, for the menu (null: nobody logged in).
  static String? userName;

  /// Whether that person owns the server (the menu shows Credits).
  static bool isOwner = false;

  /// Whether the office's login covers everything (the menu shows the front page).
  static bool everywhere = false;

  /// Reads the session kept from the last login (call once at start).
  static Future<void> loadSession() async {
    final kept = (await readLocal(_sessionKey))?.trim();
    _session = kept == null || kept.isEmpty ? null : kept;
  }

  /// Keeps [session] for the next requests, and on the device; null logs out.
  static Future<void> setSession(String? session) async {
    _session = session == null || session.isEmpty ? null : session;
    if (_session == null) {
      companyName = null;
      userName = null;
      isOwner = false;
      everywhere = false;
    }
    await writeLocal(_sessionKey, _session ?? '');
  }

  /// Who is logged in, asked at start and after logging in: whether the office's
  /// login covers everything, and the company's name for the home screen. In a
  /// browser that also says this page came through the login (so the app shows
  /// Log out). Never opens the login screen: on the office network the answer is
  /// "no" or "please log in", and nothing changes there.
  static Future<void> checkLogin(Uri me, {bool inBrowser = kIsWeb}) async {
    if (!inBrowser && !hasSession) return; // a tablet on the office network
    final http.Response response;
    try {
      response = await http.get(me, headers: _auth).timeout(const Duration(seconds: 3));
    } catch (_) {
      return; // Can't tell: leave it as it was.
    }
    final json = ApiReply(response.statusCode, response.body).json;
    final everywhere =
        response.statusCode == 200 && json is Map && json['everywhere'] == true;
    final name = everywhere ? json['company_name'] : null;
    companyName = name is String && name.trim().isNotEmpty ? name.trim() : null;
    final person = everywhere ? (json['name'] ?? json['email']) : null;
    userName = person is String && person.trim().isNotEmpty ? person.trim() : null;
    isOwner = everywhere && json['owner'] == true;
    ApiClient.everywhere = everywhere;
    if (!inBrowser) return;
    if (everywhere) {
      await setSession(browserCookie);
    } else if (_session == browserCookie) {
      await setSession(null);
    }
  }

  /// A code that logs the device's browser in once, for a minute, as the person
  /// logged in here (a tablet's browser doesn't share the app's login). Null when
  /// there is no login here or the office can't give one.
  static Future<String?> browserLoginCode(Uri handoff) async {
    if (!hasSession || _session == browserCookie) return null;
    final reply = await postJson(handoff, const {});
    final json = reply != null && reply.ok ? reply.json : null;
    final code = json is Map ? json['code'] : null;
    return code is String && code.isNotEmpty ? code : null;
  }

  static Map<String, String> get _auth => hasSession && _session != browserCookie
      ? {'Authorization': 'Bearer $_session'}
      : const {};

  static Future<ApiReply?> getJson(
    Uri url, {
    Duration timeout = const Duration(seconds: 3),
  }) =>
      _send(() => http.get(url, headers: _auth), timeout);

  /// A file (the proposal PDF), with the login like the rest.
  static Future<ApiReply?> getBytes(
    Uri url, {
    Duration timeout = const Duration(seconds: 10),
  }) =>
      _send(() => http.get(url, headers: _auth), timeout, keepBytes: true);

  static Future<ApiReply?> postJson(
    Uri url,
    Object body, {
    Duration timeout = const Duration(seconds: 5),
    bool isLogin = false,
  }) =>
      _send(
        () => http.post(
          url,
          headers: {'Content-Type': 'application/json', if (!isLogin) ..._auth},
          body: jsonEncode(body),
        ),
        timeout,
        isLogin: isLogin,
      );

  static Future<ApiReply?> patchJson(
    Uri url,
    Object body, {
    Duration timeout = const Duration(seconds: 5),
  }) =>
      _send(
        () => http.patch(
          url,
          headers: {'Content-Type': 'application/json', ..._auth},
          body: jsonEncode(body),
        ),
        timeout,
      );

  static Future<ApiReply?> putJson(
    Uri url,
    Object body, {
    Duration timeout = const Duration(seconds: 5),
  }) =>
      _send(
        () => http.put(
          url,
          headers: {'Content-Type': 'application/json', ..._auth},
          body: jsonEncode(body),
        ),
        timeout,
      );

  static Future<ApiReply?> _send(
    Future<http.Response> Function() request,
    Duration timeout, {
    bool keepBytes = false,
    bool isLogin = false,
  }) async {
    final http.Response response;
    try {
      response = await request().timeout(timeout);
    } on TimeoutException {
      return null;
    } on http.ClientException {
      return null;
    } catch (_) {
      // Any other transport failure (DNS, TLS, refused) means "offline".
      return null;
    }
    final reply = ApiReply(response.statusCode,
        keepBytes ? '' : response.body, keepBytes ? response.bodyBytes : null);
    // A wrong password is the login screen's to show, not a reason to open it.
    if (reply.needsLogin && !isLogin) onLoginNeeded?.call();
    return reply;
  }
}
