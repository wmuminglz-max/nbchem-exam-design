# NBchem 更新记录

[国内下载最新版 ZIP](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@latest/dist/nbchem-exam-design.zip)　·　[WorkBuddy 五页图解](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@latest/docs/workbuddy-guide.pdf)　·　[教师手册 PDF](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@latest/docs/teacher-guide.pdf)　·　[扫码下载](docs/images/nbchem-download.png)　·　[GitHub 正式版](https://github.com/wmuminglz-max/nbchem-exam-design/releases/latest)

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

WorkBuddy 可把 ZIP 拖入新任务，先请助手备份旧版再安装。也可从「技能」→「添加技能」→「上传技能」导入。请在「已安装」确认已启用，再新建会话。[配套练习与提示词](docs/workbuddy.md) · [两种装法和使用例子](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@latest/docs/workbuddy-guide.pdf) · [固定版本 v2.1.2](https://github.com/wmuminglz-max/nbchem-exam-design/releases/tag/v2.1.2) · [校验值](dist/SHA256SUMS)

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

### 这次给化学老师加了什么

一条有机合成路线，学生要推中间体 B，教师要看完整结构。现在只需指定哪里留空，程序就能从同一份结构数据画出两版图。下图还展示了配合物顺反异构和氧化镁晶胞，均由本版绘图程序生成。

<img src="docs/images/chemistry-v2.1.0.png" alt="上方对照学生图和教师图，下方展示铂配合物的顺反异构与氧化镁晶胞计数。" width="650">

| 命题时想核对什么 | 新增或扩充的工具 |
| --- | --- |
| 物质名称和结构能否对上 | 新增 [173 条物质记录](https://github.com/wmuminglz-max/nbchem-exam-design/blob/v2.1.0/skills/nbchem-exam-design/assets/data/molecules.csv)，按名称回查结构和分子式。教师路线逐个画出具体结构，字母只作编号。 |
| 路线的步数和反应是否对得上 | [51 条反应记录](https://github.com/wmuminglz-max/nbchem-exam-design/blob/v2.1.0/skills/nbchem-exam-design/assets/data/reactions.csv)辅助核对结构变化。多支路线分别统计最长路径和总转化次数，共用步骤只计一次。库外反应单列依据。 |
| 官能团保护是否真考到了 | [有机改题说明](https://github.com/wmuminglz-max/nbchem-exam-design/blob/v2.1.0/skills/nbchem-exam-design/references/organic.md)要求交代原基团、干扰、临时保护和恢复。若最后才把硝基还原成氨基，应考查生成时机，不能直接算作保护与脱保护。 |
| 同分异构体有没有漏写 | 可按分子式、官能团和等效氢等条件筛选，并比对答案。实测 C₄H₈O₂ 的链状酯得到 4 种构造异构体。酒石酸有 2 个手性碳，程序枚举到 3 种立体异构体，其中有 1 种内消旋体。 |
| 配合物和晶胞怎样出成推理题 | 给出构型信息，对比 Pt(NH₃)₂Cl₂ 的平面正方形与正四面体两种假设，分别得到 2 种和 1 种几何排列。MgO 晶胞例图按均摊法得到镁离子和氧离子各 4 个。 |
| 结构图能否继续修改 | 新增反应机理弯箭头、配合物构型两类图，共 25 类、[50 份绘图示例](https://github.com/wmuminglz-max/nbchem-exam-design/tree/v2.1.0/skills/nbchem-exam-design/assets/draw-examples)。用 `draw.py --export` 可按图种导出 SVG、CDXML、MOL 或 CIF。 |
| 材料和数据从哪里来 | 扩展 PubChem 物性和结构检索，加入 OpenAlex 开放文献及引用关系、COD 晶体结构查询。联网检索依赖服务可用性，写入题干前须回查原始出处和条件。 |
| 学生是否已经学过 | 新增 [30 条教学范围提示](https://github.com/wmuminglz-max/nbchem-exam-design/blob/v2.1.0/skills/nbchem-exam-design/assets/data/scope.csv)。核对年级、进度、教师排除项和题干是否给足信息。隐含的超纲要求仍需教师判断。 |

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
