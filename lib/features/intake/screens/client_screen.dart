import 'package:flutter/material.dart';

import '../../../shared/config.dart';
import '../../../shared/labels.dart';
import '../../../shared/money.dart';
import '../../../shared/platform/api_client.dart';
import '../../../shared/project_status.dart';
import '../../../shared/sales_config.dart';
import '../../../shared/theme.dart';
import '../../viewer/models/cpq_engine.dart';
import '../../viewer/models/scene_look.dart';
import '../../viewer/utils/proposal_delivery.dart';

/// One part of a client's page, with what is done of it (null: not yet).
enum ClientPart { picture, measure, design, quote, send }

/// What each part of a client has, from their row of the client list. Null
/// for a part not done yet.
@visibleForTesting
Map<ClientPart, String?> clientParts(Map<String, dynamic> client) {
  final fileOnly = client['file_only'] == true;
  final status = ProjectStatus.of(client);
  final pictures = client['ai_pictures'] is int ? client['ai_pictures'] as int : 0;
  final cabinets = ((client['placed_cabinets'] as List?) ?? const [])
      .where((c) => c is! Map || c['kind'] != 'filler')
      .length;
  final style = client['style_archetype'] as String? ?? 'japandi';
  final total = (client['total_price'] as num? ?? 0).toDouble();
  final wall = client['wall'] is Map ? client['wall'] as Map : const {};
  final width = wall['width_mm'] is num ? (wall['width_mm'] as num).round() : null;
  final back = wall['shape'] == 'lShape' && wall['return_mm'] is num
      ? (wall['return_mm'] as num).round()
      : 0;
  final quoted = !fileOnly && status != ProjectStatus.draft;
  return {
    ClientPart.picture: pictures == 0
        ? null
        : [
            pictures == 1 ? '1 picture' : '$pictures pictures',
            if (client['picture_kind'] == 'design') 'Design picture',
            if (client['picture_kind'] == 'look') 'Look picture',
            if (client['design_changed'] == true)
              'the design changed since'
            else if (client['look_changed'] == true)
              'the look changed since',
          ].join(' · '),
    ClientPart.measure: fileOnly
        ? (client['measured'] == true ? 'Walls measured' : null)
        : 'Walls measured${width == null ? '' : back > 0 ? ' · $width + $back mm, L-shape' : ' · $width mm'}',
    ClientPart.design: fileOnly
        ? null
        : [
            CPQEngine.styleNames[style] ?? style,
            if (SceneLook.colourName(client['scene']) case final colour?) colour,
            cabinetCountLabel(cabinets),
          ].join(' · '),
    ClientPart.quote: !quoted
        ? null
        : [
            'Quote ${client['quote_id'] ?? ''}',
            if (total > 0) formatMoney(total),
            if (status == ProjectStatus.deposit) 'deposit paid',
          ].join(' · '),
    ClientPart.send: switch (_sendKind(client)) {
      _Send.quote => 'The design, price and pictures, in one link',
      _Send.pictures => 'The pictures, in one link',
      _Send.nothing => null,
    },
  };
}

enum _Send { quote, pictures, nothing }

/// What the Picture part offers: a first picture, one that follows the design
/// (it is newer than the picture, or there is only a Look picture), one in the
/// new look, or the pictures there are.
String _pictureAction(Map<String, dynamic> client, bool hasPicture) {
  if (!hasPicture) return 'Make a picture';
  final followable = client['has_plan'] == true;
  if (followable && (client['design_changed'] == true || client['picture_kind'] == 'look')) {
    return 'Make one that follows the design';
  }
  if (client['look_changed'] == true) return 'Make one in the new look';
  return 'See or make pictures';
}

/// A quote made but not at the office yet (offline): its link doesn't work
/// until it is sent, so Send waits for it.
bool _quoteWaiting(Map<String, dynamic> client) =>
    client['file_only'] != true &&
    ProjectStatus.of(client) != ProjectStatus.draft &&
    client['is_offline_draft'] == true;

/// What one message can send now: the quote's link (with the design, price
/// and pictures), the pictures' link, or nothing yet.
_Send _sendKind(Map<String, dynamic> client) {
  final status = ProjectStatus.of(client);
  final unsent = client['is_offline_draft'] == true;
  if (client['file_only'] != true &&
      status != ProjectStatus.draft &&
      !unsent &&
      client['client_url'] is String) {
    return _Send.quote;
  }
  final pictures = client['ai_pictures'] is int ? client['ai_pictures'] as int : 0;
  final id = client['client_id'];
  if (pictures > 0 && id is String && id.isNotEmpty) return _Send.pictures;
  return _Send.nothing;
}

/// A client's page: their Picture, Measure, Design, Quote and Send, each with
/// what is done, opened in any order. Picture first (the hook) or measure
/// first: the same client, one file.
class ClientScreen extends StatefulWidget {
  const ClientScreen({
    super.key,
    required this.client,
    required this.reload,
    required this.onPicture,
    required this.onMeasure,
    required this.onDesign,
  });

  /// The client's row of the client list.
  final Map<String, dynamic> client;

  /// The client's row again, after a part changed it (null: not found).
  final Future<Map<String, dynamic>?> Function(Map<String, dynamic> client) reload;

  /// The AI picture of their room.
  final Future<void> Function(Map<String, dynamic> client) onPicture;

  /// Measuring step by step (a sent quote keeps its sizes: null).
  final Future<void> Function(Map<String, dynamic> client)? Function(Map<String, dynamic> client)
      onMeasure;

  /// The 3D design, where the look is chosen and the quote made.
  final Future<void> Function(Map<String, dynamic> client) onDesign;

  static Future<void> open(BuildContext context, ClientScreen screen) =>
      Navigator.of(context).push(MaterialPageRoute(builder: (_) => screen));

  @override
  State<ClientScreen> createState() => _ClientScreenState();
}

class _ClientScreenState extends State<ClientScreen> {
  late Map<String, dynamic> _client = widget.client;
  bool _busy = false;
  late String _lang = _client['client_lang'] == 'ms' ? 'ms' : 'en';

  Future<void> _run(Future<void> Function(Map<String, dynamic>) part) async {
    if (_busy) return;
    setState(() => _busy = true);
    try {
      await part(_client);
      final fresh = await widget.reload(_client);
      if (fresh != null && mounted) {
        setState(() {
          _client = fresh;
          _lang = fresh['client_lang'] == 'ms' ? 'ms' : 'en';
        });
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _say(String text) => ScaffoldMessenger.of(context)
      .showSnackBar(SnackBar(content: Text(text), duration: const Duration(seconds: 5)));

  /// The client's language, kept in their file (their link opens in it too).
  /// The parts opened after (measuring, the design) carry it on.
  /// Saved to the file first: offline, it stays as it was (and says so), or the
  /// next reload of the client would quietly switch it back.
  Future<void> _setLang(String lang) async {
    final before = _lang;
    setState(() {
      _lang = lang;
      _client = {..._client, 'client_lang': lang};
    });
    final id = _client['client_id'];
    if (id is! String || id.isEmpty) return;
    final reply = await ApiClient.patchJson(
        Uri.parse('${AppConfig.backendBaseUrl}/api/visualize/projects/${Uri.encodeComponent(id)}'),
        {'lang': lang});
    if (reply != null && reply.ok) return;
    if (!mounted) return;
    setState(() {
      _lang = before;
      _client = {..._client, 'client_lang': before};
    });
    _say("Couldn't save the client's language. Try again when you're online.");
  }

  /// One WhatsApp message with one link: the quote's, or the pictures' when
  /// there is no quote yet.
  Future<void> _send() async {
    final name = _client['client_name'] as String? ?? '';
    final String message;
    switch (_sendKind(_client)) {
      case _Send.quote:
        final style = _client['style_archetype'] as String? ?? 'japandi';
        message = ProposalDelivery.buildMessage(
          clientName: name,
          quoteId: _client['quote_id'] as String? ?? '',
          total: formatMoney((_client['total_price'] as num? ?? 0).toDouble())
              .replaceFirst('${SalesConfig.currency} ', ''),
          styleName: CPQEngine.styleNames[style] ?? style,
          depositLocked: ProjectStatus.of(_client) == ProjectStatus.deposit,
          isOfflineQueued: false,
          clientUrl: AppConfig.absolute(_client['client_url'] as String),
          lang: _lang,
          scene: _client['scene'],
        );
      case _Send.pictures:
        final id = _client['client_id'] as String;
        final reply = await ApiClient.postJson(
            Uri.parse('${AppConfig.backendBaseUrl}/api/visualize/projects/${Uri.encodeComponent(id)}/share'),
            const {});
        final json = reply != null && reply.ok ? reply.json : null;
        final url = json is Map ? json['share_url'] : null;
        if (url is! String) {
          if (mounted) _say("Couldn't make the client's link. Try again when you're online.");
          return;
        }
        message = ProposalDelivery.picturesMessage(
            clientName: name, url: AppConfig.absolute(url), lang: _lang);
      case _Send.nothing:
        return;
    }
    final result = await ProposalDelivery.sendViaWhatsApp(
        phone: _client['client_phone'] as String? ?? '', message: message);
    if (!mounted) return;
    _say(switch (result) {
      WhatsAppResult.opened => 'Opening WhatsApp…',
      WhatsAppResult.openedWithoutNumber => 'No phone number saved. Pick the contact in WhatsApp.',
      WhatsAppResult.openedInBrowser => 'Opening WhatsApp in the browser…',
      WhatsAppResult.copiedToClipboard =>
        "Couldn't open WhatsApp. The message is copied: paste it in a chat.",
    });
  }

  @override
  Widget build(BuildContext context) {
    final parts = clientParts(_client);
    final name = (_client['client_name'] as String? ?? '').trim();
    final phone = (_client['client_phone'] as String? ?? '').trim();
    final fileOnly = _client['file_only'] == true;
    final measure = widget.onMeasure(_client);
    final status = ProjectStatus.of(_client);
    final canSend = _sendKind(_client) != _Send.nothing;

    return Scaffold(
      backgroundColor: AppTheme.bg,
      appBar: AppBar(
        title: Text(name.isEmpty ? 'Unnamed client' : name),
        bottom: _busy
            ? const PreferredSize(
                preferredSize: Size.fromHeight(2),
                child: LinearProgressIndicator(minHeight: 2, color: AppTheme.accent))
            : null,
      ),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
        children: [
          if (phone.isNotEmpty)
            Padding(
              padding: const EdgeInsets.fromLTRB(4, 0, 4, 12),
              child: Text(phone,
                  style: context.textTheme.bodyMedium
                      ?.copyWith(color: context.colors.onSurfaceVariant)),
            ),
          _PartCard(
            key: const Key('part-picture'),
            icon: Icons.auto_awesome_outlined,
            title: 'Picture',
            done: parts[ClientPart.picture],
            hint: _client['has_plan'] == true
                ? 'Their own kitchen with the new cabinets. A Design picture follows what was measured.'
                : 'Their own kitchen in the new look. Measure first for a picture that follows the walls.',
            action: _pictureAction(_client, parts[ClientPart.picture] != null),
            onTap: _busy ? null : () => _run(widget.onPicture),
          ),
          _PartCard(
            key: const Key('part-measure'),
            icon: Icons.straighten_rounded,
            title: 'Measure',
            done: parts[ClientPart.measure],
            hint: measure == null
                ? 'The deposit is paid: the sizes stay as they are.'
                : status == ProjectStatus.quote
                    ? 'The quote is sent. Found a wrong size? Measure again to revise it.'
                    : 'Each wall step by step: windows, pipes, sockets and doors.',
            action: measure == null
                ? null
                : parts[ClientPart.measure] == null
                    ? 'Measure now'
                    : 'Measure again',
            onTap: _busy || measure == null ? null : () => _run(measure),
          ),
          _PartCard(
            key: const Key('part-design'),
            icon: Icons.view_in_ar_outlined,
            title: 'Design',
            done: parts[ClientPart.design],
            hint: fileOnly
                ? 'Measure first: the 3D design is laid out from the walls.'
                : 'The cabinets in 3D, and their look.',
            action: fileOnly ? null : 'Open the 3D design',
            onTap: _busy || fileOnly ? null : () => _run(widget.onDesign),
          ),
          _PartCard(
            key: const Key('part-quote'),
            icon: Icons.request_quote_outlined,
            title: 'Quote',
            done: parts[ClientPart.quote],
            hint: fileOnly
                ? 'Comes with the design.'
                : status == ProjectStatus.draft
                    ? 'In the 3D design, tap Quote.'
                    : 'The price and the proposal PDF.',
            action: fileOnly ? null : (status == ProjectStatus.draft ? 'Make the quote' : 'Open the quote'),
            onTap: _busy || fileOnly ? null : () => _run(widget.onDesign),
          ),
          _PartCard(
            key: const Key('part-send'),
            icon: Icons.send_outlined,
            title: 'Send',
            done: parts[ClientPart.send],
            hint: canSend
                ? 'One WhatsApp message with one link.'
                : _quoteWaiting(_client)
                    ? "The quote is still on this phone. When you're online, tap \"to send\" at the top of the home screen."
                    : 'Make a picture or a quote first.',
            action: canSend ? 'Send to WhatsApp' : null,
            onTap: _busy || !canSend ? null : _send,
            footer: canSend
                ? Wrap(
                    spacing: 8,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      Text('Message in',
                          style: context.textTheme.bodySmall
                              ?.copyWith(color: context.colors.onSurfaceVariant)),
                      ChoiceChip(
                        key: const Key('client-lang-en'),
                        label: const Text('English'),
                        selected: _lang == 'en',
                        onSelected: (_) => _setLang('en'),
                      ),
                      ChoiceChip(
                        key: const Key('client-lang-ms'),
                        label: const Text('Bahasa Melayu'),
                        selected: _lang == 'ms',
                        onSelected: (_) => _setLang('ms'),
                      ),
                    ],
                  )
                : null,
          ),
        ],
      ),
    );
  }
}

/// One part: its name, what is done ("2 pictures") or "Not yet", a line on
/// what it is, and what tapping does.
class _PartCard extends StatelessWidget {
  const _PartCard({
    super.key,
    required this.icon,
    required this.title,
    required this.done,
    required this.hint,
    required this.action,
    required this.onTap,
    this.footer,
  });

  final IconData icon;
  final String title;
  final String? done;
  final String hint;
  final String? action;
  final VoidCallback? onTap;
  final Widget? footer;

  @override
  Widget build(BuildContext context) {
    final isDone = done != null;
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Semantics(
        button: onTap != null,
        child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(14),
          child: Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: AppTheme.surface,
              borderRadius: BorderRadius.circular(14),
              border: Border.all(color: AppTheme.border, width: 1.1),
            ),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  padding: const EdgeInsets.all(9),
                  decoration: BoxDecoration(
                    color: (isDone ? AppTheme.success : AppTheme.textSecondary)
                        .withValues(alpha: 0.12),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Icon(isDone ? Icons.check_rounded : icon,
                      size: 22, color: isDone ? AppTheme.success : AppTheme.textSecondary),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(title,
                          style: context.textTheme.titleSmall
                              ?.copyWith(color: context.colors.onSurface)),
                      const SizedBox(height: 2),
                      Text(done ?? 'Not yet',
                          style: context.textTheme.bodyMedium?.copyWith(
                              color: isDone ? AppTheme.success : context.colors.onSurfaceVariant,
                              fontWeight: isDone ? FontWeight.w700 : null)),
                      const SizedBox(height: 4),
                      Text(hint,
                          style: context.textTheme.bodySmall
                              ?.copyWith(color: context.colors.onSurfaceVariant)),
                      if (footer != null) ...[const SizedBox(height: 8), footer!],
                      if (action != null) ...[
                        const SizedBox(height: 6),
                        Text(action!,
                            style: context.textTheme.labelLarge
                                ?.copyWith(color: context.colors.primary)),
                      ],
                    ],
                  ),
                ),
                if (onTap != null)
                  const Icon(Icons.chevron_right_rounded, color: AppTheme.accent),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
