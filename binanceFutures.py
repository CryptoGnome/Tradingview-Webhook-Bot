import json
import time
import ccxt
import random
import string
from order_sizing import calculate_qty_from_percent

with open('config.json') as config_file:
    config = json.load(config_file)

EXCHANGE_CONFIG = config['EXCHANGES']['BINANCE-FUTURES']

if EXCHANGE_CONFIG['TESTNET']:
    exchange = ccxt.binance({
        'apiKey': EXCHANGE_CONFIG['API_KEY'],
        'secret': EXCHANGE_CONFIG['API_SECRET'],
        'options': {
            'defaultType': 'future',
        },
        'urls': {
            'api': {
                'public': 'https://testnet.binancefuture.com/fapi/v1',
                'private': 'https://testnet.binancefuture.com/fapi/v1',
            }, }
    })
    exchange.set_sandbox_mode(True)
else:
    exchange = ccxt.binance({
        'apiKey': EXCHANGE_CONFIG['API_KEY'],
        'secret': EXCHANGE_CONFIG['API_SECRET'],
        'options': {
            'defaultType': 'future',
        },
        'urls': {
            'api': {
                'public': 'https://fapi.binance.com/fapi/v1',
                'private': 'https://fapi.binance.com/fapi/v1',
            }, }
    })

def get_order_reference_price(data, current_price):
    if data['type'] != 'Limit':
        price = float(current_price)
    else:
        price = float(data.get('price', 0))
    if price <= 0:
        raise ValueError('Limit orders require a price greater than 0')
    return price

class Bot:

    def __int__(self):
        pass

    def create_string(self):
        N = 7
        # using random.choices()
        # generating random strings
        res = ''.join(random.choices(string.ascii_uppercase +
                                     string.digits, k=N))
        baseId = 'x-40PTWbMI'
        self.clientId = baseId + str(res)
        return

    def get_order_quantity(self, data, reference_price):
        if 'qty_percent' not in data:
            return float(data['qty'])
        balance = exchange.fetch_balance()
        qty = calculate_qty_from_percent(balance, data['symbol'], reference_price, data['qty_percent'])
        return float(exchange.amount_to_precision(data['symbol'], qty))

    def close_position(self, symbol):
        position = exchange.fetch_positions(symbol)[0]['info']['positionAmt']
        self.create_string()
        params = {
            "newClientOrderId": self.clientId,
            'reduceOnly': True
        }
        if float(position) > 0:
            print("Closing Long Position")
            exchange.create_order(symbol, 'Market', 'Sell', float(position), price=None, params=params)
        else:
            print("Closing Short Position")
            exchange.create_order(symbol, 'Market', 'Buy', -float(position), price=None, params=params)

    def set_risk(self, symbol, data, stop_loss, take_profit):
        position = exchange.fetch_positions(symbol)
        print(position)
        price = float(position[0]['info']['entryPrice'])
        size = abs(float(position[0]['info']['positionAmt']))
        markPrice = float(exchange.fetch_ticker(data['symbol'])['last'])

        if data['order_mode'] == 'Both':
            if data['side'] == 'Buy':
                self.create_string()
                exchange.create_order(symbol, 'STOP_MARKET', 'Sell', size, params={
                    "newClientOrderId": self.clientId,
                    'reduceOnly': True,
                    'stopPrice': stop_loss,
                })
                self.create_string()
                exchange.create_order(symbol, 'TAKE_PROFIT', 'Sell', size, params={
                    "newClientOrderId": self.clientId,
                    'reduceOnly': True,
                    'stopPrice': take_profit,
                })
            else:
                self.create_string()
                exchange.create_order(symbol, 'STOP_MARKET', 'Buy', size, params={
                    "newClientOrderId": self.clientId,
                    'reduceOnly': True,
                    'stopPrice': stop_loss,
                })
                self.create_string()
                exchange.create_order(symbol, 'TAKE_PROFIT', 'Buy', size, take_profit, params={
                    "newClientOrderId": self.clientId,
                    'reduceOnly': True,
                    'stopPrice': take_profit,
                })

        elif data['order_mode'] == 'Profit':
            if data['side'] == 'Buy':
                self.create_string()
                exchange.create_order(symbol, 'TAKE_PROFIT', 'Sell', size, params={
                    "newClientOrderId": self.clientId,
                    'reduceOnly': True,
                    'stopPrice': take_profit,
                })
            else:
                self.create_string()
                exchange.create_order(symbol, 'TAKE_PROFIT', 'Buy', size, take_profit, params={
                    "newClientOrderId": self.clientId,
                    'reduceOnly': True,
                    'stopPrice': take_profit,
                })
        elif data['order_mode'] == 'Stop':
            if data['side'] == 'Buy':
                self.create_string()
                exchange.create_order(symbol, 'STOP_MARKET', 'Sell', size, params={
                    "newClientOrderId": self.clientId,
                    'reduceOnly': True,
                    'stopPrice': stop_loss,
                })
            else:
                self.create_string()
                exchange.create_order(symbol, 'STOP_MARKET', 'Buy', size, params={
                    "newClientOrderId": self.clientId,
                    'reduceOnly': True,
                    'stopPrice': stop_loss,
                })




    def run(self, data):
        print(data['close_position'])
        if data['close_position'] == 'True':
            print("Closing Position")
            self.close_position(symbol=data['symbol'])
        else:
            if 'cancel_orders' in data:
                print("Cancelling Order")
                exchange.cancel_all_orders(symbol=data['symbol'])
            if 'type' in data:
                print("Placing Order")
                if 'price' in data:
                    price = data['price']
                else:
                    price = 0
                if data['order_mode'] in ('Both', 'Profit', 'Stop'):
                    current_price = float(exchange.fetch_ticker(data['symbol'])['last'])
                    reference_price = get_order_reference_price(data, current_price)
                    qty = self.get_order_quantity(data, reference_price)

                if data['order_mode'] == 'Both':
                    take_profit_percent = float(data['take_profit_percent']) / 100
                    stop_loss_percent = float(data['stop_loss_percent']) / 100
                    if data['side'] == 'Buy':
                        take_profit_price = round(float(current_price) + (float(current_price) * take_profit_percent),
                                                  2)
                        stop_loss_price = round(float(current_price) - (float(current_price) * stop_loss_percent), 2)
                    elif data['side'] == 'Sell':
                        take_profit_price = round(float(current_price) - (float(current_price) * take_profit_percent),
                                                  2)
                        stop_loss_price = round(float(current_price) + (float(current_price) * stop_loss_percent), 2)

                    print("Take Profit Price: " + str(take_profit_price))
                    print("Stop Loss Price: " + str(stop_loss_price))

                    self.create_string()
                    params = {
                        "newClientOrderId": self.clientId,
                        'reduceOnly': False
                    }
                    if data['type'] == 'Limit':
                        exchange.create_order(data['symbol'], data['type'], data['side'], qty,
                                              price=reference_price, params=params)
                    else:
                        exchange.create_order(data['symbol'], data['type'], data['side'], qty,
                                              params=params)

                    self.set_risk(data['symbol'], data, stop_loss_price, take_profit_price)


                elif data['order_mode'] == 'Profit':
                    take_profit_percent = float(data['take_profit_percent']) / 100

                    if data['side'] == 'Buy':
                        take_profit_price = round(float(current_price) + (float(current_price) * take_profit_percent),
                                                  2)
                    elif data['side'] == 'Sell':
                        take_profit_price = round(float(current_price) - (float(current_price) * take_profit_percent),
                                                  2)

                    print("Take Profit Price: " + str(take_profit_price))

                    self.create_string()
                    params = {
                        "newClientOrderId": self.clientId,
                        'reduceOnly': False
                    }

                    if data['type'] == 'Limit':
                        exchange.create_order(data['symbol'], data['type'], data['side'], qty,
                                              price=reference_price, params=params)
                    else:
                        exchange.create_order(data['symbol'], data['type'], data['side'], qty,
                                              params=params)

                    self.set_risk(data['symbol'], data, 0, take_profit_price)


                elif data['order_mode'] == 'Stop':
                    stop_loss_percent = float(data['stop_loss_percent']) / 100

                    if data['side'] == 'Buy':
                        stop_loss_price = round(float(current_price) - (float(current_price) * stop_loss_percent), 2)
                    elif data['side'] == 'Sell':
                        stop_loss_price = round(float(current_price) + (float(current_price) * stop_loss_percent), 2)

                    print("Stop Loss Price: " + str(stop_loss_price))

                    self.create_string()
                    params = {
                        "newClientOrderId": self.clientId,
                        'reduceOnly': False
                    }

                    if data['type'] == 'Limit':
                        exchange.create_order(data['symbol'], data['type'], data['side'], qty,
                                              price=reference_price, params=params)
                    else:
                        exchange.create_order(data['symbol'], data['type'], data['side'], qty,
                                              params=params)

                    self.set_risk(data['symbol'], data, stop_loss_price, 0)

                else:
                    return {
                        'status': 'error'
                    }
