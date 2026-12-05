"""GeckoTerminal on-chain client (CoinGecko's DEX API, no key needed).

This is where the long tail actually lives: freshly created Solana pools,
trending pools by volume, and per-pool liquidity / transaction data.
Endpoints used:
  /networks/solana/trending_pools   pools with the most 24h volume
  /networks/solana/new_pools        most recently created pools
  /networks/solana/pools/{addr}     one pool in depth
  /networks/solana/tokens/{addr}    one token's on-chain data
"""

from . import config
from .http_client import get_json


def _url(path: str) -> str:
    return f"{config.GECKOTERMINAL_BASE}{path}"


def _pool_row(pool: dict) -> dict:
    a = pool.get("attributes", {})
    vol = a.get("volume_usd", {}) or {}
    txns = a.get("transactions", {}) or {}
    price = a.get("price_change_percentage", {}) or {}
    return {
        "pool_address": pool.get("id", "").replace("solana_", ""),
        "name": a.get("name", ""),
        "base_token": (a.get("base_token_price_usd") is not None),
        "price_usd": _to_float(a.get("base_token_price_usd")),
        "fdv_usd": _to_float(a.get("fdv_usd")),
        "liquidity_usd": _to_float(a.get("reserve_in_usd")),
        "volume_24h_usd": _to_float(vol.get("h24")),
        "volume_6h_usd": _to_float(vol.get("h6")),
        "volume_1h_usd": _to_float(vol.get("h1")),
        "txns_24h": _txn_count(txns.get("h24")),
        "txns_1h": _txn_count(txns.get("h1")),
        "price_change_24h": _to_float(price.get("h24")),
        "price_change_6h": _to_float(price.get("h6")),
        "price_change_1h": _to_float(price.get("h1")),
        "created_at": a.get("pool_created_at"),
        "dex": a.get("dex_id", ""),
        "base_mint": _base_mint(pool),
        "token_symbol": _token_symbol(a.get("name", "")),
    }


def _to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _txn_count(bucket):
    if not isinstance(bucket, dict):
        return 0
    return int(bucket.get("buys", 0) or 0) + int(bucket.get("sells", 0) or 0)


def _base_mint(pool: dict) -> str:
    rel = pool.get("relationships", {}) or {}
    base = rel.get("base_token", {}) or {}
    data = base.get("data", {}) or {}
    return (data.get("id") or "").replace("solana_", "")


def _token_symbol(pool_name: str) -> str:
    # pool names look like "TOKEN / SOL" — take the left side.
    return pool_name.split("/")[0].strip() if "/" in pool_name else pool_name.strip()


def trending_pools(page: int = 1):
    data = get_json(_url(f"/networks/solana/trending_pools?page={page}"))
    if not data:
        return []
    return [_pool_row(p) for p in data.get("data", [])]


def new_pools(page: int = 1):
    data = get_json(_url(f"/networks/solana/new_pools?page={page}"))
    if not data:
        return []
    return [_pool_row(p) for p in data.get("data", [])]


def pool_detail(pool_address: str):
    data = get_json(_url(f"/networks/solana/pools/{pool_address}"))
    if not data or not data.get("data"):
        return None
    return _pool_row(data["data"])


def token_onchain(mint_address: str):
    """On-chain token data by Solana mint address."""
    data = get_json(_url(f"/networks/solana/tokens/{mint_address}"))
    if not data or not data.get("data"):
        return None
    a = data["data"].get("attributes", {}) or {}
    return {
        "mint": mint_address,
        "name": a.get("name", ""),
        "symbol": a.get("symbol", ""),
        "decimals": a.get("decimals"),
        "total_supply": _to_float(a.get("total_supply")),
        "price_usd": _to_float(a.get("price_usd")),
        "fdv_usd": _to_float(a.get("fdv_usd")),
        "market_cap_usd": _to_float(a.get("market_cap_usd")),
        "volume_24h_usd": _to_float((a.get("volume_usd") or {}).get("h24")),
        # Token endpoint calls it total_reserve_in_usd (pools use reserve_in_usd).
        "liquidity_usd": _to_float(a.get("total_reserve_in_usd")),
        "coingecko_coin_id": a.get("coingecko_coin_id"),
    }


def token_top_pools(mint_address: str, page: int = 1):
    """Top pools for one token (best liquidity + price action live here)."""
    data = get_json(_url(f"/networks/solana/tokens/{mint_address}/pools?page={page}"))
    if not data:
        return []
    return [_pool_row(p) for p in data.get("data", [])]
