from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    demo_mode: bool = True
    allow_order_execution: bool = False

    featherless_api_key: str = ""
    featherless_base_url: str = "https://api.featherless.ai/v1"
    featherless_analyst_model: str = "Qwen/Qwen2.5-7B-Instruct"
    featherless_cio_model: str = "Qwen/Qwen2.5-7B-Instruct"
    featherless_max_analyst_tokens: int = 180
    featherless_max_cio_tokens: int = 180
    featherless_temperature: float = 0.15
    ai_max_candidates_per_cycle: int = 2
    ai_max_calls_per_cycle: int = 6
    ai_min_abs_quant_score: float = 0.16

    alpaca_api_key: str = ""
    alpaca_secret_key: str = ""
    alpaca_paper_base_url: str = "https://paper-api.alpaca.markets"
    alpaca_data_base_url: str = "https://data.alpaca.markets"
    alpaca_options_feed: str = "indicative"
    alpaca_cli_path: str = "alpaca"
    alpaca_cli_required_for_execution: bool = True

    option_min_dte: int = 10
    option_max_dte: int = 35
    option_target_dte: int = 21
    option_target_abs_delta: float = 0.50
    option_max_bid_ask_spread_pct: float = 0.22
    option_min_open_interest: int = 100

    min_cio_confidence: float = 0.66
    max_risk_per_trade_pct: float = 0.0125
    max_order_premium: float = 1800.0
    max_concurrent_option_positions: int = 4
    max_account_drawdown_pct: float = 0.035

    host: str = "127.0.0.1"
    port: int = 8000

    @property
    def llm_enabled(self) -> bool:
        return bool(self.featherless_api_key)

    @property
    def llm_provider(self) -> str:
        return "featherless" if self.featherless_api_key else "deterministic-demo"


@lru_cache
def get_settings() -> Settings:
    return Settings()
