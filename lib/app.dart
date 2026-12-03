import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:url_launcher/url_launcher.dart';
import 'shared/config.dart';
import 'shared/theme.dart';
import 'features/intake/screens/intake_hub_screen.dart';
import 'features/trace/screens/camera_screen.dart';
import 'features/trace/screens/sheet_screen.dart';
import 'features/trace/screens/wall_setup_screen.dart';
import 'features/trace/screens/trace_screen.dart';
import 'features/floorplan/screens/floorplan_sizes_screen.dart';
import 'features/template/screens/template_room_screen.dart';
import 'features/viewer/screens/viewer_screen.dart';
import 'features/login/login_screen.dart';
import 'shared/platform/api_client.dart';

// ─── Router ──────────────────────────────────────────────────────────────────

/// Screens that need what the previous screen handed over (a photo, a
/// design). In a browser, a reload or a typed address arrives without it,
/// so those go back to the home screen instead of failing.
String? _homeIfMissing(BuildContext context, GoRouterState state) =>
    state.extra is String ? null : '/';

final _router = GoRouter(
  initialLocation: '/',
  routes: [
    GoRoute(
      path: '/',
      name: 'intake',
      builder: (context, state) => const IntakeHubScreen(),
    ),
    GoRoute(
      path: '/login',
      name: 'login',
      builder: (context, state) => const LoginScreen(),
    ),
    GoRoute(
      path: '/camera',
      name: 'camera',
      builder: (context, state) => const CameraScreen(),
    ),
    GoRoute(
      path: '/floorplan',
      redirect: _homeIfMissing,
      name: 'floorplan',
      builder: (context, state) => FloorplanSizesScreen(
        imagePath: state.extra as String,
      ),
    ),
    GoRoute(
      path: '/template-room',
      name: 'template-room',
      builder: (context, state) => const TemplateRoomScreen(),
    ),
    GoRoute(
      path: '/wall-setup',
      redirect: _homeIfMissing,
      name: 'wall-setup',
      builder: (context, state) => WallSetupScreen(
        imagePath: state.extra as String,
      ),
    ),
    GoRoute(
      path: '/sheet',
      redirect: _homeIfMissing,
      name: 'sheet',
      builder: (context, state) => SheetScreen(
        imagePath: state.extra as String,
      ),
    ),
    GoRoute(
      path: '/trace',
      redirect: _homeIfMissing,
      name: 'trace',
      builder: (context, state) => TraceScreen(
        imagePath: state.extra as String,
      ),
    ),
    GoRoute(
      path: '/viewer',
      redirect: _homeIfMissing,
      name: 'viewer',
      builder: (context, state) => ViewerScreen(
        jsonPayload: state.extra as String,
      ),
    ),
  ],
);

// ─── App ─────────────────────────────────────────────────────────────────────

/// The office answered "please log in" (its login covers everything): the
/// login screen, unless it is open already.
/// The login ended (or there was none): in a browser the shared login page, the
/// same as the rest of Static Trace, then back to the sales app; on a tablet the
/// app's own login screen.
void _askForLogin() {
  if (kIsWeb) {
    launchUrl(Uri.parse(AppConfig.sharedLoginUrl('/sales/')), webOnlyWindowName: '_self');
    return;
  }
  if (_router.routerDelegate.currentConfiguration.uri.path != '/login') {
    _router.go('/login');
  }
}

class StaticTraceApp extends StatelessWidget {
  const StaticTraceApp({super.key});

  @override
  Widget build(BuildContext context) {
    ApiClient.onLoginNeeded = _askForLogin;
    return MaterialApp.router(
      title: 'Static Trace',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.dark,
      routerConfig: _router,
    );
  }
}
