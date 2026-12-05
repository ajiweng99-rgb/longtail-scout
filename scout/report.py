"""Report generation — Markdown + a self-contained HTML dashboard.

Both outputs carry the required "Data by CoinGecko API" attribution.
The HTML file is a single self-contained document (inline CSS, no external
assets) so it can be opened anywhere or served statically.
"""

import html as html_lib
import json
import os
from datetime import datetime, timezone

from . import config


def _fmt_usd(v):
    if v is None:
        return "—"
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "—"
    if v >= 1_000_000:
        return f"${v/1_000_000:.2f}M"
    if v >= 1_000:
        return f"${v/1_000:.1f}K"
    if v >= 1:
        return f"${v:,.2f}"
    if v >= 0.01:
        return f"${v:.4f}"
    if v > 0:
        return f"${v:.6f}"
    return "$0"


def _fmt_pct(v):
    if v is None:
        return "—"
    try:
        return f"{float(v):+.1f}%"
    except (TypeError, ValueError):
        return "—"


def _verdict_badge(v):
    return {"SCOUT": "🟢 SCOUT", "WATCH": "🟡 WATCH", "AVOID": "🔴 AVOID"}.get(v, v)


def _short_mint(m):
    if not m:
        return "—"
    return f"{m[:6]}…{m[-4:]}"


def markdown(report: dict) -> str:
    lines = []
    lines.append("# LongTail Scout — Solana Long-Tail Research Report")
    lines.append("")
    lines.append(f"Generated: {report['generated_at']} · "
                 f"Candidates researched: {report['candidates_researched']} · "
                 f"Solana slot: {report.get('solana_slot') or 'n/a'}")
    lines.append("")
    signals = report.get("signals") or []
    if signals:
        lines.append("## 🚨 Signals (SCOUT verdict)")
        lines.append("")
        for p in signals:
            lines.append(
                f"- **{p.get('symbol')}** ({p.get('name','')}) — "
                f"score {p.get('score')} — {_fmt_usd(p.get('price_usd'))} · "
                f"24h {_fmt_pct(p.get('price_change_24h'))} · "
                f"liq {_fmt_usd(p.get('liquidity_usd'))} · "
                f"vol24h {_fmt_usd(p.get('volume_24h_usd'))} — "
                f"{'; '.join(p.get('reasons') or [])}")
        lines.append("")
    lines.append("## Top picks")
    lines.append("")
    lines.append("| # | Token | Score | Verdict | Price | 24h | Liq | Vol 24h | FDV |")
    lines.append("|---|-------|-------|---------|-------|-----|-----|---------|-----|")
    for i, p in enumerate(report["top_picks"], 1):
        lines.append(
            f"| {i} | **{p.get('symbol')}** {p.get('name','')} | {p.get('score')} | "
            f"{p.get('verdict')} | {_fmt_usd(p.get('price_usd'))} | "
            f"{_fmt_pct(p.get('price_change_24h'))} | {_fmt_usd(p.get('liquidity_usd'))} | "
            f"{_fmt_usd(p.get('volume_24h_usd'))} | {_fmt_usd(p.get('fdv_usd'))} |")
    lines.append("")
    lines.append("## How the score works")
    lines.append("")
    lines.append(
        "Momentum 30 · Liquidity 25 · Volume 20 · Discovery 15 · Risk penalty −25 (incl. crash override). "
        "SCOUT ≥ 70, WATCH 45–69, AVOID < 45. The agent never trades and never "
        "moves funds — it researches, monitors, scores and publishes.")
    lines.append("")
    lines.append(f"_{config.ATTRIBUTION} · Solana data via public mainnet RPC · "
                 "LongTail Scout, Solana Long Tail hackathon (AI agents track)_")
    return "\n".join(lines)


def html_dashboard(report: dict) -> str:
    rows = ""
    for i, p in enumerate(report["top_picks"], 1):
        v = p.get("verdict", "")
        cls = {"SCOUT": "scout", "WATCH": "watch", "AVOID": "avoid"}.get(v, "")
        comps = p.get("components") or {}
        reasons = "; ".join(p.get("reasons") or []) or "—"
        mint = _short_mint(p.get("mint"))
        verified = "✅ mint verified on Solana" if p.get("onchain_verified") else "⚠️ mint not verified"
        rows += f"""
      <tr>
        <td>{i}</td>
        <td><strong>{html_lib.escape(str(p.get('symbol','')))}</strong><br>
            <span class="muted">{html_lib.escape(str(p.get('name','')))}</span></td>
        <td><span class="score">{p.get('score')}</span></td>
        <td><span class="badge {cls}">{v}</span></td>
        <td>{_fmt_usd(p.get('price_usd'))}</td>
        <td>{_fmt_pct(p.get('price_change_24h'))}</td>
        <td>{_fmt_usd(p.get('liquidity_usd'))}</td>
        <td>{_fmt_usd(p.get('volume_24h_usd'))}</td>
        <td>{_fmt_usd(p.get('fdv_usd'))}</td>
        <td><span class="muted">{mint}<br>{verified}</span></td>
        <td class="reasons">{html_lib.escape(reasons)}<br>
            <span class="muted">mom {comps.get('momentum')} · liq {comps.get('liquidity')} · vol {comps.get('volume')} · disc {comps.get('discovery')} · risk −{comps.get('risk_penalty')}</span></td>
      </tr>"""

    signals = report.get("signals") or []
    sig_html = ""
    if signals:
        items = "".join(
            f"<li><strong>{html_lib.escape(str(p.get('symbol','')))}</strong> — "
            f"score {p.get('score')}: {html_lib.escape('; '.join(p.get('reasons') or []))}</li>"
            for p in signals)
        sig_html = f"""<section class="signals"><h2>🚨 Signals — SCOUT verdict</h2><ul>{items}</ul></section>"""

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>LongTail Scout — Solana Long-Tail Research</title>
<style>
  body {{ background:#0b0e14; color:#e6e9f0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; margin:0; padding:0 18px 40px; }}
  header {{ max-width:1100px; margin:0 auto; padding:28px 0 8px; }}
  h1 {{ margin:0; font-size:26px; }} h1 span {{ color:#14f195; }}
  .sub {{ color:#9aa3b2; margin-top:6px; }}
  section {{ max-width:1100px; margin:18px auto; background:#12161f; border:1px solid #232a38; border-radius:12px; padding:16px 18px; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th {{ text-align:left; color:#9aa3b2; border-bottom:1px solid #232a38; padding:8px 6px; }}
  td {{ border-bottom:1px solid #1b2130; padding:9px 6px; vertical-align:top; }}
  .muted {{ color:#9aa3b2; font-size:12px; }}
  .score {{ font-weight:700; font-size:16px; }}
  .badge {{ padding:3px 8px; border-radius:20px; font-size:12px; font-weight:700; }}
  .badge.scout {{ background:#0e3b2a; color:#14f195; }} .badge.watch {{ background:#3b2f0e; color:#f5c542; }} .badge.avoid {{ background:#3b0e0e; color:#f47070; }}
  .reasons {{ font-size:12px; color:#c7cede; }}
  footer {{ max-width:1100px; margin:20px auto; color:#9aa3b2; font-size:12px; }}
  .signals li {{ margin:6px 0; }}
</style></head><body>
<header><h1>🔭 LongTail <span>Scout</span></h1>
<div class="sub">Autonomous research agent for Solana long-tail tokens · Generated {html_lib.escape(report['generated_at'])} · {report['candidates_researched']} candidates researched · Solana slot {report.get('solana_slot') or 'n/a'}</div></header>
{sig_html}
<section><h2>Top picks</h2>
<table><thead><tr><th>#</th><th>Token</th><th>Score</th><th>Verdict</th><th>Price</th><th>24h</th><th>Liquidity</th><th>Vol 24h</th><th>FDV</th><th>Solana mint</th><th>Why</th></tr></thead>
<tbody>{rows}</tbody></table></section>
<section><h2>How the score works</h2>
<p class="muted">Momentum 30 · Liquidity 25 · Volume 20 · Discovery 15 · Risk penalty −25 (incl. crash override). SCOUT ≥ 70, WATCH 45–69, AVOID &lt; 45. The agent researches, monitors, scores and publishes — it never trades and never moves funds.</p></section>
<footer>{config.ATTRIBUTION} · Solana data via public mainnet RPC · LongTail Scout — Solana Long Tail hackathon, AI agents track</footer>
</body></html>"""


def write_reports(report: dict, reports_dir: str) -> dict:
    """Write Markdown + HTML + raw JSON. Returns paths."""
    os.makedirs(reports_dir, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    paths = {
        "markdown": os.path.join(reports_dir, f"scout-{stamp}.md"),
        "html": os.path.join(reports_dir, f"scout-{stamp}.html"),
        "json": os.path.join(reports_dir, f"scout-{stamp}.json"),
        "latest_html": os.path.join(reports_dir, "latest.html"),
        "latest_md": os.path.join(reports_dir, "latest.md"),
    }
    with open(paths["markdown"], "w") as f:
        f.write(markdown(report))
    with open(paths["html"], "w") as f:
        f.write(html_dashboard(report))
    with open(paths["json"], "w") as f:
        json.dump(report, f, indent=2)
    with open(paths["latest_html"], "w") as f:
        f.write(html_dashboard(report))
    with open(paths["latest_md"], "w") as f:
        f.write(markdown(report))
    return paths
