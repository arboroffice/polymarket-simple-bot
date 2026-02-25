"""
Polymarket Simple Directional Bot
Just bet UP or DOWN based on momentum. No fancy arb shit.
"""

import asyncio
import json
import os
import argparse
from datetime import datetime, timezone, timedelta

import websockets
import aiohttp
from dotenv import load_dotenv

load_dotenv()

# Try Polymarket SDK
try:
    from py_clob_client.client import ClobClient
    from py_clob_client.clob_types import OrderArgs, OrderType
    from py_clob_client.order_builder.constants import BUY
    HAS_CLOB = True
except ImportError:
    HAS_CLOB = False
    print("⚠️  Install py-clob-client for live trading")

# --- CONFIG ---
PRIVATE_KEY = os.getenv("PRIVATE_KEY", "")
FUNDER = os.getenv("FUNDER_ADDRESS", "")
BET_SIZE = float(os.getenv("BET_SIZE", "25.0"))

# Simple momentum settings
LOOKBACK_SECONDS = 60  # Look at last 60 seconds of price action
MIN_MOVE = 0.002  # 0.2% minimum move to trigger bet
BET_BEFORE_CLOSE = 15  # Bet with 15 seconds left

# Track
stats = {"bets": 0, "up": 0, "down": 0}
price_history = []


def get_5min_window():
    """Get current 5-min window times."""
    now = datetime.now(timezone.utc)
    mins = (now.minute // 5) * 5
    start = now.replace(minute=mins, second=0, microsecond=0)
    end = start + timedelta(minutes=5)
    return start, end


async def binance_stream(symbol="btcusdt"):
    """Stream Binance prices."""
    url = f"wss://stream.binance.com:9443/ws/{symbol}@trade"
    while True:
        try:
            async with websockets.connect(url) as ws:
                print(f"📡 Binance {symbol.upper()} connected")
                async for msg in ws:
                    data = json.loads(msg)
                    yield {
                        "price": float(data["p"]),
                        "time": datetime.now(timezone.utc)
                    }
        except Exception as e:
            print(f"⚠️ Reconnecting... {e}")
            await asyncio.sleep(1)


async def get_market(crypto="btc"):
    """Find active Polymarket market."""
    start, _ = get_5min_window()
    ts = int(start.timestamp())
    
    for offset in [0, 300]:
        slug = f"{crypto}-updown-5m-{ts + offset}"
        url = f"https://gamma-api.polymarket.com/markets?slug={slug}"
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(url) as r:
                    data = await r.json()
                    if data:
                        m = data[0]
                        tokens = m.get("clobTokenIds", [])
                        if len(tokens) >= 2:
                            return {"up": tokens[0], "down": tokens[1], "slug": slug}
        except:
            pass
    return None


def get_momentum():
    """
    Simple momentum: compare current price to price 60 seconds ago.
    Returns: "UP", "DOWN", or None
    """
    if len(price_history) < 2:
        return None, 0
    
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=LOOKBACK_SECONDS)
    
    # Find oldest price in lookback window
    old_price = None
    for p in price_history:
        if p["time"] >= cutoff:
            old_price = p["price"]
            break
    
    if not old_price:
        return None, 0
    
    current = price_history[-1]["price"]
    change = (current - old_price) / old_price
    
    if change > MIN_MOVE:
        return "UP", change
    elif change < -MIN_MOVE:
        return "DOWN", change
    
    return None, change


def setup_client():
    """Setup Polymarket client."""
    if not HAS_CLOB or not PRIVATE_KEY:
        return None
    try:
        client = ClobClient(
            "https://clob.polymarket.com",
            key=PRIVATE_KEY,
            chain_id=137,
            signature_type=1,
            funder=FUNDER
        )
        client.set_api_creds(client.create_or_derive_api_creds())
        return client
    except:
        return None


async def place_bet(client, token_id, size):
    """Place a market buy order."""
    if not client:
        return {"status": "dry_run"}
    
    try:
        # Market order at 0.95 - will fill if available
        order = OrderArgs(token_id=token_id, price=0.95, size=size, side=BUY)
        signed = client.create_order(order)
        return client.post_order(signed, OrderType.FOK)  # Fill or kill
    except Exception as e:
        return {"error": str(e)}


async def run(dry_run=True, crypto="btc"):
    """
    Main loop. Dead simple:
    1. Watch price
    2. Near end of 5-min window, check momentum
    3. Bet UP or DOWN based on which way it's moving
    """
    global price_history
    
    print("\n" + "=" * 50)
    print("🎲 SIMPLE DIRECTIONAL BOT")
    print(f"💰 Bet Size: ${BET_SIZE}")
    print(f"📊 Lookback: {LOOKBACK_SECONDS}s")
    print(f"📈 Min Move: {MIN_MOVE:.2%}")
    print(f"⏱️ Bet at: T-{BET_BEFORE_CLOSE}s")
    print(f"🔧 Mode: {'DRY RUN' if dry_run else 'LIVE'}")
    print("=" * 50 + "\n")
    
    client = None if dry_run else setup_client()
    
    current_window = None
    bet_placed = False
    
    async for tick in binance_stream(f"{crypto}usdt"):
        # Track prices
        price_history.append(tick)
        # Keep only last 2 mins
        cutoff = tick["time"] - timedelta(seconds=120)
        price_history = [p for p in price_history if p["time"] > cutoff]
        
        # Window management
        window_start, window_end = get_5min_window()
        if window_start != current_window:
            current_window = window_start
            bet_placed = False
            print(f"\n⏰ New window: {window_start.strftime('%H:%M')} - {window_end.strftime('%H:%M')} UTC")
        
        # Time to close
        secs_left = (window_end - tick["time"]).total_seconds()
        
        # Betting zone
        if BET_BEFORE_CLOSE >= secs_left > 5 and not bet_placed:
            direction, change = get_momentum()
            
            if direction:
                stats["bets"] += 1
                stats["up" if direction == "UP" else "down"] += 1
                
                emoji = "🟢" if direction == "UP" else "🔴"
                print("\n" + "=" * 40)
                print(f"🎲 BET #{stats['bets']}")
                print(f"{emoji} {crypto.upper()} {direction}")
                print(f"📊 Momentum: {change:.3%}")
                print(f"💰 Size: ${BET_SIZE}")
                print(f"⏱️ {secs_left:.0f}s left")
                
                # Get market & place bet
                market = await get_market(crypto)
                if market:
                    token = market["up"] if direction == "UP" else market["down"]
                    result = await place_bet(client, token, BET_SIZE)
                    print(f"📝 Result: {result}")
                else:
                    print("⚠️ No market found")
                
                print("=" * 40)
                bet_placed = True
        
        # Status
        if int(secs_left) % 15 == 0 and secs_left > BET_BEFORE_CLOSE:
            _, change = get_momentum()
            arrow = "↑" if change > 0 else "↓"
            print(f"\r{crypto.upper()} ${tick['price']:,.2f} | {arrow} {abs(change):.3%} | T-{int(secs_left)}s", end="", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", default=True)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--crypto", default="btc", choices=["btc", "eth", "sol", "xrp"])
    args = parser.parse_args()
    
    dry = not args.live
    
    try:
        asyncio.run(run(dry_run=dry, crypto=args.crypto))
    except KeyboardInterrupt:
        print(f"\n\n📊 Final: {stats}")


if __name__ == "__main__":
    main()
