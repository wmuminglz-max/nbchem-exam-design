# 第三方来源与许可说明

## 一、Google DeepMind Science Skills

本 Skill 的部分做法参考并改写自 Google DeepMind Science Skills：

- science-skills 1.3.1（https://github.com/google-deepmind/science-skills ，发布页 https://github.com/google-deepmind/science-skills/releases ）
- 其化学部分 Chemistry 1.1.0

Copyright 2026 Google LLC。其软件部分按 Apache License 2.0 许可（全文见同目录 `Apache-2.0.txt`），其余材料按 Creative Commons Attribution 4.0（CC BY 4.0，https://creativecommons.org/licenses/by/4.0/legalcode ）许可。原项目声明：This is not an official Google product。本 Skill 与 Google 没有隶属或背书关系。

### 参考了哪些内容

| 原项目中的内容 | 本 Skill 中的位置 | 怎样改动 |
|---|---|---|
| CDXML 写法与 ACS 1996 版式约定 | `scripts/nbdraw/editable.py` | 按本 Skill 的画布记录重写，输出 ChemDraw 可打开的 .cdxml 与 .mol |
| 弯箭头分类（进攻、断键、键到键、键到原子、孤电子对到键）、鱼钩箭头、环外箭头不弯进环内 | `scripts/nbdraw/mechanism.py` | 重写画法；新增按中学口径的核对：孤电子对、八电子、成键断键与下一结构是否一致、原子与电荷守恒，提示用中文 |
| “先核守恒、再谈机理”“名称必须回查结构”“不用字符画表示结构” | `scripts/orgchem.py`、`SKILL.md`、`references/cheminformatics.md` | 改写为中学命题的核对步骤 |
| 立体异构体枚举、构象搜索、二面角扫描、产率表、类药性（Lipinski 五规则） | `scripts/orgchem.py` 的 stereo、conf、scan、yield、mol --drug | 重写；增加中学手性碳判据、环上顺反、内消旋体说明、教材键角对照、环形状判断 |
| PubChem PUG REST 与 PUG-View 的调用方式（pubchem_database） | `scripts/lit.py` 的 compound、props、formula、similar | 改为只用 Python 标准库，不需要密钥；性质标题译成中文并逐条列出来源 |
| OpenAlex 检索、倒排索引摘要还原、限流后按 retryAfter 等待（literature_search_openalex） | `scripts/lit.py` 的 oa、cites | 改为只用标准库；只列开放获取论文；失败时退回 Crossref |

以上程序均为本 Skill 按高中化学命题的需要重新编写，没有整段复制原项目代码。原项目的其他技能（如生物、医学数据库）没有收入。

## 二、数据来源及其条款

脚本联网时直接访问以下公开服务，使用时请遵守各自的条款。数据写进试题前，按 `references/evidence.md` 核对原始来源。

| 服务 | 用途 | 条款 |
|---|---|---|
| PubChem（美国国家医学图书馆） | 化合物、实验性质、同分子式与相似结构 | https://pubchem.ncbi.nlm.nih.gov/docs/citation-guidelines ；https://pubchem.ncbi.nlm.nih.gov/docs/pug-rest |
| OpenAlex | 开放获取论文、引用关系 | https://help.openalex.org/ （数据按 CC0 发布） |
| Crossref | DOI 核验、题录检索 | https://www.crossref.org/documentation/retrieve-metadata/rest-api/ |
| Crystallography Open Database（COD） | 晶体结构与 CIF 文件 | https://www.crystallography.net/cod/ （数据属于公有领域） |
| OPSIN（EMBL-EBI 网络服务） | 英文系统名转结构 | https://www.ebi.ac.uk/opsin/ ；https://www.ebi.ac.uk/about/terms-of-use/ |
| NIST Chemistry WebBook | 生成焓、熵 | https://webbook.nist.gov/ |

脚本不发送用户的姓名、单位或文件内容，只发送检索词、化学式、名称或 DOI。

## 三、运行时依赖

本 Skill 不附带下列软件，由 `scripts/setup_env.py` 从 Python 软件包索引安装：RDKit（BSD-3-Clause）、NumPy（BSD-3-Clause）、Matplotlib（Matplotlib License，与 PSF 许可相容）、Pillow（MIT-CMU）、python-docx（MIT）、PyMuPDF（AGPL-3.0 或商业许可，仅用于读取 PDF，可不装）、openpyxl（MIT）。
