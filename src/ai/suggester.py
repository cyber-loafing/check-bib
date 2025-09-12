from __future__ import annotations
import sys
from typing import Optional, List
import re

# 复用你已有的解析与配置工具
from ..checker import parse_bibtex, validate_entry
from ..config_loader import load_bib_config_from_yaml_str

def _extract_bibtex_block(text: str) -> str:
    """从模型输出中提取 ```bibtex ... ``` 代码块；若无，则尽力截取 @..} 段。"""
    m = re.search(r"```(?:bibtex)?\s*(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    if m:
        return m.group(1).strip()
    at = text.find("@")
    if at != -1:
        end = text.rfind("}")
        if end != -1 and end > at:
            return text[at:end + 1].strip()
    return text.strip()

def _build_prompt(entry_raw: str, missing_fields: List[str]) -> tuple[str, str]:
    """返回 (system_prompt, user_prompt)。"""
    sys = (
        "You are a meticulous BibTeX expert. "
        "Your task: return exactly ONE valid BibTeX entry in a fenced code block labeled `bibtex`. "
        "Use authoritative metadata (Crossref/DBLP/arXiv) if browsing/search tools are available. "
        "If you cannot browse, fill only fields you are confident about from the given entry; never fabricate. "
        "Strictly follow BibTeX syntax: each field ends with a comma; values wrapped with braces {…}; "
        "balanced braces; keep the key unless obviously malformed."
    )
    miss = "(无)" if not missing_fields else "\n".join(f"- {f}" for f in missing_fields)
    user = f"""帮我联网查询下述内容，并补全缺失字段（如果模型无法联网，请根据 DOI/URL 或你已知的权威信息补全；不确定的字段不要编造）。
    原始 BibTeX：
    ```bibtex
    {entry_raw.strip()}
    ```
    缺失字段为：
    {miss}

    返回要求：

    仅返回一个 BibTeX 条目；

    必须放在 bibtex 代码块 中；

    字段之间以逗号分隔，最后一个字段后也保留逗号；

    使用花括号包裹值；保持 key 不变（除非明显错误）。
    """
    return sys, user

def suggest_fix(entry_raw: str, 
                config_yaml: str, 
                api_key: Optional[str] = None, 
                model: str = "gpt-4o", 
                base_url: Optional[str] = None) -> str:

    # 依赖检查
    try:
        from openai import OpenAI # type: ignore
    except Exception:
        return "LLM suggestions unavailable: please pip install openai."
    
    if not api_key:
        return "Provide an OpenAI API key to enable suggestions."

    # 解析 & 缺失字段
    try:
        entries = parse_bibtex(entry_raw)
        if len(entries) != 1:
            return "输入必须且只能包含一个 BibTeX 条目。"
        cfg = load_bib_config_from_yaml_str(config_yaml)
        rep = validate_entry(entries[0], cfg)
        missing_fields = rep.missing_fields
    except Exception as e:
        return f"解析/校验失败：{e}"

    system_prompt, user_prompt = _build_prompt(entry_raw, missing_fields)

    # 调用 OpenAI（优先 Responses API）
    client = OpenAI(api_key=api_key, base_url=base_url) if base_url else OpenAI(api_key=api_key)
    text = None
    print("Contacting OpenAI...", file=sys.stderr)
    print(f"Model: {model}, API Key: {api_key}", file=sys.stderr)
    # Responses API
    try:
        resp = client.responses.create(
            model=model,
            input=[{"role": "system", "content": system_prompt},
                   {"role": "user", "content": user_prompt}],
            temperature=0.2,
            max_output_tokens=1200,
            extra_body={
                "enable_search": True
            }
        )
        text = resp.output_text
    except Exception:
        # 回退 Chat Completions
        try:
            chat = client.chat.completions.create(
                model=model,
                temperature=0.2,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                extra_body={
                    "enable_search": True
                }
            )
            text = chat.choices[0].message.content or ""
        except Exception as e2:
            return f"OpenAI 调用失败：{e2}"

    bib = _extract_bibtex_block(text or "")
    return bib if bib.strip() else (text or "").strip()