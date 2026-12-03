// Logging in to the office when its login covers everything
// (STATIC_TRACE_LOGIN=everything): the app keeps the session it gets and sends
// it with every request, a "please log in" answer opens the login screen, and
// the client gets their own link. The office is a stand-in here.

import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:static_trace/features/login/login_screen.dart';
import 'package:static_trace/features/viewer/utils/design_pictures.dart';
import 'package:static_trace/features/viewer/utils/proposal_delivery.dart';
import 'package:static_trace/shared/config.dart';
import 'package:static_trace/shared/platform/api_client.dart';

void main() {
  late List<http.Request> seen;
  late http.Response Function(http.Request) answer;

  MockClient office() => MockClient((request) async {
        seen.add(request);
        return answer(request);
      });

  Future<T> withOffice<T>(Future<T> Function() body) =>
      http.runWithClient(body, office);

  setUp(() async {
    seen = [];
    answer = (_) => http.Response('[]', 200);
    ApiClient.onLoginNeeded = null;
    await ApiClient.setSession(null);
    ApiClient.companyName = null;
  });

  group('the session', () {
    test('goes with every request once logged in', () async {
      await ApiClient.setSession('abc123');
      await withOffice(() async {
        await ApiClient.getJson(Uri.parse('${AppConfig.backendBaseUrl}/api/projects'));
        await ApiClient.postJson(Uri.parse(AppConfig.quoteEndpoint), {'quote_id': 'QT-1'});
        await ApiClient.getBytes(Uri.parse(AppConfig.pdfEndpoint('QT-1')));
      });
      expect(seen.map((r) => r.headers['Authorization']), everyElement('Bearer abc123'));
      expect(ApiClient.hasSession, isTrue);
    });

    test('is not sent when there is none, as on the office network', () async {
      await withOffice(() => ApiClient.getJson(Uri.parse('${AppConfig.backendBaseUrl}/api/projects')));
      expect(seen.single.headers.containsKey('Authorization'), isFalse);
      expect(ApiClient.hasSession, isFalse);
    });

    test("in a browser it is the browser's cookie, never sent by the app", () async {
      await ApiClient.setSession(ApiClient.browserCookie);
      await withOffice(() => ApiClient.getJson(Uri.parse('${AppConfig.backendBaseUrl}/api/projects')));
      expect(seen.single.headers.containsKey('Authorization'), isFalse);
      expect(ApiClient.hasSession, isTrue);
    });

    test('is not sent with the login itself', () async {
      await ApiClient.setSession('old-one');
      await withOffice(() => ApiClient.postJson(Uri.parse(AppConfig.loginEndpoint), {'email': 'a@b.test'}, isLogin: true));
      expect(seen.single.headers.containsKey('Authorization'), isFalse);
    });

    test('logging out forgets it', () async {
      await ApiClient.setSession('abc123');
      await ApiClient.setSession(null);
      expect(ApiClient.hasSession, isFalse);
    });
  });

  group('in a browser', () {
    final me = Uri.parse(AppConfig.meEndpoint);

    test("the page's own login counts when the office's login covers everything", () async {
      answer = (_) => http.Response('{"auth": true, "everywhere": true, "email": "ali@mine.test"}', 200);
      await withOffice(() => ApiClient.checkLogin(me, inBrowser: true));
      expect(ApiClient.hasSession, isTrue);
      expect(seen.single.headers.containsKey('Authorization'), isFalse);
      expect(seen.single.url.path, '/api/visualize/auth/me');
    });

    test('on the office network nothing changes, and no login opens', () async {
      var asked = 0;
      ApiClient.onLoginNeeded = () => asked++;
      for (final reply in [
        http.Response('{"detail": "Please log in."}', 401),
        http.Response('{"auth": true, "everywhere": false}', 200),
        http.Response('{"auth": false, "owner": true}', 200),
        http.Response('not json', 200),
      ]) {
        answer = (_) => reply;
        await withOffice(() => ApiClient.checkLogin(me, inBrowser: true));
        expect(ApiClient.hasSession, isFalse);
      }
      expect(asked, 0);
    });

    test('a login from before goes when the office no longer asks for one', () async {
      await ApiClient.setSession(ApiClient.browserCookie);
      answer = (_) => http.Response('{"auth": true, "everywhere": false}', 200);
      await withOffice(() => ApiClient.checkLogin(me, inBrowser: true));
      expect(ApiClient.hasSession, isFalse);
    });

    test("the company's name comes with it, and goes with the login", () async {
      answer = (_) => http.Response('{"auth": true, "everywhere": true, "company_name": "Kayu Kabinet", '
          '"name": "Ah Seng", "owner": false}', 200);
      await withOffice(() => ApiClient.checkLogin(me, inBrowser: true));
      expect(ApiClient.companyName, 'Kayu Kabinet');
      expect(ApiClient.userName, 'Ah Seng');
      expect((ApiClient.isOwner, ApiClient.everywhere), (false, true));
      await ApiClient.setSession(null);
      expect((ApiClient.companyName, ApiClient.userName, ApiClient.everywhere), (null, null, false));
    });

    test("an office it can't reach leaves it as it was", () async {
      await ApiClient.setSession(ApiClient.browserCookie);
      await http.runWithClient(() => ApiClient.checkLogin(me, inBrowser: true),
          () => MockClient((_) async => throw http.ClientException('no network')));
      expect(ApiClient.hasSession, isTrue);
    });
  });

  group('on a tablet', () {
    final me = Uri.parse(AppConfig.meEndpoint);

    test('with a login it asks with the token and learns the company', () async {
      await ApiClient.setSession('abc123');
      answer = (_) => http.Response('{"auth": true, "everywhere": true, "company_name": "Unipact"}', 200);
      await withOffice(() => ApiClient.checkLogin(me, inBrowser: false));
      expect(seen.single.headers['Authorization'], 'Bearer abc123');
      expect(ApiClient.companyName, 'Unipact');
      expect(ApiClient.hasSession, isTrue);
    });

    test('without one, on the office network, it asks nothing', () async {
      await withOffice(() => ApiClient.checkLogin(me, inBrowser: false));
      expect(seen, isEmpty);
      expect(ApiClient.companyName, isNull);
    });
  });

  group('opening the browser from a tablet', () {
    final handoff = Uri.parse(AppConfig.handoffEndpoint);

    test('asks the office for a one-time code, with the login', () async {
      await ApiClient.setSession('abc123');
      answer = (_) => http.Response('{"code": "c0de-c0de-c0de-c0de-c0de", "seconds": 60}', 200);
      final code = await withOffice(() => ApiClient.browserLoginCode(handoff));
      expect(code, 'c0de-c0de-c0de-c0de-c0de');
      expect(seen.single.method, 'POST');
      expect(seen.single.headers['Authorization'], 'Bearer abc123');
      expect(AppConfig.browserLoginUrl(code!, '/visualize/?p=abcdefgh23'),
          '${AppConfig.backendBaseUrl}/api/visualize/auth/handoff/c0de-c0de-c0de-c0de-c0de'
          '?next=%2Fvisualize%2F%3Fp%3Dabcdefgh23');
    });

    test('without a login of its own there is no code, and nothing is asked', () async {
      expect(await withOffice(() => ApiClient.browserLoginCode(handoff)), isNull);
      await ApiClient.setSession(ApiClient.browserCookie);
      expect(await withOffice(() => ApiClient.browserLoginCode(handoff)), isNull);
      expect(seen, isEmpty);
    });

    test('an office that says no gives no code', () async {
      await ApiClient.setSession('abc123');
      answer = (_) => http.Response('{"detail": "Please log in."}', 401);
      expect(await withOffice(() => ApiClient.browserLoginCode(handoff)), isNull);
    });
  });

  group('please log in', () {
    test('opens the login', () async {
      var asked = 0;
      ApiClient.onLoginNeeded = () => asked++;
      answer = (_) => http.Response('{"detail": "Please log in."}', 401);
      final reply = await withOffice(() => ApiClient.getJson(Uri.parse('${AppConfig.backendBaseUrl}/api/projects')));
      expect(reply!.needsLogin, isTrue);
      expect(asked, 1);
    });

    test('but a wrong password does not', () async {
      var asked = 0;
      ApiClient.onLoginNeeded = () => asked++;
      answer = (_) => http.Response('{"detail": "Wrong email or password."}', 401);
      await withOffice(() => ApiClient.postJson(Uri.parse(AppConfig.loginEndpoint), {}, isLogin: true));
      expect(asked, 0);
    });

    test('a PDF without a login says so', () async {
      answer = (_) => http.Response('', 401);
      await expectLater(withOffice(() => ProposalDelivery.downloadProposalPdf('QT-1')),
          throwsA(isA<ProposalUnavailable>().having((e) => e.message, 'message', contains('Log in'))));
    });

    test('a PDF with a login comes through', () async {
      await ApiClient.setSession('abc123');
      answer = (_) => http.Response.bytes(Uint8List.fromList([37, 80, 68, 70]), 200);
      final pdf = await withOffice(() => ProposalDelivery.downloadProposalPdf('QT-1'));
      expect(pdf, [37, 80, 68, 70]);
      expect(seen.single.headers['Authorization'], 'Bearer abc123');
    });
  });

  group('the login screen', () {
    Future<void> logIn(WidgetTester tester, {String email = 'ali@mine.test', String password = 'a-test-password'}) async {
      await tester.enterText(find.byKey(const Key('login-email')), email);
      await tester.enterText(find.byKey(const Key('login-password')), password);
      await tester.tap(find.byKey(const Key('login-go')));
      await tester.pumpAndSettle();
    }

    testWidgets('logs in and keeps the session', (tester) async {
      var done = false;
      answer = (_) => http.Response(jsonEncode({'ok': true, 'session': 'tok-1', 'days': 30}), 200);
      await tester.pumpWidget(MaterialApp(home: LoginScreen(onLoggedIn: () => done = true)));
      await tester.enterText(find.byKey(const Key('login-email')), 'ali@mine.test');
      await tester.enterText(find.byKey(const Key('login-password')), 'a-test-password');
      // Keeping the session waits on the device's storage: real time, not the test's.
      await tester.runAsync(() => withOffice(() async {
            await tester.tap(find.byKey(const Key('login-go')));
            for (var i = 0; i < 100 && !done; i++) {
              await Future<void>.delayed(const Duration(milliseconds: 20));
            }
          }));
      await tester.pump();
      expect(done, isTrue);
      expect(ApiClient.hasSession, isTrue);
      final sent = jsonDecode(seen.first.body) as Map<String, dynamic>;
      expect(sent, {'email': 'ali@mine.test', 'password': 'a-test-password', 'app': true});
      expect(seen.first.url.path, '/api/visualize/auth/login');
      // Then who it is, with the new login: the company's name for the home screen.
      expect(seen.last.url.path, '/api/visualize/auth/me');
      expect(seen.last.headers['Authorization'], 'Bearer tok-1');
    });

    testWidgets("shows the office's answer when it says no", (tester) async {
      answer = (_) => http.Response('{"detail": "Wrong email or password."}', 401);
      await withOffice(() async {
        await tester.pumpWidget(const MaterialApp(home: LoginScreen()));
        await logIn(tester);
      });
      expect(find.text('Wrong email or password.'), findsOneWidget);
      expect(ApiClient.hasSession, isFalse);
    });

    testWidgets('asks for both before sending anything', (tester) async {
      await withOffice(() async {
        await tester.pumpWidget(const MaterialApp(home: LoginScreen()));
        await logIn(tester, password: '');
      });
      expect(find.text('Type your email and password.'), findsOneWidget);
      expect(seen, isEmpty);
    });

    testWidgets('says when the office cannot be reached', (tester) async {
      await http.runWithClient(() async {
        await tester.pumpWidget(const MaterialApp(home: LoginScreen()));
        await logIn(tester);
      }, () => MockClient((_) async => throw http.ClientException('no network')));
      expect(find.textContaining("Can't reach the office"), findsOneWidget);
    });
  });

  group("the client's own link", () {
    test('goes in the message instead of the quote number', () {
      final message = ProposalDelivery.buildMessage(
        clientName: 'Aminah', quoteId: 'QT-1', total: '1,080.00', styleName: 'Japandi',
        depositLocked: false, isOfflineQueued: false,
        clientUrl: 'https://office.test/c/tok123tok123tok123', picturesUrl: 'https://office.test/api/client/tok123tok123tok123/pictures',
      );
      expect(message, contains('View it in 3D, with the price and pictures: https://office.test/c/tok123tok123tok123'));
      expect(message, isNot(contains('/view/QT-1')));
      // One link: the client's page has the pictures too.
      expect(message, isNot(contains('/api/client/tok123tok123tok123/pictures')));
    });

    test('an older office without links still gets the quote-number link', () {
      final message = ProposalDelivery.buildMessage(
        clientName: '', quoteId: 'QT-1', total: '1', styleName: 'Japandi', depositLocked: false, isOfflineQueued: false);
      expect(message, contains(AppConfig.portalUrl('QT-1')));
    });

    test('in a browser the login is the shared page, coming back to the sales app', () {
      expect(AppConfig.sharedLoginUrl(), '${AppConfig.backendBaseUrl}/visualize/login.html');
      expect(AppConfig.sharedLoginUrl('/sales/'), '${AppConfig.backendBaseUrl}/visualize/login.html?next=%2Fsales%2F');
    });

    test('the pictures page comes from the link', () {
      expect(AppConfig.clientPicturesUrl('/c/tok123'), '${AppConfig.backendBaseUrl}/api/client/tok123/pictures');
      expect(AppConfig.absolute('/c/tok123'), '${AppConfig.backendBaseUrl}/c/tok123');
      expect(AppConfig.absolute('https://x.test/c/a'), 'https://x.test/c/a');
    });

    test("pictures sent before the quote use the page the office names", () async {
      answer = (_) => http.Response(jsonEncode({'count': 1, 'page_url': '/api/client/draft-token-123456/pictures'}), 200);
      final page = await withOffice(() => DesignPictures.upload('QT-1', ['data:image/jpeg;base64,AAAA']));
      expect(page, '${AppConfig.backendBaseUrl}/api/client/draft-token-123456/pictures');
    });

    test('an office that names no page gets the old one', () async {
      answer = (_) => http.Response('{"count": 1}', 200);
      final page = await withOffice(() => DesignPictures.upload('QT-1', ['data:image/jpeg;base64,AAAA']));
      expect(page, AppConfig.picturesPageUrl('QT-1'));
    });
  });
}
