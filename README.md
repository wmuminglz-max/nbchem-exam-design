![命好一道化学题。NBchem 团队的命题智慧，交给每一位老师。](docs/images/banner.png)

<p align="center">
  <a href="https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@main/dist/nbchem-exam-design.zip"><strong>国内下载 ZIP</strong></a>　·　
  <a href="https://github.com/wmuminglz-max/nbchem-exam-design/releases/latest/download/nbchem-exam-design.zip"><strong>GitHub 下载 ZIP</strong></a>　·　
  <a href="https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@main/docs/workbuddy-guide.pdf"><strong>WorkBuddy 五页图解</strong></a>　·　
  <a href="docs/workbuddy.md">跟做一道题</a>　·　
  <a href="docs/teacher-guide.pdf">教师手册</a>　·　
  <a href="CHANGELOG.md">更新记录</a>　·　
  <a href="docs/images/nbchem-download.png">扫码下载</a>
</p>

# NBchem 高中化学命题 Skill

**安装只需 `nbchem-exam-design.zip`**。图册、师生版练习、说明书、二维码和校验文件均可按需选用。[查看中文下载清单](docs/下载清单.md)

**好题是磨出来的。磨题的功夫，现在可以直接拿走。**

NBchem 化学团队办了三届联考。一道题从哪里立意，在哪里设问，错误选项怎样布，哪句话该给分，都在一轮轮命题、审校和阅卷里反复推敲过。我们把这些命题智慧整理成一个 Skill，装进 AI 助手就能用。

老师说出年级、教材和想考的内容，AI 按 NBchem 的方法，从立意一路做到成卷，和老师一起命好一道题。

![把三届联考的命题智慧，蒸馏成一个 Skill。原料是联考经验、课程标准和五册教材，产物是一套能反复使用的命题方法。](docs/images/distill.png)

## 2.2.0 更新清单

以下汇总 1.1.0 以来的变化。[分版本记录](CHANGELOG.md)　·　[WorkBuddy 安装与改题](docs/workbuddy.md)　·　[下载练习包](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@v2.1.3/docs/examples/workbuddy-practice.zip)

### 新增实验装置线稿与离线图册

**13 类 171 项**，包括 153 个单件、变体及读数图和 18 套装置。可用中文名称、别名或编号查找。下图从恒压滴液漏斗画到双温区管式炉，洗气瓶的长短管、三通、瓷舟和倒置漏斗均可辨认。

![双温区管式炉组合装置，标出气路、液面和瓷舟所在温区](docs/images/lab-train.png)

[打印图册 · 19 页 PDF](docs/NBchem-实验装置图册-2.2.0.pdf)　·　[下载离线图册](https://github.com/wmuminglz-max/nbchem-exam-design/releases/download/v2.2.0/nbchem-lab.html)　·　[组合图 SVG](docs/examples/lab-train.svg)　·　[改图配置](docs/examples/lab-train.json)　·　[学生读图练习](docs/examples/lab-sheet-student.pdf)　·　[教师版](docs/examples/lab-sheet.pdf)

> 用 NBchem 画电热套蒸馏装置。画出铁架台、温度计、冷凝管内外壁和接收瓶。学生版让学生标进出水，教师版补齐。给我两版 PNG、分组 SVG 和可重画的 JSON。

解压后也可直接打开 `references/实验装置图册.html`。选 2 至 6 件仪器，点「加入对照」再点「生成对照图」。[看 WorkBuddy 教程](docs/workbuddy.md#lab) 或查 [拼装与验图](skills/nbchem-exam-design/references/apparatus.md)。

### 试卷排版

**题干和小问**　单个反应式能放下就跟在说明后面。只差一点空间时，Word 会先收窄式前的空格。放不下才把整式移到下一行，左端对齐正文，字号不变。

<img src="docs/images/stem-layout.png" width="610" alt="同一个硫酸钡沉淀反应，题干短时同行，较长时在第一种反应物前换行。">

[题干排版对照 Word](docs/examples/stem-layout.docx)　·　[打印版 PDF](docs/examples/stem-layout.pdf)

**选项中的方程式**　能放下就接在说明后面。空间不足时，整条反应式移到下一行，与选项正文左对齐。各选项单独判断，保留原字号、系数和反应条件。

<img src="docs/images/option-layout.png" width="590" alt="同一条离子方程式在短说明后同行，较长说明下整式换行，并对齐正文。">

[可编辑的 Word 样张](docs/examples/option-layout.docx)　·　[打印版 PDF](docs/examples/option-layout.pdf)

- **行内图居中**　电子式中的原子、轨道图中的方框对齐选项文字的中线，2s、2p 标签留在框下。
- **离子角标**　CO₃²⁻、SO₄²⁻、NH₄⁺ 的下标和电荷从同一列起排。Word 里仍可编辑。
- **反应条件**　“电解”下移，居中贴近等号。双条件分列在反应符号上下。
- **着重号**　“不正确”等否定词逐字加下点。检查学生卷、教师卷是否有漏点或上点。

<img src="docs/images/ion-layout.png" width="530" alt="水的电子式、基态碳原子的轨道表示式与正文居中，另有五种离子和三条方程式排版示例">

[可编辑的 Word 样张](docs/examples/ion-layout.docx)　·　[打印版 PDF](docs/examples/ion-layout.pdf)

### 检查更新

**自动检查新版**　用 NBchem 开工或续做时，有新版才提醒。三端共用检查结果，正常查过后 24 小时内不再查。断网可以继续命题，检查不会自动安装。

从 2.1.5 起，开工时会自动检查新版。更新前请先备份旧版，安装后新开会话。旧试卷需要重新出图、排版。

只想看版本，问助手“本机的 NBchem 是哪一版？” 想立即查新版，说“帮我检查 NBchem 更新”。也可以说“关闭 NBchem 自动检查”或“重新开启 NBchem 自动检查”。 [查看使用说明](skills/nbchem-exam-design/references/Skills强化与优化说明.md)

### 路线与结构式

- **合成路线**　默认逐行从左向右排。换行处用横箭头标注反应条件，支路汇合时可选折返。
- **师生两版**　学生卷只隐去待推结构。教师卷画全结构式，字母仅作编号。
- **化学方程式**　横排可逆号的上方箭头指向生成物。结构方程式可标注化学计量数，钠盐可写作 —ONa、—COONa。

<img src="docs/images/route-pair.png" width="820" alt="学生卷只隐去 B，教师卷在相同位置补全 B。第二行从左向右排，第④步为可逆反应。">

[学生卷 PDF](skills/nbchem-exam-design/evals/验收样题/第18题/成品/命题-第18题-学生版.pdf)　·　[教师卷与评分细则 PDF](skills/nbchem-exam-design/evals/验收样题/第18题/成品/命题-第18题-教师版.pdf)　·　[逐项验收单](skills/nbchem-exam-design/evals/验收样题/第18题/验收单.md)

### 化学工具

- **结构与反应**　用 173 条物质记录查结构和分子式，用 51 条反应记录核对结构变化。
- **同分异构体**　按分子式、官能团和等效氢筛选。示例中 C₄H₈O₂ 的链状酯有 4 种构造异构体。
- **配合物与晶胞**　比较配合物的顺反异构，按均摊法核对晶胞计数。下图的氧化镁晶胞含镁离子、氧离子各 4 个。

<img src="docs/images/structure-checks.png" width="680" alt="左图为铂配合物的反式和顺式，右图为氧化镁晶胞。">

新增反应机理弯箭头和配合物构型图，绘图从 23 类增至 [25 类，含 70 份示例](skills/nbchem-exam-design/assets/draw-examples)。反应条件是否相容、产物是否唯一，仍需教师结合题干判断。

**浙江卷题型**　实验和有机大题增加说法题检查。有机题中，联系路线所给物质或步骤的选项不足三项时提示核对。[三套试卷研读](skills/nbchem-exam-design/references/zhejiang-papers.md)中的 2026 年 6 月卷采用教师还原稿。

**出题与复核**　大题先给三个方案。改题保留教师指定的原料、目标物、条件和分值，文件修改后重新检查。[模型适配](skills/nbchem-exam-design/references/模型能力适配机制说明.md)　·　[实测报告](skills/nbchem-exam-design/references/自动化测试与质量验收报告.md)

## NBchem 怎样命题

方法讲得再多，不如看题。下面五条，条条出自联考试题。

| 我们的做法 | 联考里的一道题 |
| --- | --- |
| **给证据，不急着给结论** | 铜与浓硝酸反应，溶液为什么是绿色？题目给出三则材料，让学生自己分辨两种成因。 |
| **数据压在临界点上** | 血浆里的 Ca<sup>2+</sup> 会不会沉淀？算出的离子积 2.88×10<sup>−9</sup> 刚好略小于 <i>K</i><sub>sp</sub>，真算过的学生才敢下结论。 |
| **学了马上用** | 前一问刚弄懂 EDTA 的作用，后一问检验 Fe<sup>2+</sup> 时就要用它排除 Fe<sup>3+</sup> 的干扰。 |
| **让教材习题长成新题** | 铜氨液吸收 CO 本是课后习题，放进高温区和低温区组成的循环装置，考的就成了稳态与平衡的区别。 |
| **说不准的地方不设分** | 加画一条曲线，只评低温段的高低和变平的早晚，高温区不作要求，把容易争议的部分提前排除。 |

这样的案例，[案例库](skills/nbchem-exam-design/references/casebook.md)里有 22 个，连当年哪里考虑不周也写了进去。AI 命题时学的是取舍的道理，题目要重新设计，不照着旧题改。

## 直接命好一道题

先看一道题。工业上可用天然气制氢：CH<sub>4</sub> + 2H<sub>2</sub>O = CO<sub>2</sub> + 4H<sub>2</sub>。某同学认为：

> 每排放 1 mol CO<sub>2</sub>，直接燃烧 CH<sub>4</sub> 放热 890.3 kJ，先制氢再燃烧 H<sub>2</sub> 却能放热 1143.2 kJ。所以放出相同的热量，先制氢再燃烧排放的 CO<sub>2</sub> 更少。

**数据都对，结论却站不住。这位同学漏掉了什么？**

<details>
<summary><strong>展开看答案</strong></summary>

漏掉了制氢吸收的热量。由盖斯定律，1 mol CH<sub>4</sub> 参加制氢反应要吸热 252.9 kJ。如果这部分热量也靠燃烧 CH<sub>4</sub> 提供，就要多排放 CO<sub>2</sub>。假设热量全部得到利用，两条路线放出相同热量时，排放的 CO<sub>2</sub> 相等。

氢能绿不绿，要看氢气从哪里来。

</details>

这道《氢能究竟“绿”在哪里》由 AI 按本 Skill 的流程命制。它从选择性必修 1 的一道课后习题出发，先列三个方案，再选定“找出漏算的能量”这条推理，最后交出三份材料：

![一道题，三份材料，一次交齐：学生卷、教师版、命题档案。](docs/images/one-question.png)

[学生卷](docs/examples/hydrogen-student.pdf) · [教师版与命题档案](docs/examples/hydrogen-teacher.pdf) · 另有[五题小卷](docs/examples/NBchem-student.pdf)和[答案与评分细则](docs/examples/NBchem-teacher.pdf)

## 从立意到讲评，一个 Skill 管到底

| 能力 | 能替老师做的事 |
| --- | --- |
| **命题** | 命新题、改旧题、出变式，把文献和时事改成高中生能做的题。命新题先列三种推理方案，再动笔 |
| **绘图** | 实验装置、有机结构式、合成路线、晶胞、电子式、滴定曲线、工艺流程等 25 类化学图，附 70 份示例 |
| **核查** | 核对配平和电荷守恒，复算 pH 与离子分布，查有效数字、分值合计，与旧卷比对防止撞题 |
| **组卷** | 编双向细目表，按浙江选考卷的版式排出 Word 和 PDF，学生版、教师版同源生成 |
| **评分** | 写答案、解析和评分细则，列出其他可以得分的说法和常见错答 |
| **讲评** | 导入成绩表，算难度、区分度和各选项的选择情况，指出哪道题该重点讲 |
| **查据** | 课标条目、人教版五册要点、大学教材参考、常数表随时可查，出处写到册、章、节、栏目 |

![题目要的图，直接画出来：实验装置、晶胞、电化学装置、滴定曲线、有机合成路线、反应历程、催化循环。](docs/images/gallery.png)

## 三步用起来

**1. 下载通用安装包。** [国内镜像](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@main/dist/nbchem-exam-design.zip) 和 [GitHub](https://github.com/wmuminglz-max/nbchem-exam-design/releases/latest/download/nbchem-exam-design.zip) 提供同一个 ZIP。需要 `.skill` 扩展名时可用[兼容下载](https://github.com/wmuminglz-max/nbchem-exam-design/releases/latest/download/nbchem-exam-design.skill)，内容相同。留存某个版本请用 [Releases](https://github.com/wmuminglz-max/nbchem-exam-design/releases)。

<a href="docs/images/nbchem-download.png"><img src="docs/images/nbchem-download.png" width="500" alt="上方是 GitHub 项目，下方依次是国内通用 ZIP 和教师手册 PDF。三个入口均跟随项目更新。"></a>

[保存高清三码图](docs/images/nbchem-download.png)　·　[国内安装包](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@main/dist/nbchem-exam-design.zip)　·　[国内教师手册](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@main/docs/teacher-guide.pdf)　·　[校验值](dist/SHA256SUMS)

微信内打不开时，请复制链接到浏览器。上图的安装包沿用国内原链接 `@main`，以后换版可继续使用。镜像有时会暂存旧文件，若安装后版本偏旧，可用 [GitHub 最新版](https://github.com/wmuminglz-max/nbchem-exam-design/releases/latest/download/nbchem-exam-design.zip) 或[国内 v2.2.0 备用下载](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@v2.2.0/dist/nbchem-exam-design.zip)。早期带 `@e046077e` 的二维码固定在 1.1.0，请改用上图。

**2. 安装并新建会话。** 一个 ZIP 适用于 WorkBuddy、Claude Code 和 Codex。

在电脑上打开 WorkBuddy，新建任务，直接拖入刚下载的 ZIP，发送下面这句话。

> 请安装并启用附件里的 NBchem。如有旧版，请先备份再更新。完成后，请读取已安装版本并告诉我版本号。

如果本机权限不允许自动安装，点「专家·技能·连接器」→「技能」→「添加技能」→「上传技能」，选择 ZIP。在「已安装」里搜索 **nbchem**，确认开关已打开。新建任务，点「＋」→「技能」，选中 **nbchem-exam-design**。日常改题可以先试 **Kimi-K3.2-Flash**，以自己的模型列表为准。

[WorkBuddy 安装和使用图解](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@main/docs/workbuddy-guide.pdf)　·　[保存 WorkBuddy 双码图](docs/images/workbuddy-download.png)　·　[GitHub 备用图解](docs/workbuddy-guide.pdf)

Claude Code 和 Codex 分别使用 `~/.claude/skills/` 和 `~/.agents/skills/`，请放入解压后的整个 `nbchem-exam-design` 文件夹。需要一次安装到三端或备份升级，请看[三端指南](skills/nbchem-exam-design/references/Skills强化与优化说明.md)。绘图、排版和自动检查需能在本地运行脚本，推荐 Python 3.10 或更高版本。首次使用会先检查并补齐需要的库。

**3. 说出想考什么。** 下面四句可以直接复制。

命一道新题：

```text
用 NBchem 命题 Skill，面向高二，从选择性必修 1“化学反应的热效应”命一道新题。
先给我三个推理不同的方案，我选定后再写成题，附评分细则和命题档案。
```

审一道旧题：

```text
用 NBchem 命题 Skill 审这道题。先独立作答，再遮住图表重做一遍，看哪些选项仍能选对，最后给出改动最少的修改稿。
```

出一套练习：

```text
用 NBchem 命题 Skill，围绕选择性必修 2 第二章出一份说理题小练，难度适合高二新课。
学生版留作答空间，教师版写明给分点。
```

讲评一次考试：

```text
用 NBchem 命题 Skill 分析这份成绩表，找出最该讲的三道题，说明学生错在哪里，并为每道题配一道变式。
```

## 老师掌舵，AI 出力

2025 年 12 月，北京大学团队发布化学推理评测 [SUPERChem](https://arxiv.org/abs/2512.01274)。北大化学专业低年级本科生闭卷作答，正确率为 40.3%；参测模型中成绩最好的是 38.5%。北大的[结论](https://www.chem.pku.edu.cn/xyxw/9hxyzww171237.htm)是两者水平相当，模型尚未超越。

AI 已经有了做题的底子。命题还需要懂课标、懂教材、懂学生，这正是老师的长处，也是我们把团队经验写进 Skill 的原因。查资料、画图、核算、排版，交给 AI；考什么、选哪个方案、最后定不定稿，由老师说了算。

定稿之前，请老师放下答案，独立做一遍。没有学生实测时，难度系数只是估计。未公开的试卷、学生姓名、考号和原始成绩，请不要上传到公开平台。

## 写给化学同行

命题的功夫，过去多靠师傅带徒弟，一道题一道题地传。人工智能来了，这份功夫可以传得更快、更远。

这个 Skill 是 NBchem 对 AI 时代化学教育的一次探索。我们把自己的命题智慧和创新做成一个可以反复使用的样本，**请拿去用，拿去改，做出更适合自己学生的好题。** 愿它为高考备考省下一些时间，也让更多学生遇到值得想一想的题。

用着顺手，欢迎点一颗 Star，转给教研组的同事。发现哪道题、哪句话有问题，请写进 [Issues](https://github.com/wmuminglz-max/nbchem-exam-design/issues)，我们一起把它磨好。

<details>
<summary><strong>想看方法原文，或在本地运行绘图、核查和排版工具</strong></summary>

**方法原文**：[Skill 入口](skills/nbchem-exam-design/SKILL.md) · [创新设计](skills/nbchem-exam-design/references/innovation.md) · [审校清单](skills/nbchem-exam-design/references/review-checklist.md) · [解析与评分](skills/nbchem-exam-design/references/explain-scoring.md) · [组卷方法](skills/nbchem-exam-design/references/blueprint.md) · [课标索引](skills/nbchem-exam-design/references/curriculum.md) · [人教版要点](skills/nbchem-exam-design/references/textbook/textbook-core.md) · [绘图说明](skills/nbchem-exam-design/references/drawing.md) · [排版标记](skills/nbchem-exam-design/references/typography.md)

只看方法和样卷，不需要安装 Python。要在本地运行工具，从仓库根目录开始：

```bash
cd skills/nbchem-exam-design
python3 scripts/setup_env.py
python3 scripts/nb.py doctor
python3 scripts/chemcheck.py eq "2H2 + O2 = 2H2O"
python3 scripts/draw.py --list

# 检查绘图与排版环境，试做一份样卷
python3 scripts/draw.py --doctor
python3 scripts/draw.py assets/sample-set/figs/t4-phosphate.json -o phosphate.png
python3 scripts/build_paper.py assets/sample-set/paper.md -o student.docx student.pdf
python3 scripts/build_paper.py assets/sample-set/answers.md -o teacher.docx teacher.pdf
python3 scripts/lint_paper.py student.docx --key teacher.docx
```

绘图需要可用的中文字体。PDF 优先使用 LibreOffice 导出，排版后请再检查中文字体与分页。曲线配置可以包含计算表达式，请只运行可信文件。

在仓库根目录执行 `python3 tools/package_skill.py`，可按[公开文件清单](tools/skill-files.txt)重建 ZIP 和同内容的 `.skill` 文件，校验值见 [SHA256SUMS](dist/SHA256SUMS)。新增文件时请先核对发布清单和[可执行文件清单](tools/skill-executables.txt)，避免打包本地试卷。

</details>

---

**NBchem 化学团队**　·　代码 [MIT](LICENSES/MIT.txt)　·　原创文档、插图与示例 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.zh-hans)　·　[授权范围及署名示例](LICENSE)　·　[第三方来源与许可](skills/nbchem-exam-design/assets/licenses/NOTICE.md)
