from pathlib import Path

import yaml

ROOT = Path(__file__).parents[2]
CONFIG_PATH = ROOT / "config" / "pipeline_config.yaml"
DATA_DIR = ROOT / "data"


def read_config() -> dict:
    """Read the pipeline YAML."""
    with CONFIG_PATH.open(encoding="utf-8") as f:
        return yaml.safe_load(f)  # Plain data, no code
