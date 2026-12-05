"""Transparent scoring model — the agent's "decide" step.

Every candidate gets a 0-100 score built from named, auditable components,
plus a list of human-readable reasons. No black box: the report shows
exactly why a token scored what it did.

Components (weights sum to 100):
  momentum      30  price action 1h/6h/24h (capped, so one spike can't dominate)
  liquidity     25  absolute liquidity + liquidity/FDV (can you actually exit?)
  volume        20  24h volume + volume/liquidity (real trading, not wash)
  discovery     15  fresh-but-liquid launch, trending presence, tx activity
  risk penalty -25  thin liquidity, extreme FDV, single pool, no CoinGecko id,
                  unverified mint — plus a crash override (-40% day = -15)

Verdicts:
  >= 70  SCOUT  — high-conviction, worth a closer look now
  45-69  WATCH  — interesting, needs confirmation
  < 45   AVOID  — not enough signal, or the risk flags dominate
"""

import math

from . import config


def _clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def _log_scale(value, floor, ceiling):
    """Log-scale value into 0..1 between floor and ceiling."""
    if value <= 0:
        return 0.0
    if value <= floor:
        return 0.0
    if value >= ceiling:
        return 1.0
    return math.log(value / floor) / math.log(ceiling / floor)


def score_candidate(c: dict) -> dict:
    """Score one candidate dict. Returns score breakdown + verdict + reasons."""
    reasons = []

    # --- momentum (0-30) -------------------------------------------------
    ch24 = c.get("price_change_24h") or 0.0
    ch6 = c.get("price_change_6h") or 0.0
    ch1 = c.get("price_change_1h") or 0.0
    # Cap each leg so a single +500% print cannot carry the score.
    mom = (_clamp(ch24 / 30.0) * 0.6
           + _clamp(ch6 / 15.0) * 0.25
           + _clamp(ch1 / 6.0) * 0.15)
    # Strongly negative momentum drags the whole component.
    if ch24 < -20:
        mom = min(mom, 0.15)
        reasons.append(f"down {ch24:.0f}% in 24h")
    elif ch24 >= 20:
        reasons.append(f"up {ch24:.0f}% in 24h")
    momentum = mom * 30

    # --- liquidity quality (0-25) ----------------------------------------
    liq = c.get("liquidity_usd") or 0.0
    fdv = c.get("fdv_usd") or 0.0
    liq_score = _log_scale(liq, config.MIN_LIQUIDITY_USD, 1_000_000)
    ratio = (liq / fdv) if fdv > 0 else 0.0
    # Healthy pools hold >=2% of FDV as liquidity; <0.5% is exit-risky.
    ratio_score = _clamp((ratio - 0.005) / 0.05)
    liquidity = (liq_score * 0.7 + ratio_score * 0.3) * 25
    if liq < 50_000:
        reasons.append(f"thin liquidity ${liq:,.0f}")
    if fdv > 0 and ratio < 0.005:
        reasons.append("liquidity <0.5% of FDV (hard to exit)")

    # --- volume health (0-20) --------------------------------------------
    vol24 = c.get("volume_24h_usd") or 0.0
    vol_score = _log_scale(vol24, config.MIN_VOLUME_24H_USD, 2_000_000)
    vl_ratio = (vol24 / liq) if liq > 0 else 0.0
    # Volume 0.1x-3x liquidity in 24h is healthy; >10x smells like wash/churn.
    if 0.1 <= vl_ratio <= 3.0:
        vl_score = 1.0
    elif vl_ratio < 0.1:
        vl_score = _clamp(vl_ratio / 0.1)
    else:
        vl_score = _clamp(1.0 - (vl_ratio - 3.0) / 10.0)
    volume = (vol_score * 0.7 + vl_score * 0.3) * 20
    if vol24 >= 1_000_000:
        reasons.append(f"${vol24:,.0f} volume in 24h")
    if vl_ratio > 10:
        reasons.append(f"volume {vl_ratio:.0f}x liquidity (possible wash)")

    # --- discovery (0-15) ------------------------------------------------
    disc = 0.0
    if c.get("is_trending"):
        disc += 7
        reasons.append("trending on CoinGecko")
    if c.get("is_new_pool"):
        disc += 5
        reasons.append("fresh pool (new launch)")
    txns = c.get("txns_24h") or 0
    disc += _log_scale(txns, 50, 10_000) * 5
    if c.get("onchain_verified"):
        disc += 0  # verification is a gate, not a bonus (see risk below)
    discovery = min(disc, 15.0)

    # --- risk penalty (0-10, plus crash override) -------------------------
    risk = 0.0
    # A hard crash overwhelms good liquidity/volume — the token is distributing.
    if ch24 <= -40:
        risk += 15
    elif ch24 < -20:
        risk += 8
    if not c.get("onchain_verified"):
        risk += 4
        reasons.append("mint NOT verified on Solana")
    if c.get("pool_count", 1) <= 1 and (c.get("fdv_usd") or 0) > 1_000_000:
        risk += 3
        reasons.append("single pool for a $1M+ FDV")
    if not c.get("has_coingecko_id"):
        risk += 2
        reasons.append("no CoinGecko listing (on-chain only)")
    if (c.get("ath_drop_pct") or 0) > 90:
        risk += 1
        reasons.append(f"down {c['ath_drop_pct']:.0f}% from ATH")

    total = momentum + liquidity + volume + discovery - risk
    total = max(0.0, min(100.0, total))

    if total >= 70:
        verdict = "SCOUT"
    elif total >= 45:
        verdict = "WATCH"
    else:
        verdict = "AVOID"

    return {
        "score": round(total, 1),
        "verdict": verdict,
        "components": {
            "momentum": round(momentum, 1),
            "liquidity": round(liquidity, 1),
            "volume": round(volume, 1),
            "discovery": round(discovery, 1),
            "risk_penalty": round(risk, 1),
        },
        "reasons": reasons,
    }
