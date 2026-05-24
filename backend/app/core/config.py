"""应用全局配置（基于环境变量 + .env）。"""
from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # 应用
    APP_ENV: str = "dev"
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    LOG_LEVEL: str = "INFO"

    # 数据库
    DATABASE_URL: str = f"sqlite:///{ROOT_DIR / 'data' / 'db' / 'tracker.db'}"

    # LLM
    LLM_PROVIDER: str = "openai"
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_TIMEOUT: int = 60
    LLM_MAX_RETRIES: int = 3

    # 抓取
    HTTP_TIMEOUT: float = 30.0
    HTTP_USER_AGENT: str = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    )
    PLAYWRIGHT_HEADLESS: bool = True

    # 调度
    SCHED_NATIONAL_FUNDING: str = "0 7 * * 1"
    SCHED_PILOT: str = "0 8 * * 1,4"
    SCHED_LOCAL_FUNDING: str = "0 9 * * 2"
    SCHED_PE_FINANCING: str = "0 10 * * *"
    SCHED_POLICY_TRACK: str = "0 11 1 */3 *"

    # 路径
    ROOT_DIR: Path = ROOT_DIR
    CONFIG_DIR: Path = ROOT_DIR / "config"
    DATA_DIR: Path = ROOT_DIR / "data"
    RAW_DIR: Path = ROOT_DIR / "data" / "raw"
    CACHE_DIR: Path = ROOT_DIR / "data" / "cache"
    DB_DIR: Path = ROOT_DIR / "data" / "db"


settings = Settings()
