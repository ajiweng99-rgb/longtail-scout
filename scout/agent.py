"""LongTail Scout — the agent loop.

MONITOR  -> pull live Solana long-tail data (GeckoTerminal trending/new
            pools, CoinGecko Solana ecosystem + gainers + trending).
RESEARCH -> enrich every candidate: on-chain pool/token detail, CoinGecko
            market detail, and Solana mint verification via public RPC.
DECIDE   -> transparent 0-100 score + SCOUT / WATCH / AVOID verdict.
ACT      -> write the scout report (Markdown + HTML dashboard), update the
            persistent watchlist, and surface high-conviction signals.

The agent never trades and never moves funds. "Act" means publishing
research and maintaining the watchlist.
"""

import json
import os
import time
from datetime import datetime, timezone

from . import coingecko, config, geckoterminal, scoring, solana_rpc

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
WATCHLIST_PATH = os.path.join(DATA_DIR, "watchlist.json")
REPORTS_DIR = os.path.join(DATA_DIR, "reports")


def _utcnow():
    return datetime.now(timezone.utc)


def _stamp():
    return _utcnow().strftime("%Y-%m-%d %H:%M UTC")


# --------------------------------------------------------------------------
# MONITOR
# --------------------------------------------------------------------------

def monitor():
    """Gather live candidates from every source. Returns a deduped list."""
    candidates = {}
    seen_mints = set()

    def add(row, source):
        mint = (row.get("base_mint") or "").strip()
        symbol = (row.get("token_symbol") or "").strip().upper()
        if not mint and not symbol:
            return
        key = mint or f"sym:{symbol}"
        if key in candidates:
            # merge: keep the best volume/liquidity seen
            old = candidates[key]
            for f in ("volume_24h_usd", "liquidity_usd", "txns_24h"):
                if (row.get(f) or 0) > (old.get(f) or 0):
                    old[f] = row[f]
            old["sources"] = sorted(set(old.get("sources", []) + [source]))
            return
        row = dict(row)
        row["sources"] = [source]
        row["symbol"] = symbol
        row["mint"] = mint
        candidates[key] = row
        if mint:
            seen_mints.add(mint)

    # 1. On-chain trending pools — where the volume is right now.
    for page in (1, 2):
        for pool in geckoterminal.trending_pools(page=page):
            if _pool_passes(pool):
                pool["is_trending_pool"] = True
                add(pool, "geckoterminal:trending")

    # 2. New pools — fresh launches, the literal long tail.
    for page in (1, 2):
        for pool in geckoterminal.new_pools(page=page):
            if _pool_passes(pool):
                pool["is_new_pool"] = True
                add(pool, "geckoterminal:new")

    # 3. CoinGecko Solana ecosystem (long-tail slice).
    for c in coingecko.solana_ecosystem_markets():
        row = _market_row(c)
        if row:
            add(row, "coingecko:solana-ecosystem")

    # 4. Top gainers, long-tail slice.
    for c in coingecko.top_gainers():
        row = _market_row(c)
        if row:
            row["is_gainer"] = True
            add(row, "coingecko:gainers")

    # 5. Trending coins — mark (don't add new; only flag existing).
    trending = {i.get("symbol", "").upper() for i in coingecko.trending()}
    for row in candidates.values():
        if row.get("symbol") in trending:
            row["is_trending"] = True

    rows = list(candidates.values())
    # Prefer highest 24h volume first; cap the research set.
    rows.sort(key=lambda r: r.get("volume_24h_usd") or 0, reverse=True)
    return rows[: config.MAX_CANDIDATES]


def _pool_passes(pool: dict) -> bool:
    liq = pool.get("liquidity_usd") or 0
    vol = pool.get("volume_24h_usd") or 0
    if liq < config.MIN_LIQUIDITY_USD or vol < config.MIN_VOLUME_24H_USD:
        return False
    symbol = (pool.get("token_symbol") or "").lower()
    if symbol in config.EXCLUDED_SYMBOLS:
        return False
    fdv = pool.get("fdv_usd") or 0
    if fdv > config.LONGTAIL_MAX_MCAP_USD:
        return False
    # Quote side must be SOL/USDC/USDT (Solana pairs only).
    name = (pool.get("name") or "").upper()
    if not any(q in name for q in ("SOL", "USDC", "USDT")):
        return False
    return True


def _market_row(c: dict):
    mcap = c.get("market_cap") or 0
    if mcap > config.LONGTAIL_MAX_MCAP_USD:
        return None
    vol = c.get("total_volume") or 0
    if vol < config.MIN_VOLUME_24H_USD:
        return None
    return {
        "token_symbol": (c.get("symbol") or "").upper(),
        "coingecko_id": c.get("id"),
        "has_coingecko_id": True,
        "name": c.get("name", ""),
        "price_usd": c.get("current_price"),
        "fdv_usd": c.get("fully_diluted_valuation") or mcap,
        "market_cap_usd": mcap,
        "liquidity_usd": 0.0,  # unknown from markets endpoint; filled in research
        "volume_24h_usd": vol,
        "price_change_24h": c.get("price_change_percentage_24h"),
        "price_change_7d": c.get("price_change_percentage_7d_in_currency"),
        "ath_drop_pct": abs(c.get("ath_change_percentage") or 0),
        "base_mint": "",
        "txns_24h": 0,
    }


# --------------------------------------------------------------------------
# RESEARCH
# --------------------------------------------------------------------------

def research(row: dict) -> dict:
    """Enrich one candidate with on-chain detail + Solana mint verification."""
    mint = row.get("mint") or ""
    # On-chain token detail (gives real liquidity/FDV even for unlisted tokens).
    if mint:
        oc = geckoterminal.token_onchain(mint)
        if oc:
            row["name"] = row.get("name") or oc.get("name", "")
            row["fdv_usd"] = row.get("fdv_usd") or oc.get("fdv_usd") or oc.get("market_cap_usd")
            row["market_cap_usd"] = row.get("market_cap_usd") or oc.get("market_cap_usd")
            if not row.get("liquidity_usd"):
                row["liquidity_usd"] = oc.get("liquidity_usd") or 0.0
            if not row.get("volume_24h_usd"):
                row["volume_24h_usd"] = oc.get("volume_24h_usd") or 0.0
            if not row.get("price_usd"):
                row["price_usd"] = oc.get("price_usd")
            if oc.get("coingecko_coin_id"):
                row["coingecko_id"] = oc["coingecko_coin_id"]
                row["has_coingecko_id"] = True
            row["decimals"] = oc.get("decimals")
        # Top pools fill what the token endpoint lacks (24h change, best liq)
        # and give the true pool count — single-pool is a risk flag above $1M
        # FDV, so only fetch when it can change the score.
        need_pools = (not row.get("price_change_24h")
                      or (row.get("fdv_usd") or 0) > 1_000_000)
        if need_pools:
            pools = geckoterminal.token_top_pools(mint)
            if pools:
                best = max(pools, key=lambda p: p.get("liquidity_usd") or 0)
                if not row.get("price_change_24h"):
                    row["price_change_24h"] = best.get("price_change_24h")
                    row["price_change_6h"] = best.get("price_change_6h")
                    row["price_change_1h"] = best.get("price_change_1h")
                if not row.get("liquidity_usd"):
                    row["liquidity_usd"] = best.get("liquidity_usd") or 0.0
                row["pool_count"] = len(pools)

    # CoinGecko detail when we have an id (ATH drawdown, links, community).
    cid = row.get("coingecko_id")
    if cid:
        detail = coingecko.coin_detail(cid)
        if detail:
            md = detail.get("market_data") or {}
            row["ath_drop_pct"] = abs((md.get("ath_change_percentage") or {}).get("usd") or 0)
            links = detail.get("links") or {}
            row["homepage"] = (links.get("homepage") or [""])[0]
            row["twitter"] = links.get("twitter_screen_name") or ""
            row["platforms"] = detail.get("platforms") or {}
            # Fill the Solana mint from CoinGecko's own platform mapping.
            if not mint and (detail.get("platforms") or {}).get("solana"):
                row["mint"] = detail["platforms"]["solana"]
                mint = row["mint"]

    # Solana on-chain mint verification (the Solana-native check).
    if mint:
        v = solana_rpc.verify_mint(mint)
        row["onchain_verified"] = bool(v.get("exists") and v.get("is_token_program"))
        row["token_program"] = v.get("program")
        row["mint_decimals"] = v.get("decimals")
        row["mint_supply"] = v.get("supply")
        row["mint_authority"] = v.get("mint_authority")
        row["freeze_authority"] = v.get("freeze_authority")
        if v.get("error"):
            row["verify_error"] = v["error"]
    else:
        row["onchain_verified"] = False

    row["pool_count"] = row.get("pool_count") or 1
    return row


# --------------------------------------------------------------------------
# DECIDE + ACT
# --------------------------------------------------------------------------

def run_scan(verbose: bool = True):
    """Run one full agent cycle. Returns the report dict."""
    started = _utcnow()
    if verbose:
        print(f"[{_stamp()}] LongTail Scout — scan starting (live data)")
    candidates = monitor()
    if verbose:
        print(f"  monitor: {len(candidates)} candidates")
    picks = []
    for row in candidates:
        enriched = research(row)
        result = scoring.score_candidate(enriched)
        enriched["score"] = result["score"]
        enriched["verdict"] = result["verdict"]
        enriched["components"] = result["components"]
        enriched["reasons"] = result["reasons"]
        picks.append(enriched)
        if verbose:
            print(f"  {enriched.get('symbol','?'):>10}  "
                  f"{result['score']:5.1f}  {result['verdict']:6}  "
                  f"{', '.join(result['reasons'][:2])}")

    picks.sort(key=lambda r: r.get("score") or 0, reverse=True)
    top = picks[: config.TOP_PICKS]

    report = {
        "generated_at": _stamp(),
        "generated_at_iso": started.isoformat(),
        "candidates_researched": len(picks),
        "top_picks": top,
        "all": picks,
        "signals": [p for p in top if p["verdict"] == "SCOUT"],
        "solana_slot": solana_rpc.slot(),
    }
    _update_watchlist(report)
    return report


def _update_watchlist(report: dict):
    """Persist the watchlist with state across runs (first-seen, best score)."""
    os.makedirs(DATA_DIR, exist_ok=True)
    previous = {}
    if os.path.exists(WATCHLIST_PATH):
        try:
            with open(WATCHLIST_PATH) as f:
                previous = json.load(f).get("tokens", {})
        except Exception:
            previous = {}
    now = _stamp()
    for p in report["all"]:
        key = p.get("mint") or f"sym:{p.get('symbol')}"
        prev = previous.get(key, {})
        previous[key] = {
            "symbol": p.get("symbol"),
            "name": p.get("name"),
            "mint": p.get("mint"),
            "first_seen": prev.get("first_seen", now),
            "last_seen": now,
            "best_score": max(prev.get("best_score", 0), p.get("score") or 0),
            "last_score": p.get("score"),
            "last_verdict": p.get("verdict"),
            "runs_seen": prev.get("runs_seen", 0) + 1,
        }
    with open(WATCHLIST_PATH, "w") as f:
        json.dump({"updated_at": now, "tokens": previous}, f, indent=2)


def research_token(query: str):
    """Deep-dive research on one token: symbol, CoinGecko id, or mint address.

    Returns the scored candidate dict (or None if nothing live is found).
    """
    q = query.strip()
    row = None
    # Mint address (base58, 32-44 chars) -> on-chain first.
    if len(q) >= 32 and all(ch.isalnum() for ch in q):
        oc = geckoterminal.token_onchain(q)
        if oc:
            row = {
                "symbol": (oc.get("symbol") or "").upper(),
                "token_symbol": (oc.get("symbol") or "").upper(),
                "name": oc.get("name", ""),
                "mint": q,
                "fdv_usd": oc.get("fdv_usd") or oc.get("market_cap_usd"),
                "market_cap_usd": oc.get("market_cap_usd"),
                "liquidity_usd": oc.get("liquidity_usd"),
                "volume_24h_usd": oc.get("volume_24h_usd"),
                "coingecko_id": oc.get("coingecko_coin_id"),
                "has_coingecko_id": bool(oc.get("coingecko_coin_id")),
                "txns_24h": 0,
                "sources": ["geckoterminal:token"],
            }
    # CoinGecko id, or a symbol/name resolved via /search.
    if row is None:
        detail = coingecko.coin_detail(q.lower())
        if detail is None:
            for hit in coingecko.search(q):
                if (hit.get("symbol") or "").upper() == q.upper():
                    detail = coingecko.coin_detail(hit["id"])
                    if detail:
                        break
        if detail:
            md = detail.get("market_data") or {}
            row = {
                "symbol": (detail.get("symbol") or "").upper(),
                "token_symbol": (detail.get("symbol") or "").upper(),
                "name": detail.get("name", ""),
                "coingecko_id": detail.get("id"),
                "has_coingecko_id": True,
                "price_usd": (md.get("current_price") or {}).get("usd"),
                "fdv_usd": (md.get("fully_diluted_valuation") or {}).get("usd"),
                "market_cap_usd": (md.get("market_cap") or {}).get("usd"),
                "volume_24h_usd": (md.get("total_volume") or {}).get("usd"),
                "price_change_24h": (md.get("price_change_percentage_24h_in_currency") or {}).get("usd"),
                "ath_drop_pct": abs((md.get("ath_change_percentage") or {}).get("usd") or 0),
                "mint": (detail.get("platforms") or {}).get("solana", ""),
                "txns_24h": 0,
                "sources": ["coingecko:coin"],
            }
    if row is None:
        return None
    enriched = research(row)
    result = scoring.score_candidate(enriched)
    enriched["score"] = result["score"]
    enriched["verdict"] = result["verdict"]
    enriched["components"] = result["components"]
    enriched["reasons"] = result["reasons"]
    return enriched
