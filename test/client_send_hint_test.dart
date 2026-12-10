import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:static_trace/features/intake/screens/client_screen.dart';

/// The Send part of a client's page says why it can't send yet: a quote still
/// on this phone isn't "make a quote first".
void main() {
  Future<void> pumpClient(WidgetTester tester, Map<String, dynamic> client) async {
    tester.view.physicalSize = const Size(1170, 2532);
    tester.view.devicePixelRatio = 3;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(MaterialApp(
      home: ClientScreen(
        client: client,
        reload: (c) async => c,
        onPicture: (_) async {},
        onMeasure: (_) => null,
        onDesign: (_) async {},
      ),
    ));
    await tester.pumpAndSettle();
  }

  const quote = {
    'quote_id': 'QT-1', 'client_name': 'Puan Aminah', 'status': 'quote', 'total_price': 4309,
    'client_url': '/c/abc', 'client_id': 'abcdefgh23', 'wall': {'width_mm': 3600},
    'placed_cabinets': [{'kind': 'base'}],
  };

  testWidgets('a quote waiting on this phone says so, and how to send it', (tester) async {
    await pumpClient(tester, {...quote, 'is_offline_draft': true});
    expect(find.textContaining('The quote is still on this phone'), findsOneWidget);
    expect(find.text('Make a picture or a quote first.'), findsNothing);
    expect(find.text('Send to WhatsApp'), findsNothing);
  });

  testWidgets('a quote the office has can be sent', (tester) async {
    await pumpClient(tester, quote);
    expect(find.text('Send to WhatsApp'), findsOneWidget);
    expect(find.textContaining('still on this phone'), findsNothing);
  });

  testWidgets('nothing made yet: make a picture or a quote first', (tester) async {
    await pumpClient(tester, {'quote_id': 'QT-2', 'status': 'draft', 'placed_cabinets': [], 'is_offline_draft': true});
    expect(find.text('Make a picture or a quote first.'), findsOneWidget);
  });
}
