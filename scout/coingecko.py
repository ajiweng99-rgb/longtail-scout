"""CoinGecko market-data client (public v3 API, key-optional).

Endpoints used:
  /coins/markets          Solana-ecosystem markets, top gainers
  /search/trending        what the market is looking at right now
  /coins/{id}             full token detail (mcap, volume, links, ATH/ATL)
  /coins/{id}/market_chart  7-day price history for momentum
All calls work without a key; a Demo/Analyst key (COINGECKO_API_KEY) raises
the rate limit and unlocks more endpoints.
"""

from . import config
from .http_client import get_json


def _markets_url(vs="usd", category=None, order="market_cap_desc",
                 per_page=50, page=1, price_change="24h,7d"):
    url = (
        f"{config.COINGECKO_BASE}/coins/markets?vs_currency={vs}"
        f"&order={order}&per_page={per_page}&page={page}"
        f"&sparkline=false&price_change_percentage={price_change}"
    )
    if category:
        url += f"&category={category}"
    return url


def solana_ecosystem_markets(per_page=100):
    """Top Solana-ecosystem tokens by market cap, long-tail filtered."""
    data = get_json(_markets_url(category="solana-ecosystem", per_page=per_page))
    if not data:
        return []
    out = []
    for c in data:
        symbol = (c.get("symbol") or "").lower()
        cid = (c.get("id") or "").lower()
        if symbol in config.EXCLUDED_SYMBOLS or cid in config.EXCLUDED_IDS:
            continue
        mcap = c.get("market_cap") or 0
        if mcap > config.LONGTAIL_MAX_MCAP_USD:
            continue
        out.append(c)
    return out


def top_gainers(per_page=100):
    """Biggest 24h gainers across the whole market (then long-tail filtered)."""
    data = get_json(_markets_url(order="price_change_percentage_24h_desc",
                                 per_page=per_page))
    if not data:
        return []
    out = []
    for c in data:
        symbol = (c.get("symbol") or "").lower()
        cid = (c.get("id") or "").lower()
        if symbol in config.EXCLUDED_SYMBOLS or cid in config.EXCLUDED_IDS:
            continue
        if (c.get("market_cap") or 0) > config.LONGTAIL_MAX_MCAP_USD:
            continue
        out.append(c)
    return out


def trending():
    """Currently trending coins (CoinGecko search/trending)."""
    data = get_json(f"{config.COINGECKO_BASE}/search/trending")
    if not data:
        return []
    return [c["item"] for c in data.get("coins", []) if "item" in c]


def search(query: str):
    """Resolve a symbol/name to CoinGecko coin ids (/search endpoint)."""
    data = get_json(f"{config.COINGECKO_BASE}/search?query={query}")
    if not data:
        return []
    return data.get("coins", [])


def coin_detail(coin_id: str):
    """Full detail for one coin id."""
    url = (f"{config.COINGECKO_BASE}/coins/{coin_id}"
           "?localization=false&tickers=false&market_data=true"
           "&community_data=true&developer_data=false&sparkline=false")
    return get_json(url)


def market_chart_7d(coin_id: str):
    """7-day price history (for momentum confirmation)."""
    url = (f"{config.COINGECKO_BASE}/coins/{coin_id}/market_chart"
           "?vs_currency=usd&days=7&interval=daily")
    data = get_json(url)
    if not data:
        return []
    return data.get("prices", [])
