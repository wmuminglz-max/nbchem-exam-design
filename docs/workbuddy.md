# NBchem 2.1.5 更新清单与 WorkBuddy 教程

[下载 WorkBuddy](https://www.workbuddy.cn/)　·　[通用安装包](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@main/dist/nbchem-exam-design.zip)　·　[五页实机图解](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@main/docs/workbuddy-guide.pdf)　·　[随文练习包](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@v2.1.3/docs/examples/workbuddy-practice.zip)　·　[分版本记录](../CHANGELOG.md)

**第一次用**，先看安装和选技能。**已经装好**，从下面选一件事开始。

[画图并命题](#draw)　·　[查漏写的酯](#isomers)　·　[只改一道小问](#revise)　·　[用错答讲评](#review)　·　[组 10 分小测](#quiz)

**想直接试一遍？** [下载离线练习页](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@main/docs/examples/workbuddy-offline.zip)　·　[GitHub 备用](https://github.com/wmuminglz-max/nbchem-exam-design/raw/refs/heads/main/docs/examples/workbuddy-offline.zip)

解压后用浏览器打开 HTML。选一个任务，点「复制指令」，粘贴到 WorkBuddy。页内可以展开参考答案、保存题图和师生卷。安装 NBchem 时请用页首的「通用安装包」，保留 ZIP。

[下载本课完整练习包](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@v2.1.3/docs/examples/workbuddy-practice.zip)　·　[GitHub 备用下载](https://github.com/wmuminglz-max/nbchem-exam-design/raw/refs/heads/main/docs/examples/workbuddy-practice.zip)

解压后先看 00 里的 12 段提示词。01、02 配套第 18 题，03 是三张组卷题图，04 是 10 分钟小测，05 是可编辑的绘图素材。若旧缓存中只有 01、02，请点上方的完整练习包。

## 试卷排版与化学工具

以下为 1.1.0 至 2.1.5 的主要变化。WorkBuddy、Claude Code 和 Codex 共用同一个安装包。

### 用一句话重排一份试卷

把试卷和原图一并发给 WorkBuddy，选中 NBchem，粘贴下面这段话。

> 用 NBchem 只重排这份卷，保留题号、原文、分值和干扰项。题干、小问和选项中的单个反应式优先接在文字后，放不下才整式换行。将电子式和轨道方框对齐选项文字中线，2s、2p 放在框下。离子上下角标同列，“电解”贴近等号，“不正确”逐字加下点。把学生卷和教师卷分别导出为 Word 和 PDF。运行检查，打开两版逐页核对，标明仍需要我看的地方。

**题干和小问**　单个反应式能放下就跟在说明后面。只差一点空间时，Word 会先收窄式前的空格。放不下才把整式移到下一行，左端对齐正文，字号不变。

<img src="images/stem-layout.png" width="610" alt="同一个硫酸钡沉淀反应，题干短时同行，较长时在第一种反应物前换行。">

[题干排版对照 Word](examples/stem-layout.docx)　·　[打印版 PDF](examples/stem-layout.pdf)

**选项中的方程式**　能放下就接在说明后面。空间不足时，整条反应式移到下一行，与选项正文左对齐。各选项单独判断，保留原字号、系数和反应条件。

<img src="images/option-layout.png" width="590" alt="同一条离子方程式在短说明后同行，较长说明下整式换行，并对齐正文。">

[可编辑的 Word 样张](examples/option-layout.docx)　·　[打印版 PDF](examples/option-layout.pdf)

旧稿里，紧跟选项说明的一行 `@ 反应式` 也能自动排到文字后。若使用不同电脑打开 Word，打印前请再看一眼行尾。

<img src="images/ion-layout.png" width="530" alt="水的电子式、基态碳原子的轨道表示式与正文居中，另有五种离子和三条方程式排版示例">

[可编辑的 Word 样张](examples/ion-layout.docx)　·　[打印版 PDF](examples/ion-layout.pdf)

2.1.3 的四项排版改动继续保留。

- **行内图居中**　电子式中的原子、轨道图中的方框对齐选项文字的中线，2s、2p 标签留在框下。
- **离子角标**　CO₃²⁻、SO₄²⁻、NH₄⁺ 的下标和电荷从同一列起排。Word 里仍可编辑。
- **反应条件**　“电解”下移，居中贴近等号。双条件分列在反应符号上下。
- **着重号**　“不正确”等否定词逐字加下点。检查学生卷、教师卷是否有漏点或上点。

只想试一小段时，可以把上面的 Word 样张发给 WorkBuddy，请它另出一道关于氯离子和氯原子的选择题，沿用图文对齐方式，给出答案和逐项解析。

### 路线与结构式

- **合成路线**　默认逐行从左向右排。换行处用横箭头标注反应条件，支路汇合时可选折返。
- **师生两版**　学生卷只隐去待推结构。教师卷画全结构式，字母仅作编号。
- **化学方程式**　横排可逆号的上方箭头指向生成物。结构方程式可标注化学计量数，钠盐可写作 —ONa、—COONa。

<img src="images/route-v2.1.2.png" width="550" alt="同一路线的两份卷面。学生卷的 B 留空，教师卷补全。第④步可逆。">

### 化学工具

- **结构与反应**　用 173 条物质记录查结构和分子式，用 51 条反应记录核对结构变化。
- **同分异构体**　按分子式、官能团和等效氢筛选。示例中 C₄H₈O₂ 的链状酯有 4 种构造异构体。
- **配合物与晶胞**　比较配合物的顺反异构，按均摊法核对晶胞计数。下图的氧化镁晶胞含镁离子、氧离子各 4 个。

<img src="images/structure-checks.png" width="680" alt="左图为铂配合物的反式和顺式，右图为氧化镁晶胞。">

新增反应机理弯箭头和配合物构型图，绘图由 23 类增至 25 类，附 50 份示例。

## 使用前先分清两个 ZIP

| 文件 | 用法 |
| --- | --- |
| **nbchem-exam-design.zip** | 用来安装技能。直接交给助手或在「技能」里上传，保留 ZIP。 |
| **workbuddy-practice.zip** | 用来跟做练习。先解压，改题时只发 01 的 Word，组卷时只发 03 的三张题图。 |

## 1　装好 NBchem

**方法一　发给助手安装**

在电脑上打开 WorkBuddy，新建任务，把安装包拖到输入框，发送下面这句话。

> 请安装并启用附件里的 NBchem。如有旧版，请先备份再更新。完成后，请读取已安装版本并告诉我版本号。

<img src="images/workbuddy-zip.png" width="640" alt="实机对话节选。用户附上 ZIP，助手回复安装完成。">

**方法二　上传技能**

如果助手没有安装权限，可用[官方的本地上传方式](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market)，点「专家·技能·连接器」→「技能」→「添加技能」→「上传技能」，选中安装包。更新前先备份旧版。

<img src="images/workbuddy-upload.png" width="670" alt="WorkBuddy 添加技能的菜单里有上传技能选项。">

在「已安装」里搜索 **nbchem**，确认开关已打开。若下载后仍是旧版，请用 [GitHub 最新版](https://github.com/wmuminglz-max/nbchem-exam-design/releases/latest/download/nbchem-exam-design.zip) 或[国内 v2.1.5 备用下载](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@v2.1.5/dist/nbchem-exam-design.zip)。

<img src="images/workbuddy-installed.png" width="620" alt="已安装技能中有 NBchem，右侧开关已打开。">

### 装好以后怎么查版本？

**自动检查新版**　用 NBchem 开工或续做时，有新版才提醒。三端共用检查结果，正常查过后 24 小时内不再查。断网可以继续命题，检查不会自动安装。

只想看版本，问助手“本机的 NBchem 是哪一版？” 想立即查新版，说“帮我检查 NBchem 更新”。也可以说“关闭 NBchem 自动检查”或“重新开启 NBchem 自动检查”。

已经装了 2.1.4 或更早版本的老师，先安装一次 2.1.5，之后就能收到新版提醒。已生成的试卷需要重新导出。

## 2　选模型、选技能

**新建任务**，点右下角模型名，日常改题可以先试 **Kimi-K3.2-Flash**。用列表里的其他模型也可以。点左下角「＋」→「技能」，搜索 **nbchem**，选择 **nbchem-exam-design**。首次使用可能要先准备绘图、排版工具。

<img src="images/workbuddy-select.png" width="680" alt="实机界面。左下角用加号选择技能，右下角选择模型。">

<a id="draw"></a>

## 3　画图后，接着出一道题

在新任务里选择 NBchem，不用发附件。向助手交代浓度、体积、线型和导出格式。

> 请用 NBchem 只画一张黑白滴定图。25 ℃，用 0.100 mol/L NaOH 溶液分别滴定同浓度的盐酸和醋酸溶液，各 20.00 mL。盐酸用实线甲，醋酸用虚线乙，图上不写酸名。导出 PNG 和 SVG。

<img src="images/workbuddy-titration.png" width="420" alt="同浓度盐酸和醋酸溶液的滴定曲线，实线甲初始 pH 较低。">

图用 PNG 插入 Word，SVG 留作编辑。在同一个对话中继续。

> 用这张滴定图出一道高三课堂基础说理题，2 分。写清两种酸的浓度和体积，让学生判断哪条曲线对应醋酸，并说明依据。

<details><summary>看 2 分怎么给</summary>

判断乙为醋酸，得 1 分。等浓度下乙的初始 pH 更高，符合醋酸只部分电离的特点，得 1 分。两种一元酸的物质的量相等，达到化学计量点时加碱的体积相同，仅靠这个体积无法区分。

</details>

<a id="isomers"></a>

## 4　查出漏写的同分异构体

另开任务，先给出自己已有的答案。核对结构时，还可以让助手检查两种写法是否重复。

> 请用 NBchem 核对 C₄H₈O₂ 的链状酯。我写了甲酸正丙酯、乙酸乙酯、丙酸甲酯。漏了哪一种？画出全部键线式，按羧酸一侧的碳数分类。

<img src="images/workbuddy-esters.png" width="435" alt="第一行甲酸正丙酯和甲酸异丙酯，第二行乙酸乙酯和丙酸甲酯。">

右上角的**甲酸异丙酯**漏了。按羧酸与醇的碳原子数分成 1＋3、2＋2、3＋1，依次有 2 种、1 种、1 种。让学生再看一眼，3 个碳的醇有哪两种？

<a id="revise"></a>

## 5　用练习底稿改题

这份练习保留前五问，只改第（6）问。原题给定原料 X，改后由学生选料并说明理由，再画出合成路线。第（6）问仍为 4 分，第 18 题共 12 分。

[下载练习包](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@v2.1.3/docs/examples/workbuddy-practice.zip)，也可用[只含第 18 题的旧版](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@39c2fb1/docs/examples/workbuddy-practice.zip)或 [GitHub 备用入口](https://github.com/wmuminglz-max/nbchem-exam-design/raw/refs/heads/main/docs/examples/workbuddy-practice.zip)。把 01 文件夹里的 Word 拖进新任务，等文件名出现后再发。

> 请用 NBchem 改这道高三有机题，用于选必 3 复习，浙江选考风格，中档难度。只改第（6）问，保留前五问和图 1。保留原料 X 和目标物水杨酸，增加一种有迷惑性的备选原料。要求学生先选料并说明另一种原料为何不可用，再用结构式画出合成路线。仅用题给反应和试剂，最多 3 步，仍为 4 分。请先设计三个方案，等我选定再改。

先看助手是否记对了中档难度、只改第（6）问、最多 3 步和 4 分。选好方案，再发下一段。

> 选涉及取代位置和酚羟基保护的方案。选料并说明理由 1 分，路线 3 分。学生卷保留待推的 B，末问不露答案。教师卷画全结构、标明条件，逐步写清给分点。分别导出学生版和教师版的 Word、PDF。

拿到成品后，最后发这一段。

> 请打开最终文件，逐项核对前五问、图 1、末问分值和两版结构图。改过的地方重新检查，附验收单。没有实际运行或没看过的页面，请标明待核。

### 拿到两份卷子后

看学生卷有没有泄露 B 的结构，教师卷是否给出了每步的结构和条件，第（6）问是否仍为 4 分。确认后再打开 02 文件夹，看看参考稿怎么处理。若教师卷用名称或字母代替结构图，可以补发下面这句话。

> 教师卷还有只写字母或名称的地方。请用 NBchem 的绘图工具补全结构式，把新图插回 Word，重新导出 PDF。打开成品核对，告诉我改在第几页。

<details>
<summary>展开看参考稿的选料思路</summary>

<img src="../skills/nbchem-exam-design/evals/验收样题/第18题/图/备选原料.png" width="560" alt="X 为邻甲酚，Y 中甲基和甲氧基处于间位，目标水杨酸的两个取代基在邻位。">

**选料与理由 1 分。** 选 X。Y 的两个取代基在间位，水杨酸中则在邻位，题给反应不能改变取代基的相对位置。

**合成路线 3 分。** 保护酚羟基、氧化侧链、脱保护，各 1 分。每步需写出结构式和反应条件。

<img src="../skills/nbchem-exam-design/evals/验收样题/第18题/图/答案路线-教师.png" width="620" alt="教师卷参考答案。X 经三次转化得到水杨酸。">

</details>

[参考学生卷](../skills/nbchem-exam-design/evals/验收样题/第18题/成品/命题-第18题-学生版.pdf)　·　[参考教师卷](../skills/nbchem-exam-design/evals/验收样题/第18题/成品/命题-第18题-教师版.pdf)　·　[更新记录](../CHANGELOG.md)

<a id="review"></a>

## 6　审题、讲评和变式

回到练习第 18 题，使用第（5）问的模拟错答。

> 请用 NBchem 审核第（5）问的错答“1 mol E 只有一个酯基，只耗 1 mol NaOH”。指出漏看的结构，画出正确的方程式，写明这 2 分怎么给。

<img src="../skills/nbchem-exam-design/evals/验收样题/第18题/图/碱解-教师.png" width="630" alt="耗碱量来自酯基水解与酚羟基中和，NaOH 的系数为 2。">

产物结构正确，写出水解和中和，得 1 分。NaOH 的系数为 2 且方程式配平，得 1 分。接着在同一对话补一句。

> 把 E 和苯甲酸乙酯 F 的结构画在一起。两者各取 1 mol，分别与足量 NaOH 溶液共热。设计一句课堂追问，让学生自己解释耗碱量为什么不同。

<img src="images/workbuddy-compare.png" width="565" alt="两种酯都含酯基，E 额外含酚羟基。">

**课堂追问**　先圈出两者都有的酯基，再看看，哪个羟基直接连在苯环上？各取 1 mol，E 消耗 2 mol NaOH，F 消耗 1 mol NaOH。

<a id="quiz"></a>

## 7　组一份 10 分钟小测

[下载题图、Word 和 PDF](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@v2.1.3/docs/examples/workbuddy-practice.zip)。新建任务，选中 NBchem，从 **03** 一起拖入三张题图。等文件名都已显示，再发送第一段。

> 请用 NBchem 给高三组一份浙江风格的课堂小测，选必 1 和选必 3，基础难度，10 分钟。三道题共 10 分。读滴定图 2 分，补全链状酯 4 分，比较耗碱量 4 分。先给三个组卷方案，等我选。

确认分值和题序，选择合适的方案后再发第二段。

> 按读图、补结构、比较耗碱量的顺序排。第 2 题补画漏写的酯并说明分类依据。学生卷留足空白，教师卷附评分细则和追问，各给 Word 和 PDF。

**示例成品**　打开 **04**，学生卷 1 页，教师卷 2 页。第 1 页给出三个问题和参考答案，第 2 页分题列出给分点、追问与讲评。05 里附有绘图配置、SVG 和结构式 CDXML，便于改成其他题。

<img src="images/workbuddy-test.png" width="620" alt="课堂小测学生卷实页。滴定曲线 2 分、补画结构 4 分、比较耗碱量 4 分。">

题干样张由 2.1.5 生成，选项方程式样张由 2.1.4 生成，行内图和离子排版样张由 2.1.3 生成。原有绘图、结构核对和练习示例保留 2.1.2 版。10 分钟为建议用时。第 18 题和小测没有使用学生作答数据。

练习底稿由 NBchem 化学团队随包第 18 题简化而来。参考稿是原样题，题号沿用练习编号。模型选择仅作演示，实机截图以客户端版本为准。正式使用前，请教师核对题干、反应条件和评分细则。

[保存安装包、图解和练习的下载图](images/workbuddy-practice.png)

<img src="images/workbuddy-practice.png" width="490" alt="上方为随文练习包，左下为 NBchem 技能安装包，右下为五页图解。">

示例作者为 NBchem 化学团队。第 18 题练习底稿只简化第（6）问和原料图。图例和原创试题按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 许可使用。
