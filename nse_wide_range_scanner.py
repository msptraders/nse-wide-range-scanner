import json
import os
import time
from calendar import monthrange
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
import yfinance as yf

DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK_WIDE_RANGE", "")
IST = ZoneInfo("Asia/Kolkata")

# NSE FnO universe: Dec 30, 2026
# 218 baseline - 1 INOXWIND + 7 new = 224 unique stocks
WATCHLIST = [
    "360ONE", "ABB", "ACUTAAS", "ADANIENSOL", "ADANIENT", "ADANIGREEN",
    "ADANIPORTS", "ADANIPOWER", "ABCAPITAL", "ALKEM", "AMBER", "AMBUJACEM",
    "ANANDRATHI", "ANGELONE", "APARINDS", "APLAPOLLO", "APOLLOHOSP",
    "ASHOKLEY", "ASIANPAINT", "ASTRAL", "ATHERENERG", "AUBANK", "AUROPHARMA",
    "DMART", "AXISBANK", "BAJAJ-AUTO", "BAJFINANCE", "BAJAJFINSV",
    "BANDHANBNK", "BANKBARODA", "BANKINDIA", "MAHABANK", "BDL", "BEL",
    "BHARATFORG", "BHEL", "BPCL", "BHARTIARTL", "BIOCON", "BLUESTARCO",
    "BOSCHLTD", "BRITANNIA", "BSE", "CANBK", "CDSL", "CGPOWER", "CHOLAFIN",
    "CIPLA", "CUB", "COALINDIA", "COCHINSHIP", "COFORGE", "COLPAL", "CAMS",
    "CONCOR", "COROMANDEL", "CROMPTON", "CUMMINSIND", "DABUR", "DATAPATTNS",
    "DELHIVERY", "DIVISLAB", "DIXON", "DLF", "DRREDDY", "EICHERMOT",
    "ETERNAL", "FEDERALBNK", "FORCEMOT", "FORTIS", "NYKAA", "GAIL", "GVT&D",
    "GLENMARK", "GMRAIRPORT", "GODFRYPHLP", "GODREJCP", "GODREJPROP",
    "GRASIM", "HAVELLS", "HCLTECH", "HDFCAMC", "HDFCBANK", "HDFCLIFE",
    "HEROMOTOCO", "HINDALCO", "HAL", "HINDPETRO", "HINDUNILVR", "HINDZINC",
    "POWERINDIA", "HYUNDAI", "ICICIBANK", "ICICILIFE", "ICICIGI", "IDFCFIRSTB",
    "INDIANB", "INDHOTEL", "IOC", "IRFC", "INDUSTOWER", "INDUSINDBK",
    "NAUKRI", "INFY", "INDIGO", "ITC", "JINDALSTEL", "JIOFIN", "JSWENERGY",
    "JSWSTEEL", "JUBLFOOD", "KALYANKJIL", "KARURVYSYA", "KAYNES", "KEI",
    "KFINTECH", "KOTAKBANK", "KPITTECH", "LTF", "LT", "LAURUSLABS",
    "LICHSGFIN", "LICI", "LODHA", "LTM", "LUPIN", "M&M", "MANAPPURAM",
    "MANKIND", "MARICO", "MARUTI", "MFSL", "MAXHEALTH", "MAZDOCK",
    "MOTILALOFS", "MPHASIS", "MCX", "MUTHOOTFIN", "NATIONALUM", "NAVINFLUOR",
    "NBCC", "NESTLEIND", "NHPC", "NAM-INDIA", "NMDC", "NTPC", "OBEROIRLTY",
    "ONGC", "OIL", "PAYTM", "OFSS", "PAGEIND", "PATANJALI", "POLICYBZR",
    "PERSISTENT", "PETRONET", "PGEL", "PHOENIXLTD", "PIIND", "PIDILITIND",
    "PNBHOUSING", "POLYCAB", "PFC", "POWERGRID", "PREMIERENE", "PRESTIGE",
    "PNB", "RADICO", "RVNL", "RBLBANK", "RECLTD", "RELIANCE", "SAGILITY",
    "MOTHERSON", "SBICARD", "SBILIFE", "SHREECEM", "SHRIRAMFIN", "SIEMENS",
    "ENRIN", "SOLARINDS", "SONACOMS", "SRF", "SBIN", "SAIL", "SUNPHARMA",
    "SUPREMEIND", "SUZLON", "SWIGGY", "SYRMA", "TCS", "TATACONSUM",
    "TATAELXSI", "TMPV", "TATAPOWER", "TATASTEEL", "TECHM", "TITAN",
    "TORNTPHARM", "TRENT", "TIINDIA", "TVSMOTOR", "UJJIVANSFB", "ULTRACEMCO",
    "UNIONBANK", "UNITDSPR", "UNOMINDA", "UPL", "VBL", "VEDL", "VMM",
    "IDEA", "VOLTAS", "WAAREEENER", "WIPRO", "YESBANK", "ZYDUSLIFE",
    "CUPID", "GROWW", "HBLENGINE", "LENSKART", "LLOYDSME", "TDPOWERSYS",
    "WOCKPHARMA",
]

STATE_FILE = Path("wide_range_alerted.json")
SMA_LENGTH = 10
RANGE_MULTIPLIER = 2.0


def should_run(now):
    if os.getenv("MANUAL_RUN", "").lower() == "true":
        print("Manual run requested; bypassing month-end guard.")
        return True
    last_day = monthrange(now.year, now.month)[1]
    if now.day != last_day:
        print(f"Not month-end. Today {now.date()}, last day {last_day}. Skipping.")
        return False
    return True


def load_state():
    if not STATE_FILE.exists():
        return {}
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if not isinstance(state, dict):
            print("WARNING: State file is not a JSON object; starting with empty state.")
            return {}
        return state
    except (OSError, json.JSONDecodeError) as error:
        print(f"WARNING: Could not read state file: {error}. Starting with empty state.")
        return {}


def save_state(state):
    temporary_file = STATE_FILE.with_suffix(".tmp")
    temporary_file.write_text(
        json.dumps(state, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    temporary_file.replace(STATE_FILE)


def check_wide_range(symbol, now):
    try:
        data = yf.Ticker(f"{symbol}.NS").history(period="2y", interval="1mo")
    except Exception as error:
        print(f"{symbol}: yfinance error: {error}")
        return None

    if data is None or data.empty:
        print(f"{symbol}: No monthly data.")
        return None

    # Exclude the current, still-forming calendar month.
    closed = data[
        [(timestamp.year, timestamp.month) < (now.year, now.month)
         for timestamp in data.index]
    ].copy()

    if len(closed) < SMA_LENGTH + 1:
        print(f"{symbol}: Insufficient closed monthly history.")
        return None

    closed["MonthlyRange"] = closed["High"] - closed["Low"]

    # The latest closed candle is last month; target is two months ago.
    target = closed.iloc[-2]

    # Ten monthly ranges ending at and including the target candle.
    sma_window = closed["MonthlyRange"].iloc[-11:-1]
    if len(sma_window) != SMA_LENGTH:
        print(f"{symbol}: Invalid SMA window.")
        return None

    average_range = float(sma_window.mean())
    target_range = float(target["MonthlyRange"])

    if average_range <= 0:
        print(f"{symbol}: Invalid average range.")
        return None

    if target_range > average_range * RANGE_MULTIPLIER:
        return {
            "month": target.name.strftime("%Y-%m"),
            "range": target_range,
            "average": average_range,
            "high": float(target["High"]),
            "low": float(target["Low"]),
            "close": float(target["Close"]),
        }

    return None


def send_alert(symbol, data):
    if not DISCORD_WEBHOOK:
        print(
            f"{symbol}: DISCORD_WEBHOOK_WIDE_RANGE is not configured; "
            "alert not sent and state will not be updated."
        )
        return False

    title = f"{symbol} - Wide Range Month (2 Months Ago)"
    embed = {
        "title": title,
        "color": 0xF39C12,
        "description": (
            f"Month: {data['month']}\n"
            f"Monthly Range: {data['range']:.2f}\n"
            f"Avg Range (10 months): {data['average']:.2f}\n"
            f"2x Avg Range: {data['average'] * RANGE_MULTIPLIER:.2f}\n"
            f"Month High: {data['high']:.2f} | Month Low: {data['low']:.2f}\n"
            f"Month Close: {data['close']:.2f}"
        ),
    }
    payload = {"username": "MSP Wide Range Scanner", "embeds": [embed]}

    try:
        response = requests.post(DISCORD_WEBHOOK, json=payload, timeout=15)
        response.raise_for_status()
        print(f"Discord alert sent: {title}")
        return True
    except Exception as error:
        print(f"{symbol}: Discord delivery failed: {error}")
        return False


def main():
    now = datetime.now(IST)

    print("=" * 60)
    print("MSP WIDE RANGE SCANNER")
    print(f"IST Time: {now.isoformat()}")
    print(f"Watchlist: {len(WATCHLIST)} stocks")
    print("=" * 60)

    if not should_run(now):
        return

    if len(WATCHLIST) != 224 or len(set(WATCHLIST)) != 224:
        print(
            f"ERROR: Watchlist count is {len(WATCHLIST)}, "
            f"unique {len(set(WATCHLIST))}. Expected 224. Stopping."
        )
        return

    state = load_state()
    state_changed = False

    for symbol in WATCHLIST:
        try:
            result = check_wide_range(symbol, now)
            if result is None:
                continue

            target_month = result["month"]
            if state.get(symbol) == target_month:
                print(f"{symbol}: already alerted for {target_month}")
                continue

            # Mark as alerted only after Discord confirms successful delivery.
            if send_alert(symbol, result):
                state[symbol] = target_month
                state_changed = True

            time.sleep(0.3)

        except Exception as error:
            print(f"Error scanning {symbol}: {error}")
            continue

    if state_changed or not STATE_FILE.exists():
        save_state(state)

    print("Wide range scanner complete")


if __name__ == "__main__":
    main()
