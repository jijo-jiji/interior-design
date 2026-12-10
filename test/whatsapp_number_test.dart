import 'package:flutter_test/flutter_test.dart';
import 'package:static_trace/features/viewer/utils/proposal_delivery.dart';

void main() {
  group('WhatsApp number', () {
    test('a Malaysian number typed the local way gets the country code', () {
      expect(ProposalDelivery.whatsAppNumber('0123456789'), '60123456789');
      expect(ProposalDelivery.whatsAppNumber('012-345 6789'), '60123456789');
      expect(ProposalDelivery.whatsAppNumber('011-2345 6789'), '601123456789');
    });

    test('a number with its country code stays as it is', () {
      expect(ProposalDelivery.whatsAppNumber('+60 12-345 6789'), '60123456789');
      expect(ProposalDelivery.whatsAppNumber('60123456789'), '60123456789');
      expect(ProposalDelivery.whatsAppNumber('+65 9123 4567'), '6591234567');
      expect(ProposalDelivery.whatsAppNumber('0065 9123 4567'), '6591234567');
    });

    test('no number, or too short to be one, is empty', () {
      expect(ProposalDelivery.whatsAppNumber(''), '');
      expect(ProposalDelivery.whatsAppNumber('0123'), '');
    });
  });
}
