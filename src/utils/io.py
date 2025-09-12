from __future__ import annotations
from pathlib import Path
from typing import List

OUTPUT_DIR = Path("output")

def ensure_output_dir() -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    return OUTPUT_DIR

def output_path_for(uploaded_name: str) -> Path:
    safe = Path(uploaded_name).name  # 防路径穿越
    return ensure_output_dir() / safe

def read_text_if_exists(path: Path, fallback: str) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return fallback

def write_text(path: Path, text: str) -> None:
    ensure_output_dir()
    path.write_text(text, encoding="utf-8")

def list_output_bibs() -> List[Path]:
    """返回 output/ 下的所有 .bib（按 mtime 降序）。"""
    ensure_output_dir()
    return sorted(OUTPUT_DIR.glob("*.bib"), key=lambda p: p.stat().st_mtime, reverse=True)

def latest_output_bib() -> Path | None:
    files = list_output_bibs()
    return files[0] if files else None
