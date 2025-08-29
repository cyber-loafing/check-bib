#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import argparse
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Optional

import yaml

# -----------------------------------------------------------------------------
# Data structures for representing BibTeX entries and validation results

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


# -----------------------------------------------------------------------------
# Configuration loading

def load_configuration(config_path: str) -> Tuple[set, Dict[str, List[str]], Dict[str, List[str]]]:
    """
    Load the supported types, allowed fields and required fields from a YAML
    configuration file.

    Parameters
    ----------
    config_path : str
        Path to the YAML configuration file.

    Returns
    -------
    supported_types : set
        A set of supported entry types (lowercase).
    allowed_fields : Dict[str, List[str]]
        Mapping from entry type to list of allowed field names.
    required_fields : Dict[str, List[str]]
        Mapping from entry type to list of required field names.
    """
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f) or {}
    except FileNotFoundError:
        raise SystemExit(f"Configuration file not found: {config_path}")
    except yaml.YAMLError as e:
        raise SystemExit(f"Error parsing YAML configuration: {e}")

    # normalise keys to lowercase for consistency
    supported_types = set(t.lower() for t in data.get('supported_types', []))
    allowed_fields = {k.lower(): [f.lower() for f in v] for k, v in (data.get('allowed_fields') or {}).items()}
    required_fields = {k.lower(): [f.lower() for f in v] for k, v in (data.get('required_fields') or {}).items()}

    return supported_types, allowed_fields, required_fields


# -----------------------------------------------------------------------------
# Minimal BibTeX parser (as in the original script)

def _find_matching_brace(text: str, start_idx: int) -> int:
    """
    Given text and index of an opening '{', return the index of its matching '}'.
    Handles nested braces and quoted strings.
    """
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
    """
    Split 'text' by separator 'sep' only at top level (not inside braces or quotes).
    """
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
    # Remove trailing comma if present
    if v.endswith(","):
        v = v[:-1].rstrip()
    # Strip surrounding braces or quotes (single level)
    if len(v) >= 2 and ((v[0] == "{" and v[-1] == "}") or (v[0] == '"' and v[-1] == '"')):
        return v[1:-1].strip()
    return v


def parse_bibtex(text: str) -> List[BibEntry]:
    """
    Lightweight BibTeX parser for common cases.
    Returns a list of BibEntry objects.
    """
    entries: List[BibEntry] = []
    i = 0
    n = len(text)
    while i < n:
        at = text.find("@", i)
        if at == -1:
            break
        # read type name
        j = at + 1
        while j < n and text[j].isalpha():
            j += 1
        entry_type = text[at + 1:j].strip().lower()
        # skip spaces until first '{'
        while j < n and text[j].isspace():
            j += 1
        if j >= n or text[j] != "{":
            # Not a valid entry, skip and continue
            i = at + 1
            continue
        start = j
        end = _find_matching_brace(text, start)
        content = text[start + 1:end]  # inside braces
        raw_entry = text[at:end + 1]

        # content format: key, field = value, field = value, ...
        # split out the key (before the first comma at top-level)
        parts = _split_top_level(content, ",")
        if not parts:
            i = end + 1
            continue
        key = parts[0].strip()
        fields_block = content[len(parts[0]):].lstrip()
        if fields_block.startswith(","):
            fields_block = fields_block[1:].lstrip()

        # Now split fields by top-level commas
        field_items = _split_top_level(fields_block, ",")
        fields: Dict[str, str] = {}
        for item in field_items:
            if not item:
                continue
            eq_idx = item.find("=")
            if eq_idx == -1:
                # no '=' → malformed or trailing comment; ignore
                continue
            fname = item[:eq_idx].strip().lower()
            fval = _unbrace_or_unquote(item[eq_idx + 1:].strip())
            if fname:
                fields[fname] = fval

        entries.append(BibEntry(type_=entry_type, key=key, fields=fields, raw=raw_entry))
        i = end + 1
    return entries


# -----------------------------------------------------------------------------
# Validation logic

def validate_entry(entry: BibEntry, supported_types: set, allowed_fields: Dict[str, List[str]], required_fields: Dict[str, List[str]]) -> EntryReport:
    """
    Validate a single BibTeX entry against the given configuration.

    Parameters
    ----------
    entry : BibEntry
        The entry to validate.
    supported_types : set
        Set of supported entry types (lowercase).
    allowed_fields : Dict[str, List[str]]
        Mapping of entry type to allowed field names.
    required_fields : Dict[str, List[str]]
        Mapping of entry type to required field names.

    Returns
    -------
    EntryReport
        A report containing the validation status and notes.
    """
    t = entry.type_.lower()
    fields_lower = {k.lower(): v for k, v in entry.fields.items()}

    # Unknown type: mark as not-checked but not a failure; we'll list them separately.
    if t not in supported_types:
        return EntryReport(key=entry.key, type_=entry.type_, missing_fields=[], ok=True,
                           notes=["(Info) Unsupported type; not validated against required fields."])

    missing: List[str] = []
    notes: List[str] = []

    # Determine required fields based on type
    if t == "book":
        # author/editor (at least one), plus title, publisher, year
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


def generate_markdown_report(
    valid_reports: List[EntryReport],
    unknown_entries: List[BibEntry]
) -> str:
    """
    Generate a Markdown report summarising the validation results.
    """
    lines: List[str] = []
    lines.append("# BibTeX Validation Report\n")
    total = len(valid_reports) + len(unknown_entries)
    ok_count = sum(1 for r in valid_reports if r.ok)
    fail_count = sum(1 for r in valid_reports if not r.ok)

    lines.append(f"- Total entries: **{total}**")
    lines.append(f"- Checked (supported types): **{len(valid_reports)}**")
    lines.append(f"- Passed: **{ok_count}**")
    lines.append(f"- Failed: **{fail_count}**")
    lines.append(f"- Unsupported types: **{len(unknown_entries)}**\n")

    if valid_reports:
        lines.append("## Details for Supported Types\n")
        for r in valid_reports:
            status = "✅ OK" if r.ok else "❌ Missing required fields"
            lines.append(f"### `{r.key}`  —  **{r.type_}**  —  {status}")
            if r.missing_fields:
                for mf in r.missing_fields:
                    lines.append(f"- Missing: `{mf}`")
            if r.notes:
                for note in r.notes:
                    lines.append(f"- Note: {note}")
            lines.append("")  # blank line

    if unknown_entries:
        lines.append("## Entries with Unsupported Types\n")
        lines.append("| Entry Key | Type |")
        lines.append("|-----------|------|")
        for e in unknown_entries:
            lines.append(f"| `{e.key}` | `{e.type_}` |")
        lines.append("")

    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="Validate .bib entries for required fields using a YAML configuration.")
    parser.add_argument("bibfile", help="Path to your .bib file")
    parser.add_argument("-o", "--output", help="Optional path to write a Markdown report")
    parser.add_argument("-c", "--config", help="Path to the YAML configuration file (default: config.yaml)", default="config.yaml")
    args = parser.parse_args(argv)

    # Load configuration
    supported_types, allowed_fields, required_fields = load_configuration(args.config)

    # Read BibTeX file
    try:
        with open(args.bibfile, "r", encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        print(f"Error: BibTeX file not found: {args.bibfile}", file=sys.stderr)
        sys.exit(1)

    entries = parse_bibtex(text)

    # Separate supported vs unsupported for reporting
    supported_reports: List[EntryReport] = []
    unknown_entries: List[BibEntry] = []
    for e in entries:
        if e.type_.lower() in supported_types:
            supported_reports.append(validate_entry(e, supported_types, allowed_fields, required_fields))
        else:
            unknown_entries.append(e)

    # Console summary
    total = len(entries)
    ok_count = sum(1 for r in supported_reports if r.ok)
    fail_count = sum(1 for r in supported_reports if not r.ok)

    print("== BibTeX Validation Summary ==")
    print(f"Total entries: {total}")
    print(f"Checked (supported types): {len(supported_reports)}")
    print(f"  - Passed: {ok_count}")
    print(f"  - Failed: {fail_count}")
    print(f"Unsupported types: {len(unknown_entries)}")
    print()

    # Print failures (missing required fields) to stdout
    if fail_count:
        print("== Failures (Missing Required Fields) ==")
        for r in supported_reports:
            if not r.ok:
                missing_str = "; ".join(r.missing_fields)
                print(f"- {r.key} [{r.type_}]  Missing → {missing_str}")
        print()

    # Print unsupported types list
    if unknown_entries:
        print("== Entries with Unsupported Types ==")
        for e in unknown_entries:
            print(f"- {e.key}  (type: {e.type_})")
        print()

    # Optional Markdown report
    if args.output:
        md = generate_markdown_report(supported_reports, unknown_entries)
        try:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(md)
        except OSError as e:
            print(f"Error writing report to {args.output}: {e}", file=sys.stderr)
            sys.exit(1)
        print(f"Report written to: {args.output}")


if __name__ == "__main__":
    main()