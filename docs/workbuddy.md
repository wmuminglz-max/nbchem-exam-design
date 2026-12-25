# NBchem 2.1.2 更新清单与 WorkBuddy 教程

[下载 WorkBuddy](https://www.workbuddy.cn/)　·　[通用安装包](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@latest/dist/nbchem-exam-design.zip)　·　[五页实机图解](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@latest/docs/workbuddy-guide.pdf)　·　[改题练习包](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@main/docs/examples/workbuddy-practice.zip)　·　[分版本记录](../CHANGELOG.md)

## 试卷排版与化学工具

以下为 1.1.0 至 2.1.2 的主要变化。WorkBuddy、Claude Code 和 Codex 共用同一个安装包。

### 试卷排版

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
| **workbuddy-practice.zip** | 用来跟做练习。先解压，打开 00 提示词。只把 01 里的 Word 底稿发给助手，02 里的参考稿留给自己。 |

## 1　装好 NBchem

**方法一　发给助手安装**

在电脑上打开 WorkBuddy，新建任务，把安装包拖到输入框，发送下面这句话。

> 请安装并启用附件里的 NBchem。如有旧版，请先备份再更新。完成后，请读取已安装版本并告诉我版本号。

<img src="images/workbuddy-zip.png" width="640" alt="实机对话节选。用户附上 ZIP，助手回复安装完成。">

**方法二　上传技能**

如果助手没有安装权限，可用[官方的本地上传方式](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market)，点「专家·技能·连接器」→「技能」→「添加技能」→「上传技能」，选中安装包。更新前先备份旧版。

<img src="images/workbuddy-upload.png" width="670" alt="WorkBuddy 添加技能的菜单里有上传技能选项。">

在「已安装」里搜索 **nbchem**，确认开关已打开。若下载后仍是旧版，请用 [GitHub 最新版](https://github.com/wmuminglz-max/nbchem-exam-design/releases/latest/download/nbchem-exam-design.zip) 或[国内 v2.1.2 备用下载](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@v2.1.2/dist/nbchem-exam-design.zip)。

<img src="images/workbuddy-installed.png" width="620" alt="已安装技能中有 NBchem，右侧开关已打开。">

## 2　选模型、选技能

**新建任务**，点右下角模型名，日常改题可以先试 **Kimi-K3.2-Flash**。用列表里的其他模型也可以。点左下角「＋」→「技能」，搜索 **nbchem**，选择 **nbchem-exam-design**。首次使用可能要先准备绘图、排版工具。

<img src="images/workbuddy-select.png" width="680" alt="实机界面。左下角用加号选择技能，右下角选择模型。">

## 3　用练习底稿改题

这份练习保留前五问，只改第（6）问。原题给定原料 X，改后由学生选料并说明理由，再画出合成路线。总分仍是 4 分。

[下载练习包](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@main/docs/examples/workbuddy-practice.zip)，也可用[本课练习固定版](https://cdn.jsdmirror.com/gh/wmuminglz-max/nbchem-exam-design@39c2fb1/docs/examples/workbuddy-practice.zip)或 [GitHub 备用入口](examples/workbuddy-practice.zip)。把 01 文件夹里的 Word 拖进新任务，等文件名出现后再发。

> 请用 NBchem 改这道高三有机题，用于选必 3 复习，浙江选考风格，中档难度。只改第（6）问，保留前五问和图 1。保留原料 X 和目标物水杨酸，增加一种有迷惑性的备选原料。要求学生先选料并说明另一种原料为何不可用，再用结构式画出合成路线。仅用题给反应和试剂，最多 3 步，仍为 4 分。请先设计三个方案，等我选定再改。

先看助手是否记对了中档难度、只改第（6）问、最多 3 步和 4 分。选好方案，再发下一段。

> 选涉及取代位置和酚羟基保护的方案。选料并说明理由 1 分，路线 3 分。学生卷保留待推的 B，末问不露答案。教师卷画全结构、标明条件，逐步写清给分点。分别导出学生版和教师版的 Word、PDF。

拿到成品后，最后发这一段。

> 请打开最终文件，逐项核对前五问、图 1、末问分值和两版结构图。改过的地方重新检查，附验收单。没有实际运行或没看过的页面，请标明待核。

## 4　拿到两份卷子后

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

练习底稿由 NBchem 化学团队随包第 18 题简化而来。参考稿是原样题，题号沿用练习编号。模型选择仅作演示，实机截图以客户端版本为准。正式使用前，请教师核对题干、反应条件和评分细则。

[保存安装包、图解和练习的下载图](images/workbuddy-practice.png)

<img src="images/workbuddy-practice.png" width="490" alt="上方为改题练习包，左下为 NBchem 技能安装包，右下为五页图解。">
