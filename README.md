# NBchem Skills 3.0 · 高中化学命题与审题

在 **WorkBuddy、Claude Code 或 Codex** 里出题、改题、审题、组卷。从同一份题稿生成**学生卷**和**教师卷**，导出可编辑的 Word 和可打印的 PDF。教师卷包含答案、解析和逐项评分细则。

**[国内下载 v3.0.3 ZIP](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@v3.0.3/dist/nbchem-exam-design.zip)　·　[GitHub 下载 ZIP](https://github.com/wmuminglz-max/nbchem-exam-design/releases/latest/download/nbchem-exam-design.zip)**　|　[安装图解](docs/workbuddy-guide.pdf)　·　[教师手册](docs/teacher-guide.pdf)　·　[全部下载](docs/下载清单.md)　·　[更新记录](CHANGELOG.md)

**当前版本 [v3.0.3](https://github.com/wmuminglz-max/nbchem-exam-design/releases/tag/v3.0.3)**　三个平台共用 `nbchem-exam-design.zip`。首次使用请看[三端使用指南](skills/nbchem-exam-design/references/Skills强化与优化说明.md)。配套 PDF 保留历史示例，版本提醒、教材核对与旧稿迁移以本版指南为准。

## 3.0.3 的晶胞计算示例

> 帮我把这份晶胞课后作业排成学生版和教师版。学生版一页，留出计算空间。教师版保留原题、图表和详细推导。两版都要 Word 和 PDF。

学生版的页数只管学生作业。教师版默认按内容分页，只有教师明确要求时才限页或单独出答案表。根式、上下分式、指数和图下的半径标注都可以在 Word 里直接编辑。导出后还要核对 PDF 上的横线和字形。

[学生版 Word](docs/examples/crystal-student.docx) · [学生版 PDF](docs/examples/crystal-student.pdf) · [教师版 Word](docs/examples/crystal-teacher.docx) · [教师版 PDF](docs/examples/crystal-teacher.pdf) · [公式写法和分版规则](skills/nbchem-exam-design/references/公式与分版.md)

## 3.0 怎么审一道题

> 只审不改。先替学生做一遍，看看哪一问可以从别处直接抄到答案。请列出题号、原句、受影响的采分点和最小改法。

例如，前文写了“以使易挥发的反应物冷凝回流”，后面又问“冷凝管的作用是什么”。学生可以直接摘抄。要考读图推理，可以删去前文的目的说明，保留装置图，再问蒸气冷凝后回到哪里。

- **先看学生卷。** 逐问写出最短解，再核教师答案和程序提示。遮住图表重做，检查题干复述、跨问提示和表面融合等[六类问题](skills/nbchem-exam-design/references/六类命题缺陷专项审题.md)。
- **记住改动范围。** 区分改口、追加和假设。说“只改第（6）问”时保留其他题位。说“先看计划”时先核题数、分值和范围。[查看需求示例](skills/nbchem-exam-design/references/需求理解.md)
- **先查教材，再出练习。** 小测、作业和周练按实际使用的教材原页核对。安装包不含教材，已有原页可直接用，缺页时可以先看计划。[教材核对方法](skills/nbchem-exam-design/references/日常练习查教材.md)
- **按任务分工。** 命题前由模型完成短测，按薄弱项分步试作。程序核算分值、检查文件并复算记录。程序通过、独立复核与教师审定分别列出，正式卷由教师决定是否采用。[完整流程](skills/nbchem-exam-design/references/verification.md)

**用第 18 题看成品**　[学生卷](skills/nbchem-exam-design/evals/验收样题/第18题/成品/命题-第18题-学生版.pdf) · [教师卷](skills/nbchem-exam-design/evals/验收样题/第18题/成品/命题-第18题-教师版.pdf) · [一页审定摘要](skills/nbchem-exam-design/evals/验收样题/第18题/审定摘要.pdf) · [逐问验收单](skills/nbchem-exam-design/evals/验收样题/第18题/验收单.md) · [本版复测方法](skills/nbchem-exam-design/references/验收与复现.md)

## 可以做什么

| 任务 | 交给 NBchem 的材料 | 你会拿到 |
| --- | --- | --- |
| 命题、改题 | 考点、教材例题、旧题或文献 | 题目、配图、参考答案和评分细则，按需先看方案 |
| 审题 | 试卷和答案 | 按题号列出条件缺失、选项歧义、图文矛盾、计算和分值问题，附修改建议 |
| 组卷 | 年级、范围、题型、用时和总分 | 双向细目表、学生卷、教师卷，可按浙江选考卷式排版 |
| 绘图 | 仪器名称、结构、反应路线或数据 | 试卷用图、可修改的绘图配置，按图种导出矢量图或结构文件 |
| 讲评 | 脱敏后的成绩和选项统计 | 各题难度、区分度、错选分布、讲评建议和针对性变式 |

[五题小卷](docs/examples/NBchem-student.pdf) · [答案与评分细则](docs/examples/NBchem-teacher.pdf)　|　[教材改编题](docs/examples/hydrogen-student.pdf) · [教师版与命题档案](docs/examples/hydrogen-teacher.pdf)

## 实验仪器与装置

> 画一套蒸馏装置。

直接得到 **PNG 成图、分组 SVG 和 JSON 配置**。先看成图，需要修改时，可以说“改用电热套”或“去掉冷却水流向，留给学生判断”。单独要图时无需填写年级和卷型。要出题时，再说“用这张图出一道实验题”。

图册共 **13 类 171 项**，含 153 项单件、变体与读数图，另有 18 套完整装置。可按中文名、别名或编号查找，也能选 2 至 6 件并排比较。导出 PNG 插入试卷，使用分组 SVG 调整部件，保留 JSON 方便下次改图。

洗气瓶能区分长管和短管。导管穿过橡皮塞时，塞面挡住中间一段，瓶内外的管口保持对齐。斜插温度计、抽滤漏斗和横置管式炉也按这一方式绘制。

![双温区管式炉组合图。左侧为恒压滴液漏斗和洗气瓶，中央标出进气口、瓷舟和两个温区，右侧为吸收装置](docs/images/lab-train.png)

[在线预览打印图册（19 页）](docs/NBchem-实验装置图册.pdf) · [下载离线图册](https://github.com/wmuminglz-max/nbchem-exam-design/releases/latest/download/nbchem-lab.html) · [上图 SVG](docs/examples/lab-train.svg) · [上图 JSON](docs/examples/lab-train.json)

> 用 NBchem 画一套蒸馏装置，标出温度计和冷凝管。学生图留出冷却水方向让学生判断，教师图补上进水和出水。两版都给我 PNG 和 SVG。

<img src="docs/images/lab-distill.png" width="500" alt="教师图标明蒸馏装置的温度计位置、下端进水和上端出水">

[学生版读图练习](docs/examples/lab-sheet-student.pdf) · [教师版与读图要点](docs/examples/lab-sheet.pdf) · [仪器拼装与参数](skills/nbchem-exam-design/references/apparatus.md)

## 试卷排版

- **方程式**跟在题干、小问或选项说明后。空间不足时整式换行，首个反应物对齐正文，保留字号。
- **离子和着重号**与正文对齐。离子下标与电荷同列，“不正确”等词逐字加下点。
- **反应条件**居中排在符号上方或下方。可逆号按较长的条件确定宽度，上箭头指向生成物。
- **原图清晰度**　Word 嵌入原图，PDF 保留 PNG 的像素尺寸。自动检查图像是否被压缩失真，提示印刷分辨率偏低的插图。
- **行内图**按电子式的原子、轨道图的方框与正文居中，轨道名称留在框下。

<img src="docs/images/inline-layout.png" width="680" alt="WPS 文字实排样张，含离子、下着重号、硫酸钡沉淀反应和带双条件的可逆反应">

| 排版样张 | 下载 Word | 查看 PDF |
| --- | --- | --- |
| 常见场景三页合订版 | [可编辑版](docs/examples/layout-cases.docx) | [打印版](docs/examples/layout-cases.pdf) |
| 题干长短与整式换行 | [可编辑版](docs/examples/stem-layout.docx) | [打印版](docs/examples/stem-layout.pdf) |
| 选择题的四个选项 | [可编辑版](docs/examples/option-layout.docx) | [打印版](docs/examples/option-layout.pdf) |
| 电子式、离子与反应条件 | [可编辑版](docs/examples/ion-layout.docx) | [打印版](docs/examples/ion-layout.pdf) |

[查看插图放大对照、WPS 文字与 PDF 实排样张](docs/examples/layout-check.pdf)

## 有机合成路线

学生版只隐藏需要推断的结构，教师版在原位置补全。路线默认逐行从左向右排，支持支路汇合、反应条件、官能团保护和恢复。

![同一条合成路线的师生版对照，学生版留空 B，教师版补全该结构](docs/images/route-pair.png)

[第 18 题学生卷](skills/nbchem-exam-design/evals/验收样题/第18题/成品/命题-第18题-学生版.pdf) · [教师卷与评分细则](skills/nbchem-exam-design/evals/验收样题/第18题/成品/命题-第18题-教师版.pdf) · [验收单](skills/nbchem-exam-design/evals/验收样题/第18题/验收单.md)

## 化学计算和绘图

- **结构与反应**　按名称查结构和分子式，核对反应前后的结构变化。内置 173 条物质记录和 51 条反应记录。
- **同分异构体**　按分子式、官能团和等效氢筛选，对照参考答案找出漏项或重复项。
- **配合物与晶胞**　比较几何异构，按均摊法核对晶胞中粒子数。
- **定量核查**　检查方程式配平、电荷守恒、pH、离子分布和有效数字。
- **教学配图**　支持实验装置、工艺流程、晶胞、滴定曲线、能量图、反应机理等 [25 类图，70 份示例](skills/nbchem-exam-design/assets/draw-examples)。

<img src="docs/images/structure-checks.png" width="620" alt="两种铂配合物的顺反异构和氧化镁晶胞">

## 安装和使用

下载后可在 WorkBuddy 的「技能 → 添加技能 → 上传技能」中选择 ZIP，或把下面一段直接发给助手。

```text
帮我下载和安装好 https://github.com/wmuminglz-max/nbchem-exam-design，如果 GitHub 无法访问，使用 https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@v3.0.3/dist/nbchem-exam-design.zip 并在后续自动使用 Skills。
```

安装完成后新开会话。首次绘图或排版需要安装依赖。3.0.3 默认关闭自动更新提醒。可以说“查一下本机的 NBchem 版本”或“开启 NBchem 自动检查”。开启后只提醒，不自动安装。升级前备份旧版，旧任务保留原目录，在新目录重建后重新验收。

> 用 NBchem 给高三出一道 10 分的实验题，考查抽滤和洗涤。先给我三种设问方案。选定后画装置图，分别导出学生卷和带评分细则的教师卷。

[WorkBuddy 实操教程](docs/workbuddy.md) · [扫码下载](docs/images/nbchem-download.png) · [提交问题](https://github.com/wmuminglz-max/nbchem-exam-design/issues)

正式使用前请教师复核题意、反应条件、答案唯一性和评分细则。涉及学生数据时请先脱敏。

<details>
<summary>本地安装、绘图与打包命令</summary>

单独解压安装包后进入 `nbchem-exam-design` 目录。使用仓库源码时进入 `skills/nbchem-exam-design`。

```bash
python3 scripts/install.py
# 核对安装路径后执行，保留同名旧版备份
python3 scripts/install.py --apply --backup-existing
python3 scripts/setup_env.py
python3 scripts/nb.py doctor
python3 scripts/draw.py --list
python3 scripts/draw.py assets/draw-examples/apparatus-16.json -o titration.png
```

绘图需要中文字体。Word 中的拉丁字母和数字使用 Times New Roman。PDF 优先由 LibreOffice 从 Word 导出，缺字或替换字体时请核对实排效果。

在仓库根目录执行 `python3 tools/package_skill.py`，按[公开文件清单](tools/skill-files.txt)生成 ZIP 和同内容的 .skill 文件。[校验值](dist/SHA256SUMS) · [本版核验](skills/nbchem-exam-design/references/验收与复现.md) · [排版标记](skills/nbchem-exam-design/references/typography.md) · [绘图说明](skills/nbchem-exam-design/references/drawing.md)

</details>

---

**NBchem 化学团队**　·　[代码 MIT](LICENSES/MIT.txt)　·　[文档、插图与示例许可](LICENSE)　·　[第三方来源与许可](skills/nbchem-exam-design/assets/licenses/NOTICE.md)

