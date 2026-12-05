"""LongTail Scout — configuration.

Single source of truth for endpoints, thresholds and attribution.
The agent works with NO API key (CoinGecko public endpoints + GeckoTerminal
public endpoints + Solana public RPC). If the user registers for the free
Long Tail Analyst key, set COINGECKO_API_KEY and the client upgrades
automatically (higher rate limits, more endpoints).
"""

import os

# --- CoinGecko -----------------------------------------------------------
COINGECKO_BASE = "https://api.coingecko.com/api/v3"
COINGECKO_API_KEY = os.environ.get("COINGECKO_API_KEY", "").strip()
# Demo-plan key goes in header x-cg-demo-api-key; paid/Analyst key goes in
# header x-cg-pro-api-key. We auto-detect: Analyst keys start with "CG-".
USE_PRO_HEADER = COINGECKO_API_KEY.startswith("CG-")

# --- GeckoTerminal (CoinGecko on-chain) -----------------------------------
GECKOTERMINAL_BASE = "https://api.geckoterminal.com/api/v2"

# --- Solana --------------------------------------------------------------
SOLANA_RPC_URL = os.environ.get(
    "SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com"
)

# --- Scan tuning ---------------------------------------------------------
# Long-tail definition: only tokens at or below this market cap are scouted.
LONGTAIL_MAX_MCAP_USD = 50_000_000
# Mega-cap floor: anything above this is not long-tail, even if trending.
MEGACAP_MIN_MCAP_USD = 500_000_000
MIN_LIQUIDITY_USD = 10_000      # ignore pools thinner than this
MIN_VOLUME_24H_USD = 5_000      # ignore pools quieter than this
MAX_CANDIDATES = 24             # candidates researched per scan
TOP_PICKS = 10                  # picks shown in the report

# Stablecoins / wrapped majors excluded from the long-tail scan.
EXCLUDED_SYMBOLS = {
    "usdt", "usdc", "dai", "usde", "usds", "fdusd", "tusd", "usdp",
    "wbtc", "weth", "wsol", "msol", "jitosol", "stsol", "sol",
    "btc", "eth", "bnb", "xrp",
}
EXCLUDED_IDS = {
    "tether", "usd-coin", "dai", "ethena-usde", "wrapped-bitcoin",
    "weth", "wrapped-solana", "solana", "bitcoin", "ethereum",
    "binancecoin", "ripple", "usd-coin-bridged",
}

# --- Rate limiting / caching ---------------------------------------------
# Public CoinGecko without a key is heavily rate-limited; be polite.
REQUEST_DELAY_SEC = 1.2
CACHE_TTL_SEC = 600             # 10-minute file cache for API responses
CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", ".cache")

# --- Attribution (required by the Long Tail Builder Kit) -----------------
ATTRIBUTION = "Data by CoinGecko API"
USER_AGENT = "LongTail-Scout/1.0 (Solana Long Tail Hackathon; AI agents track)"
