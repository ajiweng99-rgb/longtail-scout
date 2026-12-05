"""Solana on-chain verification via the public mainnet RPC.

The agent does not just trust API labels: for every candidate it checks the
token mint actually exists on Solana mainnet and reads its decimals and
supply straight from the chain. This is what makes the entry genuinely
Solana-native rather than a CoinGecko wrapper.
"""

from . import config
from .http_client import post_json

TOKEN_PROGRAM_ID = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
# Token-2022 (Token Extensions) — most new Solana memecoins (incl. pump.fun)
# are minted here, not under the classic Token program.
TOKEN_2022_PROGRAM_ID = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
VALID_TOKEN_PROGRAMS = {TOKEN_PROGRAM_ID, TOKEN_2022_PROGRAM_ID}


def _rpc(method: str, params: list):
    return post_json(config.SOLANA_RPC_URL, {
        "jsonrpc": "2.0", "id": 1, "method": method, "params": params,
    })


def slot():
    data = _rpc("getSlot", [])
    return data.get("result") if data else None


def verify_mint(mint_address: str):
    """Verify a token mint on Solana mainnet.

    Returns dict with exists/decimals/supply/owner, or exists=False.
    A mint whose owner is NOT the SPL Token program is not a real token.
    """
    data = _rpc("getAccountInfo", [
        mint_address, {"encoding": "jsonParsed"},
    ])
    if not data:
        return {"mint": mint_address, "exists": False, "error": "rpc_unreachable"}
    result = data.get("result", {}) or {}
    value = result.get("value")
    if not value:
        return {"mint": mint_address, "exists": False, "error": "no_account"}
    info = ((value.get("data") or {}).get("parsed") or {}).get("info") or {}
    return {
        "mint": mint_address,
        "exists": True,
        "owner": value.get("owner"),
        "is_token_program": value.get("owner") in VALID_TOKEN_PROGRAMS,
        "program": ("token-2022" if value.get("owner") == TOKEN_2022_PROGRAM_ID
                    else "spl-token"),
        "decimals": info.get("decimals"),
        "supply": info.get("supply"),
        "mint_authority": info.get("mintAuthority"),
        "freeze_authority": info.get("freezeAuthority"),
    }
