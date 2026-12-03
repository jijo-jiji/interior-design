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
  AiPictureFrame({required this.url, required this.onDone}) {
    _controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..addJavaScriptChannel(kAiPictureChannel, onMessageReceived: (message) {
        try {
          final data = jsonDecode(message.message);
          if (data is Map && data['type'] == 'viz-done') {
            final pictures = data['pictures'];
            onDone(pictures is num ? pictures.toInt() : 0);
          }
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

  /// The salesperson tapped Back: how many pictures the client has now.
  final ValueChanged<int> onDone;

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
