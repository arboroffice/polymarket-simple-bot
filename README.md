# Polymarket Simple Bot

**Just bet UP or DOWN. No fancy arbitrage shit.**

## How It Works

1. Watch BTC/ETH/SOL/XRP price on Binance
2. Near end of 5-minute window, check momentum
3. If price is trending UP → bet UP
4. If price is trending DOWN → bet DOWN
5. Collect when market settles

That's it. Pure directional betting.

---

## Quick Start

```bash
# Install
pip install -r requirements.txt

# Configure
cp .env.example .env
# Add your keys

# Paper trade
python bot.py --dry-run

# Go live
python bot.py --live --crypto btc
```

---

## Settings

| Setting | Default | Description |
|---------|---------|-------------|
| BET_SIZE | $25 | Amount per bet |
| LOOKBACK_SECONDS | 60 | Check momentum over last 60s |
| MIN_MOVE | 0.2% | Minimum move to trigger bet |
| BET_BEFORE_CLOSE | 15s | Bet with 15 seconds left |

---

## Output

```
🎲 BET #5
🟢 BTC UP
📊 Momentum: +0.35%
💰 Size: $25
⏱️ 12s left
📝 Result: {filled}
```

---

## Risk

- You win if you're right, lose if you're wrong
- 5-minute windows = 288 bets/day max
- Start small, track your win rate
- This is gambling with an edge, not magic

---

## Cryptos

- `btc` - Bitcoin
- `eth` - Ethereum  
- `sol` - Solana
- `xrp` - XRP

```bash
python bot.py --live --crypto eth
```
