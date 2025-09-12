from typing import Tuple, Dict, List, Set
import yaml
from .models import BibConfig

def load_bib_config_from_yaml_str(yaml_text: str) -> BibConfig:
    data = yaml.safe_load(yaml_text) or {}
    return BibConfig(**data)

def normalize_for_checker(cfg: BibConfig) -> Tuple[Set[str], Dict[str, List[str]], Dict[str, List[str]], Set[str]]:
    """Return the 4-tuples expected by the older checker API (if ever needed)."""
    return (
        set(cfg.supported_types),
        cfg.allowed_fields,
        cfg.required_fields,
        set(cfg.bypass_types),
    )