import 'package:flutter_test/flutter_test.dart';
import 'package:static_trace/features/layout/kitchen_layout_generator.dart';
import 'package:static_trace/features/layout/kitchen_layout_models.dart';

// An L's side wall keeps its own windows and doors, measured from that wall's
// left end as you face it. The layout counts the side wall from the corner:
// on the left the corner is at the wall's right end, on the right (since the
// side wall could be put either side) at its left end.

const _generator = KitchenLayoutGenerator();

Map<String, dynamic> _payload(String side, {required double fromLeft, String type = 'door'}) => {
      'wall': {
        'width_mm': 3600.0,
        'height_mm': 2700.0,
        'shape': 'lShape',
        'return_mm': 2600.0,
        'return_side': side,
      },
      'obstacles': [
        {
          'type': type,
          'wall': 1,
          'distance_from_left_mm': fromLeft,
          'distance_from_floor_mm': type == 'door' ? 0.0 : 300.0,
          'width_mm': 800.0,
          'height_mm': type == 'door' ? 2100.0 : 1000.0,
        },
      ],
    };

void main() {
  test('a side wall on the left: the corner is at its right end', () {
    final o = KitchenRoom.fromPayload(_payload('left', fromLeft: 300)).openings.single;
    expect(o.onReturn, isTrue);
    expect(o.leftMm, 2600 - 300 - 800); // from the corner
  });

  test('a side wall on the right: the corner is at its left end', () {
    final o = KitchenRoom.fromPayload(_payload('right', fromLeft: 300)).openings.single;
    expect(o.onReturn, isTrue);
    expect(o.leftMm, 300);
  });

  test("the main wall's openings are still mirrored for a side wall on the right", () {
    final room = KitchenRoom.fromPayload({
      'wall': {'width_mm': 3600.0, 'height_mm': 2700.0, 'shape': 'lShape', 'return_mm': 2600.0, 'return_side': 'right'},
      'obstacles': [
        {'type': 'window', 'distance_from_left_mm': 500.0, 'distance_from_floor_mm': 1100.0, 'width_mm': 900.0, 'height_mm': 1000.0},
      ],
    });
    expect(room.openings.single.onReturn, isFalse);
    expect(room.openings.single.leftMm, 3600 - 500 - 900);
  });

  test('no side-wall cabinet stands in front of a side-wall door, on either side', () {
    for (final side in ['left', 'right']) {
      // The door's far end 300 mm from the corner on the right, near the far
      // end on the left: either way it is where the generator must leave room.
      final room = KitchenRoom.fromPayload(_payload(side, fromLeft: side == 'right' ? 1500 : 300));
      final door = room.openings.single;
      for (final v in _generator.generateAll(room)) {
        for (final m in v.modules.where((m) => m.wall == RunWall.returnWall && !m.isWallMounted)) {
          final clear = m.endMm <= door.leftMm + 0.5 || m.startMm >= door.rightMm - 0.5;
          expect(clear, isTrue,
              reason: '$side ${v.key}: ${m.label} at ${m.startMm}-${m.endMm}, door at ${door.leftMm}-${door.rightMm}');
        }
      }
    }
  });

  test('a side-wall window on a plain wall is ignored, not put on the main wall', () {
    final room = KitchenRoom.fromPayload({
      'wall': {'width_mm': 3600.0, 'height_mm': 2700.0},
      'obstacles': [
        {'type': 'window', 'wall': 1, 'distance_from_left_mm': 500.0, 'distance_from_floor_mm': 1100.0, 'width_mm': 900.0, 'height_mm': 1000.0},
      ],
    });
    expect(room.openings, isEmpty);
  });
}
