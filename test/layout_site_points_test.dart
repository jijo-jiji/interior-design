import 'package:flutter_test/flutter_test.dart';
import 'package:static_trace/features/layout/kitchen_catalog.dart';
import 'package:static_trace/features/layout/kitchen_layout_generator.dart';
import 'package:static_trace/features/layout/kitchen_layout_models.dart';

// The sample layouts lean towards the pipes the salesperson measured: the hob
// by the gas point, the sink by the drain when there is no window. Moving
// either costs the client a fitter. (The window still comes first for the sink.)

const _generator = KitchenLayoutGenerator();
const _rules = KitchenRules.placeholder;

/// The wall from the walkthrough: 3.6 m, a window 1500-2400 mm with its sill
/// above the worktop.
KitchenRoom _room({double? gas, double? drain, List<WallOpening>? openings}) => KitchenRoom(
      mainWallMm: 3600,
      wallHeightMm: 2700,
      openings: openings ??
          const [
            WallOpening(
                type: OpeningType.window, leftMm: 1500, floorMm: 1100, widthMm: 900, heightMm: 1000),
          ],
      gasMm: gas,
      drainMm: drain,
    );

void main() {
  test('the hob goes by the gas point, the sink stays under the window', () {
    for (final gas in [700.0, 3000.0]) {
      for (final v in _generator.generateAll(_room(gas: gas))) {
        final hob = v.ofKind(ModuleKind.hob).single;
        final sink = v.ofKind(ModuleKind.sink).single;
        expect((hob.centerMm - gas).abs(), lessThanOrEqualTo(400),
            reason: '${v.key}: hob at ${hob.centerMm}, gas at $gas');
        expect((sink.centerMm - 1950).abs(), lessThanOrEqualTo(_rules.maxSinkShiftFromWindowMm),
            reason: '${v.key}: the sink left the window');
      }
    }
  });

  test('still quick with a gas point (it runs on the phone)', () {
    final watch = Stopwatch()..start();
    for (var gas = 300.0; gas <= 3300; gas += 300) {
      _generator.generateAll(_room(gas: gas));
    }
    // 11 rooms × 3 layouts; a few milliseconds each on a PC.
    expect(watch.elapsedMilliseconds, lessThan(3000));
  });

  test('a tall unit is not put where the gas point is', () {
    final v = _generator.generate(_room(gas: 700), LayoutTier.balanced);
    for (final tall in v.ofKind(ModuleKind.tall)) {
      expect(tall.startMm, greaterThan(1500), reason: 'tall unit at ${tall.startMm}');
    }
  });

  test('with no window, the sink goes by the drain', () {
    for (final drain in [900.0, 2700.0]) {
      for (final v in _generator.generateAll(_room(drain: drain, openings: const []))) {
        final sink = v.ofKind(ModuleKind.sink).single;
        expect((sink.centerMm - drain).abs(), lessThanOrEqualTo(450),
            reason: '${v.key}: sink at ${sink.centerMm}, drain at $drain');
      }
    }
  });

  test('no pipes measured: the same layouts as before', () {
    String shape(LayoutVariant v) =>
        v.modules.map((m) => '${m.kind.name}@${m.startMm.round()}+${m.widthMm.round()}').join(' ');
    final without = _generator.generateAll(_room()).map(shape).toList();
    final withOthers = _generator
        .generateAll(KitchenRoom.fromPayload({
          'wall': {'width_mm': 3600.0, 'height_mm': 2700.0},
          'obstacles': [
            {
              'type': 'window',
              'distance_from_left_mm': 1500.0,
              'distance_from_floor_mm': 1100.0,
              'width_mm': 900.0,
              'height_mm': 1000.0
            },
          ],
          // A socket and a switch don't move anything.
          'site_points': [
            {'kind': 'socket', 'wall': 0, 'from_left_mm': 600.0, 'from_floor_mm': 1100.0},
            {'kind': 'switch', 'wall': 0, 'from_left_mm': 3000.0, 'from_floor_mm': 1200.0},
          ],
        }))
        .map(shape)
        .toList();
    expect(withOthers, without);
  });

  group('payload', () {
    Map<String, dynamic> payload({String side = 'left', List<Map<String, dynamic>> points = const []}) => {
          'wall': {
            'width_mm': 3600.0,
            'height_mm': 2700.0,
            'shape': 'lShape',
            'return_mm': 2400.0,
            'return_side': side
          },
          'obstacles': <Map<String, dynamic>>[],
          'site_points': points,
        };

    test('reads the main wall\'s gas point and drain', () {
      final room = KitchenRoom.fromPayload(payload(points: [
        {'kind': 'gas', 'wall': 0, 'from_left_mm': 700.0, 'from_floor_mm': 600.0},
        {'kind': 'drain', 'wall': 0, 'from_left_mm': 2000.0, 'from_floor_mm': 300.0},
      ]));
      expect(room.gasMm, 700);
      expect(room.drainMm, 2000);
    });

    test('a side wall on the right counts from the right, as its openings do', () {
      final room = KitchenRoom.fromPayload(payload(side: 'right', points: [
        {'kind': 'gas', 'wall': 0, 'from_left_mm': 700.0, 'from_floor_mm': 600.0},
      ]));
      expect(room.gasMm, 2900);
    });

    test('points on the side wall, or none, leave it alone', () {
      expect(KitchenRoom.fromPayload(payload()).gasMm, isNull);
      final room = KitchenRoom.fromPayload(payload(points: [
        {'kind': 'gas', 'wall': 1, 'from_left_mm': 700.0, 'from_floor_mm': 600.0},
      ]));
      expect(room.gasMm, isNull);
    });
  });
}
