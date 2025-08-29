"""
程序入口文件
"""

import argparse
import sys
from src.checker import load_configuration, parse_bibtex, validate_entry
from src.report import generate_markdown_report

def main(argv=None):
    parser = argparse.ArgumentParser(description="校验 .bib 条目的必填字段，支持 YAML 配置。")
    parser.add_argument("bibfile", help="指定 .bib 文件路径")
    parser.add_argument("-o", "--output", help="可选，输出 Markdown 报告路径")
    parser.add_argument("-c", "--config", help="YAML 配置文件路径（默认: config.yaml）", default="config.yaml")
    args = parser.parse_args(argv)

    # 加载配置
    supported_types, allowed_fields, required_fields,bypass_types = load_configuration(args.config)

    # 读取 BibTeX 文件
    try:
        with open(args.bibfile, "r", encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        print(f"Not find .bib: {args.bibfile}", file=sys.stderr)
        sys.exit(1)

    entries = parse_bibtex(text)

    # 分类校验
    supported_reports = []
    unknown_entries = []
    for e in entries:
        if e.type_.lower() in supported_types:
            supported_reports.append(validate_entry(e, supported_types, allowed_fields, required_fields))
        else:
            if e.type_.lower() in bypass_types:
                pass
            else:
                unknown_entries.append(e)

    # 控制台输出
    total = len(entries)
    ok_count = sum(1 for r in supported_reports if r.ok)
    fail_count = sum(1 for r in supported_reports if not r.ok)
    print("== BibTeX Validation Summary ==")
    print(f"Total entries: {total}")
    print(f"Checked (supported types): {len(supported_reports)}")
    print(f"  - Passed: {ok_count}")
    print(f"  - Failed: {fail_count}")
    print(f"Unsupported types: {len(unknown_entries)}\n")
    if fail_count:
        print("== Failures (Missing Required Fields) ==")
        for r in supported_reports:
            if not r.ok:
                missing_str = "; ".join(r.missing_fields)
                print(f"- {r.key} [{r.type_}]  Missing → {missing_str}")
        print()
    if unknown_entries:
        print("== Entries with Unsupported Types ==")
        for e in unknown_entries:
            print(f"- {e.key}  (type: {e.type_})")
        print()
    # 可选 Markdown 报告
    if args.output:
        md = generate_markdown_report(supported_reports, unknown_entries)
        try:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(md)
        except OSError as e:
            print(f"Error writing report to: {args.output}: {e}", file=sys.stderr)
            sys.exit(1)
        print(f"Report written to: {args.output}")

if __name__ == "__main__":
    main()
