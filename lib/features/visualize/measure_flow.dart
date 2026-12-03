import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../shared/config.dart';
import '../../shared/platform/api_client.dart';
import '../../shared/project_status.dart';
import 'measure_screen.dart';

/// Measuring step by step, from any start: the client's file on the office
/// server holds the measurements, the measure page (in the app) is where
/// they are taken, and its Done turns them into the 3D design.
///
/// The photo of the wall starts the same way: what it measured becomes
/// Wall A, and the salesperson carries on with the pipes, sockets and the
/// next walls.
class MeasureFlow {
  MeasureFlow._();

  /// The client file of [quoteId] (made if need be), or null when the office
  /// can't be reached.
  static Future<String?> clientFile(String quoteId, Map<String, dynamic> body) async {
    final reply = await ApiClient.postJson(
        Uri.parse(AppConfig.clientFileEndpoint(quoteId)), body,
        timeout: const Duration(seconds: 15));
    final json = reply != null && reply.ok ? reply.json : null;
    final id = json is Map ? json['client_id'] : null;
    return id is String && id.isNotEmpty ? id : null;
  }

  static Uri _project(String clientId, [String tail = '']) => Uri.parse(
      '${AppConfig.backendBaseUrl}/api/visualize/projects/${Uri.encodeComponent(clientId)}$tail');

  /// Puts what the photo measured in as Wall A: its length, height, windows
  /// and doors. Anything else already measured there (pipes, sockets) and the
  /// other walls stay. False when it couldn't be saved.
  static Future<bool> photoAsWallA(String clientId, Map<String, dynamic> photo) async {
    final reply = await ApiClient.getJson(_project(clientId), timeout: const Duration(seconds: 15));
    final project = reply != null && reply.ok ? reply.json : null;
    if (project is! Map) return false;
    final measure = project['measure'];
    final walls = [
      for (final w in (measure is Map ? measure['walls'] as List? : null) ?? const [])
        if (w is Map) Map<String, dynamic>.from(w),
    ];
    final wallA = photoWall(photo, walls.isEmpty ? const {} : walls.first);
    final body = {
      if (measure is Map) ...measure,
      'walls': [wallA, ...walls.skip(1)],
    }..remove('updated');
    final saved = await ApiClient.putJson(_project(clientId, '/measure'), body,
        timeout: const Duration(seconds: 15));
    return saved != null && saved.ok;
  }

  /// Wall A as the measure page keeps it, from the photo's design payload
  /// (`wall`, `obstacles`): its length, height, windows and doors, with what
  /// [old] (the Wall A measured before) had besides doors.
  static Map<String, dynamic> photoWall(Map<String, dynamic> photo, Map<dynamic, dynamic> old) {
    final wall = (photo['wall'] as Map?) ?? const {};
    double? mm(Object? v) => v is num ? v.roundToDouble() : null;
    final openings = [
      for (final o in (photo['obstacles'] as List?) ?? const [])
        if (o is Map) o,
    ];
    return {
      'name': 'Wall A',
      'length': mm(wall['width_mm']),
      'height': mm(wall['height_mm']),
      'windows': [
        for (final o in openings)
          if (o['type'] == 'window')
            {
              'from_left': mm(o['distance_from_left_mm']),
              'sill': mm(o['distance_from_floor_mm']),
              'width': mm(o['width_mm']),
              'height': mm(o['height_mm']),
            },
      ],
      'items': [
        for (final o in openings)
          if (o['type'] == 'door')
            {
              'type': 'door',
              'label': '',
              'from_left': mm(o['distance_from_left_mm']),
              'from_floor': null,
              'width': mm(o['width_mm']),
              'height': mm(o['height_mm']),
              'out': null,
            },
        // What was measured on it before, other than doors (the photo has those).
        for (final it in (old['items'] as List?) ?? const [])
          if (it is Map && it['type'] != 'door') it,
      ],
    };
  }

  /// Opens the measure page; on Done, the 3D design from what was measured.
  ///
  /// [project]: a saved design measured again (its look and client are kept;
  /// its cabinets are laid out again, after asking). [keep]: more of the
  /// design to carry over, e.g. the wall photo the measuring started from.
  static Future<void> measureThenDesign(
    BuildContext context,
    String clientId, {
    required String quoteId,
    Map<String, dynamic>? project,
    Map<String, dynamic> keep = const {},
  }) async {
    final done = await MeasureScreen.open(context, clientId, step: keep.isEmpty ? null : 4);
    if (done != true || !context.mounted) return;
    final reply = await ApiClient.getJson(_project(clientId, '/design'),
        timeout: const Duration(seconds: 15));
    if (!context.mounted) return;
    final design = reply?.json;
    if (reply == null || !reply.ok || design is! Map) {
      final detail = design is Map ? design['detail'] : null;
      say(context, detail is String ? detail : "Couldn't make the design from the measurements.");
      return;
    }
    final hadCabinets = ((project?['placed_cabinets'] as List?) ?? const []).isNotEmpty;
    if (hadCabinets) {
      final again = await showDialog<bool>(
        context: context,
        builder: (context) => AlertDialog(
          title: const Text('Lay out the cabinets again?'),
          content: const Text('The new sizes need a new layout. The cabinets '
              'in this design are replaced.'),
          actions: [
            TextButton(
                onPressed: () => Navigator.pop(context, false),
                child: const Text('Keep the old design')),
            FilledButton(
                onPressed: () => Navigator.pop(context, true),
                child: const Text('Lay out again')),
          ],
        ),
      );
      if (again != true || !context.mounted) return;
    }
    final notes = [for (final n in (design['notes'] as List?) ?? const []) '$n'];
    if (notes.isNotEmpty) say(context, notes.join(' '));
    // The look picked for the client's picture, when the design has none yet.
    final look = design['look'] is Map ? design['look'] as Map : const {};
    final payload = {
      ...keep,
      'wall': design['wall'],
      'obstacles': design['obstacles'] ?? [],
      'site_points': design['site_points'] ?? [],
      'placed_cabinets': <Object>[],
      'style_archetype': project?['style_archetype'] ?? look['style_archetype'] ?? 'japandi',
      if ((project?['benchtop_material'] ?? look['benchtop_material']) case final top?)
        'benchtop_material': top,
      if ((project?['scene'] ?? look['scene']) case final scene?) 'scene': scene,
      'client_name': project?['client_name'] ?? design['client'] ?? '',
      'client_phone': project?['client_phone'] ?? design['phone'] ?? '',
      'client_email': project?['client_email'] ?? '',
      if (project?['client_lang'] != null) 'client_lang': project!['client_lang'],
      'deposit_paid': project?['deposit_paid'] ?? 0.0,
      'quote_id': quoteId,
      'status': ProjectStatus.draft.name,
      'created_via': keep.isEmpty ? 'measure_step_by_step' : 'photo_then_step_by_step',
    };
    await context.push('/viewer', extra: jsonEncode(payload));
  }

  static void say(BuildContext context, String message) {
    if (!context.mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message), duration: const Duration(seconds: 6)));
  }
}
