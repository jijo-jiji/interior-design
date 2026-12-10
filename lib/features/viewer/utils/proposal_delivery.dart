import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../shared/config.dart';
import '../../../shared/platform/api_client.dart';
import '../models/scene_look.dart';

/// Handing the finished proposal to the client.
///
/// Both paths used to be dead ends: the WhatsApp button only copied a link to
/// the clipboard, and the signed PDF was shown as a URL the salesperson had no
/// way to open. This turns them into real handovers.
class ProposalDelivery {
  ProposalDelivery._();

  /// Message the client receives. Keep it short — it is read on a phone,
  /// usually while the consultant is still in the room.
  ///
  /// One message with one link: the client's own page (/c/…) has the 3D
  /// design, the price, the PDF and the AI pictures of their room together.
  /// [lang] is the client's language: `en` or `ms` (Bahasa Melayu).
  static String buildMessage({
    required String clientName,
    required String quoteId,
    required String total,
    required String styleName,
    required bool depositLocked,
    required bool isOfflineQueued,
    // The page with the pictures of the design, for an office too old to
    // give the client their own link.
    String? picturesUrl,
    // The client's own link from the office (/c/…), which opens without a
    // login; without it, the office's link by quote number.
    String? clientUrl,
    String lang = 'en',
    // The design's look (`scene`): a colour picked over the style's is said
    // too, so the message matches the 3D, the picture and the PDF.
    Object? scene,
  }) {
    final ms = lang == 'ms';
    final name = clientName.trim();
    final colour = SceneLook.colourName(scene, lang: lang);
    final greeting = ms
        ? (name.isEmpty ? 'Hai!' : 'Hai $name!')
        : (name.isEmpty ? 'Hi!' : 'Hi $name!');
    final status = depositLocked
        ? (ms
            ? 'Slot pembinaan anda sudah dikunci dengan deposit keutamaan RM250.'
            : 'Your build slot is locked in with the RM250 priority deposit.')
        : (ms
            ? 'Sebut harga ini sah selama 30 hari.'
            : 'This estimate holds for 30 days.');

    final buffer = StringBuffer()
      ..writeln(ms
          ? '$greeting Ini reka bentuk dapur $styleName anda${colour == null ? '' : ', dalam warna $colour'}.'
          : '$greeting Here is your $styleName kitchen design${colour == null ? '' : ', in $colour'}.')
      ..writeln()
      ..writeln(ms
          ? 'Sebut harga $quoteId — RM$total termasuk SST'
          : 'Quote $quoteId — RM$total incl. SST')
      ..writeln(status);

    // An offline draft has no server record yet, so sending a portal link that
    // 404s would look worse than sending none.
    if (!isOfflineQueued) {
      if (clientUrl != null) {
        buffer
          ..writeln()
          ..writeln(ms
              ? 'Lihat dalam 3D, dengan harga dan gambar: $clientUrl'
              : 'View it in 3D, with the price and pictures: $clientUrl');
      } else {
        buffer
          ..writeln()
          ..writeln(ms
              ? 'Lihat dalam 3D: ${AppConfig.portalUrl(quoteId)}'
              : 'View it in 3D: ${AppConfig.portalUrl(quoteId)}');
        if (picturesUrl != null) {
          buffer
            ..writeln()
            ..writeln(ms ? 'Lihat gambarnya: $picturesUrl' : 'See pictures of it: $picturesUrl');
        }
      }
    }

    return buffer.toString().trim();
  }

  /// The message for a client who has AI pictures and no quote yet: one link,
  /// their pictures. Once the quote is sent, its own link is sent instead.
  static String picturesMessage({
    required String clientName,
    required String url,
    String lang = 'en',
  }) {
    final name = clientName.trim();
    return lang == 'ms'
        ? '${name.isEmpty ? 'Hai!' : 'Hai $name!'} Ini gambaran dapur anda dengan kabinet baharu: $url'
        : '${name.isEmpty ? 'Hi!' : 'Hi $name!'} Here is how your kitchen could look with the new cabinets: $url';
  }

  /// The number as WhatsApp wants it: digits only, with the country code.
  /// A Malaysian number typed the local way (012-345 6789) gets 60 in place
  /// of its leading 0, as the visualizer does (`waNumber`); WhatsApp can't
  /// open a chat without the country code. Too short to be a number: empty.
  static String whatsAppNumber(String phone) {
    var digits = phone.replaceAll(RegExp(r'[^\d]'), '');
    if (digits.startsWith('00')) {
      digits = digits.substring(2); // 0060…: the international prefix
    } else if (digits.startsWith('0')) {
      digits = '60${digits.substring(1)}';
    }
    return digits.length >= 8 ? digits : '';
  }

  /// Opens WhatsApp with the message ready to send.
  ///
  /// The `whatsapp://` scheme is tried first so the installed app is used
  /// directly; a bare https://wa.me link resolves to whatever browser is
  /// registered when WhatsApp is absent, which is not the same thing.
  static Future<WhatsAppResult> sendViaWhatsApp({
    required String phone,
    required String message,
  }) async {
    final digits = whatsAppNumber(phone);
    final encoded = Uri.encodeComponent(message);
    final phoneParam = digits.isEmpty ? '' : 'phone=$digits&';

    final appUri = Uri.parse('whatsapp://send?${phoneParam}text=$encoded');
    // In a browser the app scheme can't be checked; wa.me hands off to the
    // app on a phone or to WhatsApp Web on a laptop.
    if (!kIsWeb && await _tryLaunch(appUri)) {
      // Without a number WhatsApp opens on its contact picker.
      return digits.isEmpty
          ? WhatsAppResult.openedWithoutNumber
          : WhatsAppResult.opened;
    }

    // wa.me works in a browser and offers to hand off to WhatsApp Web.
    final webUri = digits.isEmpty
        ? Uri.parse('https://wa.me/?text=$encoded')
        : Uri.parse('https://wa.me/$digits?text=$encoded');
    if (await _tryLaunch(webUri)) {
      return WhatsAppResult.openedInBrowser;
    }

    await Clipboard.setData(ClipboardData(text: '$message\n\n$webUri'));
    return WhatsAppResult.copiedToClipboard;
  }

  static Future<bool> _tryLaunch(Uri uri) async {
    try {
      if (!await canLaunchUrl(uri)) return false;
      return await launchUrl(uri, mode: LaunchMode.externalApplication);
    } on PlatformException {
      return false;
    }
  }

  /// Downloads the signed proposal so it can be previewed, shared or printed.
  /// Throws [ProposalUnavailable] with a message fit to show the salesperson.
  /// Works on Android and in a browser (no files involved).
  static Future<Uint8List> downloadProposalPdf(String quoteId) async {
    // With the app's login, like every request to the office.
    final response = await ApiClient.getBytes(Uri.parse(AppConfig.pdfEndpoint(quoteId)));
    if (response == null) {
      throw const ProposalUnavailable(
        'Cannot reach the studio. Reconnect and try again.',
      );
    }
    if (response.statusCode == 401) {
      throw const ProposalUnavailable('Log in to the office first.');
    }
    if (response.statusCode == 404) {
      throw const ProposalUnavailable(
        'The studio has not generated this proposal yet.',
      );
    }
    if (response.statusCode != 200) {
      throw ProposalUnavailable(
        'The studio returned an error (${response.statusCode}).',
      );
    }
    return response.bytes ?? Uint8List(0);
  }

  /// In a browser, the browser's own PDF viewer (new tab) prints and saves.
  static Future<bool> openProposalInBrowser(String quoteId) =>
      _tryLaunchWeb(Uri.parse(AppConfig.pdfEndpoint(quoteId)));

  /// Opens a page (the client's pictures, say) in the browser, where it can
  /// be looked at, saved or shared.
  static Future<bool> openPage(String url) => _tryLaunchWeb(Uri.parse(url));

  static Future<bool> _tryLaunchWeb(Uri uri) async {
    try {
      return await launchUrl(uri, webOnlyWindowName: '_blank');
    } on PlatformException {
      return false;
    }
  }
}

enum WhatsAppResult {
  /// WhatsApp opened on the client's chat.
  opened,

  /// WhatsApp opened, but the consultant must pick the contact (no number).
  openedWithoutNumber,

  /// WhatsApp is not installed — wa.me opened in a browser instead.
  openedInBrowser,

  /// Nothing could handle the link — the message is on the clipboard.
  copiedToClipboard,
}

class ProposalUnavailable implements Exception {
  final String message;
  const ProposalUnavailable(this.message);

  @override
  String toString() => message;
}
