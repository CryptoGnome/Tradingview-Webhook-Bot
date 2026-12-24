
![Gnome-YT](https://user-images.githubusercontent.com/33667144/176252098-b38ed127-2c3e-41c4-9f4f-d3187da37368.jpg)

This is a tradingview webhook  designed to be free & open source.  This bot is written using Python & Flask and is designed to run a free heroku server. It will allow you to create custom alerts in tradingview and send them to your own private webhook server that can place trades on your account via the api.

#### Support can be requested in our Discord:

https://discord.gg/Qb9unmxD6D

#### Current Exchanges 
- [Bybit](https://partner.bybit.com/b/webhookbot)
- [Binance Futures](https://www.binance.com/en/register?ref=LMFD8MJ5)
- More will be done on request or can be added by submitting a pull request.

<br>

***Help keep this tool free by creating a new account using our referral links below:***
-------------------
[Tradingview](https://www.tradingview.com/?offer_id=10&aff_id=9584)

[Create Bybit Account](https://partner.bybit.com/b/webhookbot)

[Create Binance Futures Account](https://www.binance.com/en/register?ref=LMFD8MJ5)

<br>
<br>


#### Video Tutorial:
https://youtu.be/VX68RrMvM5Q


<br>
<br>

# How to Webhook Server on Heroku

1.) Clone Project to Desktop

2.) [Create a Heroku Account](https://www.heroku.com/)

*Heroku was free, now costs only $7 but is worth it... you are investing you money here and you want to do it right.*

3.) Edit config.json to add your own api keys & add a custom key to protect the server.

```You need to create new keys on Bybit & give them the correct acess to trade and see token balance```
	
4.) Open a terminal in the cloned directory:

5.) Install Heroku CLI so you can work connect you your webserver.

https://cli-assets.heroku.com/heroku-x64.exe


6.) Submit the following lines into the terminal and press ENTER after each one to procces the code: 
 
 
``git init``

``heroku login``

``heroku create --region eu tv-trader-yourservernamehere``

``git add .``

``git commit -m "Initial Commit"``

``git push heroku master``


***Anytime you need to make a change to the code or the API keys, you can push a new build to Heroku:***

``git add .``

``git commit -m "Update"``

``git push heroku master``

# How to send alerts from TradingView to your new Webserver

After starting you server, you shoudl see an address that will allow you to access it like below:

[https://tv-trader-gnome.herokuapp.com/webhook](https://tv-trader-gnome.herokuapp.com/webhook)

#### You will want to add this when you create a new alert like show below:

![image](https://user-images.githubusercontent.com/33667144/176002365-be54dfdc-690a-433d-9702-e8e9641a45b5.png)

#### You will then want to create you syntax based on the format shownb below and place it in the alert msg field

![image](https://user-images.githubusercontent.com/33667144/176003033-26794889-e041-4737-83f1-4f850335f280.png)


_Now when your alerts fire off they should go strait to your server and get proccessed on the exchange almost instantly!_


# TradingView Alerts Format 

```
{
	"key": "678777",
	"exchange": "bybit",
	"symbol": "ETHUSD",
	"type": "Market",
	"side": "Buy",
	"qty": "1",
	"price": "1120",
	"close_position": "False",
	"cancel_orders": "True",
	"order_mode": "Both",
	"take_profit_percent": "1",
	"stop_loss_percent": "0.5"
}
```



---
| Constant |Settings Keys  |
|--|--|
|key| unique key that protects your webhook server|
|exchange | bybit, binacne-futures |
|symbol | Exchange Specific ** See Below for more |
|side|Buy or Sell		|
|type | Market or Limit		|
|order_mode| Both(Stop Loss & Take Profit Orders Used), Profit ( Omly Take Profit Orders), Stop (Only Stop Loss orders)|
|qty| amount of base currency to buy 		|
|price|  ticker in quote currency		|
|close_position| True or False 		|
|cancel_orders|True or False 		|
|take_profit_percent| any float	 (0.5)	|
|stop_loss_Percent	 |and float (0.5)		|


#### ** SYMBOLS
| EXCHANGE | SYMBOL EXAMPLE |
|--|--|
|BYBIT INVERSE| BTCUSD|
|BYBIT PERP | BTCUSDT|
|Binance Futures | BTC/USDT|

# Optional: Crowd Mood Filter

An alert can ask the bot to look at the crowd mood of the coin before it places an order. The mood is the [AssetFeed](https://assetfeed.com/market-data/api?utm_source=github&utm_medium=pr&utm_campaign=integrations&utm_content=Tradingview-Webhook-Bot) Sentiment Index: one value per day from 0 (very bearish) to 100 (very bullish).

1.) Get an API key from AssetFeed and set it as the `ASSETFEED_API_KEY` environment variable on your server (on Heroku: `heroku config:set ASSETFEED_API_KEY=your-key`).

2.) Add the mood fields to the alert message. This buy goes through only if the Bitcoin index is 55 or higher:

```
{
	"key": "678777",
	"exchange": "bybit",
	"symbol": "BTCUSDT",
	"type": "Market",
	"side": "Buy",
	"qty": "0.001",
	"close_position": "False",
	"order_mode": "Both",
	"take_profit_percent": "1",
	"stop_loss_percent": "0.5",
	"mood_asset": "bitcoin",
	"mood_min": "55"
}
```

|Settings Keys|  |
|--|--|
|mood_asset| coin slug, for example bitcoin or ethereum (not the exchange symbol; other text places no order) |
|mood_min| place the order only if the index is this value or higher |
|mood_max| place the order only if the index is this value or lower |

- Alerts without these fields work as before.
- A skipped alert places no new order. `close_position` and `cancel_orders` still work.
- If the check cannot be done (no key, API error, no value in the last 7 days), no order is placed. The server log says why.
- The index is daily and arrives with a delay: the newest value can be from the day before yesterday. The log shows its date, and the value is reused for 12 hours.
- It measures what people post, not price, and it is not a trading signal.

Tests use mocked replies: `python -m unittest test_mood_filter`
