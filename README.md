# 🔭 LongTail Scout

**An autonomous AI research agent for Solana long-tail tokens.**
Solana Long Tail Hackathon — **AI agents track** (Superteam + CoinGecko API).

The agent runs a real loop on live data — **research, monitor, decide, act**:

1. **Monitor** — pulls live Solana long-tail data from CoinGecko
   (Solana ecosystem, top gainers, trending) and GeckoTerminal on-chain
   (trending pools, brand-new pools).
2. **Research** — enriches every candidate with on-chain pool/token detail
   and **verifies the token mint on Solana mainnet** via public RPC
   (supports both the SPL Token program and Token-2022).
3. **Decide** — scores each candidate 0–100 with a transparent model
   (Momentum 30 · Liquidity 25 · Volume 20 · Discovery 15 · Risk −25)
   and a verdict: **SCOUT ≥ 70 · WATCH 45–69 · AVOID < 45**.
4. **Act** — publishes a structured scout report (Markdown + a
   self-contained HTML dashboard), maintains a persistent watchlist, and
   surfaces high-conviction SCOUT signals. It never trades and never
   moves funds.

## Quickstart

```bash
pip install -r requirements.txt   # requests only
python scout.py scan              # full live scan -> report + dashboard
python scout.py research BONK     # deep dive: symbol, CoinGecko id, or mint
python scout.py watch             # scan + show only what changed vs last run
python scout.py serve --port 8000 # scan, then serve the dashboard locally
```

No API key needed — the agent runs on CoinGecko's public endpoints,
GeckoTerminal's public on-chain API, and Solana's public RPC. To raise
rate limits, set `COINGECKO_API_KEY` (free Demo key, or the free Analyst
key given to registered Long Tail builders until 31 Dec 2026). See
`.env.example`. **Never commit a real key.**

## How CoinGecko API is used

CoinGecko data is the core of every decision the agent makes — not a
display layer. The agent calls the CoinGecko API (`scout/coingecko.py`):

- `/coins/markets` — Solana-ecosystem markets and top gainers, the
  starting candidate list for every scan.
- `/search/trending` — what the market is looking at right now; feeds
  the Discovery score.
- `/coins/{id}` — full token detail (market cap, volume, links,
  ATH/ATL) for every candidate.
- `/coins/{id}/market_chart` — 7-day price history; drives the
  Momentum score (24h / 6h / 1h legs).
- `/search` — resolves a symbol or name to CoinGecko coin ids for
  `scout.py research`.

On-chain pool data comes from GeckoTerminal
(`/networks/solana/trending_pools`, `/new_pools`, `/pools/{address}`,
`/tokens/{mint}`) and feeds the Liquidity, Volume and Risk scores;
every mint is then verified against Solana mainnet RPC. Without
CoinGecko data there is no candidate list, no momentum, and no score.

## Output

- `data/reports/scout-<timestamp>.md` — the scout report
- `data/reports/scout-<timestamp>.html` — the dashboard
- `data/reports/latest.html` — always the newest dashboard
- `data/watchlist.json` — persistent watchlist state across runs

## How the score works

| Component | Max | What it measures |
|---|---|---|
| Momentum | 30 | 24h / 6h / 1h price action, capped per leg |
| Liquidity | 25 | Absolute liquidity + liquidity/FDV (can you exit?) |
| Volume | 20 | 24h volume + volume/liquidity (real trading, not wash) |
| Discovery | 15 | Trending presence, fresh launch, transaction activity |
| Risk | −25 | Unverified mint, single pool, no CoinGecko id, thin liquidity, hard crash (−40% day = −15) |

A token down 40%+ in 24h is capped hard no matter how good its
liquidity looks — that is distribution, not opportunity.

## Why this is a real agent, not a dashboard

- It **decides**: every token gets a verdict and a reason list, and the
  agent says plainly when nothing clears the bar ("No SCOUT signals").
- It **remembers**: the watchlist persists first-seen / best-score /
  verdict changes across runs, so `watch` shows what actually changed.
- It **verifies on-chain**: a token is only trusted when its mint exists
  on Solana mainnet under a real token program.
- It **acts**: it publishes research (reports + dashboard) and raises
  signals — the deliverable, not a trade.

## Attribution

Data by CoinGecko API · Solana data via public mainnet RPC.
