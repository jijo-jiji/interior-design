import 'dart:async';
import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:image_picker/image_picker.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../../shared/config.dart';
import '../../../shared/labels.dart';
import '../../../shared/money.dart';
import '../../../shared/platform/api_client.dart';
import '../../../shared/project_status.dart';
import '../../../shared/sales_config.dart';
import '../../../shared/theme.dart';
import '../../catalog/catalog_repository.dart';
import '../../viewer/models/cpq_engine.dart';
import '../../viewer/models/scene_look.dart';
import '../../viewer/utils/offline_store.dart';
import '../../viewer/utils/proposal_delivery.dart';
import '../../visualize/ai_picture_screen.dart';
import '../../visualize/measure_flow.dart';
import '../follow_up.dart';
import '../providers/consultation_provider.dart';
import 'client_screen.dart';
import '../../../shared/widgets/static_trace_logo.dart';

/// Home screen.
/// - New client: enter the client's name, then choose how to measure the
///   room (step by step, a photo of the wall that then goes on step by step,
///   or a floor plan).
/// - Clients: every saved design, quote and order, on this phone and from
///   the office, to search and reopen in 3D.
class IntakeHubScreen extends ConsumerStatefulWidget {
  const IntakeHubScreen({super.key});

  @override
  ConsumerState<IntakeHubScreen> createState() => _IntakeHubScreenState();
}

enum _Filter { all, goAhead, draft, quote, deposit, unsent }

class _IntakeHubScreenState extends ConsumerState<IntakeHubScreen> {
  int _tab = 0; // 0 = New client, 1 = Clients
  bool _isPickingFile = false;

  bool _isLoading = false;
  List<Map<String, dynamic>> _projects = [];
  String _search = '';
  _Filter _filter = _Filter.all;
  int _waitingToSend = 0;

  final _searchField = TextEditingController();

  /// Opened from the front page at a client (`?client=<file id>`), or at
  /// the list (`?clients=1`); only the first load follows it.
  String? _openAtClient;

  @override
  void initState() {
    super.initState();
    final query = kIsWeb ? Uri.base.queryParameters : const <String, String>{};
    _openAtClient = query['client'];
    if (query['clients'] == '1' || _openAtClient != null) _tab = 1;
    _fetchProjects();
  }

  @override
  void dispose() {
    _searchField.dispose();
    super.dispose();
  }

  /// The client the front page asked for: their page opens.
  void _openAskedClient() {
    final id = _openAtClient;
    _openAtClient = null;
    if (id == null) return;
    final found = _projects.where((p) => p['client_id'] == id).firstOrNull;
    if (found != null) _openClient(found);
  }

  /// The client's page: Picture, Measure, Design, Quote and Send, in any order.
  Future<void> _openClient(Map<String, dynamic> client) async {
    await ClientScreen.open(
      context,
      ClientScreen(
        client: client,
        reload: _reloadClient,
        onPicture: _pictureFor,
        // A sent quote can be measured again (it asks first); once the
        // deposit is paid the sizes stay as they are.
        onMeasure: (c) => c['file_only'] == true
            ? _designForFile
            : switch (ProjectStatus.of(c)) {
                ProjectStatus.draft => _measureClient,
                ProjectStatus.quote => _remeasureSentQuote,
                ProjectStatus.deposit => null,
              },
        onDesign: _openProject,
      ),
    );
    if (mounted) _fetchProjects();
  }

  /// The client's row after a part changed it: found by their file, else by
  /// their quote number.
  Future<Map<String, dynamic>?> _reloadClient(Map<String, dynamic> client) async {
    await _fetchProjects();
    final id = client['client_id'];
    final quote = client['quote_id'];
    return _projects
            .where((p) => id is String && p['client_id'] == id)
            .firstOrNull ??
        _projects.where((p) => quote is String && p['quote_id'] == quote).firstOrNull;
  }

  /// The client's AI picture. A design not sent yet gets its client file first.
  Future<void> _pictureFor(Map<String, dynamic> client) async {
    var id = client['client_id'];
    if (id is! String || id.isEmpty) {
      final quoteId = client['quote_id'] as String? ?? '';
      if (quoteId.isEmpty) return;
      id = await MeasureFlow.clientFile(quoteId, {
        for (final k in const ['client_name', 'client_phone', 'wall', 'obstacles',
            'placed_cabinets', 'style_archetype', 'benchtop_material', 'scene', 'site_points'])
          if (client[k] != null) k: client[k],
      });
      if (!mounted) return;
      if (id == null) {
        return MeasureFlow.say(context,
            "Couldn't reach the office. AI pictures need the internet.");
      }
    }
    await AiPictureScreen.open(context, id);
  }

  /// Who the new client is. When the name or phone is already in the list
  /// (the client called back), offers their page instead of a second file;
  /// null when that page was opened or the sheet was closed.
  Future<Consultation?> _askNewClient() async {
    final c = await showModalBottomSheet<Consultation>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => const _NewClientSheet(),
    );
    if (c == null || !mounted) return null;
    final found = sameClient(_projects, c.clientName, c.clientPhone);
    if (found == null) return c;
    final name = (found['client_name'] as String? ?? '').trim();
    final phone = (found['client_phone'] as String? ?? '').trim();
    final open = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Already a client'),
        content: Text('${[name, phone].where((s) => s.isNotEmpty).join(', ')}\n\n'
            'Open their page, or start a new client anyway?'),
        actions: [
          TextButton(
              key: const Key('new-client-anyway'),
              onPressed: () => Navigator.pop(context, false),
              child: const Text('New client anyway')),
          FilledButton(
              key: const Key('open-existing-client'),
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Open their page')),
        ],
      ),
    );
    if (!mounted || open == null) return null;
    if (!open) return c;
    await _openClient(found);
    return null;
  }

  /// "Quick picture": the client's name, then their room photo, a look and
  /// the picture, then their page, where measuring carries on.
  Future<void> _quickPicture() async {
    final c = await _askNewClient();
    if (c == null || !mounted) return;
    final clientId = await MeasureFlow.clientFile(c.quoteId, {
      'client_name': c.clientName,
      'client_phone': c.clientPhone,
    });
    if (!mounted) return;
    if (clientId == null) {
      return MeasureFlow.say(context, "Couldn't reach the office. AI pictures need the internet.");
    }
    await AiPictureScreen.open(context, clientId);
    if (!mounted) return;
    await _fetchProjects();
    if (!mounted) return;
    final found = _projects.where((p) => p['client_id'] == clientId).firstOrNull;
    if (found != null) await _openClient(found);
  }

  Future<void> _fetchProjects() async {
    setState(() => _isLoading = true);

    // Prices, sizes and tax come from the office; fetch the latest while the
    // list loads. A design already open keeps the version it started with.
    unawaited(CatalogRepository.sync());

    final local = await OfflineStore.getDrafts();
    final waiting = (await OfflineStore.pendingSync()).length;

    // Office server offline or unreachable: show what's on the device.
    var remote = <Map<String, dynamic>>[];
    final reply = await ApiClient.getJson(
        Uri.parse('${AppConfig.backendBaseUrl}/api/projects'));
    final list = reply != null && reply.ok ? reply.json : null;
    if (list is List) {
      remote = list.whereType<Map<String, dynamic>>().toList();
    }

    // Records on this phone first (newest work), then the office's.
    final merged = <Map<String, dynamic>>[
      ...local,
      ...remote.where((p) => !local.any((d) => d['quote_id'] == p['quote_id'])),
    ];

    // Every client file too: one list. A design gets its file's pictures and
    // language; a client with only pictures or measurements (no design yet)
    // is listed on their own.
    final filesReply = await ApiClient.getJson(
        Uri.parse('${AppConfig.backendBaseUrl}/api/visualize/projects'));
    final files = filesReply != null && filesReply.ok ? filesReply.json : null;
    if (files is List) {
      for (final file in files.whereType<Map<String, dynamic>>()) {
        final quoteId = file['quote_id'];
        final i = quoteId is String
            ? merged.indexWhere((p) => p['quote_id'] == quoteId)
            : -1;
        if (i >= 0) {
          merged[i] = {
            ...merged[i],
            'client_id': merged[i]['client_id'] ?? file['id'],
            'ai_pictures': merged[i]['ai_pictures'] ?? file['versions'],
            // The file has the latest: the client's page and the design both keep it there.
            'client_lang': file['lang'] ?? merged[i]['client_lang'],
            'measured': file['measured'] == true,
            'look_changed': file['look_changed'] == true,
            ..._pictureState(file),
          };
        } else {
          // No design yet, or one started but not on this phone: picked up
          // from their file (with its quote number, when it has one).
          merged.add(fileOnlyClient(file));
        }
      }
    }

    if (mounted) {
      setState(() {
        _projects = merged;
        _waitingToSend = waiting;
        _isLoading = false;
      });
      _openAskedClient();
    }
  }

  /// "See it in their room": the client's AI picture inside the app, following
  /// this quote's design and look. Back shows the new picture count here.
  Future<void> _openAiPicture(String clientId) async {
    await AiPictureScreen.open(context, clientId);
    if (mounted) _fetchProjects();
  }

  /// Logs out of the office (the browser's cookie too) and opens the login.
  /// Logs out. In a browser: the shared login page, as from the other parts (logging
  /// in again opens the front page). On a tablet: the app's own login screen.
  Future<void> _logOut() async {
    await ApiClient.postJson(Uri.parse(AppConfig.logoutEndpoint), const {});
    await ApiClient.setSession(null);
    if (kIsWeb) {
      await launchUrl(Uri.parse(AppConfig.sharedLoginUrl()), webOnlyWindowName: '_self');
      return;
    }
    if (mounted) context.go('/login');
  }

  Future<void> _sendWaiting() async {
    final waiting = _waitingToSend;
    final count = await OfflineStore.syncQueue(AppConfig.quoteEndpoint);
    if (!mounted) return;
    final String message;
    if (count > 0) {
      message = 'Sent $count ${count == 1 ? 'quote' : 'quotes'} to the office.';
    } else if (waiting == 0) {
      message = 'Everything is already sent.';
    } else {
      message = "Couldn't reach the office. Try again when you're online.";
    }
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(message)),
    );
    _fetchProjects();
  }

  /// Asks who the design is for, then starts the chosen way of measuring.
  Future<void> _startNewClient(Future<void> Function() measure) async {
    final consultation = await _askNewClient();
    if (consultation == null || !mounted) return;
    ref.read(consultationProvider.notifier).state = consultation;
    await measure();
    if (mounted) _fetchProjects();
  }

  Future<void> _openCamera() => context.push('/camera');

  /// A client with pictures or measurements and no design yet: their first
  /// design joins their file, measured step by step (what was measured
  /// already is there).
  Future<void> _designForFile(Map<String, dynamic> file) async {
    final started = file['quote_id'];
    final quoteId = started is String && started.isNotEmpty ? started : newQuoteId();
    final clientId = await MeasureFlow.clientFile(quoteId, {
      'client_name': file['client_name'] ?? '',
      'client_phone': file['client_phone'] ?? '',
      'client_id': file['client_id'],
      if (file['client_lang'] != null) 'client_lang': file['client_lang'],
    });
    if (!mounted) return;
    if (clientId == null) return _offline();
    await MeasureFlow.measureThenDesign(context, clientId, quoteId: quoteId, project: {
      'client_name': file['client_name'] ?? '',
      'client_phone': file['client_phone'] ?? '',
      if (file['client_lang'] != null) 'client_lang': file['client_lang'],
    });
    if (mounted) _fetchProjects();
  }

  /// "Step by step": the measure page in the app, for the client just named.
  /// Its measurements are kept in the client's file; Done opens the 3D design.
  Future<void> _measureStepByStep() async {
    final c = ref.read(consultationProvider);
    if (c == null) return;
    final clientId = await MeasureFlow.clientFile(c.quoteId, {
      'client_name': c.clientName,
      'client_phone': c.clientPhone,
    });
    if (!mounted) return;
    if (clientId == null) return _offline();
    await MeasureFlow.measureThenDesign(context, clientId, quoteId: c.quoteId);
  }

  /// A saved client measured (again) step by step. A design with cabinets
  /// gets them laid out again from the new sizes, so it asks first.
  Future<void> _measureClient(Map<String, dynamic> project) async {
    final quoteId = project['quote_id'] as String? ?? '';
    if (quoteId.isEmpty) return;
    final clientId = await MeasureFlow.clientFile(quoteId, {
      for (final k in const ['client_name', 'client_phone', 'wall', 'obstacles',
          'placed_cabinets', 'style_archetype', 'benchtop_material', 'scene', 'site_points'])
        if (project[k] != null) k: project[k],
    });
    if (!mounted) return;
    if (clientId == null) return _offline();
    await MeasureFlow.measureThenDesign(context, clientId, quoteId: quoteId, project: project);
    if (mounted) _fetchProjects();
  }

  /// A wrong size found after the quote went out. Measuring again changes
  /// nothing until the design is saved: then the quote, its PDF and the
  /// client's link show the new sizes and price.
  Future<void> _remeasureSentQuote(Map<String, dynamic> project) async {
    final go = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Revise the sent quote?'),
        content: const Text('Measure again, then save the design: the quote '
            "keeps its number, and its price, PDF and the client's link "
            'change to the new sizes. Send it to the client again after.\n\n'
            'Until you save, the sent quote stays as it is.'),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('Cancel')),
          FilledButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Measure again')),
        ],
      ),
    );
    if (go == true && mounted) await _measureClient(project);
  }

  void _offline() => MeasureFlow.say(context,
      "Couldn't reach the office to measure. Measuring step by step needs the internet.");

  Future<void> _pickFloorplanImage() async {
    if (_isPickingFile) return;
    setState(() => _isPickingFile = true);

    try {
      final file = await ImagePicker().pickImage(
        source: ImageSource.gallery,
        imageQuality: 95,
      );
      if (file != null && mounted) {
        await context.push('/floorplan', extra: file.path);
      }
    } catch (_) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text("Couldn't open that image. Try another one."),
            backgroundColor: AppTheme.danger,
          ),
        );
      }
    } finally {
      if (mounted) setState(() => _isPickingFile = false);
    }
  }

  Future<void> _openProject(Map<String, dynamic> project) async {
    final payload = {
      'wall': project['wall'] ??
          {
            'width_mm': 4000.0,
            'height_mm': 2700.0,
            'depth_mm': 150.0,
          },
      'obstacles': project['obstacles'] ?? [],
      if (_floorPlanOf(project) case final plan?) 'floor_plan': plan,
      if (project['capture'] case final Map<String, dynamic> capture)
        'capture': capture,
      if (project['keep_wall_photo'] case final bool keep) 'keep_wall_photo': keep,
      if (project['wall_photo_path'] case final String path)
        'wall_photo_path': path,
      'placed_cabinets': project['placed_cabinets'] ?? [],
      'style_archetype': project['style_archetype'] ?? 'japandi',
      'benchtop_material': project['benchtop_material'],
      // Its look (doors, colour, handles…), pipes and points, and wall finish:
      // left out, a reopened design lost them, and saving it again lost them
      // for good.
      if (project['scene'] case final Map scene) 'scene': scene,
      if (project['site_points'] case final List points) 'site_points': points,
      if (project['wall_finish'] case final Map finish) 'wall_finish': finish,
      'client_name': project['client_name'] ?? '',
      'client_phone': project['client_phone'] ?? '',
      'client_email': project['client_email'] ?? '',
      if (project['client_lang'] != null) 'client_lang': project['client_lang'],
      'deposit_paid': project['deposit_paid'] ?? 0.0,
      'quote_id': project['quote_id'] ?? '',
      'status': ProjectStatus.of(project).name,
    };
    await context.push('/viewer', extra: jsonEncode(payload));
    if (mounted) _fetchProjects();
  }

  bool _isUnsent(Map<String, dynamic> p) =>
      p['is_offline_draft'] == true &&
      ProjectStatus.of(p) != ProjectStatus.draft;

  bool _matchesFilter(Map<String, dynamic> p, _Filter filter) =>
      switch (filter) {
        _Filter.all => true,
        _Filter.goAhead => wantsToGoAhead(p),
        _Filter.draft => ProjectStatus.of(p) == ProjectStatus.draft,
        _Filter.quote => ProjectStatus.of(p) == ProjectStatus.quote,
        _Filter.deposit => ProjectStatus.of(p) == ProjectStatus.deposit,
        _Filter.unsent => _isUnsent(p),
      };

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppTheme.bg,
      body: SafeArea(
        child: Column(
          children: [
            _buildHeader(),
            const Divider(color: AppTheme.border, height: 1),
            _buildTabs(),
            Expanded(child: _tab == 0 ? _buildNewClient() : _buildClients()),
          ],
        ),
      ),
    );
  }

  Widget _buildHeader() {
    final waiting = _waitingToSend > 0;
    return Padding(
      padding: const EdgeInsets.fromLTRB(20, 14, 12, 14),
      child: Row(
        children: [
          // The same name block as the other parts of Static Trace.
          const StaticTraceLogo(),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Static Trace',
                  maxLines: 1,
                  style: context.textTheme.titleSmall?.copyWith(
                      color: context.colors.onSurface,
                      fontWeight: FontWeight.w800),
                ),
                const SizedBox(height: 1),
                // One line: a long company name ends in "…".
                Text(
                  'Sales app · ${ApiClient.companyName ?? SalesConfig.brandName}',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: context.textTheme.bodySmall
                      ?.copyWith(color: context.colors.onSurfaceVariant),
                ),
              ],
            ),
          ),
          // With large text on a phone the label gives way ("All se…") before
          // anything runs off the edge. A cap rather than Flexible: Flexible
          // took half the spare room and left a gap after it, so the menu sat
          // in the middle of a wide screen instead of in the corner.
          ConstrainedBox(
            constraints: BoxConstraints(maxWidth: MediaQuery.sizeOf(context).width * 0.35),
            child: TextButton.icon(
              onPressed: _sendWaiting,
              style: TextButton.styleFrom(
                foregroundColor:
                    waiting ? AppTheme.textPrimary : AppTheme.success,
                minimumSize: const Size(48, 48),
              ),
              icon: Icon(
                waiting ? Icons.cloud_upload_outlined : Icons.cloud_done_outlined,
                size: 18,
              ),
              label: Text(waiting ? '$_waitingToSend to send' : 'All sent',
                  maxLines: 1, overflow: TextOverflow.ellipsis),
            ),
          ),
          const SizedBox(width: 4),
          _TopMenu(onOpen: _openPage, onLogOut: _logOut),
        ],
      ),
    );
  }

  /// A page of the office server from the menu. In a browser: this tab. On a
  /// tablet: the browser app, logged in with a one-time code when there's a login.
  Future<void> _openPage(String path) async {
    var url = AppConfig.pageUrl(path);
    if (!kIsWeb) {
      final code = await ApiClient.browserLoginCode(Uri.parse(AppConfig.handoffEndpoint));
      if (code != null) url = AppConfig.browserLoginUrl(code, path);
    }
    var opened = false;
    try {
      opened = await launchUrl(Uri.parse(url),
          mode: kIsWeb ? LaunchMode.platformDefault : LaunchMode.externalApplication,
          webOnlyWindowName: '_self');
    } catch (_) {
      opened = false;
    }
    if (!opened && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text("Couldn't open that page. Try again from the office.")));
    }
  }

  Widget _buildTabs() {
    Widget tab(int index, String label) {
      final selected = _tab == index;
      return Expanded(
        child: InkWell(
          onTap: () {
            setState(() => _tab = index);
            if (index == 1) _fetchProjects();
          },
          borderRadius: BorderRadius.circular(9),
          child: Container(
            constraints: const BoxConstraints(minHeight: 48),
            alignment: Alignment.center,
            decoration: BoxDecoration(
              color: selected ? AppTheme.accent : Colors.transparent,
              borderRadius: BorderRadius.circular(9),
            ),
            child: Text(
              label,
              style: context.textTheme.labelLarge?.copyWith(
                  color: selected
                      ? context.colors.onPrimary
                      : context.colors.onSurfaceVariant),
            ),
          ),
        ),
      );
    }

    return Container(
      margin: const EdgeInsets.fromLTRB(16, 12, 16, 8),
      padding: const EdgeInsets.all(4),
      decoration: BoxDecoration(
        color: AppTheme.surfaceRaised,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppTheme.border),
      ),
      child: Row(
        children: [
          tab(0, 'New client'),
          tab(1,
              _projects.isEmpty ? 'Clients' : 'Clients (${_projects.length})'),
        ],
      ),
    );
  }

  /// The newest unfinished design on this phone, to pick up where the
  /// salesperson left off.
  Map<String, dynamic>? get _lastDraft {
    final drafts = _projects
        .where((p) =>
            ProjectStatus.of(p) == ProjectStatus.draft &&
            p['saved_at'] is String)
        .toList()
      ..sort((a, b) =>
          (b['saved_at'] as String).compareTo(a['saved_at'] as String));
    return drafts.isEmpty ? null : drafts.first;
  }

  Widget _buildNewClient() {
    final lastDraft = _lastDraft;
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
      children: [
        if (lastDraft != null) ...[
          _ContinueCard(
            project: lastDraft,
            onTap: () => _openProject(lastDraft),
          ),
          const SizedBox(height: 20),
        ],
        _MeasureCard(
          key: const Key('quick-picture'),
          title: 'Quick picture',
          description:
              "Their name, a photo of their kitchen and a look: show them the "
              'new cabinets in their own room first. Measure after, on their page.',
          tag: 'Start with the picture',
          icon: Icons.auto_awesome_rounded,
          accentColor: AppTheme.accent,
          onTap: _quickPicture,
        ),
        const SizedBox(height: 24),
        Padding(
          padding: EdgeInsets.fromLTRB(4, 0, 4, 14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Or measure the room first',
                style: context.textTheme.titleMedium
                    ?.copyWith(color: context.colors.onSurface),
              ),
              SizedBox(height: 4),
              Text(
                "You'll add the client's name first.",
                style: context.textTheme.bodyMedium
                    ?.copyWith(color: context.colors.onSurfaceVariant),
              ),
            ],
          ),
        ),
        _MeasureCard(
          title: 'Step by step',
          description:
              'Measure each wall in order: its length and height, the '
              'windows, then the pipes, sockets and doors. The 3D builds as '
              'you go, and you can add the next wall at any corner.',
          tag: 'Clearest',
          icon: Icons.format_list_numbered_rounded,
          accentColor: AppTheme.success,
          onTap: () => _startNewClient(_measureStepByStep),
        ),
        const SizedBox(height: 12),
        _MeasureCard(
          title: 'Photo of the wall',
          description:
              'Take a photo: the wall is traced and its windows and doors '
              'found. Check its size with a tape, then carry on step by step.',
          tag: 'Most accurate',
          icon: Icons.camera_alt_rounded,
          accentColor: AppTheme.accent,
          onTap: () => _startNewClient(_openCamera),
        ),
        const SizedBox(height: 12),
        _MeasureCard(
          title: 'Floor plan',
          description:
              'Use a floor plan image from WhatsApp or your gallery. The '
              "kitchen's sizes are read off it for you.",
          tag: 'From a developer plan',
          icon: Icons.architecture_rounded,
          accentColor: AppTheme.success,
          isLoading: _isPickingFile,
          onTap: () => _startNewClient(_pickFloorplanImage),
        ),
      ],
    );
  }

  Widget _buildClients() {
    final q = _search.toLowerCase();
    // The clients who'd like to go ahead come first: the ones to call.
    final visible = goAheadFirst(_projects.where((p) {
      final name = (p['client_name'] as String? ?? '').toLowerCase();
      final id = (p['quote_id'] as String? ?? '').toLowerCase();
      return (name.contains(q) || id.contains(q)) && _matchesFilter(p, _filter);
    }).toList());
    int count(_Filter f) => _projects.where((p) => _matchesFilter(p, f)).length;

    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 8, 8),
          child: Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _searchField,
                  onChanged: (v) => setState(() => _search = v),
                  style: context.textTheme.bodyLarge
                      ?.copyWith(color: context.colors.onSurface),
                  decoration: InputDecoration(
                    hintText: 'Search by client or quote number',
                    hintStyle: context.textTheme.bodyMedium
                        ?.copyWith(color: context.colors.onSurfaceVariant),
                    prefixIcon: Icon(
                      Icons.search_rounded,
                      size: 20,
                      color: AppTheme.textSecondary,
                    ),
                    isDense: true,
                  ),
                ),
              ),
              IconButton(
                tooltip: 'Refresh',
                icon: const Icon(Icons.refresh_rounded, color: AppTheme.accent),
                onPressed: _fetchProjects,
              ),
            ],
          ),
        ),
        SizedBox(
          height: 48,
          child: ListView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.symmetric(horizontal: 16),
            children: [
              for (final (f, label) in [
                (_Filter.all, 'All'),
                (_Filter.goAhead, 'Wants to go ahead'),
                (_Filter.draft, 'Drafts'),
                (_Filter.quote, 'Quotes sent'),
                (_Filter.deposit, 'Deposit paid'),
                (_Filter.unsent, 'Waiting to send'),
              ])
                Padding(
                  padding: const EdgeInsets.only(right: 8),
                  child: _FilterChip(
                    label: '$label (${count(f)})',
                    isSelected: _filter == f,
                    onTap: () => setState(() => _filter = f),
                  ),
                ),
            ],
          ),
        ),
        Expanded(
          child: _isLoading
              ? const Center(
                  child: CircularProgressIndicator(color: AppTheme.accent),
                )
              : visible.isEmpty
                  ? _EmptyClients(hasAny: _projects.isNotEmpty)
                  : ListView.separated(
                      padding: const EdgeInsets.fromLTRB(16, 4, 16, 24),
                      itemCount: visible.length,
                      separatorBuilder: (_, __) => const SizedBox(height: 10),
                      itemBuilder: (context, i) {
                        final clientId = visible[i]['client_id'];
                        final fileOnly = visible[i]['file_only'] == true;
                        return _ClientCard(
                          project: visible[i],
                          unsent: _isUnsent(visible[i]),
                          onTap: () => _openClient(visible[i]),
                          onAiPicture: clientId is String && clientId.isNotEmpty
                              ? () => _openAiPicture(clientId)
                              : null,
                          // A sent quote keeps its sizes: only drafts are measured again.
                          onMeasure: fileOnly
                              ? () => _designForFile(visible[i])
                              : ProjectStatus.of(visible[i]) == ProjectStatus.draft
                                  ? () => _measureClient(visible[i])
                                  : null,
                        );
                      },
                    ),
        ),
      ],
    );
  }
}

// ── New client sheet ─────────────────────────────────────────────────────

class _NewClientSheet extends StatefulWidget {
  const _NewClientSheet();

  @override
  State<_NewClientSheet> createState() => _NewClientSheetState();
}

class _NewClientSheetState extends State<_NewClientSheet> {
  final _name = TextEditingController();
  final _phone = TextEditingController();

  @override
  void dispose() {
    _name.dispose();
    _phone.dispose();
    super.dispose();
  }

  void _continue({bool skip = false}) {
    Navigator.pop(
      context,
      Consultation(
        quoteId: newQuoteId(),
        clientName: skip ? '' : _name.text.trim(),
        clientPhone: skip ? '' : _phone.text.trim(),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final hasName = _name.text.trim().isNotEmpty;
    return Container(
      padding: EdgeInsets.only(
        bottom: MediaQuery.of(context).viewInsets.bottom,
      ),
      decoration: const BoxDecoration(
        color: AppTheme.surface,
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      child: SafeArea(
        top: false,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(20, 20, 20, 12),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                'New client',
                style: context.textTheme.titleMedium
                    ?.copyWith(color: context.colors.onSurface),
              ),
              const SizedBox(height: 4),
              Text(
                'Their design is saved under this name as you work.',
                style: context.textTheme.bodyMedium
                    ?.copyWith(color: context.colors.onSurfaceVariant),
              ),
              const SizedBox(height: 16),
              TextField(
                controller: _name,
                autofocus: true,
                textCapitalization: TextCapitalization.words,
                textInputAction: TextInputAction.next,
                onChanged: (_) => setState(() {}),
                decoration: const InputDecoration(
                  labelText: 'Client name',
                  prefixIcon: Icon(Icons.person_outline),
                ),
              ),
              const SizedBox(height: 10),
              TextField(
                controller: _phone,
                keyboardType: TextInputType.phone,
                textInputAction: TextInputAction.done,
                onSubmitted: (_) {
                  if (hasName) _continue();
                },
                decoration: const InputDecoration(
                  labelText: 'Phone / WhatsApp (optional)',
                  prefixIcon: Icon(Icons.phone_outlined),
                ),
              ),
              const SizedBox(height: 16),
              SizedBox(
                child: ElevatedButton(
                  onPressed: hasName ? _continue : null,
                  child: const Text('Continue'),
                ),
              ),
              TextButton(
                onPressed: () => _continue(skip: true),
                style: TextButton.styleFrom(minimumSize: const Size(48, 48)),
                child: const Text('Skip for now'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

// ── Widgets ──────────────────────────────────────────────────────────────

class _MeasureCard extends StatelessWidget {
  final String title;
  final String description;
  final String tag;
  final IconData icon;
  final Color accentColor;
  final VoidCallback onTap;
  final bool isLoading;

  const _MeasureCard({
    super.key,
    required this.title,
    required this.description,
    required this.tag,
    required this.icon,
    required this.accentColor,
    required this.onTap,
    this.isLoading = false,
  });

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      label: title,
      child: InkWell(
        onTap: isLoading ? null : onTap,
        borderRadius: BorderRadius.circular(18),
        child: Container(
          padding: const EdgeInsets.all(18),
          decoration: BoxDecoration(
            color: AppTheme.surface,
            borderRadius: BorderRadius.circular(18),
            border: Border.all(color: AppTheme.border, width: 1.2),
          ),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: accentColor.withValues(alpha: 0.12),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: isLoading
                    ? SizedBox(
                        width: 24,
                        height: 24,
                        child: CircularProgressIndicator(
                          color: accentColor,
                          strokeWidth: 2,
                        ),
                      )
                    : Icon(icon, color: accentColor, size: 24),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      title,
                      style: context.textTheme.titleSmall
                          ?.copyWith(color: context.colors.onSurface),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      description,
                      style: context.textTheme.bodyMedium
                          ?.copyWith(color: context.colors.onSurfaceVariant),
                    ),
                    const SizedBox(height: 8),
                    Text(
                      tag,
                      style: context.textTheme.labelMedium
                          ?.copyWith(color: accentColor),
                    ),
                  ],
                ),
              ),
              const Icon(Icons.chevron_right_rounded,
                  color: AppTheme.textSecondary),
            ],
          ),
        ),
      ),
    );
  }
}

/// "Continue Puan Aminah's design · saved 10 min ago".
class _ContinueCard extends StatelessWidget {
  const _ContinueCard({required this.project, required this.onTap});

  final Map<String, dynamic> project;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final name = (project['client_name'] as String? ?? '').trim();
    final title =
        name.isEmpty ? 'Continue the last design' : "Continue $name's design";
    final saved = DateTime.tryParse(project['saved_at'] as String? ?? '');
    final subtitle =
        saved == null ? 'Draft' : 'Draft · saved ${timeAgoLabel(saved)}';

    return Semantics(
      button: true,
      label: '$title. $subtitle',
      // The InkWell's own tap is hidden by excludeSemantics: give TalkBack
      // (and the browser's accessibility tree) the tap here.
      excludeSemantics: true,
      onTap: onTap,
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(18),
        child: Container(
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(
            color: AppTheme.accentDim,
            borderRadius: BorderRadius.circular(18),
            border: Border.all(color: AppTheme.border, width: 1.2),
          ),
          child: Row(
            children: [
              const Icon(Icons.history_rounded, color: AppTheme.accent),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      title,
                      style: context.textTheme.titleSmall
                          ?.copyWith(color: context.colors.onSurface),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      subtitle,
                      style: context.textTheme.bodyMedium
                          ?.copyWith(color: context.colors.onSurfaceVariant),
                    ),
                  ],
                ),
              ),
              const Icon(Icons.chevron_right_rounded,
                  color: AppTheme.textSecondary),
            ],
          ),
        ),
      ),
    );
  }
}

class _ClientCard extends StatelessWidget {
  final Map<String, dynamic> project;
  final bool unsent;
  final VoidCallback onTap;

  /// Opens the client's file in the visualizer; null when the office has none
  /// for them (not sent yet, or an older office).
  final VoidCallback? onAiPicture;

  /// Measures the walls step by step (drafts only), then lays the design out again.
  final VoidCallback? onMeasure;

  const _ClientCard({
    required this.project,
    required this.unsent,
    required this.onTap,
    this.onAiPicture,
    this.onMeasure,
  });

  @override
  Widget build(BuildContext context) {
    final status = ProjectStatus.of(project);
    final name = project['client_name'] as String? ?? '';
    final total = (project['total_price'] as num? ?? 0).toDouble();
    final styleKey = project['style_archetype'] as String? ?? 'japandi';
    final cabinets = ((project['placed_cabinets'] as List?) ?? const [])
        .where((c) => c is! Map || c['kind'] != 'filler')
        .length;
    final followUp = followUpLabel(project);
    final statusColor = switch (status) {
      ProjectStatus.deposit => AppTheme.success,
      ProjectStatus.quote => AppTheme.textPrimary,
      ProjectStatus.draft => AppTheme.textSecondary,
    };

    Widget tag(String text, Color color, Color background) => Container(
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
          decoration: BoxDecoration(
            color: background,
            borderRadius: BorderRadius.circular(6),
          ),
          child: Text(
            text,
            style: context.textTheme.labelSmall?.copyWith(color: color),
          ),
        );

    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(14),
      child: Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: AppTheme.surface,
          borderRadius: BorderRadius.circular(14),
          border: Border.all(color: AppTheme.border, width: 1.1),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    name.isEmpty ? 'Unnamed client' : name,
                    overflow: TextOverflow.ellipsis,
                    style: context.textTheme.titleSmall
                        ?.copyWith(color: context.colors.onSurface),
                  ),
                ),
                if (total > 0)
                  Text(
                    formatMoney(total),
                    style: context.textTheme.labelLarge
                        ?.copyWith(color: context.colors.onSurface),
                  ),
              ],
            ),
            const SizedBox(height: 4),
            Text(
              project['file_only'] == true
                  ? [
                      'No design yet',
                      if (project['measured'] == true) 'walls measured',
                      if ((project['client_phone'] as String? ?? '').isNotEmpty)
                        project['client_phone'],
                    ].join('  ·  ')
                  : [
                      project['quote_id'] ?? '',
                      CPQEngine.styleNames[styleKey] ?? styleKey,
                      if (SceneLook.colourName(project['scene']) case final colour?) colour,
                      cabinetCountLabel(cabinets),
                    ].join('  ·  '),
              style: context.textTheme.bodySmall
                  ?.copyWith(color: context.colors.onSurfaceVariant),
            ),
            // A sent quote: when, and whether the client opened their link.
            if (followUp != null) ...[
              const SizedBox(height: 4),
              Text(
                followUp,
                key: Key('follow-up-${project['quote_id']}'),
                style: context.textTheme.bodySmall?.copyWith(
                  // Sage, like "Wants to go ahead": the client is looking at it.
                  color: openedLink(project)
                      ? AppTheme.success
                      : context.colors.onSurfaceVariant,
                ),
              ),
            ],
            const SizedBox(height: 10),
            Row(
              children: [
                // The tags wrap onto a second line on a phone, beside "Open".
                Expanded(
                  child: Wrap(
                    spacing: 6,
                    runSpacing: 6,
                    children: [
                      tag(status.label, statusColor, AppTheme.surfaceRaised),
                      if (unsent)
                        tag('Waiting to send', AppTheme.textPrimary,
                            AppTheme.accentTerracotta.withValues(alpha: 0.35)),
                      // The client said on their link they'd like to go ahead.
                      if (wantsToGoAhead(project))
                        tag('Wants to go ahead', AppTheme.success,
                            AppTheme.success.withValues(alpha: 0.12)),
                    ],
                  ),
                ),
                const SizedBox(width: 8),
                Text(
                  'Open',
                  style: context.textTheme.labelLarge
                      ?.copyWith(color: context.colors.primary),
                ),
                const Icon(Icons.chevron_right_rounded,
                    color: AppTheme.accent, size: 18),
              ],
            ),
            // On its own line: next to the status it doesn't fit on a phone.
            if (onAiPicture != null || onMeasure != null)
              Wrap(
                spacing: 8,
                children: [
                  if (onMeasure != null)
                    TextButton.icon(
                      key: Key('measure-${project['quote_id']}'),
                      onPressed: onMeasure,
                      style: TextButton.styleFrom(
                        minimumSize: const Size(48, 44),
                        padding: const EdgeInsets.symmetric(horizontal: 4),
                      ),
                      icon: const Icon(Icons.straighten_rounded, size: 18),
                      label: const Text('Measure walls'),
                    ),
                  if (onAiPicture != null)
                    TextButton.icon(
                      key: Key('ai-picture-${project['quote_id']}'),
                      onPressed: onAiPicture,
                      style: TextButton.styleFrom(
                        minimumSize: const Size(48, 44),
                        padding: const EdgeInsets.symmetric(horizontal: 4),
                      ),
                      icon: const Icon(Icons.auto_awesome_outlined, size: 18),
                      label: Text(_aiLabel(project['ai_pictures'])),
                    ),
                ],
              ),
          ],
        ),
      ),
    );
  }
}

/// The menu at the top right, the same in every part of Static Trace: who is
/// logged in, the other parts, Credits (the owner), Feedback and Log out.
/// It is drawn like the web pages' menu: a white card with a thin border,
/// rounded rows that turn oat under the pointer, and a sage dot on the part
/// you're in.
class _TopMenu extends StatelessWidget {
  const _TopMenu({required this.onOpen, required this.onLogOut});

  final void Function(String path) onOpen;
  final VoidCallback onLogOut;

  @override
  Widget build(BuildContext context) {
    final who = [ApiClient.userName, ApiClient.companyName].whereType<String>().join(' · ');
    PopupMenuItem<String> row(String label, {String? value, Key? key, bool current = false}) =>
        PopupMenuItem<String>(
          key: key,
          value: value,
          enabled: !current,
          height: 40,
          padding: EdgeInsets.zero,
          child: _MenuRow(label: label, current: current),
        );
    // The rows draw their own rounded highlight, so the menu's square one is
    // switched off (the theme is carried into the menu when it opens).
    return Theme(
      data: Theme.of(context).copyWith(
        hoverColor: Colors.transparent,
        focusColor: Colors.transparent,
        highlightColor: Colors.transparent,
        splashColor: Colors.transparent,
      ),
      child: PopupMenuButton<String>(
        key: const Key('top-menu'),
        tooltip: 'Menu',
        icon: const Icon(Icons.menu_rounded, size: 20),
        iconColor: AppTheme.textPrimary,
        style: IconButton.styleFrom(
          fixedSize: const Size(40, 40),
          backgroundColor: AppTheme.surface,
          side: const BorderSide(color: AppTheme.border),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
        ),
        position: PopupMenuPosition.under,
        offset: const Offset(0, 6),
        constraints: const BoxConstraints(minWidth: 256, maxWidth: 256),
        menuPadding: const EdgeInsets.all(6),
        color: AppTheme.surface,
        surfaceTintColor: Colors.transparent,
        elevation: 10,
        shadowColor: const Color(0x52241F1B),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(12),
          side: const BorderSide(color: AppTheme.border),
        ),
        onSelected: (path) => path == 'logout' ? onLogOut() : onOpen(path),
        itemBuilder: (context) => [
          if (who.isNotEmpty)
            PopupMenuItem<String>(
              enabled: false,
              height: 0,
              padding: EdgeInsets.zero,
              child: Container(
                width: double.infinity,
                margin: const EdgeInsets.only(bottom: 4),
                padding: const EdgeInsets.fromLTRB(12, 8, 12, 10),
                decoration: const BoxDecoration(
                    border: Border(bottom: BorderSide(color: AppTheme.borderSubtle))),
                child: Text(who,
                    style: context.textTheme.bodySmall
                        ?.copyWith(fontSize: 12, color: AppTheme.textSecondary)),
              ),
            ),
          if (ApiClient.everywhere) row('Front page', value: '/'),
          row('Sales app', current: true), // where you are
          row('Studio', value: '/studio/'),
          if (ApiClient.isOwner) row('Credits', value: '/visualize/credits.html'),
          row('Feedback', value: '/visualize/?feedback=1'),
          if (ApiClient.hasSession) row('Log out', value: 'logout', key: const Key('log-out')),
        ],
      ),
    );
  }
}

/// One row of the top menu: rounded, oat under the pointer or keyboard focus,
/// and oat with a sage dot for the part you're in.
class _MenuRow extends StatefulWidget {
  const _MenuRow({required this.label, this.current = false});

  final String label;
  final bool current;

  @override
  State<_MenuRow> createState() => _MenuRowState();
}

class _MenuRowState extends State<_MenuRow> {
  bool _pointer = false;

  @override
  Widget build(BuildContext context) {
    // The menu item around this row holds the keyboard focus.
    final focused = Focus.maybeOf(context)?.hasPrimaryFocus ?? false;
    final lit = widget.current || _pointer || focused;
    return MouseRegion(
      onEnter: (_) => setState(() => _pointer = true),
      onExit: (_) => setState(() => _pointer = false),
      child: Container(
        width: double.infinity,
        height: 40,
        padding: const EdgeInsets.symmetric(horizontal: 12),
        decoration: BoxDecoration(
          color: lit ? AppTheme.surfaceRaised : null,
          borderRadius: BorderRadius.circular(10),
        ),
        child: Row(children: [
          Expanded(
            child: Text(widget.label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: context.textTheme.bodyMedium?.copyWith(
                    fontSize: 14, fontWeight: FontWeight.w600, color: AppTheme.textPrimary)),
          ),
          if (widget.current)
            Container(
                width: 7,
                height: 7,
                decoration: const BoxDecoration(color: AppTheme.success, shape: BoxShape.circle)),
        ]),
      ),
    );
  }
}

/// "AI picture", or "AI pictures (2)" once there are some.
String _aiLabel(Object? count) =>
    count is int && count > 0 ? 'AI pictures ($count)' : 'AI picture';

class _EmptyClients extends StatelessWidget {
  final bool hasAny;
  const _EmptyClients({required this.hasAny});

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.folder_open_rounded,
                size: 44, color: AppTheme.textSecondary),
            const SizedBox(height: 10),
            Text(
              hasAny
                  ? 'No clients match.'
                  : 'No clients yet. Start one from New client.',
              textAlign: TextAlign.center,
              style: context.textTheme.bodyMedium
                  ?.copyWith(color: context.colors.onSurfaceVariant),
            ),
          ],
        ),
      ),
    );
  }
}

class _FilterChip extends StatelessWidget {
  final String label;
  final bool isSelected;
  final VoidCallback onTap;

  const _FilterChip({
    required this.label,
    required this.isSelected,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return Center(
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(20),
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 150),
          constraints: const BoxConstraints(minHeight: 40),
          alignment: Alignment.center,
          padding: const EdgeInsets.symmetric(horizontal: 14),
          decoration: BoxDecoration(
            color: isSelected ? AppTheme.accent : AppTheme.surface,
            borderRadius: BorderRadius.circular(20),
            border: Border.all(
              color: isSelected ? AppTheme.accent : AppTheme.border,
            ),
          ),
          child: Text(
            label,
            style: context.textTheme.labelMedium?.copyWith(
                color: isSelected
                    ? context.colors.onPrimary
                    : context.colors.onSurface),
          ),
        ),
      ),
    );
  }
}

/// A project's floor plan (for the 3D's Room and House views), with a
/// picture stored on the office server turned into a full address the 3D
/// page can load.
Map<String, dynamic>? _floorPlanOf(Map<String, dynamic> project) {
  final plan = project['floor_plan'];
  if (plan is! Map) return null;
  final out = Map<String, dynamic>.from(plan);
  final image = out['image'];
  if (image is String && image.startsWith('/')) {
    out['image'] = '${AppConfig.backendBaseUrl}$image';
  }
  return out;
}

/// What the client's file says of their picture: a Look or Design picture,
/// made before the design changed, and whether there is a design to follow.
Map<String, dynamic> _pictureState(Map<String, dynamic> file) => {
      'picture_kind': file['picture_kind'],
      'design_changed': file['design_changed'] == true,
      'has_plan': file['has_plan'] == true,
    };

/// A client file with no design yet (pictures or measurements only), as a
/// row of the client list.
@visibleForTesting
Map<String, dynamic> fileOnlyClient(Map<String, dynamic> file) => {
      'file_only': true,
      'client_id': file['id'],
      if (file['quote_id'] != null) 'quote_id': file['quote_id'],
      'client_name': file['client'] ?? '',
      'client_phone': file['phone'] ?? '',
      'client_lang': file['lang'],
      'ai_pictures': file['versions'] ?? 0,
      'measured': file['measured'] == true,
      'look_changed': file['look_changed'] == true,
      ..._pictureState(file),
      'status': ProjectStatus.draft.name,
      'updated_at': file['updated'],
    };

/// The client in [clients] with this phone number (however it was typed) or,
/// failing that, this name (case and spaces aside); null when none.
@visibleForTesting
Map<String, dynamic>? sameClient(
    List<Map<String, dynamic>> clients, String name, String phone) {
  final number = ProposalDelivery.whatsAppNumber(phone);
  if (number.isNotEmpty) {
    final byPhone = clients
        .where((p) =>
            ProposalDelivery.whatsAppNumber(p['client_phone'] as String? ?? '') ==
            number)
        .firstOrNull;
    if (byPhone != null) return byPhone;
  }
  String key(String s) => s.trim().toLowerCase().replaceAll(RegExp(r'\s+'), ' ');
  final wanted = key(name);
  if (wanted.isEmpty) return null;
  return clients
      .where((p) => key(p['client_name'] as String? ?? '') == wanted)
      .firstOrNull;
}
