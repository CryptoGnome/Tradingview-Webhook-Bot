"""Optional crowd mood check for alerts, based on the AssetFeed Sentiment Index.

The index is one number per coin per day, from 0 (very bearish) to 100 (very bullish).
API reference: https://assetfeed.com/market-data/api?utm_source=github&utm_medium=pr&utm_campaign=integrations&utm_content=Tradingview-Webhook-Bot
"""
import json
import os
import time
import urllib.parse
import urllib.request

API_URL = 'https://api.assetfeed.com/api/v2/get_chart_data'
CACHE_SECONDS = 12 * 3600

_cache = {}


def latest_index(asset):
    """Return (date, value) of the newest day with a value in the last 7 days, or None."""
    cached = _cache.get(asset)
    if cached and time.time() - cached[0] < CACHE_SECONDS:
        return cached[1]

    api_key = os.environ.get('ASSETFEED_API_KEY')
    if not api_key:
        raise RuntimeError('ASSETFEED_API_KEY is not set')

    query = urllib.parse.urlencode({'class': 'crypto', 'identifier': asset, 'kind': 'index', 'days': 7})
    request = urllib.request.Request(API_URL + '?' + query, headers={
        'Authorization': 'Bearer ' + api_key,
        'User-Agent': 'Tradingview-Webhook-Bot',
    })
    with urllib.request.urlopen(request, timeout=5) as response:
        data = json.load(response)['data']

    # For text that is not an exact coin the API searches by name and may answer about another one.
    found = data['asset']['identifier']
    if found.lower() != str(asset).lower():
        raise ValueError('AssetFeed answered about %s, set mood_asset to the coin slug' % found)

    # A null value is a day with too few posts to tell, not a zero.
    days = sorted((point['date'], point['value']) for point in data['series'] if point['value'] is not None)
    if any(type(value) not in (int, float) or not 0 <= value <= 100 for _, value in days):
        raise ValueError('index value outside 0..100')
    if not days:
        return None
    _cache[asset] = (time.time(), days[-1])
    return days[-1]


def allows(data):
    """True if the alert may place its order.

    Alerts without mood fields, and alerts that do not place an order, always pass.
    An alert that asks for a check which cannot be done does not pass.
    """
    fields = ('mood_asset', 'mood_min', 'mood_max')
    if all(data.get(field) is None for field in fields):
        return True
    if data.get('close_position') == 'True' or 'type' not in data:
        return True

    try:
        asset = data.get('mood_asset')
        if not asset:
            raise ValueError('set mood_asset')
        low, high = data.get('mood_min'), data.get('mood_max')
        if low is None and high is None:
            raise ValueError('set mood_min or mood_max')
        low = 0.0 if low is None else float(low)
        high = 100.0 if high is None else float(high)
        latest = latest_index(asset)
        if latest is None:
            print('Mood filter: no index value for ' + asset + ' in the last 7 days, order skipped')
            return False
        day, value = latest
        passed = low <= value <= high
    except Exception as e:
        print('Mood filter: check failed, order skipped:', repr(e))
        return False

    print('Mood filter: %s index %s on %s, allowed %g to %g, order %s'
          % (asset, value, day, low, high, 'allowed' if passed else 'skipped'))
    return passed
