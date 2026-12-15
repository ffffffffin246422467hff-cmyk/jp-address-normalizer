"""jp-address-normalizer — MCP server with ONE tool.

Tool: normalize_japanese_address
  Full-width -> half-width, space removal, postcode extraction,
  prefecture extraction. Logic copied verbatim from
  ../jp-skills/skills.py (address skill only). No wareki, no invoice.

Transport:
  - Preferred: FastMCP (MCPize recommended, `pip install fastmcp`).
    MCPize bridges stdio to HTTP automatically, so `mcp.run()` is enough.
  - Fallback: if FastMCP is not importable, a stdlib-only minimal
    MCP JSON-RPC server over stdio is used instead. Same tool, same
    results. Set FORCE_STDLIB=1 to force the fallback (used by tests).

No network calls, no secrets, no external APIs. stdlib only besides
the optional fastmcp dependency.
"""

import json
import os
import re
import sys

# --------------------------------------------------------------------------
# Core logic — copied verbatim from ../jp-skills/skills.py (address only)
# --------------------------------------------------------------------------

_FULL_TO_HALF = str.maketrans(
    "０１２３４５６７８９ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺａｂｃｄｅｆｇｈｉｊｋｌｍｎｏｐｑｒｓｔｕｖｗｘｙｚ－ー‐",
    "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz---",
)

PREFECTURES = [
    "北海道", "青森県", "岩手県", "宮城県", "秋田県", "山形県", "福島県",
    "茨城県", "栃木県", "群馬県", "埼玉県", "千葉県", "東京都", "神奈川県",
    "新潟県", "富山県", "石川県", "福井県", "山梨県", "長野県", "岐阜県",
    "静岡県", "愛知県", "三重県", "滋賀県", "京都府", "大阪府", "兵庫県",
    "奈良県", "和歌山県", "鳥取県", "島根県", "岡山県", "広島県", "山口県",
    "徳島県", "香川県", "愛媛県", "高知県", "福岡県", "佐賀県", "長崎県",
    "熊本県", "大分県", "宮崎県", "鹿児島県", "沖縄県",
]


def normalize_japanese_address(raw: str) -> dict:
    """Normalize a Japanese address string."""
    if not raw or not isinstance(raw, str):
        return {"ok": False, "error": "address is required (string)"}
    s = raw.translate(_FULL_TO_HALF)
    s = re.sub(r"\s+", "", s)
    s = s.replace("−", "-").replace("―", "-")
    # postcode: 123-4567 or 1234567
    postcode = None
    m = re.search(r"(\d{3})-?(\d{4})", s)
    if m:
        postcode = f"{m.group(1)}-{m.group(2)}"
        s = s.replace(m.group(0), "")
    prefecture = None
    for p in PREFECTURES:
        if p in s:
            prefecture = p
            break
    # remove postcode remnants, keep rest as normalized
    normalized = s
    return {
        "ok": True,
        "input": raw,
        "normalized": normalized,
        "postcode": postcode,
        "prefecture": prefecture,
        "has_postcode": postcode is not None,
        "has_prefecture": prefecture is not None,
    }


# --------------------------------------------------------------------------
# Tool definition (shared by both transports)
# --------------------------------------------------------------------------

TOOL_NAME = "normalize_japanese_address"
TOOL_DESCRIPTION = (
    "Normalize a Japanese address: convert full-width characters to "
    "half-width, remove spaces, extract the postcode (NNN-NNNN) and the "
    "prefecture. Input: {\"address\": \"...\"}. "
    "Returns normalized address, postcode, prefecture, and flags."
)
TOOL_INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "address": {
            "type": "string",
            "description": "Raw Japanese address, e.g. '１００-０００１ 東京都千代田区千代田１－１'",
        }
    },
    "required": ["address"],
}


# --------------------------------------------------------------------------
# FastMCP path (MCPize recommended)
# --------------------------------------------------------------------------

try:
    from fastmcp import FastMCP
except ImportError:  # pragma: no cover - fallback path below
    FastMCP = None


def _build_fastmcp():
    # NOTE: the tool function must NOT be named normalize_japanese_address:
    # a nested def with that name would shadow the global core function in
    # this scope (UnboundLocalError / infinite recursion). Use a distinct
    # function name and pass the public tool name explicitly.
    mcp = FastMCP("jp-address-normalizer")

    @mcp.tool(name=TOOL_NAME)
    def tool_normalize_japanese_address(address: str) -> dict:
        """Normalize a Japanese address: full-width to half-width, remove
        spaces, extract postcode and prefecture."""
        return normalize_japanese_address(address)

    return mcp


# --------------------------------------------------------------------------
# Stdlib-only MCP JSON-RPC fallback (stdio transport)
# --------------------------------------------------------------------------

def _rpc_result(req_id, result):
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _rpc_error(req_id, code, message):
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _handle_request(req):
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}
    if method == "initialize":
        return _rpc_result(req_id, {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "jp-address-normalizer", "version": "1.0.0"},
        })
    if method == "tools/list":
        return _rpc_result(req_id, {
            "tools": [{
                "name": TOOL_NAME,
                "description": TOOL_DESCRIPTION,
                "inputSchema": TOOL_INPUT_SCHEMA,
            }]
        })
    if method == "tools/call":
        if params.get("name") != TOOL_NAME:
            return _rpc_error(req_id, -32602, f"Unknown tool: {params.get('name')}")
        args = params.get("arguments") or {}
        result = normalize_japanese_address(args.get("address"))
        return _rpc_result(req_id, {
            "content": [{
                "type": "text",
                "text": json.dumps(result, ensure_ascii=False),
            }]
        })
    if method is None:
        return None
    return _rpc_error(req_id, -32601, f"Method not found: {method}")


def _serve_stdio():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            sys.stderr.write(f"invalid JSON: {exc}\n")
            continue
        # JSON-RPC notification (no id): no response.
        if req.get("id") is None:
            continue
        resp = _handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


def main():
    use_fastmcp = os.environ.get("FORCE_STDLIB") != "1" and FastMCP is not None
    if use_fastmcp:
        _build_fastmcp().run()
    else:
        if FastMCP is None:
            sys.stderr.write(
                "fastmcp not installed; using stdlib-only MCP fallback.\n"
            )
        _serve_stdio()


if __name__ == "__main__":
    main()
