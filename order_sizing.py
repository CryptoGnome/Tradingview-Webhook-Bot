def get_quote_currency(symbol):
    if not symbol:
        return 'USDT'
    if '/' in symbol:
        return symbol.split('/')[-1]
    for quote in ('USDT', 'BUSD', 'USDC', 'USD', 'BTC', 'ETH'):
        if symbol.endswith(quote):
            return quote
    return 'USDT'


def get_available_balance(balance, quote_currency):
    if not balance:
        return 0
    if quote_currency in balance:
        if isinstance(balance[quote_currency], dict):
            if balance[quote_currency].get('free') is not None:
                return float(balance[quote_currency].get('free'))
            return float(balance[quote_currency].get('total') or 0)
        return float(balance[quote_currency] or 0)
    free = balance.get('free', {})
    total = balance.get('total', {})
    if isinstance(free, dict) and quote_currency in free:
        return float(free.get(quote_currency) or 0)
    if isinstance(total, dict) and quote_currency in total:
        return float(total.get(quote_currency) or 0)
    return 0


def calculate_qty_from_percent(balance, symbol, price, qty_percent):
    percent = float(qty_percent)
    if percent <= 0 or percent > 100:
        raise ValueError('qty_percent must be greater than 0 and less than or equal to 100')
    price = float(price)
    if price <= 0:
        raise ValueError('price must be greater than 0')

    quote_currency = get_quote_currency(symbol)
    available_balance = get_available_balance(balance, quote_currency)
    if available_balance <= 0:
        raise ValueError(f'No available {quote_currency} balance')

    return (available_balance * (percent / 100)) / price
