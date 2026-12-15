# jp-address-normalizer — MCPize 7-day test package

One skill only: **normalize-japanese-address**.
No wareki, no invoice skill in this package — those stay out of the
7-day test on purpose.

Status: **NOT published. No account created. No money spent.**
Everything below is ready for the user to publish with their own
account; nothing here talks to MCPize yet.

## What it does

One MCP tool, `normalize_japanese_address`:

- Input: `{"address": "１００-０００１ 東京都千代田区千代田１－１"}`
- Output: normalized address, `postcode` (`100-0001`), `prefecture`
  (`東京都`), `has_postcode`, `has_prefecture`.
- Logic is copied verbatim from `../jp-skills/skills.py` (address skill
  only): full-width → half-width, space removal, postcode extraction,
  prefecture extraction. No network calls, no external APIs, no secrets.

## Files

| File | What it is |
|---|---|
| `server.py` | MCP server. FastMCP if installed, otherwise a stdlib-only minimal MCP JSON-RPC server over stdio (same tool, same results). |
| `requirements.txt` | `fastmcp>=2.0` — the only dependency. |
| `mcpize.yaml` | MCPize deploy + pricing config (see below). |
| `test_server.py` | 4 tests, all passing (see Verification). |

## Pricing decision (one model only)

**Pay-per-call via x402: $0.05 USDC per call, on Base.**
No subscription is configured, deliberately — an agent making a
single address lookup will not sign up for a $5/month plan, and
x402 is the agent-native model (no signup, no API key, pay and go).
Subscriptions can be added later from the dashboard if steady human
traffic appears; do not mix both in this file.

**Free tier — read this before promising "100 free":**
MCPize's x402 `pricing:` block has NO free-allowance field in the
official monetization docs (only `protocol` / `network` / `recipient` /
`asset` / `tools[].price`). So "first 100 calls free per month" cannot
be expressed in `mcpize.yaml`. It is honoured in the test phase
instead: `network: base-sepolia` (testnet), where test USDC is free
from faucets, so the whole 7-day test costs $0. If a real free tier is
wanted later, add a Free subscription plan in the MCPize dashboard —
the dashboard is the source of truth at runtime.

**Revenue share:** 80% to creator, 20% to MCPize (servers monetized
on or after 2026-06-10, per MCPize docs/Terms).

## What the user must do themselves (Muse cannot do these)

1. **Create a Base wallet you control** — Coinbase Wallet, Rabby, or
   MetaMask with Base added. Copy your EIP-55 checksummed address.
   MCPize never custodies funds; x402 USDC settles directly to this
   wallet on-chain.
2. **Edit `mcpize.yaml`:** replace `YOUR_BASE_WALLET_ADDRESS` with
   that address. Leave `network: base-sepolia` for the test. Only
   switch it to `base` (mainnet) after the testnet flow works
   end-to-end.
3. **Create a free MCPize account** at https://mcpize.com
   (this is the step that must be verified first — cf. the
   SkillExchange failure: do not assume signup works until it does).
4. **Install the CLI and log in:**
   ```bash
   npm install -g mcpize
   mcpize login
   ```
5. **Deploy and publish from this folder:**
   ```bash
   cd ~/workspace/mcp-skills/mcpize-address
   mcpize deploy
   mcpize publish
   ```
   Expected output (per MCPize docs): `Validating mcpize.yaml...`,
   `Generating documentation...`, `Creating marketplace listing...`,
   `Server published successfully!` and a listing URL like
   `https://mcpize.com/mcp/jp-address-normalizer`.
6. **Watch the dashboard for 7 days.** Any tool call at all = signal
   to continue; zero calls = stop, do not build the other 17 skills.

## Stripe Connect — correction to the usual advice

The "$50 minimum payout via Stripe Connect" applies to
**subscription** payouts. This package is pay-per-call-only via
x402, and x402 USDC settles directly to your wallet on-chain —
**Stripe Connect is NOT needed for these payouts**, and MCPize
never holds the funds. Stripe Connect becomes necessary only if
you later add a subscription plan, or if you upgrade from the Free
hosting plan. Do not connect Stripe for this test unless you add a
subscription.

Hosting: Free plan is $0 (per MCPize FAQ: 1 vCPU / 512 MB RAM,
250K requests/mo). No spend is required to run the test.

## Verification (done 2026-12-14, this machine)

- Python 3.12.3 (MCPize requires 3.10+). Node v24.22.1, npm 10.9.4.
  `mcpize` CLI is **not** installed here — the user installs it in step 4.
- `python3 test_server.py` → **4 passed, 0 failed.**
  - full-width postcode + prefecture extraction
  - address without postcode (`has_postcode: false`)
  - empty input → `ok: false` with error
  - full MCP stdio round-trip: initialize → tools/list →
    tools/call, via the stdlib fallback
- FastMCP path verified separately in a venv: `fastmcp` **4.2.9**
  installed fine (note: docs say "FastMCP 2.0", PyPI now serves
  4.x; `fastmcp>=2.0` still resolves). Interactive stdio driver:
  initialize OK, `tools/list` returns exactly
  `["normalize_japanese_address"]`, `tools/call` returns
  `postcode 100-0001`, `prefecture 東京都`. Exit 0.
- System Python refused `pip install fastmcp` (PEP 668,
  externally-managed environment) — that is why the server has a
  stdlib fallback, and why MCPize installs from `requirements.txt`
  at deploy time. Do not use `--break-system-packages` on the host.

## Blockers / things NOT yet verified (honest list)

1. **MCPize signup itself is unverified.** The SkillExchange lesson:
   a live-looking site can still fail registration. The user must
   try step 3 and confirm the account actually creates before
   spending any more effort.
2. **`mcpize deploy` / `mcpize publish` have not been run** — they
   need the user's account + login. The `mcpize.yaml` follows the
   official docs examples verbatim, but CLI validation is the real
   test and has not happened yet.
3. **No Base wallet exists yet** — the placeholder address must be
   replaced or pay-per-call cannot go live (testnet will still work
   with a real testnet address; mainnet needs a real mainnet one).
4. **Demand is unknown.** Nothing here proves any agent will call
   this tool. That is exactly what the 7-day test measures.
5. FastMCP 4.x vs the docs' "FastMCP 2.0" naming — the code works
   on 4.2.9 as verified, but MCPize's build environment will
   install whatever `fastmcp>=2.0` resolves to at deploy time.
