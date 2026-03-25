# ClawFounder Agent

ClawFounder Agent is a production-minded MVP for a crypto founder's daily operational brief. It collects GitHub activity, wallet movements, Telegram community signals, and token price data, then turns them into a concise daily founder update that can be delivered to Telegram.

## What it does

- Pulls commits, pull requests, and issues created in the last 24 hours from GitHub.
- Fetches wallet balance and recent transfers from Alchemy.
- Reads recent Telegram messages through the Bot API when available.
- Fetches token price and 24-hour change from CoinGecko.
- Generates a founder-facing daily brief with alerts for unusual activity.
- Can run once for testing or stay alive as a simple daily scheduler.

## Project structure

```text
clawfounder/
├── agent/
│   └── clawfounder_agent.py
├── config/
│   └── config.json
├── scheduler/
│   └── daily_job.py
├── tools/
│   ├── github_tool.py
│   ├── price_tool.py
│   ├── telegram_tool.py
│   └── wallet_tool.py
├── main.py
├── README.md
└── requirements.txt
```

## Setup

1. Create a virtual environment and install dependencies:

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. Keep non-secret defaults in [`config/config.json`](/home/badman/Projects/clawfounder/config/config.json).

3. Copy [`.env.example`](/home/badman/Projects/clawfounder/.env.example) to `.env` and place secrets there. Environment variables override matching values from `config.json`.

4. Set these values:

- `github.repo`: GitHub repository in `owner/repo` format.
- `github.token`: Optional GitHub token to avoid rate limits.
- `wallet.address`: Wallet to monitor.
- `wallet.alchemy_api_key`: Alchemy API key.
- `telegram.bot_token`: Telegram bot token.
- `telegram.chat_id`: Destination chat or group ID.
- `price.token_id`: CoinGecko token ID for the treasury asset.
- `alerts.large_transaction_usd`: Threshold for flagging large transactions.

## Usage

Generate a brief once and print it:

```bash
python3 main.py
```

Generate a brief and send it to Telegram:

```bash
python3 main.py --send
```

Run the simple daily scheduler:

```bash
python3 main.py --mode schedule
```

Run provider connection tests:

```bash
python3 main.py --mode test-connections
```

## Notes

- Telegram message reading is best-effort for the MVP because bots only see messages they are allowed to access in the target chat.
- Wallet USD values are derived from the configured CoinGecko asset price. Non-native token transfers are included in the transaction list but default to `0` USD unless you later extend pricing logic.
- The summarization layer is intentionally lightweight so you can swap it for an LLM or ElizaOS-compatible planner later.
- `test-connections` performs a real Telegram send probe, so expect a short test ping in the configured destination chat.

## Example output

```text
ClawFounder Daily Brief — 2026-03-25

Code Activity
- Commits: 4
- New PRs: 1
- New Issues: 2
- Last commit: 3 hours ago

Treasury
- Wallet Balance: $124,430.21
- Change (24h): +2.84%
- Largest Transaction: $18,000.00

Community
- Messages (24h): 36
- Sentiment: Neutral
- Summary: Community discussion centered on token price discussion, support requests.

Alerts
- Large outgoing transaction detected: $18,000.00.
```
