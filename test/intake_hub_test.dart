import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/semantics.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:static_trace/features/intake/providers/consultation_provider.dart';
import 'package:static_trace/features/intake/screens/intake_hub_screen.dart';
import 'package:static_trace/features/viewer/utils/offline_store.dart';
import 'package:static_trace/shared/platform/api_client.dart';

void main() {
  late ProviderContainer container;

  Future<void> pumpHome(WidgetTester tester) async {
    tester.view.physicalSize = const Size(1170, 2532);
    tester.view.devicePixelRatio = 3;
    addTearDown(tester.view.reset);
    container = ProviderContainer();
    addTearDown(container.dispose);
    final router = GoRouter(routes: [
      GoRoute(path: '/', builder: (_, __) => const IntakeHubScreen()),
      GoRoute(
        path: '/template-room',
        builder: (_, __) => const Scaffold(body: Text('Room size screen')),
      ),
      GoRoute(
        path: '/viewer',
        builder: (_, state) => Scaffold(body: Text('3D view: ${state.extra}')),
      ),
    ]);
    await tester.pumpWidget(UncontrolledProviderScope(
      container: container,
      child: MaterialApp.router(routerConfig: router),
    ));
    await tester.pump();
  }

  testWidgets('home screen has no sales jargon or invented stats',
      (tester) async {
    await pumpHome(tester);
    expect(find.text('SS Love'), findsOneWidget);
    expect(find.textContaining('Closer'), findsNothing);
    expect(find.textContaining('Avg Close'), findsNothing);
    expect(find.textContaining('Three.js'), findsNothing);
  });

  testWidgets('starting a new client asks for their name first',
      (tester) async {
    await pumpHome(tester);
    await tester.tap(find.text('Room size only'));
    await tester.pumpAndSettle();

    expect(find.text('New client'), findsWidgets);
    final continueButton = find.widgetWithText(ElevatedButton, 'Continue');
    expect(tester.widget<ElevatedButton>(continueButton).onPressed, isNull);

    await tester.enterText(
        find.widgetWithText(TextField, 'Client name'), 'Puan Aminah');
    await tester.pump();
    await tester.tap(continueButton);
    await tester.pumpAndSettle();

    final consultation = container.read(consultationProvider);
    expect(consultation, isNotNull);
    expect(consultation!.clientName, 'Puan Aminah');
    expect(consultation.quoteId, startsWith('QT-'));
    expect(find.text('Room size screen'), findsOneWidget);
  });

  testWidgets('the name can be skipped for a quick showroom demo',
      (tester) async {
    await pumpHome(tester);
    await tester.tap(find.text('Room size only'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Skip for now'));
    await tester.pumpAndSettle();

    expect(container.read(consultationProvider)?.clientName, '');
    expect(find.text('Room size screen'), findsOneWidget);
  });

  testWidgets('no Continue card without a saved draft', (tester) async {
    await pumpHome(tester);
    expect(find.textContaining('Continue'), findsNothing);
  });

  testWidgets('the newest draft can be picked up from the home screen',
      (tester) async {
    await tester.runAsync(() async {
      await OfflineStore.saveDraft({
        'quote_id': 'QT-OLDER',
        'status': 'draft',
        'client_name': 'Encik Lim',
      });
      await Future<void>.delayed(const Duration(milliseconds: 5));
      await OfflineStore.saveDraft({
        'quote_id': 'QT-NEWEST',
        'status': 'draft',
        'client_name': 'Puan Aminah',
      });
    });
    addTearDown(() async {
      await OfflineStore.removeDraft('QT-OLDER');
      await OfflineStore.removeDraft('QT-NEWEST');
    });
    await pumpHome(tester);
    // Let the list load (the office server is unreachable in tests).
    for (var i = 0; i < 5; i++) {
      await tester.runAsync(
          () => Future<void>.delayed(const Duration(milliseconds: 50)));
      await tester.pump(const Duration(seconds: 1));
    }

    expect(find.text("Continue Puan Aminah's design"), findsOneWidget);
    expect(find.text('Draft · saved just now'), findsOneWidget);
    expect(find.text("Continue Encik Lim's design"), findsNothing);
    // A screen reader can open it too (not just a finger tap).
    final card = tester
        .getSemantics(find.bySemanticsLabel(RegExp('^Continue Puan')))
        .getSemanticsData();
    expect(card.hasAction(SemanticsAction.tap), isTrue);

    await tester.tap(find.text("Continue Puan Aminah's design"));
    await tester.pumpAndSettle();
    expect(find.textContaining('QT-NEWEST'), findsOneWidget);
  });

  testWidgets("a client with a file in the visualizer gets an AI picture button",
      (tester) async {
    // The office answers the client list: one quote with its client file, one
    // from an older office without.
    final office = MockClient((request) async {
      if (request.url.path == '/api/projects') {
        return http.Response(
            jsonEncode([
              {'quote_id': 'QT-WITH', 'client_name': 'Puan Aminah', 'status': 'quote',
               'total_price': 1000, 'client_id': 'abcdefgh23', 'ai_pictures': 2},
              {'quote_id': 'QT-WITHOUT', 'client_name': 'Encik Lim', 'status': 'quote', 'total_price': 900},
            ]),
            200);
      }
      return http.Response('{}', 404);
    });
    await http.runWithClient(() async {
      await pumpHome(tester);
      await tester.tap(find.textContaining('Clients').first);
      for (var i = 0; i < 5; i++) {
        await tester.runAsync(
            () => Future<void>.delayed(const Duration(milliseconds: 50)));
        await tester.pump(const Duration(seconds: 1));
      }
    }, () => office);

    expect(find.byKey(const Key('ai-picture-QT-WITH')), findsOneWidget);
    expect(find.text('AI pictures (2)'), findsOneWidget);
    expect(find.byKey(const Key('ai-picture-QT-WITHOUT')), findsNothing);
  });

  testWidgets("a client who'd like to go ahead is marked in the list",
      (tester) async {
    final office = MockClient((request) async {
      if (request.url.path == '/api/projects') {
        return http.Response(
            jsonEncode([
              {'quote_id': 'QT-KEEN', 'client_name': 'Puan Aminah', 'status': 'quote', 'total_price': 1000,
               'client_go_ahead_at': '2026-12-03T09:00:00Z'},
              {'quote_id': 'QT-PAID', 'client_name': 'Encik Lim', 'status': 'deposit', 'total_price': 900,
               'deposit_paid': 250, 'client_go_ahead_at': '2026-12-01T09:00:00Z'},
              {'quote_id': 'QT-QUIET', 'client_name': 'Siti', 'status': 'quote', 'total_price': 800},
            ]),
            200);
      }
      return http.Response('{}', 404);
    });
    await http.runWithClient(() async {
      await pumpHome(tester);
      await tester.tap(find.textContaining('Clients').first);
      for (var i = 0; i < 5; i++) {
        await tester.runAsync(
            () => Future<void>.delayed(const Duration(milliseconds: 50)));
        await tester.pump(const Duration(seconds: 1));
      }
    }, () => office);

    // Once the deposit is in, it's an order: the tag has done its job.
    expect(find.text('Wants to go ahead'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('a long company name stays on one line on a phone', (tester) async {
    ApiClient.companyName = 'Unipact Kabinet & Interior Design Specialists (Selangor) Sdn Bhd';
    addTearDown(() => ApiClient.companyName = null);
    await pumpHome(tester);
    final name = tester.widget<Text>(find.textContaining('Unipact Kabinet'));
    expect(name.maxLines, 1);
    expect(name.overflow, TextOverflow.ellipsis);
    expect(tester.takeException(), isNull);
  });
}
