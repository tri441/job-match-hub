"""Minimal offline compatibility adapter for the supplied matching snapshot."""
from pathlib import Path
import yaml
class Settings:
    embedding_model = 'intfloat/multilingual-e5-base'
settings = Settings()
def load_config():
    return yaml.safe_load((Path(__file__).parents[1] / 'config/scoring.yaml').read_text(encoding='utf-8'))
