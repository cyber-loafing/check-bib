"""
报告生成相关逻辑模块
"""

# 后续将迁移check.py中的报告生成相关函数

def generate_markdown_report(
    valid_reports: list,
    unknown_entries: list
) -> str:
    """
    生成Markdown格式的校验报告。
    """
    lines = []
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
            lines.append("")
    if unknown_entries:
        lines.append("## Entries with Unsupported Types\n")
        lines.append("| Entry Key | Type |")
        lines.append("|-----------|------|")
        for e in unknown_entries:
            lines.append(f"| `{e.key}` | `{e.type_}` |")
        lines.append("")
    return "\n".join(lines)
