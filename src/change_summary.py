from __future__ import annotations
from typing import Dict, Tuple
from .checker import parse_bibtex

def compare_entry_fields(before_raw: str, after_raw: str) -> Tuple[Dict[str, str], Dict[str, str], Dict[str, Tuple[str, str]]]:
    """
    返回 (added, removed, modified)
    - added:   新增字段 -> new_val
    - removed: 被删除字段 -> old_val
    - modified:修改字段 -> (old_val, new_val)
    """
    try:
        b = parse_bibtex(before_raw)[0]
        a = parse_bibtex(after_raw)[0]
    except Exception:
        return {}, {}, {}

    bf, af = b.fields, a.fields
    added = {k: af[k] for k in af.keys() - bf.keys()}
    removed = {k: bf[k] for k in bf.keys() - af.keys()}
    common = bf.keys() & af.keys()
    modified = {k: (bf[k], af[k]) for k in common if str(bf[k]).strip() != str(af[k]).strip()}
    return added, removed, modified

def brief_change_text(before_raw: str, after_raw: str) -> str:
    """返回像 'title*, pages+, number-, doi*' 这样的简要变更摘要。"""
    added, removed, modified = compare_entry_fields(before_raw, after_raw)
    parts = []
    parts += [f"{k}+" for k in sorted(added)]
    parts += [f"{k}-" for k in sorted(removed)]
    parts += [f"{k}*" for k in sorted(modified)]
    return ", ".join(parts) if parts else "(no field changes)"
