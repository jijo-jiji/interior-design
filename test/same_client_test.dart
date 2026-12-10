import 'package:flutter_test/flutter_test.dart';
import 'package:static_trace/features/intake/screens/intake_hub_screen.dart';

void main() {
  final clients = <Map<String, dynamic>>[
    {
      'client_name': 'Puan Aminah',
      'client_phone': '012-345 6789',
      'quote_id': 'QT-A'
    },
    {'client_name': 'Encik Ali', 'client_phone': '', 'quote_id': 'QT-B'},
  ];

  group('A new client who is already in the list', () {
    test('is found by their phone, however it was typed', () {
      expect(sameClient(clients, 'Aminah', '+60 12 345 6789')?['quote_id'],
          'QT-A');
      expect(sameClient(clients, '', '0123456789')?['quote_id'], 'QT-A');
    });

    test('is found by their name, case and spaces aside', () {
      expect(sameClient(clients, '  encik   ALI ', '')?['quote_id'], 'QT-B');
    });

    test('someone new is not matched', () {
      expect(sameClient(clients, 'Puan Siti', '0198887777'), isNull);
      expect(sameClient(clients, '', ''), isNull);
    });
  });
}
