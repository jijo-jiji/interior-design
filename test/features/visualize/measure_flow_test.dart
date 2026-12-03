import 'package:flutter_test/flutter_test.dart';
import 'package:static_trace/features/visualize/measure_flow.dart';

void main() {
  group('photoWall', () {
    final photo = {
      'wall': {'width_mm': 3612.4, 'height_mm': 2698.0, 'depth_mm': 150.0},
      'obstacles': [
        {'type': 'window', 'distance_from_left_mm': 1200.2, 'distance_from_floor_mm': 1050.0,
            'width_mm': 1000.0, 'height_mm': 1100.0},
        {'type': 'door', 'distance_from_left_mm': 2700.0, 'distance_from_floor_mm': 0.0,
            'width_mm': 800.0, 'height_mm': 2100.0},
      ],
    };

    test('the photo gives Wall A its sizes, windows and doors', () {
      final wall = MeasureFlow.photoWall(photo, const {});
      expect(wall['name'], 'Wall A');
      expect(wall['length'], 3612);
      expect(wall['height'], 2698);
      expect(wall['windows'], [
        {'from_left': 1200, 'sill': 1050, 'width': 1000, 'height': 1100},
      ]);
      expect(wall['items'], [
        {'type': 'door', 'label': '', 'from_left': 2700, 'from_floor': null,
            'width': 800, 'height': 2100, 'out': null},
      ]);
    });

    test('pipes measured before stay; old doors give way to the photo\'s', () {
      final old = {
        'items': [
          {'type': 'gas', 'from_left': 2000, 'from_floor': 600},
          {'type': 'door', 'from_left': 10, 'width': 900},
        ],
      };
      final items = MeasureFlow.photoWall(photo, old)['items'] as List;
      expect(items.map((i) => (i as Map)['type']), ['door', 'gas']);
      expect((items.first as Map)['from_left'], 2700);
    });
  });
}
