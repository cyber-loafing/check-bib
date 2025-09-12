from typing import Dict, List, Tuple
from .models import BibEntry, EntryReport, BibConfig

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

def validate_entry(entry: BibEntry, cfg: BibConfig) -> EntryReport:
    t = entry.type_.lower()
    fields_lower = entry.fields
    # Not supported -> treat as OK with info note (mirrors CLI behavior)
    if t not in set(cfg.supported_types):
        return EntryReport(
            key=entry.key,
            type_=entry.type_,
            missing_fields=[],
            ok=True,
            notes=["(Info) Unsupported type; not validated against required fields."],
        )
    missing: List[str] = []
    notes: List[str] = []
    # Special handling for 'book' author/editor
    if t == "book":
        has_author = ("author" in fields_lower and str(fields_lower["author"]).strip())
        has_editor = ("editor" in fields_lower and str(fields_lower["editor"]).strip())
        if not (has_author or has_editor):
            missing.append("author/editor (at least one required)")
        for rf in cfg.required_fields.get("book", []):
            if rf not in fields_lower or not str(fields_lower[rf]).strip():
                missing.append(rf)
    else:
        for rf in cfg.required_fields.get(t, []):
            if rf not in fields_lower or not str(fields_lower[rf]).strip():
                missing.append(rf)

    allowed = cfg.allowed_fields.get(t, [])
    unexpected = [f for f in fields_lower.keys() if f not in allowed]
    if unexpected:
        notes.append(f"Unexpected fields: {', '.join(unexpected)}")

    ok = (len(missing) == 0)
    return EntryReport(key=entry.key, type_=entry.type_, missing_fields=missing, ok=ok, notes=notes)

def parse_bibtex_spans(text: str) -> List[Tuple[BibEntry, int, int]]:
    """
    返回 [(entry, start_idx, end_idx)]，start/end 覆盖从 '@' 到匹配的 '}' 位置（含）。
    """
    spans = []
    i, n = 0, len(text)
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
        start_brace = j
        end = _find_matching_brace(text, start_brace)
        raw_entry = text[at:end + 1]
        content = text[start_brace + 1:end]
        # 复用已有的拆分逻辑
        parts = _split_top_level(content, ",")
        if not parts:
            i = end + 1
            continue
        key = parts[0].strip()
        fields_block = content[len(parts[0]):].lstrip()
        if fields_block.startswith(","):
            fields_block = fields_block[1:].lstrip()
        field_items = _split_top_level(fields_block, ",")

        fields = {}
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

        entry = BibEntry(type_=entry_type, key=key, fields=fields, raw=raw_entry)
        spans.append((entry, at, end + 1))
        i = end + 1
    return spans

def replace_entry_by_key(text: str, key: str, new_raw: str) -> str:
    """
    找到 key 对应条目并用 new_raw 替换；找不到则抛 KeyError。
    """
    for entry, s, e in parse_bibtex_spans(text):
        if entry.key == key:
            return text[:s] + new_raw + text[e:]
    raise KeyError(f"Entry with key '{key}' not found.")


# ===== Lint helpers for edited raw entry =====

def _top_level_eq_positions(s: str) -> list[int]:
    """统计 s 中在引号外、花括号层级为0时出现的 '=' 位置。"""
    pos = []
    depth = 0
    in_quotes = False
    i = 0
    while i < len(s):
        c = s[i]
        if c == '"' and (i == 0 or s[i-1] != "\\"):
            in_quotes = not in_quotes
        elif not in_quotes:
            if c == "{":
                depth += 1
            elif c == "}":
                depth = max(depth - 1, 0)
        if not in_quotes and depth == 0 and c == "=":
            pos.append(i)
        i += 1
    return pos

def _guess_second_field_name(fragment_after_first_eq: str) -> str | None:
    """在第二个字段附近猜测字段名（用于报错提示）。"""
    import re
    m = re.search(r"([A-Za-z][A-Za-z0-9_\-:]*)\s*=", fragment_after_first_eq)
    return m.group(1) if m else None

def lint_entry_raw(raw: str) -> list[str]:
    """
    返回语法问题列表（有问题则阻止保存）。
    重点抓：
      - key 后缺逗号
      - 两个字段被粘一起（缺逗号，导致一行内出现多个 '='）
      - 花括号不配对
    """
    issues: list[str] = []
    try:
        at = raw.find("@")
        if at == -1:
            return ["Entry must start with '@type{...}'."]

        # 找到 type 后的第一个 '{' 与其匹配的 '}'
        j = at + 1
        while j < len(raw) and raw[j].isalpha():
            j += 1
        while j < len(raw) and raw[j].isspace():
            j += 1
        if j >= len(raw) or raw[j] != "{":
            return ["Missing '{' after entry type."]
        start = j
        end = _find_matching_brace(raw, start)  # 若不配对会抛出异常
        content = raw[start + 1 : end]

        parts = _split_top_level(content, ",")
        if not parts:
            return ["Empty entry body."]
        key = parts[0].strip()
        # key 后是否还有字段，且是否以逗号开头（标准写法需要有逗号）
        after_key = content[len(parts[0]):]
        if after_key.strip() and not after_key.lstrip().startswith(","):
            issues.append("Missing comma after entry key (e.g., `@type{key, ...}`).")

        # 针对每个字段条目：检查顶层 '=' 数量
        fields_block = after_key.lstrip()
        if fields_block.startswith(","):
            fields_block = fields_block[1:].lstrip()
        items = _split_top_level(fields_block, ",") if fields_block else []

        for it in items:
            if not it.strip():
                continue
            eqs = _top_level_eq_positions(it)
            if len(eqs) == 0:
                # 允许末尾逗号带来的空项，但非空项必须包含 '='
                issues.append(f"Missing '=' in field assignment near: `{it.strip()[:60]}`")
            elif len(eqs) > 1:
                # 很可能是两个字段之间缺逗号
                # 猜测第二个字段名，给出更精准提示
                second = _guess_second_field_name(it[eqs[0]+1:])
                if second:
                    issues.append(f"Probably missing comma before `{second}`.")
                else:
                    issues.append("Probably missing comma between two fields.")
        return issues
    except ValueError:
        return ["Unbalanced braces in entry (check '{' and '}')."]
    except Exception as e:
        return [f"Unexpected parse error: {e}"]
