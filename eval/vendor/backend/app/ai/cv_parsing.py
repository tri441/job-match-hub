"""Only the skill dictionary interface required by the supplied matching module."""
from functools import lru_cache
from pathlib import Path
import yaml
@lru_cache
def skill_dictionary():
    data = yaml.safe_load((Path(__file__).parents[2] / 'config/skills.yaml').read_text(encoding='utf-8'))
    return {alias.lower(): name for name, aliases in data.items() for alias in [name, *aliases]}
