// Fix 5: the capture screens speak plainly and catch slips.
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:static_trace/features/template/screens/template_room_screen.dart';
import 'package:static_trace/features/trace/providers/wall_provider.dart';
import 'package:static_trace/features/trace/screens/camera_screen.dart';
import 'package:static_trace/features/trace/screens/sheet_screen.dart';
import 'package:static_trace/features/trace/screens/wall_setup_screen.dart';
import 'package:static_trace/features/trace/utils/opening_finder.dart';
import 'package:static_trace/shared/labels.dart';
import 'package:static_trace/shared/theme.dart';
import 'helpers/fake_corner_suggester.dart';

void main() {
  late ProviderContainer container;

  Future<void> pump(WidgetTester tester, Widget screen) async {
    tester.view.physicalSize = const Size(1170, 2532);
    tester.view.devicePixelRatio = 3;
    addTearDown(tester.view.reset);
    container = ProviderContainer(overrides: [noCornerModel, noWallSegmenter]);
    addTearDown(container.dispose);
    final router = GoRouter(routes: [
      GoRoute(path: '/', builder: (_, __) => screen),
      GoRoute(
        path: '/trace',
        builder: (_, __) => const Scaffold(body: Text('Trace screen')),
      ),
    ]);
    await tester.pumpWidget(UncontrolledProviderScope(
      container: container,
      child: MaterialApp.router(theme: AppTheme.theme, routerConfig: router),
    ));
    await tester.pump();
  }

  group('wall size', () {
    bool? returned;

    Future<void> pumpWallSize(WidgetTester tester,
        {void Function(WallSetupNotifier)? traced, WallLabels? labels}) async {
      tester.view.physicalSize = const Size(1170, 2532);
      tester.view.devicePixelRatio = 3;
      addTearDown(tester.view.reset);
      container = ProviderContainer(overrides: [
        noCornerModel,
        wallSegmenterProvider.overrideWithValue(FakeWallSegmenter(labels)),
      ]);
      addTearDown(container.dispose);
      traced?.call(container.read(wallSetupProvider.notifier));
      returned = null;
      final router = GoRouter(routes: [
        GoRoute(
          path: '/',
          builder: (context, __) => Scaffold(
            body: Center(
              child: ElevatedButton(
                onPressed: () async => returned =
                    await context.push<bool>('/wall-setup'),
                child: const Text('Open'),
              ),
            ),
          ),
        ),
        GoRoute(
          path: '/wall-setup',
          builder: (_, __) => const WallSetupScreen(imagePath: 'wall.png'),
        ),
        GoRoute(
          path: '/sheet',
          builder: (_, __) => const SheetScreen(imagePath: 'wall.png'),
        ),
      ]);
      await tester.pumpWidget(UncontrolledProviderScope(
        container: container,
        child: MaterialApp.router(theme: AppTheme.theme, routerConfig: router),
      ));
      await tester.tap(find.text('Open'));
      await tester.pumpAndSettle();
    }

    Future<void> next(WidgetTester tester) async {
      await tester.ensureVisible(find.text('Next: windows & doors'));
      await tester.tap(find.text('Next: windows & doors'));
      await tester.pumpAndSettle();
    }

    /// A 1600 × 1200 photo with the wall traced head-on, [w] × [h] px.
    void Function(WallSetupNotifier) tracedAt(double w, double h) => (n) {
          n.setPhoto(const Size(1600, 1200));
          final l = (1 - w / 1600) / 2, t = (1 - h / 1200) / 2;
          n.moveCorner(WallCorner.topLeft, Offset(l, t));
          n.moveCorner(WallCorner.topRight, Offset(1 - l, t));
          n.moveCorner(WallCorner.bottomRight, Offset(1 - l, 1 - t));
          n.moveCorner(WallCorner.bottomLeft, Offset(l, 1 - t));
        };

    group('from an A4 sheet', () {
      String box(WidgetTester tester, String label) => tester
          .widget<TextFormField>(find.widgetWithText(TextFormField, label))
          .controller!
          .text;

      testWidgets('a sheet marked on the wall measures it', (tester) async {
        // The wall 1,200 × 900 px head-on; an A4 sheet 63 × 89.1 px on it:
        // 0.3 px per mm, so a 4,000 × 3,000 mm wall.
        await pumpWallSize(tester, traced: (n) {
          tracedAt(1200, 900)(n);
          const l = 700 / 1600, t = 500 / 1200;
          const r = 763 / 1600, b = 589.1 / 1200;
          n.setSheet(const [Offset(l, t), Offset(r, t), Offset(r, b), Offset(l, b)]);
        });
        expect(find.textContaining('Measured from the A4 sheet'), findsOneWidget);
        expect(box(tester, 'Wall width'), '4000');
        expect(box(tester, 'Ceiling height'), '3000');
        expect(find.text('Check the A4 sheet'), findsOneWidget);
        await next(tester);
        expect(returned, isTrue);
        expect(container.read(wallSetupProvider).sizeFrom, 'sheet');
      });

      testWidgets('marked from the wall-size screen, the boxes follow it',
          (tester) async {
        await pumpWallSize(tester, traced: tracedAt(1200, 900));
        expect(find.textContaining('tape an A4 sheet'), findsOneWidget);
        await tester.enterText(
            find.widgetWithText(TextFormField, 'Wall width'), '3000');
        await tester.ensureVisible(
            find.text('Measure from an A4 sheet on the wall'));
        await tester.tap(find.text('Measure from an A4 sheet on the wall'));
        await tester.pumpAndSettle();
        expect(find.text('Mark the A4 sheet'), findsOneWidget);
        // The dots start as an A4 sheet on a 2,700 mm wall, the default.
        expect(find.textContaining('about 3,600 mm wide and 2,700 mm high'),
            findsOneWidget);
        // An arrow tap moves the selected dot.
        final left = find.byTooltip('Move sheet’s top left corner left');
        await tester.ensureVisible(left);
        await tester.pump();
        await tester.tap(left);
        await tester.pump();
        expect(find.textContaining('about 3,600 mm wide'), findsNothing);
        await tester.tap(find.byTooltip('Move sheet’s top left corner right'));
        await tester.pump();
        await tester.ensureVisible(find.text('Use this sheet'));
        await tester.pump();
        await tester.tap(find.text('Use this sheet'));
        await tester.pumpAndSettle();
        // Back, and what was typed gives way to the sheet.
        expect(find.textContaining('Measured from the A4 sheet'), findsOneWidget);
        expect(box(tester, 'Wall width'), '3600');
        expect(box(tester, 'Ceiling height'), '2700');
      });

      testWidgets('the sheet can be taken away again', (tester) async {
        await pumpWallSize(tester, traced: (n) {
          tracedAt(1200, 900)(n);
          const l = 700 / 1600, t = 500 / 1200;
          const r = 763 / 1600, b = 589.1 / 1200;
          n.setSheet(const [Offset(l, t), Offset(r, t), Offset(r, b), Offset(l, b)]);
        });
        await tester.ensureVisible(find.text('Check the A4 sheet'));
        await tester.tap(find.text('Check the A4 sheet'));
        await tester.pumpAndSettle();
        await tester.ensureVisible(find.text('There’s no sheet on this wall'));
        await tester.tap(find.text('There’s no sheet on this wall'));
        await tester.pumpAndSettle();
        expect(container.read(wallSetupProvider).sheet, isNull);
        expect(find.textContaining('Measured from the A4 sheet'), findsNothing);
        expect(box(tester, 'Ceiling height'), '2700');
      });

      testWidgets('a sheet off the wall is not used', (tester) async {
        await pumpWallSize(tester, traced: (n) {
          tracedAt(1200, 900)(n);
          n.setSheet(const [
            Offset(0.02, 0.4),
            Offset(0.06, 0.4),
            Offset(0.06, 0.47),
            Offset(0.02, 0.47),
          ]);
        });
        expect(find.textContaining('Measured from the A4 sheet'), findsNothing);
        expect(find.textContaining('off the traced wall'), findsOneWidget);
        await tester.ensureVisible(find.text('Check the A4 sheet'));
        await tester.tap(find.text('Check the A4 sheet'));
        await tester.pumpAndSettle();
        expect(find.textContaining('off the wall you traced'), findsOneWidget);
        final use = tester.widget<ButtonStyleButton>(find.ancestor(
            of: find.text('Use this sheet'),
            matching: find.bySubtype<ButtonStyleButton>()));
        expect(use.onPressed, isNull);
      });
    });

    testWidgets('no engineering jargon, no thickness field', (tester) async {
      await pumpWallSize(tester);
      expect(find.text('Wall size'), findsOneWidget);
      expect(find.textContaining('px'), findsNothing);
      expect(find.textContaining('ratio'), findsNothing);
      expect(find.textContaining('thickness'), findsNothing);
    });

    testWidgets('a measurement in cm is caught before moving on',
        (tester) async {
      await pumpWallSize(tester);
      await tester.enterText(
          find.widgetWithText(TextFormField, 'Wall width'), '360');
      await next(tester);
      expect(find.textContaining('That looks small for a wall width'),
          findsOneWidget);
      expect(returned, isNull);
    });

    testWidgets('sensible sizes go back to the trace screen', (tester) async {
      await pumpWallSize(tester);
      await tester.enterText(
          find.widgetWithText(TextFormField, 'Wall width'), '3600');
      await tester.enterText(
          find.widgetWithText(TextFormField, 'Ceiling height'), '2800');
      await next(tester);
      expect(returned, isTrue);
      final wall = container.read(wallSetupProvider);
      expect(wall.widthMm, 3600);
      expect(wall.heightMm, 2800);
      expect(wall.depthMm, 150);
      expect(wall.sizeFromTape, isTrue);
    });

    testWidgets('nothing to measure by: the usual ceiling, the width from '
        'the traced wall', (tester) async {
      // 900 × 600 px: 1.5 wide for 1 high, so 4,050 mm for 2,700.
      await pumpWallSize(tester, traced: tracedAt(900, 600));
      expect(find.textContaining('the usual 2,700 mm ceiling'), findsOneWidget);
      expect(find.widgetWithText(TextFormField, '4050'), findsOneWidget);
      expect(find.widgetWithText(TextFormField, '2700'), findsOneWidget);
      await next(tester);
      expect(returned, isTrue);
      expect(container.read(wallSetupProvider).sizeFrom, 'assumed');
    });

    /// Labels for the 1600 × 1200 photo traced at 900 × 600 px: base
    /// cabinets along the wall, their worktop 30% of the way up it.
    WallLabels kitchenLabels() {
      const n = 128, l = 0.21875, t = 0.25, w = 0.5625, h = 0.5;
      final ids = Uint8List(n * n);
      for (var y = 0; y < n; y++) {
        for (var x = 0; x < n; x++) {
          final u = ((x + 0.5) / n - l) / w, v = ((y + 0.5) / n - t) / h;
          ids[y * n + x] = v > 1
              ? WallLabels.floor
              : (v > 0.7 && u >= 0 && u <= 1)
                  ? WallLabels.cabinet
                  : WallLabels.wall;
        }
      }
      return WallLabels(n, n, ids);
    }

    testWidgets('measured from the photo by the worktop, no typing needed',
        (tester) async {
      await pumpWallSize(tester,
          traced: tracedAt(900, 600), labels: kitchenLabels());
      await tester.pumpAndSettle();
      expect(find.textContaining('using the worktop'), findsOneWidget);
      // 900 mm is 30% of the wall: about 3,000 mm high, 4,500 wide.
      expect(container.read(wallSetupProvider).heightMm, 2700); // until Next
      final fields = tester
          .widgetList<TextFormField>(find.byType(TextFormField))
          .map((f) => double.parse(f.controller!.text))
          .toList();
      expect(fields[1], closeTo(3000, 60));
      expect(fields[0], closeTo(fields[1] * 1.5, 10));
      await next(tester);
      expect(container.read(wallSetupProvider).sizeFrom, 'worktop');
    });

    testWidgets('halfway through typing a number, the other box is left alone',
        (tester) async {
      // A square on the photo, head-on: 2,700 × 2,700 to begin with.
      await pumpWallSize(tester, traced: tracedAt(800, 800));
      for (final partial in ['2', '25', '250']) {
        await tester.enterText(
            find.widgetWithText(TextFormField, 'Ceiling height'), partial);
        await tester.pump();
        expect(find.widgetWithText(TextFormField, '2700'), findsOneWidget,
            reason: 'width untouched at "$partial"');
      }
      await tester.enterText(
          find.widgetWithText(TextFormField, 'Ceiling height'), '2500');
      await tester.pump();
      expect(find.widgetWithText(TextFormField, '2500'), findsNWidgets(2));
    });

    testWidgets('typing one measurement works out the other', (tester) async {
      // A square on the photo, head-on.
      await pumpWallSize(tester, traced: tracedAt(800, 800));
      await tester.enterText(
          find.widgetWithText(TextFormField, 'Ceiling height'), '2500');
      await tester.pump();
      expect(find.widgetWithText(TextFormField, '2500'), findsNWidgets(2));
      expect(find.textContaining('Width worked out from your height'),
          findsOneWidget);
      await tester.enterText(
          find.widgetWithText(TextFormField, 'Wall width'), '2600');
      await tester.pump();
      // Both typed: both kept as typed.
      expect(find.widgetWithText(TextFormField, '2500'), findsOneWidget);
      await next(tester);
      expect(container.read(wallSetupProvider).sizeFrom, 'typed');
      expect(container.read(wallSetupProvider).widthMm, 2600);
    });

    testWidgets('untraced, nothing is guessed', (tester) async {
      await pumpWallSize(tester);
      expect(find.textContaining('From the photo'), findsNothing);
      expect(find.textContaining('Use a tape'), findsOneWidget);
    });

    testWidgets('says when the tape disagrees with the traced wall',
        (tester) async {
      // A square on the photo, head-on; both measurements typed.
      await pumpWallSize(tester, traced: tracedAt(800, 800));
      await tester.enterText(
          find.widgetWithText(TextFormField, 'Ceiling height'), '2600');
      await tester.enterText(
          find.widgetWithText(TextFormField, 'Wall width'), '4000');
      await tester.pump();
      expect(find.textContaining('looks about 2,600 mm wide'), findsOneWidget);

      // Matching: quiet, and no tick, since proportions don't prove the
      // corners.
      await tester.enterText(
          find.widgetWithText(TextFormField, 'Wall width'), '2600');
      await tester.pump();
      expect(find.textContaining('looks about'), findsNothing);
      expect(find.byIcon(Icons.check_circle_rounded), findsNothing);
    });
  });

  group('room size', () {
    testWidgets('offers only the shapes the layouts support', (tester) async {
      await pump(tester, const TemplateRoomScreen());
      expect(find.text('Single wall'), findsOneWidget);
      expect(find.text('L-shape'), findsOneWidget);
      expect(find.textContaining('Galley'), findsNothing);
      expect(find.textContaining('Studio'), findsNothing);
    });
  });

  group('camera', () {
    testWidgets('a camera problem is explained, with a way forward',
        (tester) async {
      // There is no camera in a widget test, so it fails to start.
      await pump(tester, const CameraScreen());
      await tester.runAsync(
          () => Future<void>.delayed(const Duration(milliseconds: 100)));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500));
      // In the bar, and on the screen where the preview would be.
      expect(find.textContaining("The camera didn't start"), findsNWidgets(2));
      expect(find.textContaining('Exception'), findsNothing);
      expect(find.widgetWithText(SnackBarAction, 'Gallery'), findsOneWidget);
      expect(find.byTooltip('Back'), findsOneWidget);
      // No spinner left turning: the message is there instead.
      expect(find.byType(CircularProgressIndicator), findsNothing);
      await tester.pump(const Duration(seconds: 10));
    });
  });

  test('time-ago labels', () {
    final now = DateTime(2026, 11, 4, 12);
    String ago(Duration d) => timeAgoLabel(now.subtract(d), now: now);
    expect(ago(const Duration(seconds: 20)), 'just now');
    expect(ago(const Duration(minutes: 10)), '10 min ago');
    expect(ago(const Duration(hours: 3)), '3 h ago');
    expect(ago(const Duration(hours: 30)), 'yesterday');
    expect(ago(const Duration(days: 4)), '4 days ago');
  });
}
