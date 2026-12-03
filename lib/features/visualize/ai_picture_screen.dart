import 'package:flutter/material.dart';

import '../../shared/config.dart';
import 'ai_picture_frame.dart';

/// "See it in their room": the client's AI picture inside the sales app, not in
/// another tab. The page follows the client's design and look; its Back button
/// (or the system back) returns here, with how many pictures the client has.
class AiPictureScreen extends StatefulWidget {
  const AiPictureScreen({super.key, required this.clientId});

  /// The client file (visualize_projects), e.g. the quote's `client_id`.
  final String clientId;

  /// Opens the screen; the result is the client's picture count, or null when
  /// the page never said (system back).
  static Future<int?> open(BuildContext context, String clientId) =>
      Navigator.of(context).push<int>(MaterialPageRoute(
        builder: (_) => AiPictureScreen(clientId: clientId),
        fullscreenDialog: true,
      ));

  /// The page, embedded: no menu, client list or message of its own.
  static String pageUrl(String clientId) => '${AppConfig.visualizerUrl(clientId)}&embed=1';

  @override
  State<AiPictureScreen> createState() => _AiPictureScreenState();
}

class _AiPictureScreenState extends State<AiPictureScreen> {
  late final AiPictureFrame _frame = AiPictureFrame(
    url: AiPictureScreen.pageUrl(widget.clientId),
    onDone: (data) {
      final pictures = data['pictures'];
      if (mounted) Navigator.of(context).pop(pictures is num ? pictures.toInt() : 0);
    },
  );

  @override
  void initState() {
    super.initState();
    _frame.load();
  }

  @override
  void dispose() {
    _frame.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        backgroundColor: const Color(0xFFFAF7F2),
        body: SafeArea(child: _frame.buildView()),
      );
}
