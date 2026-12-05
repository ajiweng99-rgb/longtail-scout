"""Deterministic unit tests for the scoring model.

The scoring model is pure math — no network — so these run offline and
fast. Run:  python -m pytest tests/   or   python -m unittest discover tests
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import unittest

from scout.scoring import score_candidate


def _base(**over):
    c = {
        "price_change_24h": 25.0,
        "price_change_6h": 10.0,
        "price_change_1h": 2.0,
        "liquidity_usd": 500_000,
        "fdv_usd": 5_000_000,
        "volume_24h_usd": 2_000_000,
        "txns_24h": 2_000,
        "is_trending": True,
        "is_new_pool": False,
        "onchain_verified": True,
        "has_coingecko_id": True,
        "pool_count": 3,
        "ath_drop_pct": 40,
    }
    c.update(over)
    return c


class TestScoring(unittest.TestCase):
    def test_strong_candidate_scores_high(self):
        r = score_candidate(_base())
        self.assertGreaterEqual(r["score"], 70)
        self.assertEqual(r["verdict"], "SCOUT")

    def test_thin_liquidity_penalised(self):
        r = score_candidate(_base(liquidity_usd=12_000, fdv_usd=8_000_000))
        self.assertLess(r["score"], score_candidate(_base())["score"])
        self.assertIn("thin liquidity $12,000", r["reasons"])

    def test_unverified_mint_penalised(self):
        r = score_candidate(_base(onchain_verified=False))
        self.assertLess(r["score"], score_candidate(_base())["score"])
        self.assertIn("mint NOT verified on Solana", r["reasons"])

    def test_crashing_token_capped(self):
        r = score_candidate(_base(price_change_24h=-45.0))
        self.assertLess(r["components"]["momentum"], 5)
        self.assertEqual(r["verdict"], "AVOID")

    def test_wash_volume_penalised(self):
        # volume 50x liquidity -> wash suspicion lowers the volume component
        r = score_candidate(_base(volume_24h_usd=25_000_000, liquidity_usd=500_000))
        self.assertIn("possible wash", " ".join(r["reasons"]))

    def test_score_bounded(self):
        for kwargs in ({}, {"price_change_24h": 1000.0},
                       {"price_change_24h": -99.0, "liquidity_usd": 1}):
            r = score_candidate(_base(**kwargs))
            self.assertGreaterEqual(r["score"], 0)
            self.assertLessEqual(r["score"], 100)

    def test_verdict_bands(self):
        self.assertEqual(score_candidate(_base())["verdict"], "SCOUT")
        mid = _base(price_change_24h=15.0, liquidity_usd=300_000,
                    volume_24h_usd=500_000, is_trending=False, txns_24h=800)
        self.assertEqual(score_candidate(mid)["verdict"], "WATCH")
        low = _base(price_change_24h=-30.0, liquidity_usd=11_000,
                    volume_24h_usd=6_000, is_trending=False,
                    onchain_verified=False, has_coingecko_id=False, txns_24h=10)
        self.assertEqual(score_candidate(low)["verdict"], "AVOID")


if __name__ == "__main__":
    unittest.main()
