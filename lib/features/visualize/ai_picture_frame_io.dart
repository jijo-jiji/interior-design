import 'dart:convert';

import 'package:flutter/widgets.dart';
import 'package:image_picker/image_picker.dart';
import 'package:webview_flutter/webview_flutter.dart';
import 'package:webview_flutter_android/webview_flutter_android.dart';

import '../../shared/config.dart';
import '../../shared/platform/api_client.dart';

/// The channel the AI picture page calls on Back (`window.StaticTrace`).
const kAiPictureChannel = 'StaticTrace';

/// Tablet: the AI picture page in a WebView. The WebView has no login of its
/// own, so it opens through a one-time login code (as the browser did before).
class AiPictureFrame {
  AiPictureFrame({required this.url, required this.onDone, this.doneType = 'viz-done'}) {
    _controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..addJavaScriptChannel(kAiPictureChannel, onMessageReceived: (message) {
        try {
          final data = jsonDecode(message.message);
          if (data is Map && data['type'] == doneType) onDone(data);
        } on FormatException {
          // not ours
        }
      });
    final android = _controller.platform;
    if (android is AndroidWebViewController) {
      // The page's "add a room photo": the camera or the gallery.
      android.setOnShowFileSelector(_pickPhoto);
    }
  }

  /// The page to show, a full address.
  final String url;

  /// The page said it is done (its Back, or the measure page's Done): what it sent.
  final ValueChanged<Map<dynamic, dynamic>> onDone;

  /// The `type` of the page's done message: `viz-done` (AI picture) or
  /// `measure-done` (the measure page).
  final String doneType;

  late final WebViewController _controller;
  late final Widget _view = WebViewWidget(controller: _controller);

  /// Logs the WebView in with a one-time code, then opens the page.
  Future<void> load() async {
    final path = url.startsWith(AppConfig.backendBaseUrl) ? url.substring(AppConfig.backendBaseUrl.length) : url;
    final code = await ApiClient.browserLoginCode(Uri.parse(AppConfig.handoffEndpoint));
    await _controller.loadRequest(Uri.parse(code == null ? url : AppConfig.browserLoginUrl(code, path)));
  }

  Widget buildView() => _view;

  void dispose() {}

  static Future<List<String>> _pickPhoto(FileSelectorParams params) async {
    final photo = await ImagePicker().pickImage(
      source: params.isCaptureEnabled ? ImageSource.camera : ImageSource.gallery,
      maxWidth: 2400,
      maxHeight: 2400,
      imageQuality: 90,
    );
    return photo == null ? [] : [Uri.file(photo.path).toString()];
  }
}
