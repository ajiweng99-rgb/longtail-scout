# Submission checklist — Solana Long Tail hackathon, AI agents track

- Event: **Long Tail** (Superteam + CoinGecko API), 1–15 Dec 2026
- Track: **AI agents** — agents that research, monitor, decide and act on
  live CoinGecko data
- Prize: $25,000 USDC + CoinGecko API plans across 4 tracks
  (each track $27,310 in USDC + API plans)
- Submissions close: **15 Dec 2026, 23:59 UTC = 16 Dec 06:59 WIB**
- Results: **22 Dec 2026**
- Submit on: **Superteam Earn** (also listed on hackathons.solana.com)

## What is ready now (packaged 2 Dec 2026)

- [x] Working product, built end-to-end, runs on live data (no mocks)
- [x] Uses Solana: Solana-ecosystem tokens, on-chain GeckoTerminal pools,
      and mint verification against Solana mainnet RPC (SPL Token +
      Token-2022)
- [x] Uses CoinGecko data with the required attribution
      ("Data by CoinGecko API") on every screen/report
- [x] Unit tests for the scoring model (7/7 pass)
- [x] Live scan verified: 24 real candidates scored, reports generated
      (fresh run 2 Dec 06:31 UTC — STONK 66.1, CLAUDIA 65.7, JOB 62.4 top)
- [x] Local git repo ready: branch `main`, commit `59fc79f`
      (+ push script), 17 files, no secrets, `.gitignore` covers
      `data/` / `.env` / `__pycache__`
- [x] Sample dashboard included: `docs/sample-dashboard.html`
- [x] Demo video ready: `demo/longtail-scout-demo.mp4`
      (2:24, 1280x720 — title + real `python scout.py scan` output +
      real dashboard table + end card; built from the actual run, no AI video)

## Still needed before submitting (USER steps — Muse cannot do these)

1. **Log into GitHub as `ajiweng99-rgb` and push** (one-time):
   ```bash
   gh auth login            # your account, your browser/credentials
   cd ~/workspace/solana-long-tail
   ./push-to-github.sh      # creates public repo `longtail-scout` + pushes
   ```
   Repo will be: https://github.com/ajiweng99-rgb/longtail-scout
   (gh CLI on this VM is NOT logged in — the push needs your login.
   Never share your password; `gh auth login` is the safe way.)
2. **Register for the hackathon + free Analyst API key** (one-time, free):
   the registration form emails the CoinGecko Analyst key (free until
   31 Dec 2026). The agent runs WITHOUT any key, so this is optional
   for the demo, but the key raises rate limits and unlocks more
   endpoints. Keep the key in `.env` / env vars — **never commit it**
   (a leaked key disqualifies the entry).
3. **Create a Superteam Earn account** and submit the entry on the
   Long Tail listing before 15 Dec 2026, 23:59 UTC. Typical submission
   fields (verify against the live listing): public repo link, demo video
   (upload `demo/longtail-scout-demo.mp4` or a link to it), and a short
   description. Verify against the live Superteam Earn listing FAQ
   before submitting (eligibility, multiple-track entries, prior work).
4. **Do NOT re-enter this project into SLAY HACKS or any other
   competition** — it was built for the Solana Long Tail hackathon.

## Demo script (what the video shows)

1. `python scout.py scan` — live scan, real tokens, real scores.
2. `data/reports/latest.html` — the dashboard with top picks.
3. Scoring methodology in the README (transparent, auditable).

## Honest assessment

This is a genuinely working, competitive entry for the AI agents track:
real live data, a real agent loop, Solana-native verification, and a
transparent scoring model. It is NOT a guaranteed win — 1,000+ builders
are in the hackathon and the AI agents track will have polished,
full-stack dashboards. The edge here is that the agent actually
*decides* (verdicts + reasons + "nothing cleared the bar" honesty)
rather than just displaying charts. Treat it as a strong, credible
entry with a real shot, not a sure thing.
