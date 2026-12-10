import 'package:flutter_test/flutter_test.dart';
import 'package:static_trace/features/intake/screens/client_screen.dart';
import 'package:static_trace/features/viewer/models/scene_look.dart';
import 'package:static_trace/features/viewer/utils/proposal_delivery.dart';

// A colour picked over the style's (on the Look sheet, or carried from the AI
// picture) is named beside the style, or the client read "Japandi Natural"
// next to a navy kitchen.
void main() {
  String message({Object? scene, String lang = 'en'}) => ProposalDelivery.buildMessage(
        clientName: 'Puan Siti',
        quoteId: 'QT-1',
        total: '6,782',
        styleName: 'Japandi Natural',
        depositLocked: false,
        isOfflineQueued: false,
        clientUrl: 'https://x/c/abc',
        lang: lang,
        scene: scene,
      );

  test('the message names the colour, in the client\'s language', () {
    expect(message(scene: {'colour': 'navy'}).split('\n').first,
        'Hi Puan Siti! Here is your Japandi Natural kitchen design, in Navy blue.');
    expect(message(scene: {'colour': 'navy'}, lang: 'ms').split('\n').first,
        'Hai Puan Siti! Ini reka bentuk dapur Japandi Natural anda, dalam warna Biru navy.');
  });

  test("the style's own colour: the message is as before", () {
    for (final scene in [null, const <String, Object>{}, {'colour': 'tartan'}, {'handles': 'matte_black'}]) {
      expect(message(scene: scene).split('\n').first, 'Hi Puan Siti! Here is your Japandi Natural kitchen design.');
    }
  });

  test('every colour has a name in both languages', () {
    expect(SceneLook.colourNamesMs.keys, SceneLook.colourOptions.keys);
  });

  test("the client's page names the colour beside the style", () {
    final parts = clientParts({
      'quote_id': 'QT-1', 'status': 'quote', 'style_archetype': 'japandi',
      'scene': {'colour': 'navy', 'handles': 'matte_black'},
      'placed_cabinets': [{'kind': 'base'}, {'kind': 'base'}],
    });
    expect(parts[ClientPart.design], 'Japandi Natural · Navy blue · 2 cabinets');
  });
}
