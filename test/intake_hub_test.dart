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
    expect(find.text('Static Trace'), findsOneWidget);
    expect(find.text('Sales app · SS Love'), findsOneWidget);
    expect(find.textContaining('Closer'), findsNothing);
    expect(find.textContaining('Avg Close'), findsNothing);
    expect(find.textContaining('Three.js'), findsNothing);
  });

  testWidgets('starting a new client asks for their name first',
      (tester) async {
    await pumpHome(tester);
    await tester.tap(find.text('Step by step'));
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
    // No office in a test: measuring step by step says it needs the internet.
    await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 200)));
    await tester.pumpAndSettle();
    expect(find.textContaining('needs the internet'), findsOneWidget);
  });

  testWidgets('there is no "Room size only" card: step by step does it',
      (tester) async {
    await pumpHome(tester);
    expect(find.text('Room size only'), findsNothing);
    expect(find.text('Step by step'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Photo of the wall'), 200);
    expect(find.text('Photo of the wall'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Floor plan'), 200);
    expect(find.text('Floor plan'), findsOneWidget);
  });

  testWidgets('the name can be skipped for a quick showroom demo',
      (tester) async {
    await pumpHome(tester);
    await tester.tap(find.text('Step by step'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Skip for now'));
    await tester.pumpAndSettle();

    expect(container.read(consultationProvider)?.clientName, '');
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

  testWidgets('a design opened again keeps its look, points and wall finish',
      (tester) async {
    final office = MockClient((request) async {
      if (request.url.path == '/api/projects') {
        return http.Response(
            jsonEncode([
              {'quote_id': 'QT-LOOK', 'client_name': 'Puan Siti', 'status': 'draft',
               'saved_at': '2026-12-05T09:00:00Z',
               'scene': {'doors': 'shaker', 'colour': 'navy', 'handles': 'matte_black'},
               'site_points': [{'kind': 'gas', 'wall': 1, 'from_left_mm': 3000, 'from_floor_mm': 600}],
               'wall_finish': {'kind': 'paint', 'area_m2': 4.2}},
            ]),
            200);
      }
      return http.Response('{}', 404);
    });
    await http.runWithClient(() async {
      await pumpHome(tester);
      for (var i = 0; i < 5; i++) {
        await tester.runAsync(
            () => Future<void>.delayed(const Duration(milliseconds: 50)));
        await tester.pump(const Duration(seconds: 1));
      }
      await tester.tap(find.text("Continue Puan Siti's design"));
      await tester.pumpAndSettle();
    }, () => office);

    final shown = tester.widget<Text>(find.textContaining('3D view: ')).data!;
    final payload =
        jsonDecode(shown.substring('3D view: '.length)) as Map<String, dynamic>;
    expect(payload['scene'],
        {'doors': 'shaker', 'colour': 'navy', 'handles': 'matte_black'});
    expect((payload['site_points'] as List).single['wall'], 1);
    expect(payload['wall_finish'], {'kind': 'paint', 'area_m2': 4.2});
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

  testWidgets('the clients to call come first, with their own filter and when they opened their link',
      (tester) async {
    final office = MockClient((request) async {
      if (request.url.path == '/api/projects') {
        return http.Response(
            jsonEncode([
              {'quote_id': 'QT-NEW', 'client_name': 'Siti', 'status': 'quote', 'total_price': 800,
               'created_at': '2026-12-11T07:00:00Z', 'client_opens': 0},
              {'quote_id': 'QT-SEEN', 'client_name': 'Encik Lim', 'status': 'quote', 'total_price': 900,
               'created_at': '2026-12-09T07:00:00Z', 'client_opens': 2,
               'client_opened_at': DateTime.now().toUtc().subtract(const Duration(days: 1)).toIso8601String()},
              {'quote_id': 'QT-KEEN', 'client_name': 'Puan Aminah', 'status': 'quote', 'total_price': 1000,
               'created_at': '2026-12-01T07:00:00Z', 'client_go_ahead_at': '2026-12-03T09:00:00Z'},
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

    // Puan Aminah wants to go ahead: first in the list, though her quote is the oldest.
    final keen = tester.getTopLeft(find.text('Puan Aminah')).dy;
    expect(keen, lessThan(tester.getTopLeft(find.text('Siti')).dy));
    expect(keen, lessThan(tester.getTopLeft(find.text('Encik Lim')).dy));
    // What each client did with their link.
    expect(find.textContaining('Not opened yet'), findsOneWidget);
    expect(find.textContaining('Opened 2×, last yesterday'), findsOneWidget);
    // Her own filter.
    await tester.tap(find.text('Wants to go ahead (1)'));
    await tester.pump();
    expect(find.text('Puan Aminah'), findsOneWidget);
    expect(find.text('Siti'), findsNothing);
    expect(find.text('Encik Lim'), findsNothing);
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

  group('the menu, top right', () {
    tearDown(() async {
      await ApiClient.setSession(null);
    });

    Future<List<String>> openMenu(WidgetTester tester) async {
      await pumpHome(tester);
      await tester.tap(find.byKey(const Key('top-menu')));
      await tester.pumpAndSettle();
      return tester
          .widgetList<PopupMenuItem<String>>(find.byWidgetPredicate((w) => w is PopupMenuItem<String>))
          .map((i) => i.value ?? '')
          .toList();
    }

    testWidgets('on the office network: the other parts and Feedback', (tester) async {
      final items = await openMenu(tester);
      expect(items, containsAllInOrder(['/studio/', '/visualize/?feedback=1']));
      // The AI picture is made from a client's page, not a separate part.
      expect(items, isNot(contains('/visualize/')));
      expect(items, isNot(contains('/')));
      expect(items, isNot(contains('logout')));
      expect(items, isNot(contains('/visualize/credits.html')));
    });

    testWidgets('logged in as the owner: who, the front page, Credits and Log out', (tester) async {
      await tester.runAsync(() => ApiClient.setSession('abc123'));
      ApiClient.userName = 'Adam';
      ApiClient.companyName = 'Unipact';
      ApiClient.isOwner = true;
      ApiClient.everywhere = true;
      final items = await openMenu(tester);
      expect(find.text('Adam · Unipact'), findsOneWidget);
      expect(items, containsAllInOrder(['/', '/studio/', '/visualize/credits.html',
                                        '/visualize/?feedback=1', 'logout']));
      expect(tester.takeException(), isNull);
    });

    // It once sat in the middle of a wide screen: the "All sent" button took
    // half the header's spare room and left a gap after it.
    for (final (what, size) in [('a phone', Size(1170, 2532)), ('a wide window', Size(2400, 1500))]) {
      testWidgets('sits in the top right corner on $what, and opens under it', (tester) async {
        await pumpHome(tester);
        tester.view.physicalSize = size;
        await tester.pumpAndSettle();
        final screen = size.width / tester.view.devicePixelRatio;
        final button = tester.getRect(find.byKey(const Key('top-menu')));
        expect(screen - button.right, lessThan(20), reason: 'the menu button is in the corner');

        await tester.tap(find.byKey(const Key('top-menu')));
        await tester.pumpAndSettle();
        // The menu's card: the nearest Material around its rows.
        final card = find.ancestor(of: find.text('Feedback'), matching: find.byType(Material)).first;
        final menu = tester.getRect(card);
        expect((menu.right - button.right).abs(), lessThan(12), reason: 'the menu lines up with its button');
        expect(menu.top, greaterThanOrEqualTo(button.bottom - 8), reason: 'the menu opens under the button');
        expect(menu.width, closeTo(256, 1));
        expect(tester.takeException(), isNull);
      });
    }
  });
}
