import 'package:flutter_test/flutter_test.dart';
import 'package:static_trace/features/intake/follow_up.dart';
import 'package:static_trace/shared/labels.dart';

/// Following up a sent quote in the client list (the 5 December walkthrough,
/// idea 15): who to call first, and what the client did with their link.
void main() {
  // 12 Dec 2026, 10:00 on this phone.
  final now = DateTime(2026, 12, 12, 10);
  String utc(DateTime local) => local.toUtc().toIso8601String();

  group('the follow-up line of a sent quote', () {
    test('says when it was sent and that the client hasn\'t opened it yet', () {
      expect(
          followUpLabel({'status': 'quote', 'created_at': utc(DateTime(2026, 12, 11, 15)), 'client_opens': 0},
              now: now),
          'Sent 11 Dec  ·  Not opened yet');
    });

    test('says how often the client opened it, and when last', () {
      expect(
          followUpLabel({
            'status': 'quote',
            'created_at': utc(DateTime(2026, 12, 9, 15)),
            'client_opens': 2,
            'client_opened_at': utc(DateTime(2026, 12, 11, 9)),
          }, now: now),
          'Sent 9 Dec  ·  Opened 2×, last yesterday');
      expect(
          followUpLabel({
            'status': 'quote',
            'created_at': utc(DateTime(2026, 12, 12, 8)),
            'client_opens': 1,
            'client_opened_at': utc(DateTime(2026, 12, 12, 9, 50)),
          }, now: now),
          'Sent 12 Dec  ·  Opened 10 min ago');
    });

    test('a quote from before the office counted only says when it was sent', () {
      expect(followUpLabel({'status': 'quote', 'created_at': utc(DateTime(2025, 11, 30, 12))}, now: now),
          'Sent 30 Nov 2025');
    });

    test('nothing for a draft, an order, or a quote still on this phone', () {
      expect(followUpLabel({'status': 'draft', 'created_at': utc(now), 'client_opens': 0}, now: now), isNull);
      expect(followUpLabel({'status': 'quote', 'deposit_paid': 250, 'client_opens': 3}, now: now), isNull);
      expect(
          followUpLabel({'status': 'quote', 'is_offline_draft': true, 'created_at': utc(now)}, now: now),
          isNull);
    });
  });

  group('who to call first', () {
    test('a client who\'d like to go ahead, until the deposit is in', () {
      expect(wantsToGoAhead({'status': 'quote', 'client_go_ahead_at': '2026-12-11T09:00:00Z'}), isTrue);
      expect(
          wantsToGoAhead({'status': 'quote', 'deposit_paid': 250, 'client_go_ahead_at': '2026-12-11T09:00:00Z'}),
          isFalse);
      expect(wantsToGoAhead({'status': 'quote'}), isFalse);
    });

    test('they come first, the newest first; everyone else keeps their order', () {
      final clients = [
        {'quote_id': 'A', 'status': 'quote'},
        {'quote_id': 'B', 'status': 'quote', 'client_go_ahead_at': '2026-12-10T09:00:00Z'},
        {'quote_id': 'C', 'status': 'draft'},
        {'quote_id': 'D', 'status': 'quote', 'client_go_ahead_at': '2026-12-11T09:00:00Z'},
        {'quote_id': 'E', 'status': 'quote', 'deposit_paid': 250, 'client_go_ahead_at': '2026-12-12T09:00:00Z'},
      ];
      expect(goAheadFirst(clients).map((p) => p['quote_id']), ['D', 'B', 'A', 'C', 'E']);
    });
  });

  test('a short date has the year only when it isn\'t this year', () {
    expect(shortDateLabel(DateTime(2026, 1, 5), now: now), '5 Jan');
    expect(shortDateLabel(DateTime(2025, 12, 31), now: now), '31 Dec 2025');
  });
}
