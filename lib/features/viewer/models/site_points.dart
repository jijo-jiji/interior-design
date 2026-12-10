/// What the salesperson notes on the client's wall besides doors and windows:
/// pipes, the gas point, sockets, the hood's vent hole, a water heater. Each
/// is a point on the main wall (`wall` 0) or an L-shape's return wall (1), at
/// its centre, in mm from that wall's left end and up from the floor, so the 3D view, the office and the AI picture know
/// where they are.
///
/// They don't change the price, and nothing is blocked by them: they're kept
/// beside the doors and windows (`obstacles`), not among them. The sample
/// layouts lean towards them (the hob by the gas point, the sink by the drain
/// when there's no window: see `KitchenRoom.gasMm`). The kinds are the same words
/// the visualizer's old measure page used, so its measurements read the same.
class SitePointKind {
  const SitePointKind(this.key, this.name, this.fromFloorMm);

  /// The saved word, e.g. `gas`.
  final String key;

  /// "Gas point".
  final String name;

  /// Where one usually is, up from the floor (mm), for a new one.
  final double fromFloorMm;
}

class SitePoints {
  SitePoints._();

  static const kinds = [
    SitePointKind('drain', 'Drain pipe', 300),
    SitePointKind('pipe', 'Water pipe', 500),
    SitePointKind('gas', 'Gas point', 600),
    SitePointKind('socket', 'Socket', 1100),
    SitePointKind('switch', 'Switch', 1200),
    SitePointKind('hood_vent', 'Hood vent hole', 2100),
    SitePointKind('water_heater', 'Water heater', 1800),
  ];

  static SitePointKind? kindOf(String? key) {
    for (final k in kinds) {
      if (k.key == key) return k;
    }
    return null;
  }

  static String nameOf(Map<String, dynamic> p) =>
      kindOf(p['kind'] as String?)?.name ?? 'Point';

  /// "Gas point · 600 from the left, 1400 up".
  static String detailOf(Map<String, dynamic> p) =>
      '${nameOf(p)} · ${_mm(p['from_left_mm'])} mm from the left corner, '
      '${_mm(p['from_floor_mm'])} mm up from the floor';

  /// A new point of [kind] at [fromLeftMm] (where the wall was tapped, or its
  /// middle), at the usual height, inside a wall [widthMm] × [heightMm].
  static Map<String, dynamic> make(String kind, double fromLeftMm,
      {required double widthMm, required double heightMm}) {
    final k = kindOf(kind)!;
    return {
      'kind': kind,
      'wall': 0,
      'from_left_mm': fromLeftMm.clamp(0, widthMm).roundToDouble(),
      'from_floor_mm': k.fromFloorMm.clamp(0, heightMm).roundToDouble(),
    };
  }

  /// The points as saved: known kinds only, sizes kept inside the wall.
  static List<Map<String, dynamic>> read(Object? raw,
      {double widthMm = 20000, double heightMm = 20000}) {
    if (raw is! List) return [];
    return [
      for (final p in raw)
        if (p is Map && kindOf(p['kind'] as String?) != null)
          {
            'kind': p['kind'] as String,
            // An L-shape's return wall keeps its own: moving it to the main
            // wall put it in the wrong place.
            'wall': p['wall'] == 1 ? 1 : 0,
            'from_left_mm': _num(p['from_left_mm']).clamp(0, widthMm).toDouble(),
            'from_floor_mm': _num(p['from_floor_mm']).clamp(0, heightMm).toDouble(),
          },
    ];
  }

  static double _num(Object? v) => v is num ? v.toDouble() : double.tryParse('$v') ?? 0;
  static String _mm(Object? v) => _num(v).round().toString();
}
