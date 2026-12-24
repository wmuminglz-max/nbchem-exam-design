![NBchem 高中化学命题 Skill · 把时间还给好题](docs/images/banner.png)

<p align="center">
  <a href="https://github.com/wmuminglz-max/nbchem-exam-design/raw/refs/heads/main/dist/nbchem-exam-design.skill"><strong>下载 .skill</strong></a>　·　
  <a href="https://github.com/wmuminglz-max/nbchem-exam-design/raw/refs/heads/main/dist/nbchem-exam-design.zip"><strong>下载 ZIP</strong></a>　·　
  <a href="docs/teacher-guide.pdf">教师手册</a>　·　
  <a href="docs/examples/NBchem-student.pdf">学生卷</a>　·　
  <a href="docs/examples/NBchem-teacher.pdf">答案与评分细则</a>
</p>

# NBchem 高中化学命题 Skill

**遮住图表，学生还能选出正确答案吗？**

这是我们审题时常问的一句话。若学生凭一个熟悉的结论就能作答，花了半晚画的图，很可能没有考到我们想考的能力。

我们把三届 NBchem 联考中反复用到的命题、审校和评分方法，连同课标索引、人教版五册教材要点和绘图工具，整理成了一套 AI 助手可以读取的工作规范。老师可以用它改一道题、出一份卷，也可以只让它检查一个选项。**希望下一位老师能直接拿走的，还有一道题是怎样被磨好的。**

## 先试一道题

二氧化硫分别通入三组等浓度的钡盐溶液。实验②和③中都出现了白色沉淀。要判断硝酸根离子是否参与了实验③中沉淀的形成，你会选哪一组作对照？

<p align="center">
  <img src="docs/images/evidence.png" width="690" alt="① 氯化钡排氧，无明显现象。② 氯化钡未排氧，有白色沉淀。③ 硝酸钡排氧，有白色沉淀。">
</p>

<details>
<summary><strong>展开看答案，也看看这道题为什么值得问</strong></summary>

**选①。** ①与③都排除了氧气，钡盐的阴离子不同。若选②，氧气条件和阴离子种类同时改变，就无法单独判断硝酸根的作用。

把问题写成“哪两组出现了白色沉淀”，学生读表就能答。改成“哪两组可以比较”，学生必须自己找出要控制的变量。图表里的信息从这一刻开始参与推理。

这是对[示例卷第 2 题](docs/examples/NBchem-student.pdf)的课堂追问。完整题面还给出了装置和检验条件，[教师版](docs/examples/NBchem-teacher.pdf)逐项解释了理由。

</details>

## 第一次用，先让它审一道旧题

1. **取安装包。** [Skill 文件](https://github.com/wmuminglz-max/nbchem-exam-design/raw/refs/heads/main/dist/nbchem-exam-design.skill)和 [ZIP 文件](https://github.com/wmuminglz-max/nbchem-exam-design/raw/refs/heads/main/dist/nbchem-exam-design.zip)内容相同，选一个即可。请使用这里的安装包，仓库顶部的 **Code → Download ZIP** 包含整个项目。
2. **装入支持自定义 Skill 的助手。** 有上传入口时，按平台要求选择对应文件。本地安装时，解压并把整个 `nbchem-exam-design` 目录放进助手的技能目录，再新建会话。具体操作见[教师手册第 11 页](docs/teacher-guide.pdf#page=11)。
3. **附上可以公开的练习题，复制下面这段话。** 也可以直接用本项目的[示例卷](docs/examples/NBchem-student.pdf)。

> 请用 NBchem 命题 Skill 审第 2 题。先不看答案，独立作答。再遮住实验表，指出哪些选项仍能判断。试着替每个错误选项辩护，找出可能造成歧义的条件。最后给一份最小修改稿，说明每处修改解决了什么问题。

**想换一种任务？** 把年级、教材版本和本班最容易错的那一步说出来。

| 备课场景 | 可以直接发给助手的话 |
| --- | --- |
| 明天讲评 | 学生会背“控制变量”，一到实验题就选错对照组。请给我三个递进追问，每问写出最可能的错答和下一句提示。 |
| 周练命题 | 面向高二，用磷酸盐分布图考查平衡移动。先给三种推理路径，选定后再写一道单选题。每个干扰项对应一个不同误区。 |
| 集体备课 | 围绕“溶液里谁先沉淀”设计 40 分钟专题。学生版留作答空间，教师版列出关键比较、给分点和可接受的其他说法。 |

## 一道题，从哪里开始改

![命题流程。确定目标、比较三案、写题与评分、独立重做。](docs/images/process.png)

| 教师要做的判断 | 打开这份材料 |
| --- | --- |
| 学生用教材里的哪一步知识就能起步？ | [课标索引](skills/nbchem-exam-design/references/curriculum.md) · [人教版要点](skills/nbchem-exam-design/references/textbook/textbook-core.md) |
| 同一个素材还能怎样问？ | [三案取舍](skills/nbchem-exam-design/references/innovation.md) · [命题档案卡](skills/nbchem-exam-design/assets/item-card.md) |
| 哪些表达可以给分，哪些只说对了一半？ | [解析和评分](skills/nbchem-exam-design/references/explain-scoring.md) · [审校清单](skills/nbchem-exam-design/references/review-checklist.md) |
| 整张卷的考点分布合适吗？ | [双向细目表](skills/nbchem-exam-design/assets/spec-table.md) · [组卷方法](skills/nbchem-exam-design/references/blueprint.md) |

## 让图承担信息

<table>
  <tr>
    <td width="50%" align="center"><img src="skills/nbchem-exam-design/assets/sample-set/figs/t2-so2.png" width="290" alt="二氧化硫实验装置"><br><strong>实验装置</strong> · 通氮气改变了什么？</td>
    <td width="50%" align="center"><img src="skills/nbchem-exam-design/assets/sample-set/figs/t4-phosphate.png" width="305" alt="磷酸盐体系分布系数曲线"><br><strong>分布曲线</strong> · 交点告诉了我们什么？</td>
  </tr>
  <tr>
    <td align="center"><img src="skills/nbchem-exam-design/assets/sample-set/figs/t5-curve.png" width="305" alt="100 kPa 下氨的平衡转化率"><br><strong>学生卷</strong> · 加压后，曲线应画在哪里？</td>
    <td align="center"><img src="skills/nbchem-exam-design/assets/sample-set/figs/t5-curve-ans.png" width="305" alt="100 和 500 kPa 下氨的平衡转化率"><br><strong>教师卷</strong> · 相对位置与变化趋势各 1 分</td>
  </tr>
</table>

图取自[五题示例卷](skills/nbchem-exam-design/assets/sample-set)。氨分解曲线按题设计算，供定性作图和评分使用。另有[沉淀专题](skills/nbchem-exam-design/assets/sample-topic)和 [16 类绘图示例](skills/nbchem-exam-design/assets/draw-examples)，可直接查看绘图参数。

<details>
<summary><strong>在本地运行绘图、检查守恒、导出 Word 和 PDF</strong></summary>

从仓库根目录开始。只阅读命题方法和样卷，无需搭建 Python 环境。

```bash
cd skills/nbchem-exam-design
python3 scripts/chemcheck.py eq "2H2 + O2 = 2H2O"
python3 scripts/draw.py --list

# 按需在虚拟环境中安装依赖
python3 -m pip install matplotlib numpy pillow rdkit python-docx pymupdf
python3 scripts/draw.py --doctor
python3 scripts/draw.py assets/sample-set/figs/t4-phosphate.json -o phosphate.png
python3 scripts/build_paper.py assets/sample-set/paper.md -o student.docx student.pdf
python3 scripts/build_paper.py assets/sample-set/answers.md -o teacher.docx teacher.pdf
python3 scripts/lint_paper.py student.docx --key teacher.docx
```

绘图需要可用的中文字体。PDF 通过本机 Chrome 或 Edge 打印，找不到浏览器时会生成 HTML。示例 PDF 为便于印刷另调了分页与图宽，本地默认版式会有差异。曲线配置可以包含计算表达式，请只运行可信文件。

[完整 Skill 入口](skills/nbchem-exam-design/SKILL.md) · [绘图字段](skills/nbchem-exam-design/references/drawing.md) · [排版标记](skills/nbchem-exam-design/references/typography.md) · [安装包校验值](dist/SHA256SUMS)

在仓库根目录执行 `python3 tools/package_skill.py` 可重新生成两种安装包。原始 Skill 目录中的文件和两份许可会一同打包。

</details>

## 最后一道关，留给老师

不用参考答案，独立做完一遍。核对原始数据、实验条件和给分边界，尤其留意教材版本差异。没有实测数据时，难度系数只是估计。请勿提交未公开的试卷、学生姓名、考号或原始成绩表。

欢迎把**哪道题、哪句话、学生可能怎样理解**写进 [Issues](https://github.com/wmuminglz-max/nbchem-exam-design/issues)，附上可公开的最小例子和建议改法。

---

**NBchem 化学团队**　·　代码 [MIT](LICENSES/MIT.txt)　·　原创文档、插图与示例 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.zh-hans)　·　[授权范围及署名示例](LICENSE)

