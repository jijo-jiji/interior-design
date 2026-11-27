// Runs the app's depth-patch corner finder on depth maps of real photos made
// by tool/wall_corner_training/finder_check.py. Skipped unless FINDER_DIR is
// set: it's a measuring tool, not a test of its own.
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:static_trace/features/trace/utils/corner_finder.dart';

void main() {
  final dir = Platform.environment['FINDER_DIR'];
  test('the corner finder on real photos', () {
    final index = jsonDecode(File('$dir/index.json').readAsStringSync()) as List;
    final found = <Object?>[];
    for (final item in index.cast<Map<String, dynamic>>()) {
      final bytes = File('$dir/${item['depth']}').readAsBytesSync();
      final values = Float32List.view(Uint8List.fromList(bytes).buffer);
      final corners = cornersFromDepth(
          DepthMap(item['w'] as int, item['h'] as int, values));
      found.add(corners == null
          ? null
          : [
              for (final c in corners) [c.dx, c.dy]
            ]);
    }
    File('$dir/found.json').writeAsStringSync(jsonEncode(found));
  }, skip: dir == null ? 'set FINDER_DIR (finder_check.py does)' : false);
}
