import io
import pandas as pd
import streamlit as st

from src.models import BibConfig
from src.checker import lint_entry_raw, parse_bibtex, validate_entry, replace_entry_by_key, parse_bibtex_spans
from src.config_loader import load_bib_config_from_yaml_str
from src.utils.io import output_path_for, read_text_if_exists, write_text, latest_output_bib, list_output_bibs
from src.ai.suggester import suggest_fix
from src.utils.diff_utils import unified
from src.change_summary import brief_change_text

st.set_page_config(page_title="BibTeX Checker", page_icon="📚", layout="wide")
st.title("📚 BibTeX Checker")

# ----- Session state -----
ss = st.session_state
ss.setdefault("uploaded_name", None)
ss.setdefault("working_text", None)      # 始终来源于 output/<name>.bib
ss.setdefault("output_path", None)
ss.setdefault("change_log", [])          # [{old_key, new_key, before, after}]
ss.setdefault("openai_api_key", "")
ss.setdefault("openai_base_url", "")
ss.setdefault("openai_model", "gpt-4o-mini")
ss.setdefault("selected_key", None)      # 由 3) 表格点击写入



# ---------- Sidebar: YAML config + LLM 设置 ----------
with st.sidebar:
    st.header("Configuration")
    cfg_file = st.file_uploader("Upload YAML config (optional)", type=["yml", "yaml"])
    if cfg_file is None:
        with open("example/config.yaml", "r", encoding="utf-8") as f:
            default_yaml = f.read()
        st.caption("Using default config at `example/config.yaml`")
    else:
        default_yaml = cfg_file.read().decode("utf-8")
    st.code(default_yaml, language="yaml")

    try:
        cfg: BibConfig = load_bib_config_from_yaml_str(default_yaml)
        st.success("Config loaded ✔")
    except Exception as e:
        st.error(f"Failed to parse YAML: {e}")
        st.stop()

    st.divider()
    st.subheader("AI Suggestions (optional)")
    ss.openai_api_key = st.text_input("OpenAI API key", value=ss.openai_api_key, type="password", help="Stored in session only")
    col_a, col_b = st.columns(2)
    with col_a:
        ss.openai_model = st.text_input("Model", value=ss.openai_model)
    with col_b:
        ss.openai_base_url = st.text_input("Base URL (optional)", value=ss.openai_base_url)

# ---------- 1) 上传 .bib ----------
st.subheader("1) Upload a .bib file")
bib_file = st.file_uploader("BibTeX file", type=["bib"], key="bib_uploader")

# 情况A：上传新文件 -> 写入 output 并作为工作文本
if bib_file is not None:
    uploaded_name = getattr(bib_file, "name", "uploaded.bib")
    ss.uploaded_name = uploaded_name
    ss.output_path = output_path_for(uploaded_name)
    uploaded_text = bib_file.read().decode("utf-8", errors="replace")
    # 如果 output 已经有同名，则以 output 为准（你说“最开始就加载 output”）
    current_text = read_text_if_exists(ss.output_path, uploaded_text)
    write_text(ss.output_path, current_text)
    ss.working_text = current_text

# 情况B：尚未有 working_text —— 尝试自动加载 output/ 最近的 .bib
if ss.working_text is None:
    latest = latest_output_bib()
    if latest:
        ss.output_path = latest
        ss.uploaded_name = latest.name
        ss.working_text = latest.read_text(encoding="utf-8")
        st.caption(f"Loaded from output/: **{latest.name}**")
    else:
        st.info("Upload a .bib to start, or place one under `output/`.")
        st.stop()

# 可选：展开选择 output/ 其他文件
with st.expander("Or choose an existing file under `output/`", expanded=False):
    outs = list_output_bibs()
    if outs:
        names = [p.name for p in outs]
        idx = st.selectbox("Existing .bib files", options=range(len(outs)), format_func=lambda i: names[i], key="pick_output")
        if st.button("Load selected", key="btn_load_output"):
            chosen = outs[idx]
            ss.output_path = chosen
            ss.uploaded_name = chosen.name
            ss.working_text = chosen.read_text(encoding="utf-8")
            st.rerun()
    else:
        st.caption("No .bib found in `output/`.")

# ---------- 使用 working_text 做解析/校验 ----------
entries = parse_bibtex(ss.working_text)

supported_types = set(cfg.supported_types)
bypass_types = set(cfg.bypass_types)

supported_reports = []
unknown_entries = []
for e in entries:
    if e.type_.lower() in supported_types:
        supported_reports.append(validate_entry(e, cfg))
    else:
        if e.type_.lower() in bypass_types:
            pass
        else:
            unknown_entries.append(e)

checked = len(supported_reports)
ok_count = sum(1 for r in supported_reports if r.ok)
fail_count = checked - ok_count

# ---------- 2) Summary（去掉 Total） ----------
st.subheader("2) Summary")
c1, c2, c3 = st.columns(3)
c1.metric("Checked", checked)
c2.metric("Passed", ok_count)
c3.metric("Failed", fail_count)
if fail_count:
    st.warning("Some entries failed required-field checks. See details below.")

# ---------- 3) Details ----------
def report_to_rows(reports):
    for r in reports:
        yield {
            "key": r.key,
            "type": r.type_,
            "ok": r.ok,
            "missing_fields": "; ".join(r.missing_fields) if r.missing_fields else "",
            "notes": "; ".join(r.notes) if r.notes else "",
        }

df = pd.DataFrame(list(report_to_rows(supported_reports)))
if not df.empty:
    st.subheader("3) Details for Supported Types")
    show_failed_only = st.toggle("Show failures only", value=False, key="failed_only")
    df_view = df[~df["ok"]] if show_failed_only else df

    # ⇩⇩ 新：支持行选择；选择后自动 rerun 并把 key 写入 ss.selected_key
    st.caption("Tip: click a row to edit it below.")
    st.dataframe(
        df_view,
        use_container_width=True,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        key="tbl_supported",
    )
    sel_rows = st.session_state.get("tbl_supported", {}).get("selection", {}).get("rows", [])
    if sel_rows:
        sel_idx = sel_rows[0]
        try:
            ss.selected_key = str(df_view.iloc[sel_idx]["key"])
        except Exception:
            pass




# ---------- 4) 修改区 ----------
st.subheader("4) Edit & Save (works on `output/`)")
if not ss.selected_key:
    st.info("In section 3, click a row (key) to edit here.")
else:
    # 找到选中 key 的原文（before）
    all_spans = parse_bibtex_spans(ss.working_text)
    cur_before = None
    cur_entry = None
    for e, s, t in all_spans:
        if e.key == ss.selected_key:
            cur_entry = e
            cur_before = ss.working_text[s:t]
            break

    if cur_entry is None:
        st.error(f"Key '{ss.selected_key}' not found in current text.")
    else:
        with st.expander(f"Current fields for `{ss.selected_key}`", expanded=False):
            st.json(cur_entry.fields)

        st.markdown("**Edit raw BibTeX (copy/paste allowed)**")
        # 用“动态 key”确保当你在 3）里换行时，文本框会刷新为对应原文
        edited_text = st.text_area(
            "Raw entry",
            value=cur_before or "",
            height=460,
            key=f"edit_raw_box_{ss.selected_key}"
        )

        col1, col2 = st.columns([1,1])
        with col1:
            ask_llm = st.button("Get AI suggestions")
        with col2:
            confirm_save = st.button("Confirm & Save")

        if ask_llm:
            with st.spinner("正在生成建议…请稍候"):
                suggestion = suggest_fix(
                    entry_raw=edited_text,
                    config_yaml=default_yaml,
                    api_key=ss.openai_api_key,
                    model=ss.openai_model,
                    base_url=ss.openai_base_url or None,
                )
            st.markdown("**Suggestions**")
            st.code(suggestion)

        if confirm_save:
            # === 先做语法 Lint（抓缺逗号等） ===
            lint_issues = lint_entry_raw(edited_text)
            if lint_issues:
                st.error("Syntax errors detected. Please fix before saving:")
                for msg in lint_issues:
                    st.markdown(f"- {msg}")
            else:
                # 再做结构化解析（必须恰好一个条目）
                parsed_new = parse_bibtex(edited_text)
                if len(parsed_new) != 1:
                    st.error("Edited text must contain exactly ONE BibTeX entry.")
                else:
                    new_entry = parsed_new[0]
                    # 必要字段校验（不拦截保存，仅提示）
                    rep = validate_entry(new_entry, cfg)
                    if rep.ok:
                        st.success("Validation passed.")
                    else:
                        st.warning(f"Missing fields: {', '.join(rep.missing_fields)}")
        
                    try:
                        new_text = replace_entry_by_key(ss.working_text, ss.selected_key, edited_text)
                    except KeyError as e:
                        st.error(str(e))
                    else:
                        # 仅在内容变化时记录到 change_log
                        if edited_text != cur_before:
                            ss.change_log.append({
                                "old_key": ss.selected_key,
                                "new_key": new_entry.key,
                                "before": cur_before,
                                "after": edited_text,
                            })
                        # 写回 output 并刷新
                        write_text(ss.output_path, new_text)
                        ss.working_text = new_text
                        ss.selected_key = new_entry.key
                        st.success(f"Saved to: {ss.output_path}")
                        st.rerun()
        

if unknown_entries:
    st.subheader("Entries with Unsupported Types")
    unk = pd.DataFrame([{"key": e.key, "type": e.type_} for e in unknown_entries])

    st.caption("Tip: click a row to edit it below.")
    st.dataframe(
        unk,
        use_container_width=True,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        key="tbl_unsupported",
    )
    sel_rows_unk = st.session_state.get("tbl_unsupported", {}).get("selection", {}).get("rows", [])
    if sel_rows_unk:
        sel_idx = sel_rows_unk[0]
        try:
            ss.selected_key = str(unk.iloc[sel_idx]["key"])
        except Exception:
            pass


# ---------- 5) Change History / Diffs（表格 + 详情） ----------
# ---------- 5) Change History / Diffs（按 key 合并汇总 + 详情） ----------
if ss.change_log:
    st.subheader("5) Change History / Diffs")

    # 先做逐次改动的统计（+/- 行数、字段摘要）
    rows = []
    for idx, item in enumerate(ss.change_log, 1):
        diff_text = unified(item["before"], item["after"], fromfile="before", tofile="after")
        plus = sum(1 for ln in diff_text.splitlines() if ln.startswith("+") and not ln.startswith("+++"))
        minus = sum(1 for ln in diff_text.splitlines() if ln.startswith("-") and not ln.startswith("---"))
        brief = brief_change_text(item["before"], item["after"])
        rows.append({
            "#": idx,
            "old_key": item["old_key"],
            "new_key": item["new_key"],
            "changes": brief,  # 形如 "pages+, publisher+, title*"
            "+": plus,
            "-": minus,
            "_diff": diff_text,
        })

    # —— 合并策略：按“当前 key（new_key）”聚合 —— #
    from collections import defaultdict
    agg = defaultdict(lambda: {"count": 0, "changes": set(), "+": 0, "-": 0, "indices": []})

    for r in rows:
        key = r["new_key"] or r["old_key"]
        agg[key]["count"] += 1
        agg[key]["+"] += r["+"]
        agg[key]["-"] += r["-"]
        agg[key]["indices"].append(r["#"])
        # 拆成标记集合并去重
        tokens = [t.strip() for t in r["changes"].split(",") if t.strip()]
        agg[key]["changes"].update(tokens)

    # 生成汇总表（每个 key 一行）
    merged_rows = []
    for i, (k, v) in enumerate(agg.items(), 1):
        merged_rows.append({
            "#": i,
            "key": k,
            "changes": ", ".join(sorted(v["changes"])) if v["changes"] else "(no field changes)",
            "edits": v["count"],  # 该 key 被编辑了几次
            "+": v["+"],
            "-": v["-"],
        })

    df_changes = pd.DataFrame(merged_rows)
    st.dataframe(df_changes, use_container_width=True, hide_index=True)

    # 逐 key 展开：展示每一次改动的详细 unified diff
    for i, (k, v) in enumerate(agg.items(), 1):
        title = f"[{i}] `{k}` · {len(v['indices'])} edit(s) · {', '.join(sorted(v['changes'])) if v['changes'] else '(no field changes)'}"
        with st.expander(title, expanded=False):
            # 保持时间顺序展示每一次改动
            for idx in v["indices"]:
                r = rows[idx - 1]
                st.markdown(f"**Edit #{idx}**  —  `{r['old_key']}` → `{r['new_key']}`")
                st.code(r["_diff"], language="diff")



# # ---------- 导出 CSV ----------
# if not df.empty:
#     csv_bytes = df.to_csv(index=False).encode("utf-8")
#     st.download_button(
#         "Download results as CSV",
#         data=csv_bytes,
#         file_name="bibtex_check_results.csv",
#         mime="text/csv"
#     )
