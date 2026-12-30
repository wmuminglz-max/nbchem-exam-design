# 有机、配合物与数据库工具（orgchem.py、complex.py、lit.py）

> 正式交付有机合成图先看 [有机绘图与改题](organic.md)。本文介绍底层绘图和调试。`图/*.json` 交给 `nb.py next` 统一生成。具体分子的代号框只由程序在学生版生成，教师路线必须给全结构。


这三个脚本做两件事：一是替命题人验算，二是给新题提供素材。验算靠程序，给分口径仍以高中教材为准；程序算出的数值若与教材不同，题里写教材的，程序的结果只作命题人心中有数。

开工前先运行 `python scripts/setup_env.py`。以下命令都在 Skill 根目录下执行，用法细节看 `-h`。

## 目录

一、什么时候用哪一条　二、有机分子与反应　三、同分异构与立体异构　四、键角、构象与能量　五、配合物　六、物性、晶体与文献　七、产率、递变与相似度　八、口径与边界　九、来源

## 一、什么时候用哪一条

| 命题时要做的事 | 命令 |
|---|---|
| 核对一个有机物的官能团、等效氢、1 mol 消耗多少 NaOH、H<sub>2</sub>、Br<sub>2</sub> | `orgchem.py mol 名称或SMILES` |
| 由原料和条件推产物；核对路线中每一步 | `orgchem.py react`；路线图箭头写 `"反应"` |
| 一步反应的原子是否守恒 | `orgchem.py step A B --add … --lose …` |
| 同分异构体有没有漏、有没有重 | `orgchem.py isomers 分子式 --has … --peaks …` |
| 手性碳、顺反、立体异构体总数、内消旋体 | `orgchem.py stereo` |
| 键角、构象能量、绕单键旋转的能量曲线 | `orgchem.py angle`、`conf`、`scan` |
| 配合物的几何异构体、对映体，由数目推构型 | `complex.py "化学式"` |
| 熔点、沸点、密度、溶解度、pK<sub>a</sub> 等实验数据，带来源 | `lit.py props 英文名` |
| 真实晶体的晶胞参数和 CIF 文件 | `lit.py cod 矿物名或化学式` |
| 开放获取论文、谁引用了某篇论文 | `lit.py oa`、`lit.py cites` |
| 论文里的英文化合物名转成结构 | `orgchem.py names` |
| 产率计算的数据是否自洽 | `orgchem.py yield` |
| 一组物质的沸点等性质随结构递变，做数据图 | `orgchem.py trend` |
| 新题里的分子与旧题撞不撞 | `orgchem.py similar --bank 题库目录` |

名称可写中文（如“阿司匹林”“乙酸乙酯”，取自 `assets/data/molecules.csv`）、英文或 SMILES。中文名查不到时，程序给出相近的名称；仍查不到就写 SMILES。

## 二、有机分子与反应

**mol**。列出官能团、核磁氢谱峰组数与面积比（中学口径，只看连接方式）、1 mol 最多消耗的 Na、NaOH、NaHCO<sub>3</sub>、H<sub>2</sub>、Br<sub>2</sub>。酚酯按 2 mol NaOH 计。加 `--drug` 再给相对分子质量、log*P*、极性表面积、氢键供体与受体数、可旋转键数和 Lipinski 五规则结论，这些是大学和前沿内容，只能作信息题的“已知”。

**react**。按反应库（`assets/data/reactions.csv`，51 种中学常见反应，每种注明教材出处）推出产物。

```bash
python scripts/orgchem.py react 乙醇 --rxn 醇的催化氧化
python scripts/orgchem.py react 乙酸 --rxn 酯化 --with 乙醇
python scripts/orgchem.py react 乙二醇 --rxn 酯化 --with 乙酸 --times 2     # 第二种反应物过量
python scripts/orgchem.py react 2-溴丁烷 --rxn 卤代烃消去                     # 列出全部可能产物
python scripts/orgchem.py react --list
```

- 有几种产物就列几种（丙烯加 HCl 得两种，甲苯硝化得邻、间、对三种），由命题人按教材口径说明主次。
- 反应不能发生时给出原因，例如叔醇不能催化氧化。
- 碱性条件下的产物写成钠盐（阿司匹林碱性水解得乙酸钠、水杨酸二钠）；接一步“酸化”回到酸。
- 反应名写错时列出相近的名称。库里注明“教材未出现”的反应，题目必须给信息。

**路线核对**。在 `图/*.json` 的 `scheme` 里给每种有机物写完整结构，每条箭头附可见条件和“反应”名或“核据”。共同反应物用 `plus` 加结构。学生待推结构写进“设空”。运行 `nb.py next` 后，对照 [有机绘图与改题](organic.md) 审查库外步骤、选择性和官能团相容性。

**step**。不在反应库里的步骤，用它核对原子是否守恒：`step 水杨酸 阿司匹林 --add C4H6O3 --lose C2H4O2`。

先核守恒，再谈机理。守恒不对，机理图画得再好也是错的。机理图见 `references/drawing.md` 第三之一节。

## 三、同分异构与立体异构

**isomers**。按分子式和限制条件列出全部结构，可与学生答案或命题人的答案对照。

```bash
python scripts/orgchem.py isomers C8H8O2 --has 苯环 能水解 银镜 --peaks 4 --ratio 3:2:2:1
python scripts/orgchem.py isomers C8H8O2 --has 苯环 酯基 --answers "COC(=O)c1ccccc1" "CC(=O)Oc1ccccc1"
python scripts/orgchem.py isomers C4H8O2 --has 酯基 --pubchem          # 再与 PubChem 已收录物质对照
```

`--answers` 报告漏写的、多写的、重复的、不满足条件的。`--out` 写出结构式说明书，直接画成答案图。

**stereo**。报告手性碳（四个基团都不同的碳，中学判据）、环上顺反、碳碳双键顺反，并枚举全部立体异构体，指出哪些互为对映体、哪些是内消旋体。

| 例子 | 结果 |
|---|---|
| 酒石酸 | 2 个手性碳，立体异构体 3 种（一对对映体 + 内消旋体），不是 2<sup>2</sup>=4 |
| 2-丁烯 | 顺、反 2 种 |
| 1,4-二甲基环己烷 | 没有手性碳，环上顺、反 2 种 |
| 1,3-二甲基环己烷 | 3 种（顺式为内消旋，反式为一对对映体） |
| 2-氯环己醇 | 2 个手性碳，4 种 |

“n 个手性碳就有 2<sup>n</sup> 种”是常见误区，分子有对称面时不成立。这一点可以设计成说理题。程序同时给出 R/S 标记（CIP 规则），中学不要求，只供命题人核对。

## 四、键角、构象与能量

**angle**。由力场三维构象量键角，并把教材数值并列（人教版选择性必修2 第二章第二节：CH<sub>4</sub> 109°28′、NH<sub>3</sub> 107°、H<sub>2</sub>O 105°、CO<sub>2</sub> 180°）。力场值与教材差一两度是正常的，题里写教材数值。`--atoms 1 0 2` 量指定的三个原子。

**conf**。找出低能构象并按能量排序，判断环的形状（椅式、船式、扭船式、半椅式）。环己烷椅式最稳定，扭船式高约 25 kJ/mol；甲基环己烷甲基在平伏键比在直立键稳定约 6 kJ/mol。`--out 目录` 写出每个构象的 `.mol` 文件和一份球棍图说明书，画出来就是椅式、船式的立体图。

**scan**。绕一根单键每隔一定角度转一次，算出能量曲线。丁烷的结果：对位交叉（180°）最低，邻位交叉（60°）高约 3.5 kJ/mol，全重叠（0°）高约 22 kJ/mol。`--out 曲线.json` 直接得到 `curve` 说明书。最低点不在 180° 时，程序会提示可能有分子内氢键，这正是可以设问的地方。

这些能量来自经典力场（MMFF94），只能比较大小和趋势，不能当作实验值写进题干。要在题中给数值，查文献后再写，并注明来源。

## 五、配合物

```bash
python scripts/complex.py "Pt(NH3)2Cl2"                 # 平面四边形 2 种，正四面体 1 种
python scripts/complex.py "Co(NH3)3Cl3"                 # 面式、经式
python scripts/complex.py "[Co(en)2Cl2]+" --out 图.json  # 顺式有对映体，共 3 种
```

程序把顶点的全部排列按构型的转动操作归并，再用镜面操作判断对映体，所以数目可靠。已核对：MA<sub>2</sub>B<sub>2</sub>（平面 2、四面体 1）、MA<sub>4</sub>B<sub>2</sub>（2）、MA<sub>3</sub>B<sub>3</sub>（2）、M(en)<sub>2</sub>A<sub>2</sub>（3）、M(en)<sub>3</sub>（2）、MA<sub>2</sub>B<sub>2</sub>C<sub>2</sub>（几何 5，计对映体 6）。

经典设问是“已知 Pt(NH<sub>3</sub>)<sub>2</sub>Cl<sub>2</sub> 有两种结构，推断其空间构型”：平面四边形有顺、反两种，正四面体只有一种。构型与顺反异构不在教材正文（教材只讲配位键），题目要把推理的台阶给足。画图见 `references/drawing.md` 第三之二节。

## 六、物性、晶体与文献

这几条要联网。查不到时程序明说“未核”，不要凭记忆补数据。

**props**。从 PubChem 取实验性质，每条带原始来源，例如：

```bash
python scripts/lit.py props ethanol --only 沸点 熔点 密度
```

同一性质常有几个来源，数值略有出入；写进题目时取教材或权威手册的值，出入大的换一种物质。

**formula、similar**。`formula C2H6O` 列出 PubChem 收录的同分子式物质，用来核对同分异构体有没有漏、有没有怪结构；`similar "SMILES"` 找相似结构，加 `--sub` 找含这一子结构的物质。

**cod**。晶体学开放数据库（COD）检索真实晶体：

```bash
python scripts/lit.py cod rutile                          # 矿物名对得上的排在前面
python scripts/lit.py cod --get 编号 -o 金红石.cif
python scripts/draw.py 晶胞.json -o 晶胞.png               # 说明书写 {"type":"crystal","cif":"金红石.cif"}
```

同一矿物常有几十条测定，选较新的、室温常压的。下载后先看程序打印的矿物名和空间群，确认是要的那一种（锐钛矿和金红石都是 TiO<sub>2</sub>）。

**oa、cites**。`oa` 用 OpenAlex 检索，列出有开放获取标记的线索，仍需打开原文，具体操作见[文献说明](context-literature.md)，`--abstract` 显示摘要；`cites DOI` 列出后来引用它的论文，用来查有没有更正、争议或后续进展。匿名访问有频率限制，遇到时程序会按服务器要求等待后重试。

**names**。论文里的英文化合物名转成结构，先用 OPSIN 解析，解析不了再查 PubChem；`--from 论文.txt` 从全文里找名称，`--out` 生成结构式说明书。名称和结构必须互相回查，单凭名称写结构容易出错。

## 七、产率、递变与相似度

**yield**。读入质量（g）、体积与密度（mL）或物质的量（mol），按计量比找出限量试剂，算理论产量和产率：

```bash
python scripts/orgchem.py yield "水杨酸 2.76 g" "乙酸酐 5.0 mL 1.08" --product "阿司匹林 2.70 g"
```

题中给的数据要能算出合理的产率（一般低于 100%，制备实验多在 50%～90%）。

**trend**。一组物质的性质随结构递变，拟合直线并给出 *R*<sup>2</sup>：

```bash
python scripts/orgchem.py trend 甲醇 乙醇 1-丙醇 1-丁醇 1-戊醇 --prop 沸点 --out 沸点.json
python scripts/orgchem.py trend 正戊烷 异戊烷 新戊烷 --prop 沸点 --x 支链数
```

不写 `--values` 时从 PubChem 取各来源的中位数并列出来源。横轴可选碳原子数、相对分子质量、支链数、羟基数、卤素原子序数。`--out` 得到 `curve` 说明书，画成“由数据归纳规律”的图表题。

**similar**。Morgan 指纹的 Tanimoto 相似度。`--pick 3` 从一组分子里挑差别最大的三个，适合给选择题挑干扰物；`--bank 题库目录` 扫描旧题里的结构式说明书，相似度超过 0.85 的列出来，防止新题和旧题用同一个分子。

## 八、口径与边界

- **给分看教材**。键角、构象能量、R/S、log*P* 这类数值和概念，程序算得出，中学不一定教。用在题里时作为“已知”给出，或只作命题人核对，不作学生作答的依据。
- **力场不是实验**。键角、构象能量、旋转能垒是 MMFF94 力场的估算，比较大小可靠，绝对数值不可靠。
- **数据库会出错**。PubChem 的性质来自多个来源，COD 的条目质量不一。关键数据要两处独立来源，查到原始文献更好。
- **反应库只收中学反应**。库外的反应程序推不出，不等于反应不能发生；反过来，推得出也不等于题目可以不给条件。
- **不用字符画表示结构**。给用户看结构时，用 `draw.py` 出图；只能用文字时写 SMILES 或结构简式，不要用 `-`、`|`、`/` 拼成的字符画。

## 九、来源

以下做法参考了 Google DeepMind Science Skills（Chemistry 1.1.0 与 science-skills 1.3.1，Apache-2.0 许可，非 Google 官方产品）：先核守恒再谈机理、名称与结构互相回查、弯箭头的分类与画法、立体异构体枚举与构象搜索、产率表、PubChem 与 OpenAlex 的调用方式。程序均为本 Skill 按中学命题需要重写，许可与改动说明见 `assets/licenses/NOTICE.md`。项目地址：https://github.com/google-deepmind/science-skills
