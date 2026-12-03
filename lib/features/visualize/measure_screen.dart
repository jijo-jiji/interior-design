import 'package:flutter/material.dart';

import '../../shared/config.dart';
import 'ai_picture_frame.dart';

/// "Measure step by step": the measure page inside the sales app. The
/// salesperson measures each wall in order (length, height, windows, then the
/// pipes, sockets and doors on it) and sees it build in 3D. Its Done button
/// asks for the 3D design; its Back returns without one.
class MeasureScreen extends StatefulWidget {
  const MeasureScreen({super.key, required this.clientId, this.step});

  /// The client file the measurements are saved in.
  final String clientId;

  /// The step to open at (4: the pipes and sockets, after the photo).
  final int? step;

  /// Opens the page; true when the salesperson tapped Done (make the design
  /// now), false or null for Back.
  static Future<bool?> open(BuildContext context, String clientId, {int? step}) =>
      Navigator.of(context).push<bool>(MaterialPageRoute(
        builder: (_) => MeasureScreen(clientId: clientId, step: step),
        fullscreenDialog: true,
      ));

  static String pageUrl(String clientId, {int? step}) =>
      '${AppConfig.backendBaseUrl}/visualize/measure.html'
      '?p=${Uri.encodeQueryComponent(clientId)}&embed=1${step == null ? '' : '&step=$step'}';

  @override
  State<MeasureScreen> createState() => _MeasureScreenState();
}

class _MeasureScreenState extends State<MeasureScreen> {
  late final AiPictureFrame _frame = AiPictureFrame(
    url: MeasureScreen.pageUrl(widget.clientId, step: widget.step),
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
