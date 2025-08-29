# BibTeX 条目校验工具

## 项目简介
本工具用于校验 .bib 文献条目的必填字段，支持自定义 YAML 配置。
可输出校验结果到控制台或生成 Markdown 格式报告，便于学术论文参考文献的规范管理。

## 配置说明
- supported_types：支持校验的文献类型（如 article、book 等）
- allowed_fields：每种类型允许出现的字段（可选填）
- required_fields：每种类型必须填写的字段（缺失则报错）

当前配置的config.yaml内容如下：
```yaml
supported_types:
  - article
  - inproceedings
  - book
  - misc

allowed_fields:
  article:
    - author
    - title
    - journal
    - volume
    - number
    - year
    - pages
  inproceedings:
    - author
    - title
    - booktitle
    - year
    - pages
    - publisher
    - address
  book:
    - author
    - editor
    - title
    - publisher
    - year
    - volume
    - number
    - series
    - address
    - edition
    - month
    - note
  misc:
    - author
    - title
    - year
    - note

required_fields:
  article:
    - author
    - title
    - journal
    - volume
    - number
    - year
    - pages
  inproceedings:
    - author
    - title
    - booktitle
    - year
    - pages
    - publisher
    - address
  book:
    - title
    - publisher
    - year
  misc:
    - author
    - title
    - year
    - note
bypass_types:
  - String
```
与TVCG论文的参考文献格式要求一致，
其中allowed 是“可以有”，required 是“必须有”。通常 required_fields 是 allowed_fields 的子集。
bypass_types 用于跳过某些类型的校验，比如 String 类型。

## 使用说明
1. 准备待校验的 .bib 文件（如 data/template.bib）。
2. 配置 config.yaml，定义支持的类型、允许字段和必填字段。
3. 命令行运行：
    ```bash
    python main.py data/template.bib -o report.md
    ```
   - -o <输出路径>：生成 Markdown 报告到指定文件
   - -c <配置文件路径>：指定 YAML 配置文件（默认 config.yaml）

## 输出解析
当前report输出结果为

<img src="./assets/img1.png" width="50%" height="50%">

- 其中第一个条目中缺失pages，并且error字段超出required范围。

- `unknown`为不在supported_types中的类型，因此被归类为Unsupported Types。
- `string` 字段为 bypass_types 中的类型，因此被跳过校验。

## TODO
1. 对于报告中失败的信息只能爬取缺失的字段,提供更新建议
2. 提供统一格式的publishers/journals列表名称