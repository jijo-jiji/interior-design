import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:static_trace/features/intake/screens/client_screen.dart';
import 'package:static_trace/features/intake/screens/intake_hub_screen.dart';
import 'package:static_trace/features/viewer/utils/proposal_delivery.dart';

/// The client's page (one app, step 4): Picture, Measure, Design, Quote and
/// Send, each saying what is done, opened in any order.
void main() {
  group('what each part says', () {
    test('a client with only pictures: picture done, the rest not yet, the pictures can be sent', () {
      final parts = clientParts(fileOnlyClient(
          {'id': 'abcdefgh23', 'client': 'Cik Ros', 'phone': '0199', 'versions': 2, 'lang': 'ms'}));
      expect(parts[ClientPart.picture], '2 pictures');
      expect(parts[ClientPart.measure], isNull);
      expect(parts[ClientPart.design], isNull);
      expect(parts[ClientPart.quote], isNull);
      expect(parts[ClientPart.send], 'The pictures, in one link');
    });

    test('measured first, no picture: nothing to send yet', () {
      final parts = clientParts(fileOnlyClient({'id': 'abcdefgh23', 'client': 'Cik Ros', 'measured': true}));
      expect(parts[ClientPart.measure], 'Walls measured');
      expect(parts[ClientPart.picture], isNull);
      expect(parts[ClientPart.send], isNull);
    });

    test('an L-shape says both walls', () {
      final parts = clientParts({
        'quote_id': 'QT-2', 'client_name': 'Puan Aminah', 'status': 'quote',
        'wall': {'width_mm': 2400, 'shape': 'lShape', 'return_mm': 3600},
      });
      expect(parts[ClientPart.measure], 'Walls measured · 2400 + 3600 mm, L-shape');
    });

    test('a sent quote: the design, the quote and its link', () {
      final parts = clientParts({
        'quote_id': 'QT-1', 'client_name': 'Puan Aminah', 'status': 'quote', 'total_price': 18400,
        'client_url': '/c/abc', 'client_id': 'abcdefgh23', 'ai_pictures': 1, 'look_changed': true,
        'style_archetype': 'japandi', 'wall': {'width_mm': 3000},
        'placed_cabinets': [{'kind': 'base'}, {'kind': 'filler'}],
      });
      expect(parts[ClientPart.picture], '1 picture · the look changed since');
      expect(parts[ClientPart.measure], 'Walls measured · 3000 mm');
      expect(parts[ClientPart.design], contains('1 cabinet'));
      expect(parts[ClientPart.quote], allOf(startsWith('Quote QT-1'), contains('18,400')));
      expect(parts[ClientPart.send], 'The design, price and pictures, in one link');
    });

    test('a design picture made before the design changed says so', () {
      final row = fileOnlyClient({'id': 'abcdefgh23', 'client': 'Cik Ros', 'versions': 1,
          'picture_kind': 'design', 'design_changed': true, 'look_changed': true, 'has_plan': true});
      expect(clientParts(row)[ClientPart.picture], '1 picture · Design picture · the design changed since');
      expect(row['has_plan'], isTrue);
    });

    test('a look picture says what it is', () {
      final row = fileOnlyClient({'id': 'abcdefgh23', 'versions': 2, 'picture_kind': 'look'});
      expect(clientParts(row)[ClientPart.picture], '2 pictures · Look picture');
    });

    test('a draft design: no quote yet', () {
      final parts = clientParts({'quote_id': 'QT-2', 'status': 'draft', 'placed_cabinets': []});
      expect(parts[ClientPart.design], isNotNull);
      expect(parts[ClientPart.quote], isNull);
      expect(parts[ClientPart.send], isNull);
    });
  });

  test('the pictures-only message has one link, in the client\'s language', () {
    expect(ProposalDelivery.picturesMessage(clientName: 'Cik Ros', url: 'https://x/v?t=1', lang: 'ms'),
        'Hai Cik Ros! Ini gambaran dapur anda dengan kabinet baharu: https://x/v?t=1');
    expect(ProposalDelivery.picturesMessage(clientName: '', url: 'https://x/v?t=1'),
        startsWith('Hi! Here is how your kitchen'));
  });

  Future<void> pumpHome(WidgetTester tester, http.Client office) async {
    tester.view.physicalSize = const Size(1170, 2532);
    tester.view.devicePixelRatio = 3;
    addTearDown(tester.view.reset);
    final container = ProviderContainer();
    addTearDown(container.dispose);
    final router = GoRouter(routes: [
      GoRoute(path: '/', builder: (_, __) => const IntakeHubScreen()),
      GoRoute(path: '/viewer', builder: (_, state) => Scaffold(body: Text('3D view: ${state.extra}'))),
    ]);
    await http.runWithClient(() async {
      await tester.pumpWidget(UncontrolledProviderScope(
        container: container,
        child: MaterialApp.router(routerConfig: router),
      ));
      await tester.pump();
    }, () => office);
  }

  Future<void> settle(WidgetTester tester) async {
    for (var i = 0; i < 5; i++) {
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 50)));
      await tester.pump(const Duration(seconds: 1));
    }
  }

  testWidgets('tapping a client opens their page; Design opens the 3D', (tester) async {
    final office = MockClient((request) async {
      if (request.url.path == '/api/projects') {
        return http.Response(
            jsonEncode([
              {'quote_id': 'QT-WITH', 'client_name': 'Puan Aminah', 'status': 'quote',
               'total_price': 1000, 'client_id': 'abcdefgh23', 'ai_pictures': 2, 'client_url': '/c/abc'},
            ]),
            200);
      }
      return http.Response('[]', 200);
    });
    await http.runWithClient(() async {
      await pumpHome(tester, office);
      await tester.tap(find.textContaining('Clients').first);
      await settle(tester);
      await tester.tap(find.text('Puan Aminah'));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('part-picture')), findsOneWidget);
      expect(find.text('2 pictures'), findsOneWidget);
      // A sent quote can still be measured again, to revise it.
      expect(find.text('The quote is sent. Found a wrong size? Measure again to revise it.'),
          findsOneWidget);
      expect(find.byKey(const Key('client-lang-en')), findsOneWidget);

      await tester.tap(find.text('Open the 3D design'));
      await settle(tester);
      expect(find.textContaining('QT-WITH'), findsOneWidget);
    }, () => office);
    expect(tester.takeException(), isNull);
  });

  testWidgets('Quick picture asks the name, then says it needs the office', (tester) async {
    final office = MockClient((request) async => http.Response('no', 503));
    await http.runWithClient(() async {
      await pumpHome(tester, office);
      await tester.tap(find.byKey(const Key('quick-picture')));
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField).first, 'Cik Ros');
      await tester.pump();
      await tester.tap(find.text('Continue'));
      await settle(tester);
      expect(find.textContaining('AI pictures need the internet'), findsOneWidget);
    }, () => office);
  });
}
