"""Load optional user configuration from the working directory."""
from pathlib import Path

import yaml
from dotenv import load_dotenv


def load_config(path="config.yaml"):
    load_dotenv(Path.cwd() / ".env")
    config_path = Path(path)
    if not config_path.exists():
        return {}
    with config_path.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream) or {}
