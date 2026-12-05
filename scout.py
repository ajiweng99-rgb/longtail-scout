#!/usr/bin/env python3
"""LongTail Scout — CLI.

Usage:
  python scout.py scan                    full live scan -> report + dashboard
  python scout.py scan --quiet            same, minimal output
  python scout.py research <token>        deep dive: symbol, CoinGecko id, or mint
  python scout.py watch                   scan + show only what changed vs last run
  python scout.py serve [--port 8000]     scan, then serve the dashboard locally

No API key needed. Set COINGECKO_API_KEY to use a free Demo key or the
hackathon Analyst key for higher rate limits.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from scout import agent, report as report_mod


def cmd_scan(args):
    rep = agent.run_scan(verbose=not args.quiet)
    paths = report_mod.write_reports(rep, agent.REPORTS_DIR)
    print(f"\nReport:  {paths['markdown']}")
    print(f"Dashboard: {paths['html']}")
    print(f"Latest dashboard: {paths['latest_html']}")
    if rep.get("signals"):
        print(f"\n🚨 {len(rep['signals'])} SCOUT signal(s): "
              + ", ".join(p.get("symbol", "?") for p in rep["signals"]))
    else:
        print("\nNo SCOUT signals this run — nothing cleared the 70 bar.")
    return 0


def cmd_research(args):
    result = agent.research_token(args.query)
    if not result:
        print(f"No live data found for '{args.query}'.")
        return 1
    print(f"\n{result.get('symbol')} — {result.get('name')}")
    print(f"  score: {result['score']}  verdict: {result['verdict']}")
    print(f"  price: {result.get('price_usd')}  24h: {result.get('price_change_24h')}%")
    print(f"  liquidity: ${result.get('liquidity_usd') or 0:,.0f}  "
          f"vol24h: ${result.get('volume_24h_usd') or 0:,.0f}  "
          f"fdv: ${result.get('fdv_usd') or 0:,.0f}")
    print(f"  mint: {result.get('mint') or 'unknown'}  "
          f"verified on Solana: {result.get('onchain_verified')}")
    print(f"  components: {result.get('components')}")
    print(f"  reasons: {'; '.join(result.get('reasons') or [])}")
    return 0


def cmd_watch(args):
    before = {}
    if os.path.exists(agent.WATCHLIST_PATH):
        with open(agent.WATCHLIST_PATH) as f:
            before = json.load(f).get("tokens", {})
    rep = agent.run_scan(verbose=False)
    report_mod.write_reports(rep, agent.REPORTS_DIR)
    print(f"Scan done ({rep['generated_at']}). Changes vs last run:")
    changed = 0
    for p in rep["all"]:
        key = p.get("mint") or f"sym:{p.get('symbol')}"
        prev = before.get(key)
        if prev is None:
            print(f"  NEW  {p.get('symbol')} — {p['score']} {p['verdict']}")
            changed += 1
        elif prev.get("last_verdict") != p["verdict"]:
            print(f"  {prev.get('last_verdict')} -> {p['verdict']}  "
                  f"{p.get('symbol')} — {p['score']}")
            changed += 1
    if changed == 0:
        print("  No verdict changes.")
    return 0


def cmd_serve(args):
    rep = agent.run_scan(verbose=False)
    report_mod.write_reports(rep, agent.REPORTS_DIR)
    print(f"Dashboard: {os.path.join(agent.REPORTS_DIR, 'latest.html')}")
    print(f"Serving at http://127.0.0.1:{args.port}/latest.html  (Ctrl+C to stop)")
    os.chdir(agent.REPORTS_DIR)
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    ThreadingHTTPServer(("127.0.0.1", args.port),
                        SimpleHTTPRequestHandler).serve_forever()
    return 0


def main():
    parser = argparse.ArgumentParser(description="LongTail Scout")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("scan", help="full live scan")
    p.add_argument("--quiet", action="store_true")
    p.set_defaults(fn=cmd_scan)
    p = sub.add_parser("research", help="deep dive on one token")
    p.add_argument("query", help="symbol, CoinGecko id, or Solana mint address")
    p.set_defaults(fn=cmd_research)
    p = sub.add_parser("watch", help="scan + show what changed")
    p.set_defaults(fn=cmd_watch)
    p = sub.add_parser("serve", help="scan then serve the dashboard")
    p.add_argument("--port", type=int, default=8000)
    p.set_defaults(fn=cmd_serve)
    args = parser.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
