
# BibTeX 条目校验与报告工具

## 项目简介

本项目旨在为学术论文参考文献的 BibTeX 条目提供自动化校验和格式规范化支持。支持自定义 YAML 配置，能够检测必填字段缺失、类型不支持等问题，并生成详细的 Markdown 报告，方便论文作者和编辑规范管理参考文献。

## 主要功能

- 校验 `.bib` 文件中各条目的必填字段和允许字段
- 支持自定义文献类型及字段规则（YAML 配置）
- 跳过特定类型（如 `String`）的校验
- 便于集成到学术论文写作、审稿流程

## 安装方法

1. **环境要求**：Python 3.10以上
2. **依赖安装**：
   ```powershell
   pip install -r requirements.txt
   ```
   或使用项目自带的 `pyproject.toml` 进行依赖管理（推荐使用 [UV](https://github.com/astral-sh/uv) 或 `pip`）。

## 使用方法

1. 准备待校验的 `.bib` 文件（如 `example/template.bib`）。
2. 配置 `config.yaml`，定义支持的类型、允许字段和必填字段（可参考 `example/config.yaml`）。
3. 命令行运行：
   ```powershell
   streamlit run app.py
   ```

## 配置说明

YAML 配置文件示例（`example/config.yaml`）：

```yaml
supported_types:
  - article
  - inproceedings
  - book
  - misc

allowed_fields:
  article: [author, title, journal, volume, number, year, pages]
  inproceedings: [author, title, booktitle, year, pages, publisher, address]
  book: [author, editor, title, publisher, year, volume, number, series, address, edition, month, note]
  misc: [author, title, year, note]

required_fields:
  article: [author, title, journal, volume, number, year, pages]
  inproceedings: [author, title, booktitle, year, pages, publisher, address]
  book: [title, publisher, year]
  misc: [author, title, year, note]

bypass_types:
  - String
```

- `supported_types`：支持校验的文献类型
- `allowed_fields`：每种类型允许出现的字段
- `required_fields`：每种类型必须填写的字段
- `bypass_types`：跳过校验的类型（如 `String`）


## 目录结构

```
├── app.py                  # Streamlit Web 应用入口
├── main.py                 # 命令行校验入口
├── pyproject.toml          # 项目依赖与元数据
├── README.md               # 项目说明文档
├── report.md               # 示例报告
├── assets/                 # 图片等资源
├── example/                # 示例配置与样例 bib 文件
├── output/                 # 校验报告输出目录
└── src/                    # 核心代码
    ├── checker.py          # BibTeX 校验逻辑
    ├── report.py           # Markdown 报告生成
    ├── config_loader.py    # 配置加载
    ├── models.py           # 数据模型
    ├── change_summary.py   # 变更摘要
    ├── ai/                 # AI 智能建议模块
    └── utils/              # 工具函数
```

## 开发与扩展

- 支持 Streamlit Web 端展示（运行 `streamlit run app.py`）
- AI 智能建议模块（`src/ai/suggester.py`）可扩展自动补全、规范化字段等功能
- 可根据实际需求扩展支持的文献类型和字段规则

## 界面使用说明
<img src="./assets/interface.png" width="80%" height="80%">

介绍TODO

## TODO

1. 提供统一格式的出版社、期刊名称列表
2. 增加更多类型的 BibTeX 支持
3. 优化报告展示样式与交互

## 许可证

MIT License

---

如需进一步帮助或定制功能，请提交 Issue 或 PR。