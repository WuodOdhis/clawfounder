from __future__ import annotations

import argparse
import json
import logging
import os
from pathlib import Path
from typing import Any, Dict

from agent.clawfounder_agent import ClawFounderAgent
from scheduler.daily_job import run_forever


DEFAULT_CONFIG_PATH = Path("config/config.json")
DEFAULT_DOTENV_PATH = Path(".env")


ENV_VAR_MAP = {
    "github": {
        "repo": "CLAWFOUNDER_GITHUB_REPO",
        "token": "CLAWFOUNDER_GITHUB_TOKEN",
    },
    "wallet": {
        "address": "CLAWFOUNDER_WALLET_ADDRESS",
        "network": "CLAWFOUNDER_WALLET_NETWORK",
        "alchemy_api_key": "CLAWFOUNDER_ALCHEMY_API_KEY",
        "native_symbol": "CLAWFOUNDER_WALLET_NATIVE_SYMBOL",
        "native_decimals": "CLAWFOUNDER_WALLET_NATIVE_DECIMALS",
    },
    "telegram": {
        "bot_token": "CLAWFOUNDER_TELEGRAM_BOT_TOKEN",
        "chat_id": "CLAWFOUNDER_TELEGRAM_CHAT_ID",
        "lookback_hours": "CLAWFOUNDER_TELEGRAM_LOOKBACK_HOURS",
    },
    "price": {
        "token_id": "CLAWFOUNDER_PRICE_TOKEN_ID",
        "vs_currency": "CLAWFOUNDER_PRICE_VS_CURRENCY",
    },
    "alerts": {
        "no_commit_days": "CLAWFOUNDER_ALERT_NO_COMMIT_DAYS",
        "large_transaction_usd": "CLAWFOUNDER_ALERT_LARGE_TRANSACTION_USD",
    },
}


def load_dotenv(dotenv_path: Path = DEFAULT_DOTENV_PATH) -> None:
    if not dotenv_path.exists():
        return

    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _coerce_value(example: Any, new_value: str) -> Any:
    if isinstance(example, bool):
        return new_value.lower() in {"1", "true", "yes", "on"}
    if isinstance(example, int):
        return int(new_value)
    if isinstance(example, float):
        return float(new_value)
    return new_value


def apply_env_overrides(config: Dict[str, Any]) -> Dict[str, Any]:
    merged = json.loads(json.dumps(config))
    for section, keys in ENV_VAR_MAP.items():
        merged.setdefault(section, {})
        for key, env_var in keys.items():
            env_value = os.getenv(env_var)
            if env_value is None or env_value == "":
                continue
            current_value = merged[section].get(key)
            merged[section][key] = env_value if current_value is None else _coerce_value(current_value, env_value)
    return merged


def load_config(config_path: Path = DEFAULT_CONFIG_PATH) -> Dict[str, Any]:
    load_dotenv()
    with config_path.open("r", encoding="utf-8") as handle:
        file_config = json.load(handle)
    return apply_env_overrides(file_config)


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def run_connection_tests(config: Dict[str, Any]) -> int:
    agent = ClawFounderAgent(config)
    logger = logging.getLogger(__name__)

    github_data = agent.github_tool.fetch_activity()
    price_data = agent.price_tool.fetch_price()
    wallet_data = agent.wallet_tool.fetch_wallet_activity(price_data=price_data)
    telegram_messages = agent.telegram_tool.fetch_recent_messages(
        hours=config.get("telegram", {}).get("lookback_hours", 24)
    )
    telegram_send_probe = agent.telegram_tool.send_message("ClawFounder Agent test ping.")

    logger.info(
        "GitHub | status=%s repo=%s commits_24h=%s prs_24h=%s issues_24h=%s",
        github_data.get("status"),
        "configured" if github_data.get("repo") else "missing",
        github_data.get("commit_count_24h"),
        github_data.get("pull_request_count_24h"),
        github_data.get("issue_count_24h"),
    )
    logger.info(
        "Price | status=%s token=%s price=%s change_24h=%s",
        price_data.get("status"),
        price_data.get("token_id"),
        price_data.get("price_usd"),
        price_data.get("change_24h_pct"),
    )
    logger.info(
        "Wallet | status=%s balance_usd=%s tx_count_24h=%s",
        wallet_data.get("status"),
        wallet_data.get("balance_usd"),
        wallet_data.get("transaction_count_24h"),
    )
    logger.info("Telegram Read | messages_24h=%s", len(telegram_messages))
    logger.info(
        "Telegram Send | ok=%s status=%s",
        telegram_send_probe.get("ok"),
        telegram_send_probe.get("status", "ok"),
    )

    failures = []
    if github_data.get("status") != "ok":
        failures.append("github")
    if price_data.get("status") != "ok":
        failures.append("price")
    if wallet_data.get("status") != "ok":
        failures.append("wallet")
    if not telegram_send_probe.get("ok"):
        failures.append("telegram_send")

    if failures:
        logger.error("Connection test failed for: %s", ", ".join(failures))
        return 1

    logger.info("All live connection tests passed.")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="ClawFounder Agent MVP")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG_PATH), help="Path to config.json")
    parser.add_argument(
        "--mode",
        choices=("run-once", "schedule", "test-connections"),
        default="run-once",
        help="Run once for testing or stay up as a daily scheduler.",
    )
    parser.add_argument(
        "--send",
        action="store_true",
        help="Send the generated brief to Telegram after generating it.",
    )
    args = parser.parse_args()

    configure_logging()
    config = load_config(Path(args.config))

    if args.mode == "schedule":
        run_forever(config)
        return
    if args.mode == "test-connections":
        raise SystemExit(run_connection_tests(config))

    agent = ClawFounderAgent(config)
    result = agent.run()
    print(result.brief)

    if args.send:
        delivery = agent.send_brief(result.brief)
        logging.getLogger(__name__).info("Telegram delivery response: %s", delivery)


if __name__ == "__main__":
    main()
