# NBchem 更新记录

[国内下载 v3.0.3 ZIP](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@v3.0.3/dist/nbchem-exam-design.zip)　·　[WorkBuddy 五页图解](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@main/docs/workbuddy-guide.pdf)　·　[教师手册 PDF](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@main/docs/teacher-guide.pdf)　·　[扫码下载](docs/images/nbchem-download.png)　·　[GitHub 正式版](https://github.com/wmuminglz-max/nbchem-exam-design/releases/latest)

## v3.0.3　2026 年 12 月 30 日

- **可编辑公式**　Word 题干、表格、选项、图题、答案和解析支持原生 OMML 根式、上下分式和指数，可嵌套。旧稿的简单根式可直接迁移，范围有歧义时提示核对。判断题对号和单位斜杠保持原意。
- **两版分别分页**　学生作业按教师要求控制篇幅。教师版默认不限页，保留题干、原图、答案、推导和评分细则，补充易错分析与讲评建议。仅排版时保留原有材料。只有明确要求时才限教师页数或仅交答案。
- **成品复核**　对照源稿与两版 Word 的公式参数、原题和图序，核对打印 PDF 的可见横线、指数与字形。按需生成学生 A3 双面拼版，检查各面顺序和留白。增加教师推导后，测试会重新比对学生版 Word 正文及 A4、A3 打印画面。
- **复测**　保留既有 820 项测试，新增 42 项。完整离线核验另含实际排版、遮住横线的故障样例和两版独立分页。公开第 18 题用旧例输入回放并逐页查看，复算仅记录同会话自查。

[公式与分版说明](skills/nbchem-exam-design/references/公式与分版.md)　·　[晶胞学生卷](docs/examples/crystal-student.pdf)　·　[教师详解](docs/examples/crystal-teacher.pdf)　·　[本地复测](skills/nbchem-exam-design/references/验收与复现.md)

## v3.0.2　2026 年 12 月 29 日

**NBchem Skills 3.0 首次公开发布**　从 v2.2.3 升级时请先备份同名技能。只需安装一次 3.0.2。旧任务从原始材料在新目录重建，重新核图、验收和审定，保留原目录。

### 命题和审题

- **理解要求**　模型整理教师原话，程序复核题位和分值。多轮改口保留未变的题组，试探性问句不直接覆盖方案。支持仅交计划、只改指定选项和只审不改。
- **先试做，再审校**　命题前由模型完成工具题和六类化学短测，再按薄弱项分步试作。纯绘图、排版和知识咨询跳过整套命题短测。各档执行同一套终审。
- **逐问审查**　先用学生能看到的内容作答，再看参考答案和机检提示。逐项遮掉图表、条件和数据，复核反例、跨问泄答及各模块是否真正参与推理。
- **教材和文献**　日常练习先核所用教材原页，记录到题号。没有相应材料时先给计划。文献改题区分原文实测、换算和教学自拟数据。
- **交付与审定**　检查学生文件中可能泄露答案的内容。验收单分列程序核验、独立复核和教师决定。正式卷须由教师审定对应版本，改动后重新核验。

### 安装与复测

- 自动检查新版默认关闭，可手动开启。检查只提醒，不覆盖已有安装。
- 从发布包解压后离线运行 820 项单元测试，实绘 70 个示例，复算第 18 题并检查 18 组基础和 38 组强化变更。模拟三个平台的目录试装、备份和续做。这些结果不代表模型审题准确率。
- [三端使用指南](skills/nbchem-exam-design/references/Skills强化与优化说明.md) · [核验与复现](skills/nbchem-exam-design/references/验收与复现.md) · [第 18 题审定摘要](skills/nbchem-exam-design/evals/验收样题/第18题/审定摘要.pdf)

## v2.2.3　2026 年 12 月 28 日

- **直接出图**　“画一套蒸馏装置”直接生成 PNG、分组 SVG 和 JSON。支持图册中的 171 项、部分仪器对照图和常见有机物结构式。可指定电热套、冷却水标注等细节。
- **区分配图与组卷**　“用于试卷”“给第 8 题配图”不触发年级、进度或卷型提问。只说“画张图”时仅确认对象。同时要求出题或组卷时保留原流程。
- **橡皮塞遮挡**　导管、漏斗颈和温度计穿过橡皮塞时，塞面的剖面斜线连续，穿入部分隐藏，两侧管段保留。横放、倾斜和后接管路按同一规则处理。
- **仪器辨认**　未接管的单孔塞、双孔塞和三孔塞保留孔道，可按“橡皮塞”“双孔橡皮塞”等名称检索。
- **图册和样张**　重绘 13 类 171 项，更新其中 11 张单件图和 8 套装置图。同步更新离线图册、打印图册及学生和教师读图练习。已有图片可用原 JSON 重新出图。

## v2.2.2　2026 年 12 月 28 日

### Word 与 PDF

- **插图**　Word 嵌入原图。PDF 导出关闭降采样和 JPEG 有损压缩，逐图比对 PNG 像素和使用次数。原图排入后低于 300 PPI 时提示复核。
- **WPS 文字**　修正同一行里汉字、带双角标的离子和着重号高低不齐的问题。带条件的可逆号与上下文字使用原生公式，解决部分环境下符号和条件不显示的问题。
- **表格与换行**　按实际公式宽度排表格，给上下条件留出空间。避免长设问的最后一两个字单独占一行。显式分页后的小问继续参加题号与分值核对。
- **校样**　逐页预览提高到 180 dpi。12 份 DOCX 在 WPS 文字实排 45 页，两条 PDF 输出各 45 页。44 张不同的 PNG 共出现 60 次，两条 PDF 输出均保留原像素。455 项回归测试通过。

[放大对照与实排验收](docs/examples/layout-check.pdf) · [三页 Word](docs/examples/layout-cases.docx) · [三页 PDF](docs/examples/layout-cases.pdf)

## v2.2.1　2026 年 12 月 27 日

### 试卷排版

- 修正一行中同时出现离子、汉字和着重号时的高低错位。下标和电荷同列，否定词逐字加下点。
- 调整行内方程式与汉字的中线。Word 的元素符号、数字与公式角标指定 Times New Roman，LibreOffice 导出时用独立的公式字体配置。
- 双条件可逆号按较长的一行确定宽度。上方箭头向右，条件文字可以编辑。读回 Word 时使用实际显示的条件。

[三行实排](docs/images/inline-layout.png) · [Word 样张](docs/examples/ion-layout.docx) · [PDF 样张](docs/examples/ion-layout.pdf)

### 实验装置

- 滴定管、量筒和刻度吸量管的读数图只绘制一条液面轮廓。教师版的辅助线避开弯月面的读数点。
- 调整冷凝管的水套和盘管、蒸馏装置的接管、索氏提取器的磨口、柱层析的管尖。移液管转动时容量标记随管身旋转。
- 修正瓷舟中颗粒和粗导管的画布边界，统一 SVG、PNG、PDF 的部件遮挡次序。

[仪器图册](docs/NBchem-实验装置图册.pdf) · [学生版读图练习](docs/examples/lab-sheet-student.pdf) · [教师版](docs/examples/lab-sheet.pdf)

426 项回归测试通过，70 份绘图示例重画完成，171 项仪器图逐一比对三种格式。[验证范围](skills/nbchem-exam-design/references/自动化测试与质量验收报告.md)

## v2.2.0　2026 年 12 月 27 日

- **仪器线稿**　按器形绘出磨口、双层管壁、球泡、活塞、铁架台、夹具、电热套和升降台。液体、颗粒、塞子和炉壁用不同线纹区分，便于黑白打印。
- **组合装置**　图册共 13 类 171 项，其中 153 个单件、变体和局部读数，18 套装置。覆盖蒸馏、回流、索氏提取、抽滤、分液、双温区管式炉、排水量气、盐桥原电池和隔膜电解池等。
- **读数与辨认**　滴定前后图、量筒和温度计可显示刻度及液面。支持选取 2 至 6 件仪器并排，学生保留编号，教师补上名称、进出水或读数辅助线。
- **装配和排版**　可查看接口，核对错接、端口占用、液位和部分方向错误。装置 PNG 配套导出分组 SVG。保留 JSON 可重画，改动后需复验，手改矢量图另存保护。
- **示例与验收**　25 类 70 份示例重绘通过，其中 27 份为装置。解压通用包运行 413 项回归测试，全部通过。使用 LibreOffice 逐页检查两份三页课堂样张。

[图册](https://github.com/wmuminglz-max/nbchem-exam-design/releases/download/v2.2.0/nbchem-lab.html)　·　[组合装置](docs/images/lab-train.png)　·　[教师样张](docs/examples/lab-sheet.pdf)　·　[学生样张](docs/examples/lab-sheet-student.pdf)　·　[验证范围](skills/nbchem-exam-design/references/自动化测试与质量验收报告.md)

## v2.1.5　2026 年 12 月 26 日

- **题干和小问**　单个反应式能放下就跟在说明后面。只差一点空间时，Word 会先收窄式前的空格。放不下才把整式移到下一行，左端对齐正文，字号不变。
- **保留多行排法**　连续多条反应、带 ΔH 或 K 数据列的方程式、用空行明确隔开的独立式维持原排法。检查时区分化学反应与浓度、平衡常数等算式。
- **自动检查新版**　用 NBchem 开工或续做时，有新版才提醒。三端共用检查结果，正常查过后 24 小时内不再查。断网可以继续命题，检查不会自动安装。
- **国内下载**　提醒提供带版本号的下载地址。公开发布页较慢时，程序会核对国内版本记录与该版本的 ZIP 校验清单。不会把镜像里的旧包推荐为升级目标。

[题干排版对照 Word](docs/examples/stem-layout.docx)　·　[打印版 PDF](docs/examples/stem-layout.pdf)

344 项回归测试通过，其中新增 44 项。50 个绘图示例重新绘制成功。第 18 题通过 15 项验收，17 个故障副本均被识别。[完整记录](skills/nbchem-exam-design/references/自动化测试与质量验收报告.md)

## v2.1.4　2026 年 12 月 26 日

- **选项中的方程式**　能放下就接在说明后面。空间不足时，整条反应式移到下一行，与选项正文左对齐。各选项单独判断，保留原字号、系数和反应条件。
- **旧稿兼容**　选项说明下一行若用 `@ ` 写了一个反应式，程序也会尝试同行。题干里的独立方程式、连续多条反应和带 ΔH、K 对齐列的方程式保留原排法。
- **化学核对**　检查选项时一并读取下一行的反应式。若选项不守恒，提示检查是否有意设置干扰项。答案、解析里的不守恒仍要求修正。
- **成品检查**　检查行尾明显有余量却被手动换行的选项。没有 LibreOffice 或 PyMuPDF 时，Word 按字宽估算，打印前请看一下临界行。

[可编辑的 Word 样张](docs/examples/option-layout.docx)　·　[打印版 PDF](docs/examples/option-layout.pdf)　·　[固定版本 v2.1.4](https://github.com/wmuminglz-max/nbchem-exam-design/releases/tag/v2.1.4)

本地 300 项回归测试通过，新增 24 项。50 个绘图示例重绘成功，随包样题 15 项验收通过，17 个故障副本都被检出。[验收报告](skills/nbchem-exam-design/references/自动化测试与质量验收报告.md)

## v2.1.3　2026 年 12 月 26 日

- **行内图居中**　电子式中的原子、轨道图中的方框对齐选项文字的中线，2s、2p 标签留在框下。
- **离子角标**　CO₃²⁻、SO₄²⁻、NH₄⁺ 的下标和电荷从同一列起排。Word 里仍可编辑。
- **反应条件**　“电解”下移，居中贴近等号。双条件分列在反应符号上下。
- **着重号**　“不正确”等否定词逐字加下点。检查学生卷、教师卷是否有漏点或上点。

另外修复了部分手动分页处多出空白的问题，长卷的 PDF 字形检查在较早版本的 Python 中分批运行。旧试卷需要用原稿重新导出。

<img src="docs/images/ion-layout.png" width="530" alt="水的电子式、基态碳原子的轨道表示式与正文居中，另有五种离子和三条方程式排版示例">

[可编辑的 Word 样张](docs/examples/ion-layout.docx)　·　[打印版 PDF](docs/examples/ion-layout.pdf)　·　[固定版本 v2.1.3](https://github.com/wmuminglz-max/nbchem-exam-design/releases/tag/v2.1.3)

本地通过 276 项回归测试，重绘 50 份绘图示例。随包样题 15 项验收通过，17 个故障副本均被识别。样张经 LibreOffice 和 Chrome 导出查看。[测试说明与记录](skills/nbchem-exam-design/references/自动化测试与质量验收报告.md)

## v2.1.2　2026 年 12 月 25 日

本次公开发布含 v2.1.1 的修订。自 v1.1.0 以来，安装包由 169 个文件增至 309 个。WorkBuddy、Claude Code 和 Codex 仍用同一份 ZIP。

### 按浙江选考的题式检查

对照 [2025 年 1 月、2025 年 6 月和 2026 年 6 月三套试卷](skills/nbchem-exam-design/references/zhejiang-papers.md)，逐题记录考点、设问次序与选项特点。前两套依据公开出版的命题解析，2026 年 6 月卷采用教师还原稿，引用原题前需另核原卷。下面是 NBchem 的命题检查规则，供老师备课参考。

- **合成路线逐行从左往右读。** 两套 6 月卷采用这种读法。换行的横箭头可放在上行末尾或下行开头。2025 年 1 月卷有两支汇合，程序仍保留“折返”选项。
- **实验大题、有机大题检查说法题。** 浙江选考卷型下，命题、组卷、文献改题会检查“下列说法正确（或不正确）的是”。缺少时要求补上。有机题若不足三个选项联系路线里的物质或步骤，会提示核对。元素与结构大题缺少选择型小问，也会提示核对。
- **清理题面。** 提示检查键盘输入的 `->`、`=>`、`<-` 和混入试题、答案、解析中的“（4 级）”等内部标记。区分合成路线的箭头、方程式的等号与可逆号。
- **随包练习第 18 题** 补入第（3）问的四个选项，涉及酚的显色、侧链氧化、酯化的可逆性和碳原子共面。第 18 题是练习自身的编号，浙江选考的有机合成大题在第 20 题。

<img src="docs/images/route-v2.1.2.png" alt="随包样题中，学生卷只留空 B，教师卷补全 B。每一行都由左向右。" width="620">

[学生卷 PDF](skills/nbchem-exam-design/evals/验收样题/第18题/成品/命题-第18题-学生版.pdf)　·　[教师卷与评分细则 PDF](skills/nbchem-exam-design/evals/验收样题/第18题/成品/命题-第18题-教师版.pdf)　·　[逐项验收单](skills/nbchem-exam-design/evals/验收样题/第18题/验收单.md)

### 安装与验收

WorkBuddy 可把 ZIP 拖入新任务，先请助手备份旧版再安装。也可从「技能」→「添加技能」→「上传技能」导入。请在「已安装」确认已启用，再新建会话。[配套练习与提示词](docs/workbuddy.md) · [两种装法和使用例子](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@main/docs/workbuddy-guide.pdf) · [固定版本 v2.1.2](https://github.com/wmuminglz-max/nbchem-exam-design/releases/tag/v2.1.2) · [校验值](dist/SHA256SUMS)

本次本地复跑通过 241 项回归测试，25 类绘图的 50 份示例全部重绘完成。随包练习验收 15 项通过，17 个故意改坏的副本全部被识别。试做与复核在同一会话完成。三个安装目录的识别和接力在隔离环境验证，未逐款测评各客户端模型。[测试说明与原始记录](skills/nbchem-exam-design/references/自动化测试与质量验收报告.md)

## v2.1.1　2026 年 12 月 25 日

按教师审读意见改了五处。本版 230 项回归测试通过，改动随 v2.1.2 发布。

1. **教学进度。** 依据必修两册修订加聚、炔烃、芳香烃、卤代烃名称、银镜反应和烷烃异构体计数的范围提示。氢键和范德华力改为提醒教师核对，修正化学平衡定量内容的进度判断。
2. **可逆号。** 横排时上方箭头指向生成物，画法改变后旧图需重新绘制。
3. **第 18 题第（5）问。** 改为 E 与足量 NaOH 溶液共热，同时考查酯的碱性水解和酚的酸性。结构方程式支持化学计量数，产物的钠盐可写作 —ONa 和 —COONa。
4. **开工前提问。** 已知要求不重复问，缺少信息时一轮最多问四项。大题、专题和组卷先给三个方案供挑选，设计卡记录由谁选定。
5. **依赖准备。** 在技能目录先运行 `python3 scripts/setup_env.py`，检查和安装缺少的库。工具无法运行时明确说明尚未完成的检查。

## v2.1.0　2026 年 12 月 25 日

v2.0 为内部试用版，化学工具、分步出题和开工前提问随 v2.1.0 一并公开。

### 化学工具与绘图

同一份数据可生成留空的学生图与补全结构的教师图。下图包含两版有机合成路线、配合物顺反异构与氧化镁晶胞。

<img src="docs/images/chemistry-v2.1.0.png" alt="上方对照学生图和教师图，下方展示铂配合物的顺反异构与氧化镁晶胞计数。" width="650">

| 项目 | 新增或扩充的工具 |
| --- | --- |
| 结构查询 | 新增 [173 条物质记录](https://github.com/wmuminglz-max/nbchem-exam-design/blob/v2.1.0/skills/nbchem-exam-design/assets/data/molecules.csv)，按名称回查结构和分子式。教师路线逐个画出具体结构，字母只作编号。 |
| 反应与步数 | [51 条反应记录](https://github.com/wmuminglz-max/nbchem-exam-design/blob/v2.1.0/skills/nbchem-exam-design/assets/data/reactions.csv)辅助核对结构变化。多支路线分别统计最长路径和总转化次数，共用步骤只计一次。库外反应单列依据。 |
| 官能团保护 | [有机改题说明](https://github.com/wmuminglz-max/nbchem-exam-design/blob/v2.1.0/skills/nbchem-exam-design/references/organic.md)要求交代原基团、干扰、临时保护和恢复。若最后才把硝基还原成氨基，应考查生成时机，不能直接算作保护与脱保护。 |
| 同分异构体 | 可按分子式、官能团和等效氢等条件筛选，并比对答案。实测 C₄H₈O₂ 的链状酯得到 4 种构造异构体。酒石酸有 2 个手性碳，程序枚举到 3 种立体异构体，其中有 1 种内消旋体。 |
| 配合物与晶胞 | 给出构型信息，对比 Pt(NH₃)₂Cl₂ 的平面正方形与正四面体两种假设，分别得到 2 种和 1 种几何排列。MgO 晶胞例图按均摊法得到镁离子和氧离子各 4 个。 |
| 图形导出 | 新增反应机理弯箭头、配合物构型两类图，共 25 类、[50 份绘图示例](https://github.com/wmuminglz-max/nbchem-exam-design/tree/v2.1.0/skills/nbchem-exam-design/assets/draw-examples)。用 `draw.py --export` 可按图种导出 SVG、CDXML、MOL 或 CIF。 |
| 数据检索 | 扩展 PubChem 物性和结构检索，加入 OpenAlex 开放文献及引用关系、COD 晶体结构查询。联网检索依赖服务可用性，写入题干前须回查原始出处和条件。 |
| 教学范围 | 新增 [30 条教学范围提示](https://github.com/wmuminglz-max/nbchem-exam-design/blob/v2.1.0/skills/nbchem-exam-design/assets/data/scope.csv)。核对年级、进度、教师排除项和题干是否给足信息。隐含的超纲要求仍需教师判断。 |

**方法来源**　 参考 [Google DeepMind Science Skills](https://github.com/google-deepmind/science-skills) 的 Chemistry 1.1.0 中有关结构回查、可编辑绘图、立体化学和文献检索的做法，按高中命题需要改写。涉及的模块、第三方来源及许可见[来源说明](https://github.com/wmuminglz-max/nbchem-exam-design/blob/v2.1.0/skills/nbchem-exam-design/assets/licenses/NOTICE.md)。结构计算使用 RDKit，具体用法见[化学工具手册](https://github.com/wmuminglz-max/nbchem-exam-design/blob/v2.1.0/skills/nbchem-exam-design/references/cheminformatics.md)。

**使用边界**　 反应记录命中只说明结构变化符合候选规则。区域选择性、反应条件相容性、产物是否唯一以及评分口径，需要结合题干逐项判定。涉及教材外概念，应在题中提供推理所需的信息。

### 一个包，三个助手

WorkBuddy、Claude Code 和 Codex 使用同一份技能。保留完整任务目录，换端后可以接着做。程序根据实际读图、运行工具和纠错情况调整每一步的提示。先保留教师的原始要求，完成后再核对图、分值、答案和实际成品。文件改动后重新检查，无法核实的项目如实标记。

[三端安装与升级](https://github.com/wmuminglz-max/nbchem-exam-design/blob/v2.1.0/skills/nbchem-exam-design/references/Skills强化与优化说明.md)　·　[模型适配说明](https://github.com/wmuminglz-max/nbchem-exam-design/blob/v2.1.0/skills/nbchem-exam-design/references/模型能力适配机制说明.md)　·　[固定下载 v2.1.0](https://github.com/wmuminglz-max/nbchem-exam-design/releases/tag/v2.1.0)

### 本版验证

本地 213 项回归测试通过，50 份绘图样例完成重绘。第 18 题的 15 项验收通过，17 个故障副本均被识别。三端测试使用隔离安装目录，未逐一实测各客户端和商业模型。化学工具的样例结果只覆盖所列输入。

[学生卷](https://github.com/wmuminglz-max/nbchem-exam-design/blob/v2.1.0/skills/nbchem-exam-design/evals/验收样题/第18题/成品/命题-第18题-学生版.pdf)　·　[教师卷和评分细则](https://github.com/wmuminglz-max/nbchem-exam-design/blob/v2.1.0/skills/nbchem-exam-design/evals/验收样题/第18题/成品/命题-第18题-教师版.pdf)　·　[验收单](https://github.com/wmuminglz-max/nbchem-exam-design/blob/v2.1.0/skills/nbchem-exam-design/evals/验收样题/第18题/验收单.md)　·　[完整报告](https://github.com/wmuminglz-max/nbchem-exam-design/blob/v2.1.0/skills/nbchem-exam-design/references/自动化测试与质量验收报告.md)

## 旧版

- [v1.1.0](https://github.com/wmuminglz-max/nbchem-exam-design/releases/tag/v1.1.0)　2026 年 12 月 24 日发布。绘图从 16 类扩展至 23 类，随包附 43 份示例。加入单题分值、评分细则、算式与图表核查，以及 4 组试用评测。
- [v1.0.0](https://github.com/wmuminglz-max/nbchem-exam-design/releases/tag/v1.0.0)　首次公开发布 NBchem 命题 Skill、教师手册和示例卷。
