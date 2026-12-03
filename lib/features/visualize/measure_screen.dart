import 'package:flutter/material.dart';

import '../../shared/config.dart';
import 'ai_picture_frame.dart';

/// "Measure step by step": the measure page inside the sales app. The
/// salesperson measures each wall in order (length, height, windows, then the
/// pipes, sockets and doors on it) and sees it build in 3D. Its Done button
/// asks for the 3D design; its Back returns without one.
class MeasureScreen extends StatefulWidget {
  const MeasureScreen({super.key, required this.clientId});

  /// The client file the measurements are saved in.
  final String clientId;

  /// Opens the page; true when the salesperson tapped Done (make the design
  /// now), false or null for Back.
  static Future<bool?> open(BuildContext context, String clientId) =>
      Navigator.of(context).push<bool>(MaterialPageRoute(
        builder: (_) => MeasureScreen(clientId: clientId),
        fullscreenDialog: true,
      ));

  static String pageUrl(String clientId) =>
      '${AppConfig.backendBaseUrl}/visualize/measure.html'
      '?p=${Uri.encodeQueryComponent(clientId)}&embed=1';

  @override
  State<MeasureScreen> createState() => _MeasureScreenState();
}

class _MeasureScreenState extends State<MeasureScreen> {
  late final AiPictureFrame _frame = AiPictureFrame(
    url: MeasureScreen.pageUrl(widget.clientId),
    doneType: 'measure-done',
    onDone: (data) {
      if (mounted) Navigator.of(context).pop(data['design'] == true);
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
