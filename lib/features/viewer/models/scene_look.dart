import 'dart:convert';

/// How the design is dressed in the 3D view and in its pictures: the style of
/// the doors, the backsplash, the decor, the room around the kitchen and the
/// light. Presentation only: none of it changes the price.
class SceneLook {
  const SceneLook({
    this.doors = 'slab',
    this.backsplash = 'subway',
    this.decor = true,
    this.room = true,
    this.mood = 'day',
    this.colour,
    this.handles,
  });

  /// `slab` (flat), `shaker` (framed, recessed panel) or `raised`.
  final String doors;

  /// `none`, `subway` or `hex`.
  final String backsplash;

  /// Plates, jars, plants and the like on the worktop. Never part of the quote.
  final bool decor;

  /// The room around the kitchen: side walls, ceiling with downlights, skirting
  /// and a floor. Never part of the quote.
  final bool room;

  /// `day` or `evening` (warm, with the under-cabinet lights on).
  final String mood;

  /// The cabinets' colour, in the AI picture page's words (`white_matte`,
  /// `navy`…); null: the style's own. Picked for a picture first, it carries
  /// into the design, so the 3D and the picture show the same kitchen.
  final String? colour;

  /// The handles, in the picture page's words (`brushed_brass`, `none`…);
  /// null: the style's own.
  final String? handles;

  static const doorOptions = {
    'slab': 'Flat',
    'shaker': 'Shaker',
    'raised': 'Raised panel',
  };
  static const backsplashOptions = {
    'none': 'None',
    'subway': 'Subway tile',
    'hex': 'Hexagon tile',
  };
  static const moodOptions = {'day': 'Day', 'evening': 'Evening'};

  /// The same choices as the AI picture page, so a look picked there shows
  /// in 3D as it is.
  static const colourOptions = {
    'white_matte': 'Pure white',
    'sage_green': 'Sage green',
    'navy': 'Navy blue',
    'light_oak': 'Light oak',
    'walnut': 'Walnut',
    'charcoal': 'Charcoal',
  };
  /// The colours' names in Bahasa Melayu, as on the AI picture page.
  static const colourNamesMs = {
    'white_matte': 'Putih bersih',
    'sage_green': 'Hijau sage',
    'navy': 'Biru navy',
    'light_oak': 'Oak cerah',
    'walnut': 'Walnut',
    'charcoal': 'Kelabu arang',
  };

  /// The name of the colour picked in a saved design's look ([scene]: its
  /// `scene`), in English or Bahasa Melayu ([lang] `ms`); null when the
  /// cabinets are the style's own colour. Said beside the style's name, or the
  /// client read "Japandi Natural" next to a navy kitchen.
  static String? colourName(Object? scene, {String lang = 'en'}) {
    final key = scene is Map ? scene['colour'] : null;
    return (lang == 'ms' ? colourNamesMs : colourOptions)[key];
  }

  static const handleOptions = {
    'brushed_brass': 'Brushed brass',
    'matte_black': 'Matte black',
    'stainless': 'Stainless',
    'none': 'Handleless',
  };

  /// Reads a saved design's `scene`, using the defaults for anything missing
  /// or not recognised (an older design, or a newer app's value).
  factory SceneLook.fromJson(Object? json) {
    if (json is! Map) return const SceneLook();
    String pick(String key, Map<String, String> options, String fallback) {
      final value = json[key];
      return value is String && options.containsKey(value) ? value : fallback;
    }

    return SceneLook(
      doors: pick('doors', doorOptions, 'slab'),
      backsplash: pick('backsplash', backsplashOptions, 'subway'),
      decor: json['decor'] is bool ? json['decor'] as bool : true,
      room: json['room'] is bool ? json['room'] as bool : true,
      mood: pick('mood', moodOptions, 'day'),
      colour: colourOptions.containsKey(json['colour'])
          ? json['colour'] as String
          : null,
      handles: handleOptions.containsKey(json['handles'])
          ? json['handles'] as String
          : null,
    );
  }

  Map<String, dynamic> toJson() => {
        'doors': doors,
        'backsplash': backsplash,
        'decor': decor,
        'room': room,
        'mood': mood,
        if (colour != null) 'colour': colour,
        if (handles != null) 'handles': handles,
      };

  SceneLook copyWith({
    String? doors,
    String? backsplash,
    bool? decor,
    bool? room,
    String? mood,
    String? Function()? colour,
    String? Function()? handles,
  }) =>
      SceneLook(
        doors: doors ?? this.doors,
        backsplash: backsplash ?? this.backsplash,
        decor: decor ?? this.decor,
        room: room ?? this.room,
        mood: mood ?? this.mood,
        colour: colour == null ? this.colour : colour(),
        handles: handles == null ? this.handles : handles(),
      );

  /// The calls that put this look on the 3D page, in the order it needs
  /// (the doors first: they rebuild every cabinet).
  List<String> get javaScript => [
        "setDoorStyle('$doors')",
        "setBacksplash('$backsplash')",
        'setDecor($decor)',
        'setRoom($room)',
        "setMood('$mood')",
        'setCabinetLook(${jsonEncode(colour)}, ${jsonEncode(handles)})',
      ];

  @override
  bool operator ==(Object other) =>
      other is SceneLook &&
      other.doors == doors &&
      other.backsplash == backsplash &&
      other.decor == decor &&
      other.room == room &&
      other.mood == mood &&
      other.colour == colour &&
      other.handles == handles;

  @override
  int get hashCode =>
      Object.hash(doors, backsplash, decor, room, mood, colour, handles);
}
