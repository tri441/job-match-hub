from pathlib import Path
import yaml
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
    redis_url: str = "redis://localhost:6380"
    upload_dir: Path = ROOT / "backend/uploads"


settings = Settings()
engine = create_engine(settings.database_url, pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)


def load_weights(path: Path = ROOT / "backend/config/scoring.yaml") -> dict[str, int]:
    weights = yaml.safe_load(path.read_text())["weights"]
    expected = {"skills", "semantic", "experience", "location", "salary"}
    if set(weights) != expected or sum(weights.values()) != 100 or min(weights.values()) < 0:
        raise ValueError("scoring weights must cover all components and total 100")
    return weights
