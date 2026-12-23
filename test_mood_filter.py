import io
import json
import os
import sys
import unittest
from datetime import date, timedelta
from unittest import mock

import mood_filter


def reply(values, coin='bitcoin'):
    """A 7-day index reply that ends the day before yesterday."""
    last = date.today() - timedelta(days=2)
    series = [{'date': str(last - timedelta(days=len(values) - 1 - i)), 'value': value}
              for i, value in enumerate(values)]
    asset = {'class': 'crypto', 'identifier': coin, 'name': coin.title()}
    body = {'success': True, 'data': {'asset': asset, 'kind': 'index', 'days': 7, 'series': series}, 'meta': None}
    return io.BytesIO(json.dumps(body).encode())


def alert(**extra):
    data = {'close_position': 'False', 'type': 'Market', 'side': 'Buy',
            'mood_asset': 'bitcoin', 'mood_min': '45'}
    data.update(extra)
    return data


class MoodFilterTest(unittest.TestCase):
    def setUp(self):
        mood_filter._cache.clear()
        patcher = mock.patch.dict(os.environ, {'ASSETFEED_API_KEY': 'test-key'})
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = mock.patch('urllib.request.urlopen')
        self.urlopen = patcher.start()
        self.addCleanup(patcher.stop)

    def answer(self, *values):
        self.urlopen.side_effect = lambda *args, **kwargs: reply(list(values))

    def test_alert_without_mood_fields_makes_no_request(self):
        self.assertTrue(mood_filter.allows({'close_position': 'False', 'type': 'Market'}))
        self.urlopen.assert_not_called()

    def test_close_and_cancel_only_alerts_are_never_checked(self):
        self.assertTrue(mood_filter.allows(alert(close_position='True')))
        cancel_only = alert(cancel_orders='True')
        del cancel_only['type']
        self.assertTrue(mood_filter.allows(cancel_only))
        self.urlopen.assert_not_called()

    def test_requests_seven_days_of_the_coin_index(self):
        self.answer(30, 31, 32, 33, 34, 35, 50)
        mood_filter.allows(alert())
        request = self.urlopen.call_args[0][0]
        self.assertEqual(
            'https://api.assetfeed.com/api/v2/get_chart_data'
            '?class=crypto&identifier=bitcoin&kind=index&days=7', request.full_url)
        self.assertEqual('Bearer test-key', request.get_header('Authorization'))

    def test_latest_value_is_compared_with_min_and_max(self):
        self.answer(90, 90, 90, 90, 90, 90, 50)
        self.assertTrue(mood_filter.allows(alert(mood_min='50')))
        self.assertFalse(mood_filter.allows(alert(mood_min='51')))
        self.assertTrue(mood_filter.allows(alert(mood_min=None, mood_max='50')))
        self.assertFalse(mood_filter.allows(alert(mood_min=None, mood_max='49')))
        self.assertFalse(mood_filter.allows(alert(mood_min='10', mood_max='20')))

    def test_null_latest_day_is_skipped_not_read_as_zero(self):
        self.answer(10, 10, 10, 10, 10, 60, None)
        self.assertTrue(mood_filter.allows(alert(mood_min='55')))
        mood_filter._cache.clear()
        self.assertFalse(mood_filter.allows(alert(mood_min=None, mood_max='5')))

    def test_week_of_nulls_blocks_the_order(self):
        self.answer(*[None] * 7)
        self.assertFalse(mood_filter.allows(alert(mood_min=None, mood_max='100')))

    def test_api_error_blocks_the_order(self):
        self.urlopen.side_effect = OSError('timed out')
        self.assertFalse(mood_filter.allows(alert()))

    def test_unexpected_reply_blocks_the_order(self):
        self.urlopen.side_effect = lambda *args, **kwargs: io.BytesIO(b'[]')
        self.assertFalse(mood_filter.allows(alert()))

    def test_missing_key_blocks_the_order_without_a_request(self):
        del os.environ['ASSETFEED_API_KEY']
        self.assertFalse(mood_filter.allows(alert()))
        self.urlopen.assert_not_called()

    def test_incomplete_or_bad_fields_block_the_order(self):
        self.answer(50, 50, 50, 50, 50, 50, 50)
        for data in (alert(mood_min=None), alert(mood_asset=None), alert(mood_min='high')):
            self.assertFalse(mood_filter.allows(data), data)

    def test_a_value_outside_the_index_range_blocks_the_order(self):
        for bad in (float('inf'), float('nan'), 500, -1, '60', True):
            mood_filter._cache.clear()
            self.answer(60, 60, 60, 60, 60, 60, bad)
            self.assertFalse(mood_filter.allows(alert(mood_min=None, mood_max='100')), bad)
            self.assertFalse(mood_filter.allows(alert(mood_min='0')), bad)

    def test_an_answer_about_another_coin_blocks_the_order(self):
        # The server searches by name when the text is not an exact coin.
        self.urlopen.side_effect = lambda *args, **kwargs: reply([60] * 7, 'some-other-coin')
        self.assertFalse(mood_filter.allows(alert(mood_asset='BTCUSDT')))
        self.assertEqual({}, mood_filter._cache)

    def test_value_is_reused_for_twelve_hours(self):
        self.answer(50, 50, 50, 50, 50, 50, 50)
        with mock.patch('time.time', return_value=1000):
            mood_filter.allows(alert())
            mood_filter.allows(alert())
        self.assertEqual(1, self.urlopen.call_count)
        with mock.patch('time.time', return_value=1000 + 12 * 3600):
            mood_filter.allows(alert())
        self.assertEqual(2, self.urlopen.call_count)


class WebhookTest(unittest.TestCase):
    """The real Flask route with the exchange libraries replaced by mocks."""

    @classmethod
    def setUpClass(cls):
        modules = {name: mock.MagicMock() for name in ('pybit', 'ccxt', 'binanceFutures')}
        with mock.patch.dict(sys.modules, modules):
            import app
        cls.app = app

    def send(self, mood_allows, **extra):
        data = {'key': '12345', 'exchange': 'bybit', 'symbol': 'BTCUSDT', 'type': 'Market',
                'side': 'Buy', 'qty': '1', 'close_position': 'False', 'order_mode': 'None',
                'cancel_orders': 'True'}
        data.update(extra)
        self.app.session.reset_mock()
        with mock.patch('mood_filter.allows', return_value=mood_allows):
            self.app.app.test_client().post('/webhook', data=json.dumps(data))
        return self.app.session

    def test_allowed_alert_places_the_order(self):
        self.send(True).place_active_order.assert_called_once()

    def test_blocked_alert_places_no_order_but_still_cancels(self):
        session = self.send(False)
        session.place_active_order.assert_not_called()
        session.cancel_all_active_orders.assert_called_once()

    def test_wrong_webhook_key_never_reaches_the_filter(self):
        with mock.patch('mood_filter.allows') as allows:
            self.app.app.test_client().post('/webhook', data=json.dumps({'key': '1'}))
        allows.assert_not_called()


if __name__ == '__main__':
    unittest.main()
