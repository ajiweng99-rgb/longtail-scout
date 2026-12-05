#!/usr/bin/env bash
# One-step publish for LongTail Scout.
# PREREQUISITE: log into GitHub first with YOUR account (ajiweng99-rgb):
#   gh auth login
# Then run this script. It creates the public repo and pushes this commit.
set -e
cd "$(dirname "$0")"
git branch -M main
if ! git remote get-url origin >/dev/null 2>&1; then
  gh repo create longtail-scout --public --description "Autonomous AI research agent for Solana long-tail tokens — Solana Long Tail Hackathon, AI agents track"
  git remote add origin https://github.com/ajiweng99-rgb/longtail-scout.git
fi
git push -u origin main
echo "Pushed. Repo: https://github.com/ajiweng99-rgb/longtail-scout"
