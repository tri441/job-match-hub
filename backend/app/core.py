import re
from pathlib import Path
import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
    database_url: str = "postgresql+psycopg://app:app@localhost:5433/jobhub"
    frontend_url: str = "http://localhost:5173"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    seed_password: str = ""
    clamav_host: str = "localhost"
    clamav_port: int = 3310
    embedding_model: str = "intfloat/multilingual-e5-base"
    redis_url: str = "redis://localhost:6380"
    upload_dir: Path = ROOT / "backend/uploads"
    min_pool_size: int = Field(default=5, ge=2)
    min_skill_freq: int = Field(default=2, ge=2)
    enable_search_embeddings: bool = False


settings = Settings()
engine = create_engine(settings.database_url, pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)


def load_config(path: Path = ROOT / "backend/config/scoring.yaml") -> dict:
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    weights, (low, high) = config["weights"], config["semantic_calibration"]
    expected = {"skills", "semantic", "experience", "location", "salary"}
    if set(weights) != expected or sum(weights.values()) != 100 or min(weights.values()) < 0 or not low < high:
        raise ValueError("invalid scoring configuration")
    return config


def load_weights() -> dict[str, int]:
    return load_config()["weights"]


CV_JOB_TIMEOUT = 720  # seconds, RQ job timeout for CV parsing


def load_ocr_config(path: Path = ROOT / "backend/config/ocr.yaml") -> dict:
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    integer = lambda key, low, high: isinstance(config.get(key), int) and not isinstance(config.get(key), bool) and low <= config[key] <= high
    dpis = config.get("dpis")
    checks = [integer("min_page_chars", 1, 10_000), integer("max_pages", 1, 100), integer("timeout_seconds", 1, 600),
              integer("total_budget_seconds", 1, CV_JOB_TIMEOUT - 60), integer("max_side_pixels", 500, 10_000),
              isinstance(dpis, list) and bool(dpis) and all(isinstance(d, int) and 72 <= d <= 600 for d in dpis),
              isinstance(config.get("languages"), str) and re.fullmatch(r"[a-z_]+(\+[a-z_]+)*", config["languages"]) is not None]
    if not all(checks) or config["total_budget_seconds"] < config["timeout_seconds"]:
        raise ValueError("invalid OCR configuration")
    return config
