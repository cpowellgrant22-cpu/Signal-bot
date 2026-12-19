"""Live market data and signal engine for MJH Signal Bot.

Developed by M Jihan Hasan.
Standard library only — no pip packages required.
"""

from __future__ import annotations

import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

TIMEFRAMES = {"1m": 1, "5m": 5, "15m": 15}
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


@dataclass(frozen=True)
class Market:
    key: str
    label: str
    category: str
    source: str
    symbol: str
    decimals: int


def _build_markets() -> dict[str, Market]:
    markets: dict[str, Market] = {}

    currencies = {
        "EURUSD": ("EUR/USD", "EURUSD=X", 5), "GBPUSD": ("GBP/USD", "GBPUSD=X", 5),
        "USDJPY": ("USD/JPY", "USDJPY=X", 3), "AUDUSD": ("AUD/USD", "AUDUSD=X", 5),
        "USDCAD": ("USD/CAD", "USDCAD=X", 5), "USDCHF": ("USD/CHF", "USDCHF=X", 5),
        "NZDUSD": ("NZD/USD", "NZDUSD=X", 5), "EURGBP": ("EUR/GBP", "EURGBP=X", 5),
        "EURJPY": ("EUR/JPY", "EURJPY=X", 3), "GBPJPY": ("GBP/JPY", "GBPJPY=X", 3),
        "AUDJPY": ("AUD/JPY", "AUDJPY=X", 3), "EURCHF": ("EUR/CHF", "EURCHF=X", 5),
        "GBPCHF": ("GBP/CHF", "GBPCHF=X", 5), "NZDJPY": ("NZD/JPY", "NZDJPY=X", 3),
        "CADJPY": ("CAD/JPY", "CADJPY=X", 3), "AUDCAD": ("AUD/CAD", "AUDCAD=X", 5),
        "EURAUD": ("EUR/AUD", "EURAUD=X", 5), "GBPAUD": ("GBP/AUD", "GBPAUD=X", 5),
        "AUDNZD": ("AUD/NZD", "AUDNZD=X", 5), "EURCAD": ("EUR/CAD", "EURCAD=X", 5),
        "GBPCAD": ("GBP/CAD", "GBPCAD=X", 5), "EURNZD": ("EUR/NZD", "EURNZD=X", 5),
        "GBPNZD": ("GBP/NZD", "GBPNZD=X", 5), "NZDCAD": ("NZD/CAD", "NZDCAD=X", 5),
        "NZDCHF": ("NZD/CHF", "NZDCHF=X", 5), "CADCHF": ("CAD/CHF", "CADCHF=X", 5),
        "CHFJPY": ("CHF/JPY", "CHFJPY=X", 3), "AUDCHF": ("AUD/CHF", "AUDCHF=X", 5),
        "USDBDT": ("USD/BDT", "BDT=X", 4), "USDINR": ("USD/INR", "INR=X", 4),
        "USDBRL": ("USD/BRL", "BRL=X", 4), "USDARS": ("USD/ARS", "ARS=X", 4),
        "USDPHP": ("USD/PHP", "PHP=X", 4), "USDIDR": ("USD/IDR", "IDR=X", 2),
        "USDEGP": ("USD/EGP", "EGP=X", 4), "USDCOP": ("USD/COP", "COP=X", 2),
        "USDDZD": ("USD/DZD", "DZD=X", 4), "USDPKR": ("USD/PKR", "PKR=X", 4),
        "USDZAR": ("USD/ZAR", "ZAR=X", 4), "USDMXN": ("USD/MXN", "MXN=X", 4),
        "USDTRY": ("USD/TRY", "TRY=X", 4), "USDPLN": ("USD/PLN", "PLN=X", 4),
        "USDTHB": ("USD/THB", "THB=X", 4), "USDSGD": ("USD/SGD", "SGD=X", 5),
    }
    for key, (label, symbol, decimals) in currencies.items():
        markets[key] = Market(key, label, "Currencies", "yahoo", symbol, decimals)

    crypto = {
        "BTCUSD": ("BTC/USD", "BTCUSDT", 2), "ETHUSD": ("ETH/USD", "ETHUSDT", 2),
        "BNBUSD": ("BNB/USD", "BNBUSDT", 2), "SOLUSD": ("SOL/USD", "SOLUSDT", 3),
        "XRPUSD": ("XRP/USD", "XRPUSDT", 4), "DOGEUSD": ("DOGE/USD", "DOGEUSDT", 5),
        "ADAUSD": ("ADA/USD", "ADAUSDT", 4), "LTCUSD": ("LTC/USD", "LTCUSDT", 2),
        "TRXUSD": ("TRX/USD", "TRXUSDT", 5), "DOTUSD": ("DOT/USD", "DOTUSDT", 3),
        "LINKUSD": ("LINK/USD", "LINKUSDT", 3), "AVAXUSD": ("AVAX/USD", "AVAXUSDT", 3),
        "ATOMUSD": ("ATOM/USD", "ATOMUSDT", 3), "NEARUSD": ("NEAR/USD", "NEARUSDT", 3),
        "UNIUSD": ("UNI/USD", "UNIUSDT", 3), "BCHUSD": ("BCH/USD", "BCHUSDT", 2),
    }
    for key, (label, symbol, decimals) in crypto.items():
        markets[key] = Market(key, label, "Crypto", "binance", symbol, decimals)

    commodities = {
        "XAUUSD": ("Gold (XAU/USD)", "GC=F", 2), "XAGUSD": ("Silver (XAG/USD)", "SI=F", 3),
        "USOIL": ("Crude Oil WTI", "CL=F", 2), "UKOIL": ("Brent Oil", "BZ=F", 2),
        "NATGAS": ("Natural Gas", "NG=F", 3), "COPPER": ("Copper", "HG=F", 4),
        "PLATINUM": ("Platinum", "PL=F", 2), "PALLADIUM": ("Palladium", "PA=F", 2),
        "CORN": ("Corn", "ZC=F", 2), "WHEAT": ("Wheat", "ZW=F", 2),
        "COFFEE": ("Coffee", "KC=F", 2), "SUGAR": ("Sugar", "SB=F", 3),
    }
    for key, (label, symbol, decimals) in commodities.items():
        markets[key] = Market(key, label, "Commodities", "yahoo", symbol, decimals)

    stocks = {
        "AAPL": ("Apple", "AAPL"), "MSFT": ("Microsoft", "MSFT"), "NVDA": ("NVIDIA", "NVDA"),
        "AMZN": ("Amazon", "AMZN"), "GOOGL": ("Alphabet", "GOOGL"), "META": ("Meta", "META"),
        "TSLA": ("Tesla", "TSLA"), "NFLX": ("Netflix", "NFLX"), "AMD": ("AMD", "AMD"),
        "INTC": ("Intel", "INTC"), "BA": ("Boeing", "BA"), "DIS": ("Disney", "DIS"),
        "SPX": ("S&P 500", "^GSPC"), "NASDAQ": ("NASDAQ", "^IXIC"), "DJI": ("Dow Jones", "^DJI"),
    }
    for key, (label, symbol) in stocks.items():
        markets[key] = Market(key, label, "Stocks", "yahoo", symbol, 2)

    return markets


MARKETS = _build_markets()
CATEGORIES = ["Currencies", "Crypto", "Commodities", "Stocks"]
_cache: dict[str, tuple[float, object]] = {}


def find_market(text: str) -> Market | None:
    """Accept BTCUSD, BTC/USD, btc, EUR/USD, gold, apple and similar input."""
    if not text:
        return None
    raw = text.strip().upper()
    compact = raw.replace("/", "").replace("-", "").replace(" ", "")
    if compact in MARKETS:
        return MARKETS[compact]
    aliases = {
        "BTC": "BTCUSD", "ETH": "ETHUSD", "BNB": "BNBUSD", "SOL": "SOLUSD",
        "XRP": "XRPUSD", "DOGE": "DOGEUSD", "GOLD": "XAUUSD", "XAU": "XAUUSD",
        "SILVER": "XAGUSD", "XAG": "XAGUSD", "OIL": "USOIL", "APPLE": "AAPL",
        "TESLA": "TSLA", "GOOGLE": "GOOGL", "EUR": "EURUSD", "GBP": "GBPUSD",
    }
    if compact in aliases:
        return MARKETS[aliases[compact]]
    for market in MARKETS.values():
        if raw == market.label.upper():
            return market
    return None


def _get_json(url: str, ttl: int):
    cached = _cache.get(url)
    if cached and time.time() - cached[0] < ttl:
        return cached[1]
    request = urllib.request.Request(
        url, headers={"Accept": "application/json", "User-Agent": USER_AGENT}
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            data = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        if cached:
            return cached[1]
        raise RuntimeError("Live data source is not responding right now.") from exc
    _cache[url] = (time.time(), data)
    return data


def fetch_candles(market: Market, timeframe: str) -> tuple[list[dict], str]:
    if timeframe not in TIMEFRAMES:
        raise ValueError("Unknown timeframe.")
    ttl = 15 if timeframe == "1m" else 30 if timeframe == "5m" else 60
    candles: list[dict] = []

    if market.source == "binance":
        rows = None
        for host in (
            "data-api.binance.vision", "api.binance.com", "api1.binance.com",
            "api2.binance.com", "api3.binance.com",
        ):
            url = (
                f"https://{host}/api/v3/klines?symbol={urllib.parse.quote(market.symbol)}"
                f"&interval={timeframe}&limit=150"
            )
            try:
                candidate = _get_json(url, ttl)
                if isinstance(candidate, list) and candidate and isinstance(candidate[0], list):
                    rows = candidate
                    break
            except RuntimeError:
                continue
        if rows is None:
            fallback = Market(
                market.key, market.label, market.category, "yahoo",
                market.symbol.replace("USDT", "-USD"), market.decimals,
            )
            return fetch_candles(fallback, timeframe)
        for row in rows:
            candles.append({
                "t": int(row[0]) // 1000,
                "o": float(row[1]), "h": float(row[2]),
                "l": float(row[3]), "c": float(row[4]),
            })
        source_name = "Binance"
    else:
        range_value = "1d" if timeframe == "1m" else "2d" if timeframe == "5m" else "5d"
        symbol = urllib.parse.quote(market.symbol, safe="")
        url = (
            f"https://query2.finance.yahoo.com/v8/finance/chart/{symbol}"
            f"?interval={timeframe}&range={range_value}&includePrePost=false"
        )
        data = _get_json(url, ttl)
        try:
            result = data["chart"]["result"][0]
            timestamps = result["timestamp"]
            quote = result["indicators"]["quote"][0]
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError("No live data is available for this market right now.") from exc
        for i, ts in enumerate(timestamps):
            values = [quote[field][i] for field in ("open", "high", "low", "close")]
            if any(value is None for value in values):
                continue
            candles.append({
                "t": int(ts), "o": float(values[0]), "h": float(values[1]),
                "l": float(values[2]), "c": float(values[3]),
            })
        source_name = "Yahoo Finance"

    candles.sort(key=lambda candle: candle["t"])
    candles = candles[-150:]
    if len(candles) < 40:
        raise RuntimeError("Not enough live candles for this market yet.")
    return candles, source_name


def ema_series(data: list[float], period: int) -> list[float]:
    factor = 2 / (period + 1)
    output: list[float] = []
    value = data[0]
    for index, item in enumerate(data):
        value = item if index == 0 else item * factor + value * (1 - factor)
        output.append(value)
    return output


def rsi(data: list[float], period: int = 14) -> float:
    if len(data) < period + 1:
        return 50.0
    gain = loss = 0.0
    for index in range(len(data) - period, len(data)):
        change = data[index] - data[index - 1]
        if change > 0:
            gain += change
        else:
            loss -= change
    if loss <= 0:
        return 100.0
    return 100 - 100 / (1 + (gain / period) / (loss / period))


def macd(data: list[float]) -> dict:
    ema12 = ema_series(data, 12)
    ema26 = ema_series(data, 26)
    line = [a - b for a, b in zip(ema12, ema26)]
    signal = ema_series(line, 9)
    return {
        "hist": line[-1] - signal[-1],
        "prev_hist": line[-2] - signal[-2],
    }


def stochastic(candles: list[dict], period: int = 14) -> float:
    recent = candles[-period:]
    high = max(c["h"] for c in recent)
    low = min(c["l"] for c in recent)
    if high <= low:
        return 50.0
    return (candles[-1]["c"] - low) / (high - low) * 100


def bollinger(data: list[float], period: int = 20) -> dict:
    recent = data[-period:]
    middle = sum(recent) / period
    deviation = math.sqrt(sum((item - middle) ** 2 for item in recent) / period)
    return {"mid": middle, "upper": middle + 2 * deviation, "lower": middle - 2 * deviation}


def atr(candles: list[dict], period: int = 14) -> float:
    ranges = []
    for index in range(1, len(candles)):
        candle, previous = candles[index], candles[index - 1]
        ranges.append(max(
            candle["h"] - candle["l"],
            abs(candle["h"] - previous["c"]),
            abs(candle["l"] - previous["c"]),
        ))
    recent = ranges[-period:]
    return sum(recent) / len(recent) if recent else 0.0


def adx(candles: list[dict], period: int = 14) -> float:
    if len(candles) < period * 2 + 1:
        return 0.0
    tr_sum = plus_sum = minus_sum = 0.0
    dx_values: list[float] = []
    for index in range(1, len(candles)):
        candle, previous = candles[index], candles[index - 1]
        up = candle["h"] - previous["h"]
        down = previous["l"] - candle["l"]
        plus_dm = up if up > down and up > 0 else 0.0
        minus_dm = down if down > up and down > 0 else 0.0
        true_range = max(
            candle["h"] - candle["l"],
            abs(candle["h"] - previous["c"]),
            abs(candle["l"] - previous["c"]),
        )
        if index <= period:
            tr_sum += true_range
            plus_sum += plus_dm
            minus_sum += minus_dm
            continue
        tr_sum = tr_sum - tr_sum / period + true_range
        plus_sum = plus_sum - plus_sum / period + plus_dm
        minus_sum = minus_sum - minus_sum / period + minus_dm
        if tr_sum <= 0:
            continue
        plus_di = 100 * plus_sum / tr_sum
        minus_di = 100 * minus_sum / tr_sum
        if plus_di + minus_di > 0:
            dx_values.append(100 * abs(plus_di - minus_di) / (plus_di + minus_di))
    if not dx_values:
        return 0.0
    recent = dx_values[-period:]
    return sum(recent) / len(recent)


def candle_pattern(candles: list[dict]) -> tuple[str, int]:
    previous, current = candles[-2], candles[-1]
    body = abs(current["c"] - current["o"])
    full_range = max(current["h"] - current["l"], 1e-12)
    upper = current["h"] - max(current["o"], current["c"])
    lower = min(current["o"], current["c"]) - current["l"]
    if (previous["c"] < previous["o"] and current["c"] > current["o"]
            and current["c"] >= previous["o"] and current["o"] <= previous["c"]):
        return "Bullish Engulfing", 12
    if (previous["c"] > previous["o"] and current["c"] < current["o"]
            and current["c"] <= previous["o"] and current["o"] >= previous["c"]):
        return "Bearish Engulfing", -12
    if lower > body * 2 and upper < body * 0.6 and body / full_range > 0.08:
        return "Hammer", 8
    if upper > body * 2 and lower < body * 0.6 and body / full_range > 0.08:
        return "Shooting Star", -8
    if body / full_range < 0.1:
        return "Doji", 0
    if current["c"] >= current["o"]:
        return "Bullish Candle", 3
    return "Bearish Candle", -3


def _bias(points: int) -> str:
    return "Bullish" if points > 0 else "Bearish" if points < 0 else "Neutral"


def analyze(market: Market, timeframe: str) -> dict:
    candles, source_name = fetch_candles(market, timeframe)
    closes = [candle["c"] for candle in candles]
    price = closes[-1]
    ema9 = ema_series(closes, 9)
    ema21 = ema_series(closes, 21)
    rsi_value = rsi(closes)
    macd_value = macd(closes)
    stoch_value = stochastic(candles)
    bands = bollinger(closes)
    atr_value = atr(candles)
    adx_value = adx(candles)
    pattern_name, pattern_points = candle_pattern(candles)
    recent = candles[-30:]
    support = min(candle["l"] for candle in recent)
    resistance = max(candle["h"] for candle in recent)
    range_position = (price - support) / max(resistance - support, 1e-12)

    indicators: list[dict] = []
    score = 0

    def add(name: str, value: str, points: int) -> None:
        nonlocal score
        score += points
        indicators.append({
            "name": name, "value": value, "bias": _bias(points), "points": points,
        })

    ema_diff_pct = (ema9[-1] - ema21[-1]) / max(price, 1e-12) * 100
    add(
        "Trend (EMA 9/21)",
        "EMA 9 above EMA 21" if ema_diff_pct >= 0 else "EMA 9 below EMA 21",
        24 if ema_diff_pct > 0.02 else -24 if ema_diff_pct < -0.02 else 0,
    )
    add(
        "MACD",
        "Histogram positive" if macd_value["hist"] >= 0 else "Histogram negative",
        (24 if macd_value["hist"] > macd_value["prev_hist"] else 14)
        if macd_value["hist"] > 0
        else (-24 if macd_value["hist"] < macd_value["prev_hist"] else -14),
    )
    add(
        "RSI (14)", f"{rsi_value:.1f}",
        8 if rsi_value < 30 else -8 if rsi_value > 70 else 12 if rsi_value > 55
        else -12 if rsi_value < 45 else 0,
    )
    add(
        "Stochastic (14)", f"{stoch_value:.1f}",
        6 if stoch_value < 20 else -6 if stoch_value > 80 else 6 if stoch_value > 60
        else -6 if stoch_value < 40 else 0,
    )
    add(
        "Bollinger Bands",
        "At upper band" if price >= bands["upper"] else "At lower band"
        if price <= bands["lower"] else "Above midline" if price > bands["mid"] else "Below midline",
        -6 if price >= bands["upper"] else 6 if price <= bands["lower"]
        else 6 if price > bands["mid"] else -6,
    )
    momentum = (price - closes[-11]) / atr_value if atr_value > 0 else 0.0
    add(
        "Momentum (10)", f"{momentum:.2f} x ATR",
        8 if momentum > 1.5 else 4 if momentum > 0.5 else -8 if momentum < -1.5
        else -4 if momentum < -0.5 else 0,
    )
    add("Candle Pattern", pattern_name, pattern_points)
    add(
        "Support / Resistance",
        "Near support" if range_position < 0.12 else "Near resistance"
        if range_position > 0.88 else "Mid range",
        8 if range_position < 0.12 else -8 if range_position > 0.88 else 0,
    )
    indicators.append({
        "name": "Trend Strength (ADX)",
        "value": f"{adx_value:.1f}",
        "bias": "Strong trend" if adx_value >= 25 else "Moderate trend" if adx_value >= 16 else "Sideways",
        "points": 0,
    })

    score = max(-100, min(100, score))
    absolute = abs(score)
    direction = "WAIT" if absolute < 22 else "UP" if score > 0 else "DOWN"
    if adx_value < 16 and absolute < 35:
        direction = "WAIT"
    confidence = (
        min(55, round(35 + absolute / 2))
        if direction == "WAIT"
        else min(82, round(52 + absolute * 0.36))
    )
    if adx_value < 16 and direction != "WAIT":
        confidence = min(confidence, 58)

    timeframe_minutes = TIMEFRAMES[timeframe]
    now = int(time.time())
    last_candle_time = candles[-1]["t"]
    market_open = now - last_candle_time <= max(1200, timeframe_minutes * 360)
    if not market_open:
        direction = "WAIT"
        confidence = 0

    return {
        "market": market,
        "timeframe": timeframe,
        "direction": direction,
        "confidence": confidence,
        "score": score,
        "strength": (
            "Market closed" if not market_open else "No clear setup" if direction == "WAIT"
            else "Strong" if absolute >= 60 else "Moderate" if absolute >= 40 else "Weak"
        ),
        "price": price,
        "change_pct": (price - closes[0]) / max(closes[0], 1e-12) * 100,
        "support": support,
        "resistance": resistance,
        "indicators": indicators,
        "market_open": market_open,
        "last_candle_time": last_candle_time,
        "server_time": now,
        "entry_time": int(math.ceil((now + 1) / (timeframe_minutes * 60)) * timeframe_minutes * 60),
        "expiry_minutes": timeframe_minutes,
        "source": source_name,
    }
