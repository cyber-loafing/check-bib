"""
Bib条目校验核心逻辑模块
"""


from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Optional
import yaml

@dataclass
class BibEntry:
    type_: str
    key: str
    fields: Dict[str, str] = field(default_factory=dict)
    raw: str = ""  # raw text for potential debugging

@dataclass
class EntryReport:
    key: str
    type_: str
    missing_fields: List[str]
    ok: bool
    notes: List[str] = field(default_factory=list)


def load_configuration(config_path: str) -> Tuple[set, Dict[str, List[str]], Dict[str, List[str]], set]:
    """
    读取YAML配置文件，返回支持的类型、允许字段和必填字段。
    """
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f) or {}
    except FileNotFoundError:
        raise SystemExit(f"Configuration file not found: {config_path}")
    except yaml.YAMLError as e:
        raise SystemExit(f"Error parsing YAML configuration: {e}")

    supported_types = set(t.lower() for t in data.get('supported_types', []))
    allowed_fields = {k.lower(): [f.lower() for f in v] for k, v in (data.get('allowed_fields') or {}).items()}
    required_fields = {k.lower(): [f.lower() for f in v] for k, v in (data.get('required_fields') or {}).items()}
    bypass_types = set(t.lower() for t in data.get('bypass_types', []))
    return supported_types, allowed_fields, required_fields, bypass_types


def _find_matching_brace(text: str, start_idx: int) -> int:
    assert text[start_idx] == "{"
    depth = 0
    i = start_idx
    in_quotes = False
    while i < len(text):
        c = text[i]
        if c == '"' and (i == 0 or text[i - 1] != "\\"):
            in_quotes = not in_quotes
        elif not in_quotes:
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    raise ValueError("Unbalanced braces in BibTeX entry.")


def _split_top_level(text: str, sep: str) -> List[str]:
    parts = []
    buf = []
    depth = 0
    in_quotes = False
    i = 0
    while i < len(text):
        c = text[i]
        if c == '"' and (i == 0 or text[i - 1] != "\\"):
            in_quotes = not in_quotes
            buf.append(c)
        elif not in_quotes and c == "{":
            depth += 1
            buf.append(c)
        elif not in_quotes and c == "}":
            depth = max(depth - 1, 0)
            buf.append(c)
        elif not in_quotes and depth == 0 and text.startswith(sep, i):
            parts.append("".join(buf).strip())
            buf = []
            i += len(sep)
            continue
        else:
            buf.append(c)
        i += 1
    if buf:
        parts.append("".join(buf).strip())
    return parts


def _unbrace_or_unquote(value: str) -> str:
    v = value.strip()
    if v.endswith(","):
        v = v[:-1].rstrip()
    if len(v) >= 2 and ((v[0] == "{" and v[-1] == "}") or (v[0] == '"' and v[-1] == '"')):
        return v[1:-1].strip()
    return v


def parse_bibtex(text: str) -> List[BibEntry]:
    entries: List[BibEntry] = []
    i = 0
    n = len(text)
    while i < n:
        at = text.find("@", i)
        if at == -1:
            break
        j = at + 1
        while j < n and text[j].isalpha():
            j += 1
        entry_type = text[at + 1:j].strip().lower()
        while j < n and text[j].isspace():
            j += 1
        if j >= n or text[j] != "{":
            i = at + 1
            continue
        start = j
        end = _find_matching_brace(text, start)
        content = text[start + 1:end]
        raw_entry = text[at:end + 1]
        parts = _split_top_level(content, ",")
        if not parts:
            i = end + 1
            continue
        key = parts[0].strip()
        fields_block = content[len(parts[0]):].lstrip()
        if fields_block.startswith(","):
            fields_block = fields_block[1:].lstrip()
        field_items = _split_top_level(fields_block, ",")
        fields: Dict[str, str] = {}
        for item in field_items:
            if not item:
                continue
            eq_idx = item.find("=")
            if eq_idx == -1:
                continue
            fname = item[:eq_idx].strip().lower()
            fval = _unbrace_or_unquote(item[eq_idx + 1:].strip())
            if fname:
                fields[fname] = fval
        entries.append(BibEntry(type_=entry_type, key=key, fields=fields, raw=raw_entry))
        i = end + 1
    return entries


def validate_entry(entry: BibEntry, supported_types: set, allowed_fields: Dict[str, List[str]], required_fields: Dict[str, List[str]]) -> EntryReport:
    t = entry.type_.lower()
    fields_lower = {k.lower(): v for k, v in entry.fields.items()}
    if t not in supported_types:
        return EntryReport(key=entry.key, type_=entry.type_, missing_fields=[], ok=True,
                           notes=["(Info) Unsupported type; not validated against required fields."])
    missing: List[str] = []
    notes: List[str] = []
    if t == "book":
        if not (("author" in fields_lower and fields_lower["author"].strip())
                or ("editor" in fields_lower and fields_lower["editor"].strip())):
            missing.append("author/editor (at least one required)")
        for rf in required_fields.get("book", []):
            if rf not in fields_lower or not str(fields_lower[rf]).strip():
                missing.append(rf)
    else:
        for rf in required_fields.get(t, []):
            if rf not in fields_lower or not str(fields_lower[rf]).strip():
                missing.append(rf)
    allowed = allowed_fields.get(t, [])
    unexpected = [f for f in fields_lower.keys() if f not in allowed]
    if unexpected:
        notes.append(f"Unexpected fields: {', '.join(unexpected)}")
    ok = (len(missing) == 0)
    return EntryReport(key=entry.key, type_=entry.type_, missing_fields=missing, ok=ok, notes=notes)
