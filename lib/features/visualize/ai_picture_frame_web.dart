import 'dart:js_interop';

import 'package:flutter/widgets.dart';
import 'package:web/web.dart' as web;

/// Browser: the AI picture page in an iframe. It is on the same server as the
/// app, so the browser's login comes with it. Its Back button posts
/// `{type: 'viz-done', client, pictures}` to this window.
class AiPictureFrame {
  AiPictureFrame({required this.url, required this.onDone, this.doneType = 'viz-done'}) {
    _listener = _onWindowMessage.toJS;
    web.window.addEventListener('message', _listener);
  }

  /// The page to show, a full address.
  final String url;

  /// The page said it is done (its Back, or the measure page's Done): what it sent.
  final ValueChanged<Map<dynamic, dynamic>> onDone;

  /// The `type` of the page's done message: `viz-done` (AI picture) or
  /// `measure-done` (the measure page).
  final String doneType;

  late final JSFunction _listener;
  web.HTMLIFrameElement? _frame;

  late final Widget _view = HtmlElementView.fromTagName(
    tagName: 'iframe',
    onElementCreated: (element) {
      final frame = element as web.HTMLIFrameElement;
      frame
        ..title = 'AI picture'
        ..style.border = 'none'
        ..style.width = '100%'
        ..style.height = '100%'
        ..style.display = 'block'
        // The page may use the camera for the room photo, and show the
        // before/after full screen for the client (without "fullscreen" the
        // browser refused, and the picture only filled the app's area).
        ..allow = 'camera; clipboard-write; fullscreen'
        ..allowFullscreen = true
        ..src = url;
      _frame = frame;
    },
  );

  /// Fresh login code addresses are not needed in a browser: always ready.
  Future<void> load() async {}

  Widget buildView() => _view;

  void dispose() {
    web.window.removeEventListener('message', _listener);
  }

  void _onWindowMessage(web.MessageEvent event) {
    // Only the page in this frame, from this server.
    if (event.origin != web.window.location.origin) return;
    final source = event.source;
    final frameWindow = _frame?.contentWindow;
    if (source == null || frameWindow == null || !source.strictEquals(frameWindow).toDart) return;
    final data = event.data.dartify();
    if (data is! Map || data['type'] != doneType) return;
    onDone(data);
  }
}
