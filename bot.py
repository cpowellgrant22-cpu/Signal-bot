#!/usr/bin/env python3
"""MJH Signal Bot — public Telegram bot for live market signal analysis.

Developed by M Jihan Hasan.
Standard library only. Run: python bot.py
"""

from __future__ import annotations

import html
import json
import logging
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from pathlib import Path

from database import Database
from engine import CATEGORIES, MARKETS, TIMEFRAMES, analyze, find_market

BASE_DIR = Path(__file__).resolve().parent
DHAKA = timezone(timedelta(hours=6))
PAGE_SIZE = 12
SIGNAL_COOLDOWN = 5
SCAN_COOLDOWN = 30

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("mjh-signal-bot")


def load_env() -> None:
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env()
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
ADMIN_CHAT_ID = int(os.environ.get("ADMIN_CHAT_ID", "0") or 0)
DEVELOPER_NAME = os.environ.get("DEVELOPER_NAME", "M Jihan Hasan").strip()
WEBSITE_URL = os.environ.get("WEBSITE_URL", "https://toolbazar.cv").strip()
NOTIFY_NEW_USER = os.environ.get("NOTIFY_NEW_USER", "1").strip() not in {"0", "false", "no"}
DB_PATH = os.environ.get("DB_PATH", str(BASE_DIR / "bot.db"))


class Telegram:
    def __init__(self, token: str) -> None:
        self.base = f"https://api.telegram.org/bot{token}"

    def call(self, method: str, payload: dict | None = None, timeout: int = 35) -> dict:
        request = urllib.request.Request(
            f"{self.base}/{method}",
            data=json.dumps(payload or {}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "ignore")
            raise RuntimeError(f"Telegram API {method} failed: HTTP {exc.code} {detail}") from exc
        if not result.get("ok"):
            raise RuntimeError(f"Telegram API {method} failed: {result}")
        return result

    def send(self, chat_id: int, text: str, keyboard: dict | None = None) -> dict:
        payload: dict = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if keyboard:
            payload["reply_markup"] = keyboard
        return self.call("sendMessage", payload)

    def edit(self, chat_id: int, message_id: int, text: str, keyboard: dict | None = None) -> None:
        payload: dict = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if keyboard:
            payload["reply_markup"] = keyboard
        try:
            self.call("editMessageText", payload)
        except RuntimeError as exc:
            if "message is not modified" not in str(exc):
                self.send(chat_id, text, keyboard)

    def answer_callback(self, callback_id: str, text: str = "") -> None:
        try:
            self.call("answerCallbackQuery", {"callback_query_id": callback_id, "text": text})
        except RuntimeError:
            pass


def button(text: str, data: str) -> dict:
    return {"text": text, "callback_data": data}


def keyboard(rows: list[list[dict]]) -> dict:
    return {"inline_keyboard": rows}


def home_keyboard() -> dict:
    return keyboard([
        [button("Currencies", "cat:Currencies:0"), button("Crypto", "cat:Crypto:0")],
        [button("Commodities", "cat:Commodities:0"), button("Stocks", "cat:Stocks:0")],
        [button("Top Signals", "scan"), button("Help", "help")],
        [{"text": "Open Website", "url": WEBSITE_URL}],
    ])


def category_keyboard(category: str, page: int) -> dict:
    markets = [market for market in MARKETS.values() if market.category == category]
    pages = max(1, (len(markets) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(page, pages - 1))
    current = markets[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]
    rows = []
    for index in range(0, len(current), 2):
        rows.append([
            button(market.label, f"pair:{market.key}") for market in current[index:index + 2]
        ])
    navigation = []
    if page > 0:
        navigation.append(button("Previous", f"cat:{category}:{page - 1}"))
    navigation.append(button(f"{page + 1}/{pages}", "noop"))
    if page < pages - 1:
        navigation.append(button("Next", f"cat:{category}:{page + 1}"))
    rows.append(navigation)
    rows.append([button("Home", "home")])
    return keyboard(rows)


def timeframe_keyboard(pair_key: str) -> dict:
    return keyboard([
        [button("1 minute", f"sig:{pair_key}:1m"),
         button("5 minutes", f"sig:{pair_key}:5m"),
         button("15 minutes", f"sig:{pair_key}:15m")],
        [button("Back to markets", "home")],
    ])


def signal_keyboard(pair_key: str, timeframe: str) -> dict:
    return keyboard([
        [button("Refresh signal", f"sig:{pair_key}:{timeframe}")],
        [button("1m", f"sig:{pair_key}:1m"), button("5m", f"sig:{pair_key}:5m"),
         button("15m", f"sig:{pair_key}:15m")],
        [button("Markets", "home"), {"text": "Website", "url": WEBSITE_URL}],
    ])


def esc(value: object) -> str:
    return html.escape(str(value), quote=False)


def format_price(value: float, decimals: int) -> str:
    return f"{value:,.{decimals}f}"


def dhaka_time(unix_time: int) -> str:
    return datetime.fromtimestamp(unix_time, DHAKA).strftime("%I:%M:%S %p")


def welcome_text(first_name: str = "") -> str:
    greeting = f"Welcome, {esc(first_name)}." if first_name else "Welcome."
    return (
        f"<b>MJH Signal Bot</b>\n{greeting}\n\n"
        "Live signal analysis for <b>87 markets</b> — currencies, crypto, "
        "commodities and stocks.\n\n"
        "Choose a category below, or use:\n"
        "<code>/signal BTCUSD 5m</code>\n"
        "<code>/signal EUR/USD 5m</code>\n"
        "<code>/scan</code> — strongest crypto setups\n\n"
        f"Developed by <b>{esc(DEVELOPER_NAME)}</b>"
    )


def help_text() -> str:
    return (
        "<b>How to use</b>\n\n"
        "/start — main menu\n"
        "/markets — choose a market\n"
        "/signal BTCUSD 5m — live signal\n"
        "/signal EUR/USD 5m — currency signal\n"
        "/scan — scan popular crypto markets\n"
        "/about — about this bot\n\n"
        "Timeframes: <b>1m, 5m, 15m</b>\n"
        "WAIT means indicators are not aligned. Do not force a trade.\n\n"
        "Signals are probability-based analysis, not a guarantee of profit. "
        "Test on a demo account first and never risk money you cannot afford to lose.\n\n"
        f"Developed by <b>{esc(DEVELOPER_NAME)}</b>"
    )


def signal_text(result: dict) -> str:
    market = result["market"]
    direction = result["direction"]
    icon = "🟢" if direction == "UP" else "🔴" if direction == "DOWN" else "🟡"
    arrow = "⬆" if direction == "UP" else "⬇" if direction == "DOWN" else "⏸"
    decimals = market.decimals
    change = result["change_pct"]
    lines = [
        f"{icon} <b>{esc(market.label)} — {direction} {arrow}</b>",
        f"{esc(market.category)} · {result['timeframe']} · {esc(result['source'])}",
        "",
        f"<b>Price:</b> {format_price(result['price'], decimals)} "
        f"({change:+.2f}%)",
    ]
    if result["market_open"]:
        lines.extend([
            f"<b>Confidence:</b> {result['confidence']}%",
            f"<b>Score:</b> {result['score']:+d} / 100 · {esc(result['strength'])}",
            f"<b>Entry:</b> {dhaka_time(result['entry_time'])} (Dhaka)",
            f"<b>Expiry:</b> {result['expiry_minutes']} minute"
            f"{'s' if result['expiry_minutes'] != 1 else ''}",
        ])
    else:
        last = datetime.fromtimestamp(result["last_candle_time"], DHAKA).strftime("%d %b %Y, %I:%M %p")
        lines.extend([
            "<b>Market:</b> Closed",
            f"<b>Last live candle:</b> {last} (Dhaka)",
            "Signal will resume when the market opens.",
        ])
    lines.extend([
        f"<b>Support:</b> {format_price(result['support'], decimals)}",
        f"<b>Resistance:</b> {format_price(result['resistance'], decimals)}",
        "",
        "<b>Indicators</b>",
    ])
    for row in result["indicators"]:
        marker = "🟢" if row["bias"] == "Bullish" else "🔴" if row["bias"] == "Bearish" else "⚪"
        lines.append(f"{marker} {esc(row['name'])}: {esc(row['value'])} — {esc(row['bias'])}")
    lines.extend([
        "",
        "<i>Probability-based analysis, not a guaranteed result. Demo test first.</i>",
        f"Developed by <b>{esc(DEVELOPER_NAME)}</b>",
    ])
    return "\n".join(lines)


class SignalBot:
    def __init__(self, telegram: Telegram, database: Database) -> None:
        self.telegram = telegram
        self.db = database
        self.last_signal_at: dict[int, float] = {}
        self.last_scan_at: dict[int, float] = {}

    def is_admin(self, chat_id: int, user_id: int) -> bool:
        return ADMIN_CHAT_ID != 0 and (chat_id == ADMIN_CHAT_ID or user_id == ADMIN_CHAT_ID)

    def register_user(self, user: dict, chat_id: int) -> None:
        user_id = int(user.get("id", chat_id))
        username = str(user.get("username", ""))
        first_name = str(user.get("first_name", ""))
        is_new = self.db.touch_user(user_id, username, first_name)
        if is_new and NOTIFY_NEW_USER and ADMIN_CHAT_ID and user_id != ADMIN_CHAT_ID:
            name = f"@{username}" if username else first_name or "Unknown"
            try:
                self.telegram.send(
                    ADMIN_CHAT_ID,
                    f"<b>New bot user</b>\n{esc(name)}\nChat ID: <code>{user_id}</code>\n"
                    f"Total users: <b>{self.db.stats()['users']}</b>",
                )
            except RuntimeError:
                log.exception("Could not notify admin about new user")

    def cooldown_left(self, store: dict[int, float], user_id: int, seconds: int) -> int:
        remaining = seconds - (time.time() - store.get(user_id, 0))
        return max(0, int(remaining + 0.999)) if remaining > 0 else 0

    def deliver_signal(
        self, chat_id: int, user_id: int, pair_key: str, timeframe: str,
        message_id: int | None = None,
    ) -> None:
        wait = self.cooldown_left(self.last_signal_at, user_id, SIGNAL_COOLDOWN)
        if wait:
            self.telegram.send(chat_id, f"Please wait {wait} second{'s' if wait != 1 else ''} and try again.")
            return
        market = MARKETS.get(pair_key)
        if not market or timeframe not in TIMEFRAMES:
            self.telegram.send(chat_id, "Unknown market or timeframe. Use /markets to choose one.")
            return
        self.last_signal_at[user_id] = time.time()
        try:
            result = analyze(market, timeframe)
        except Exception as exc:
            log.exception("Signal failed for %s %s", pair_key, timeframe)
            text = f"<b>{esc(market.label)}</b>\n{esc(exc)}\n\nPlease try again in a moment."
            if message_id:
                self.telegram.edit(chat_id, message_id, text, signal_keyboard(pair_key, timeframe))
            else:
                self.telegram.send(chat_id, text, signal_keyboard(pair_key, timeframe))
            return
        self.db.count_signal(user_id)
        text = signal_text(result)
        markup = signal_keyboard(pair_key, timeframe)
        if message_id:
            self.telegram.edit(chat_id, message_id, text, markup)
        else:
            self.telegram.send(chat_id, text, markup)

    def deliver_scan(self, chat_id: int, user_id: int, message_id: int | None = None) -> None:
        wait = self.cooldown_left(self.last_scan_at, user_id, SCAN_COOLDOWN)
        if wait:
            self.telegram.send(chat_id, f"Scan is cooling down. Try again in {wait} seconds.")
            return
        self.last_scan_at[user_id] = time.time()
        keys = ["BTCUSD", "ETHUSD", "BNBUSD", "SOLUSD", "XRPUSD", "DOGEUSD", "ADAUSD", "LTCUSD"]

        def run(key: str) -> dict | None:
            try:
                return analyze(MARKETS[key], "5m")
            except Exception:
                log.exception("Scan failed for %s", key)
                return None

        with ThreadPoolExecutor(max_workers=4) as executor:
            results = [result for result in executor.map(run, keys) if result]
        results.sort(key=lambda item: abs(item["score"]), reverse=True)
        lines = ["<b>Top Crypto Signals — 5m</b>", ""]
        rows = []
        for result in results:
            market = result["market"]
            icon = "🟢" if result["direction"] == "UP" else "🔴" if result["direction"] == "DOWN" else "🟡"
            lines.append(
                f"{icon} <b>{esc(market.label)}</b> — {result['direction']} · "
                f"{result['confidence']}% · Score {result['score']:+d}"
            )
            rows.append([button(f"{market.label} signal", f"sig:{market.key}:5m")])
        lines.extend([
            "",
            "<i>Strongest score first. WAIT means no clear setup.</i>",
            f"Developed by <b>{esc(DEVELOPER_NAME)}</b>",
        ])
        rows.append([button("Home", "home")])
        text = "\n".join(lines)
        if message_id:
            self.telegram.edit(chat_id, message_id, text, keyboard(rows))
        else:
            self.telegram.send(chat_id, text, keyboard(rows))
        self.db.count_signal(user_id)

    def handle_command(self, message: dict) -> None:
        chat_id = int(message["chat"]["id"])
        user = message.get("from", {})
        user_id = int(user.get("id", chat_id))
        self.register_user(user, chat_id)
        text = str(message.get("text", "")).strip()
        parts = text.split()
        command = parts[0].split("@")[0].lower() if parts else ""
        args = parts[1:]

        if command in {"/start", "/menu"}:
            self.telegram.send(chat_id, welcome_text(str(user.get("first_name", ""))), home_keyboard())
        elif command == "/markets":
            self.telegram.send(
                chat_id, "<b>Choose a market category</b>",
                keyboard([
                    [button("Currencies", "cat:Currencies:0"), button("Crypto", "cat:Crypto:0")],
                    [button("Commodities", "cat:Commodities:0"), button("Stocks", "cat:Stocks:0")],
                ]),
            )
        elif command == "/signal":
            if not args:
                self.telegram.send(
                    chat_id,
                    "Use: <code>/signal BTCUSD 5m</code>\nOr choose from /markets.",
                    home_keyboard(),
                )
                return
            market = find_market(args[0])
            timeframe = args[1].lower() if len(args) > 1 else "5m"
            if timeframe in {"1", "5", "15"}:
                timeframe += "m"
            if not market:
                self.telegram.send(chat_id, "Market not found. Use /markets to see all 87 markets.")
                return
            if timeframe not in TIMEFRAMES:
                self.telegram.send(chat_id, "Timeframe must be 1m, 5m or 15m.")
                return
            self.deliver_signal(chat_id, user_id, market.key, timeframe)
        elif command == "/scan":
            self.deliver_scan(chat_id, user_id)
        elif command in {"/help"}:
            self.telegram.send(chat_id, help_text(), home_keyboard())
        elif command == "/about":
            self.telegram.send(
                chat_id,
                "<b>MJH Signal Bot</b>\n"
                "Live analysis for 87 markets using EMA, MACD, RSI, Stochastic, "
                "Bollinger Bands, momentum, candle patterns, support/resistance and ADX.\n\n"
                f"Website: {esc(WEBSITE_URL)}\n"
                f"Developed by <b>{esc(DEVELOPER_NAME)}</b>",
                home_keyboard(),
            )
        elif command == "/stats":
            if not self.is_admin(chat_id, user_id):
                self.telegram.send(chat_id, "This command is for the admin only.")
                return
            stats = self.db.stats()
            self.telegram.send(
                chat_id,
                "<b>Bot Statistics</b>\n\n"
                f"Total users: <b>{stats['users']}</b>\n"
                f"New users (24h): <b>{stats['new_24h']}</b>\n"
                f"Active users (24h): <b>{stats['active_24h']}</b>\n"
                f"Signals served: <b>{stats['signals']}</b>",
            )
        elif command == "/broadcast":
            if not self.is_admin(chat_id, user_id):
                self.telegram.send(chat_id, "This command is for the admin only.")
                return
            broadcast_text = text[len(parts[0]):].strip() if parts else ""
            if not broadcast_text:
                self.telegram.send(chat_id, "Use: <code>/broadcast Your message</code>")
                return
            sent = failed = 0
            for target in self.db.all_chat_ids():
                try:
                    self.telegram.send(target, esc(broadcast_text))
                    sent += 1
                except RuntimeError:
                    failed += 1
                time.sleep(0.05)
            self.telegram.send(chat_id, f"Broadcast complete.\nSent: <b>{sent}</b>\nFailed: <b>{failed}</b>")
        elif command.startswith("/"):
            self.telegram.send(chat_id, "Unknown command. Use /help.", home_keyboard())
        else:
            market = find_market(text)
            if market:
                self.telegram.send(
                    chat_id, f"<b>{esc(market.label)}</b>\nChoose a timeframe.",
                    timeframe_keyboard(market.key),
                )
            else:
                self.telegram.send(chat_id, welcome_text(str(user.get("first_name", ""))), home_keyboard())

    def handle_callback(self, callback: dict) -> None:
        callback_id = str(callback.get("id", ""))
        user = callback.get("from", {})
        message = callback.get("message", {})
        chat_id = int(message.get("chat", {}).get("id", user.get("id", 0)))
        message_id = int(message.get("message_id", 0)) or None
        user_id = int(user.get("id", chat_id))
        self.register_user(user, chat_id)
        data = str(callback.get("data", ""))
        self.telegram.answer_callback(callback_id)

        if data == "noop":
            return
        if data == "home":
            if message_id:
                self.telegram.edit(chat_id, message_id, welcome_text(str(user.get("first_name", ""))), home_keyboard())
            else:
                self.telegram.send(chat_id, welcome_text(str(user.get("first_name", ""))), home_keyboard())
        elif data == "help":
            if message_id:
                self.telegram.edit(chat_id, message_id, help_text(), home_keyboard())
        elif data == "scan":
            self.deliver_scan(chat_id, user_id, message_id)
        elif data.startswith("cat:"):
            _, category, page = data.split(":", 2)
            if category in CATEGORIES and message_id:
                self.telegram.edit(
                    chat_id, message_id, f"<b>{esc(category)}</b>\nChoose a market.",
                    category_keyboard(category, int(page)),
                )
        elif data.startswith("pair:"):
            pair_key = data.split(":", 1)[1]
            market = MARKETS.get(pair_key)
            if market and message_id:
                self.telegram.edit(
                    chat_id, message_id,
                    f"<b>{esc(market.label)}</b>\n{esc(market.category)} · Choose a timeframe.",
                    timeframe_keyboard(pair_key),
                )
        elif data.startswith("sig:"):
            _, pair_key, timeframe = data.split(":", 2)
            self.deliver_signal(chat_id, user_id, pair_key, timeframe, message_id)

    def run(self) -> None:
        me = self.telegram.call("getMe")["result"]
        log.info("Bot started: @%s", me.get("username", "unknown"))
        try:
            self.telegram.call("setMyCommands", {"commands": [
                {"command": "start", "description": "Main menu"},
                {"command": "markets", "description": "Choose a market"},
                {"command": "signal", "description": "Get a live signal"},
                {"command": "scan", "description": "Top crypto signals"},
                {"command": "help", "description": "How to use"},
                {"command": "about", "description": "About this bot"},
            ]})
        except RuntimeError:
            log.exception("Could not set bot commands")

        offset = int(self.db.get_setting("update_offset", "0") or 0)
        while True:
            try:
                response = self.telegram.call(
                    "getUpdates",
                    {"offset": offset, "timeout": 30, "allowed_updates": ["message", "callback_query"]},
                    timeout=40,
                )
                for update in response.get("result", []):
                    offset = int(update["update_id"]) + 1
                    self.db.set_setting("update_offset", str(offset))
                    try:
                        if "message" in update and "text" in update["message"]:
                            self.handle_command(update["message"])
                        elif "callback_query" in update:
                            self.handle_callback(update["callback_query"])
                    except Exception:
                        log.exception("Failed to handle update %s", update.get("update_id"))
            except KeyboardInterrupt:
                log.info("Bot stopped")
                return
            except Exception:
                log.exception("Polling error; retrying in 5 seconds")
                time.sleep(5)


def main() -> int:
    if not BOT_TOKEN or BOT_TOKEN == "PASTE_YOUR_BOT_TOKEN_HERE":
        print("BOT_TOKEN is missing. Copy .env.example to .env and paste your BotFather token.")
        return 1
    if not ADMIN_CHAT_ID:
        print("ADMIN_CHAT_ID is missing in .env.")
        return 1
    bot = SignalBot(Telegram(BOT_TOKEN), Database(DB_PATH))
    bot.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
