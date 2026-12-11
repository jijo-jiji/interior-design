import '../../shared/labels.dart';
import '../../shared/project_status.dart';

/// Following up a sent quote, in the client list: who to call first, and what
/// the client did with their link.

/// The client said on their link that they'd like to go ahead, and no deposit
/// is in yet: the first one to call. (Once the deposit is in, it's an order.)
bool wantsToGoAhead(Map<String, dynamic> project) =>
    project['client_go_ahead_at'] is String &&
    ProjectStatus.of(project) != ProjectStatus.deposit;

/// The clients who'd like to go ahead first (the newest first), then everyone
/// else in the order they were in.
List<Map<String, dynamic>> goAheadFirst(List<Map<String, dynamic>> clients) {
  final keen = clients.where(wantsToGoAhead).toList()
    ..sort((a, b) => (b['client_go_ahead_at'] as String)
        .compareTo(a['client_go_ahead_at'] as String));
  return [...keen, ...clients.where((p) => !wantsToGoAhead(p))];
}

/// For a sent quote: when it was sent and whether the client opened their
/// link, "Sent 11 Dec · Opened 2×, last yesterday" or "Sent 11 Dec · Not
/// opened yet". The office counts visits, not reloads, and not the company's
/// own people checking the link. Quotes from before it counted only say when
/// they were sent. Null for a draft, an order, or a quote still on this phone.
String? followUpLabel(Map<String, dynamic> project, {DateTime? now}) {
  if (ProjectStatus.of(project) != ProjectStatus.quote ||
      project['is_offline_draft'] == true) {
    return null;
  }
  final parts = <String>[];
  final sent = DateTime.tryParse(project['created_at'] as String? ?? '');
  if (sent != null) parts.add('Sent ${shortDateLabel(sent.toLocal(), now: now)}');
  final opens = project['client_opens'];
  if (opens is num) {
    final last = DateTime.tryParse(project['client_opened_at'] as String? ?? '');
    if (opens <= 0 || last == null) {
      parts.add('Not opened yet');
    } else {
      final ago = timeAgoLabel(last.toLocal(), now: now);
      parts.add(opens == 1 ? 'Opened $ago' : 'Opened ${opens.toInt()}×, last $ago');
    }
  }
  return parts.isEmpty ? null : parts.join('  ·  ');
}

/// Whether the client has opened their link at all (for the line's colour).
bool openedLink(Map<String, dynamic> project) =>
    (project['client_opens'] as num? ?? 0) > 0;
