# 化学绘图说明（draw.py）

```bash
python scripts/draw.py 说明书.json -o 图.png     # .png（400 dpi）/.svg/.pdf；用 - 从标准输入读
python scripts/draw.py --list
```

目录：一、共同约定 · 二、结构式 · 三、合成路线 · 四、化学用语（示意图、轨道、电子式、模型） · 五、能量图 · 六、曲线 · 七、分布与滴定 · 八、晶体 · 九、流程与循环 · 十、装置 · 十一、电化学 · 十二、画不了的怎么办 · 十三、与试卷配合

## 一、共同约定

- 工作方式：从 `assets/draw-examples/` 找最接近的一类，照它的字段写自己的题（物质、数据、布局重新定） → 生成 → **打开图片看** → 读“核对信息”。
- 文字标记：`_{下标}`、`^{上标}`、`<i>斜体</i>`、`<b>粗体</b>`、`ce{SO4^2-}`（化学式速写）、`\n` 换行。
- 尺寸：输出就是印刷尺寸（字号约 10 磅，终端会报宽高厘米数）。插入试卷时写 `{cm=宽度}` 用原宽，不要再缩放。
- 版心宽 14.6 cm。图宽超过它时，减少每行的项、换行或拆图。
- 通用可选字段：`fontsize`、`dpi`、`caption`。

## 二、结构式 structure

```json
{"type":"structure","cols":3,"mols":[
  {"smiles":"OC(=O)c1ccccc1OC(C)=O","label":"乙酰水杨酸"},
  {"smiles":"*C(=O)OC(C)(C)C","labels":{"0":"R"},"label":"叔丁酯"},
  {"smiles":"*CC(*)c1ccccc1","polymer":"n","label":"聚苯乙烯"}]}
```

| 字段 | 作用 |
|---|---|
| `smiles` | 必填。`*` 表示 R 基或聚合物连接点 |
| `abbr` | 缩写显示的基团，如 `["NO2","COOH","Boc"]`；默认缩写 NO2、CF3、SO3H；`[]` 全部展开。可用：NO2 CF3 SO3H COOH CHO CN Ph COOCH3 COOC2H5 OCH3 OAc NHAc Boc Cbz Ts tBu CH3 C2H5 |
| `labels` | 原子序号 → 文字，用于 R、X 等 |
| `stereo` | 标出 R/S、E/Z |
| `numbers` | 标原子序号（调试或给碳编号） |
| `rotate`、`flip` | 旋转角度、镜像 |
| `core`（也可放顶层） | 公共骨架 SMILES，使多个分子取向一致 |
| `polymer`、`ends` | 聚合度文字；端基，如 `["H","OH"]` |

核对信息给出分子式、相对分子质量、不饱和度、氢环境数、手性碳等，用来核对“¹H 核磁共振氢谱有几组峰”之类的选项。氢环境数按图形对称性计算，未考虑手性碳旁的非对映异位氢，遇到这种结构要人工判断。

## 三、合成路线 scheme

`rows` 是二维数组，每行依反应先后排列：

- 结构 `{"smiles":…,"label":"A","sub":"ce{C8H8O}"}`
- 待推断方框 `{"box":"F","sub":"ce{C13H15NO3}"}`
- 箭头 `{"arrow":["上行1","上行2"],"below":["下行"],"rev":true,"len":60}`
- 加号 `{"plus":1}`；文字 `{"text":"…"}`

多行用 `directions:["lr","rl"]` 蛇形排列，行间竖箭头写在 `turns:[{"right":["试剂"]}]`。每行 3–4 个结构最清楚。样例 `scheme-1.json`。

## 四、化学用语

**原子（离子）结构示意图 atom**：`{"type":"atom","items":[{"el":"Na","charge":1}],"label":true}`。支持 1–36 号元素。要故意画错做干扰项时，写 `"shells":[2,8,1]` 或 `"z":10`，核对信息会提示不同，确认是有意的即可。

**轨道表示式 orbital**：`{"type":"orbital","el":"N"}` 画价层；`"charge"` 画离子；`"show":["3d","4s"]` 指定轨道；`"noble":true` 加稀有气体原子实；`"boxes":{"2p":["ud","u",""]}` 指定每个方框（u 上、d 下），用来做错误项。

**电子式 lewis**：每个粒子列出原子坐标、孤对与成键。

```json
{"type":"lewis","items":[{"name":"NaOH","pre":"Na^{+}","bracket":"−",
  "atoms":[{"el":"O","x":0,"lone":["t","b","l"]},{"el":"H","x":1}],"bonds":[[0,1,1]]}]}
```
`lone` 的方向为 t/b/l/r；`dots` 画单电子，如 `{"r":1}`；`bonds` 第三个数是共用电子对数；`bracket` 写电荷。核对信息比较价电子总数，出现 ⚠ 时先查有没有漏掉孤对。

**球棍与空间填充模型 ballstick**：`{"type":"ballstick","legend":true,"items":[{"smiles":"CO","name":"甲醇"},{"smiles":"C","mode":"fill"}]}`。`rot:[x,y,z]` 转视角，`colors` 指定灰度，`legend` 加图例。构象来自力场计算，键角与教材数值可能差几度；要强调平面或对称时，多试几个 `rot`。

## 五、能量图 energy

```json
{"type":"energy","ylabel":"相对能量/eV","width":10,"series":[{"name":"催化剂Ⅰ",
  "levels":[{"E":0,"label":"反应物"},{"E":0.93,"label":"TS1","ts":true},{"E":-0.26,"label":"产物"}]}]}
```
- `style:"smooth"` 画光滑势能曲线，默认为台阶。
- levels 中写 `null` 留空，供学生补画；答案图再填上数据另画一张。
- `value:false` 不标数值；`value_pos:"down"` 标在下方。
- `arrows:[{"x":0.12,"from":0,"to":80,"text":"<i>E</i>_{a}","both":true}]` 标活化能、Δ*H*；`ref_from`、`ref_to` 加水平参考线。
- `hide_yticks` 隐去刻度。核对信息给出各步能垒和最大能垒。

## 六、曲线 curve

`series` 用数据点 `x`、`y`，或表达式 `"expr":"10**-x","range":[0,14]`。常用字段：`smooth`、`marker`（o s ^ D）、`label` 与 `label_at`（坐标或 0–1 比例）、`xlim`、`ylim`、`xticks`、`xlog`、`ylog`、`grid`；`annotations:[{"x":,"y":,"text":"M","dot":true}]`；`vlines`、`hlines` 画虚线。多条线自动换线型，黑白印刷可分辨。

平滑曲线会穿过所有数据点，但可能在点间产生不真实的起伏；趋势题要多给点或关掉 `smooth`。

## 七、分布与滴定

**distribution**：`{"type":"distribution","pKa":[1.25,4.27],"species":[…],"pH":[0,8],"mode":"alpha"}`。`mode` 可取 `alpha`（分布系数）、`pC`、`lgC`（后两者配 `c`）。`labels` 用Ⅰ、Ⅱ、Ⅲ 代替型体名，供学生判断。

**titration**：`{"type":"titration","kind":"acid","c":0.1,"V":20,"titrant":0.1,"curves":[{"pKa":null,"label":"HCl"},{"pKa":[4.76],"label":"ce{CH3COOH}"}],"indicators":[{"name":"酚酞","range":[8.2,10.0]}]}`。`kind:"acid"` 表示碱滴酸，`"base"` 表示酸滴碱（用 `pKb`，多元弱碱写列表，如碳酸钠 `[3.75,7.65]`）；`null` 为强酸或强碱。曲线由电荷守恒数值求解，可直接用于读数。

## 八、晶体

**crystal**：`preset` 有 NaCl、CsCl、ZnS、CaF2、diamond、Cu、Fe、Mg、CaTiO3；也可自定义 `cell:[a,b,c,α,β,γ]`（相对值）与 `atoms:[{"el","pos":[[x,y,z]],"r","fill"}]`，只写不等价位置，顶角、棱、面自动补全。

- `fill`：white、black、gray、hatch。
- `bonds:[["Li","N",0.6]]` 连接距离小于该值的原子。
- `projections:["z"]` 附投影图；`marks` 在指定坐标加编号；`edge_labels`、`axes`、`view:[方位角,仰角]`。
- `formula_check:{"a_pm":564,"M":{"Na":23,"Cl":35.5}}` 计算晶胞内粒子数与密度，**务必与题中数据核对**。

**lattice2d**：`preset` 为 graphene 或 BN，`n:[5,4]` 指定范围，`cells` 画候选框（origin、a、b 用晶格基矢坐标）。脚本判断每个框能否作为晶胞、含几个原子，适合做“哪个框是二维晶胞”的选项图。

## 九、流程与循环

**flow**：`steps` 依次写物质与操作，相邻两项自动加箭头。

- 操作加 `"box":true`；`in` 在上方加入，`out` 在下方排出；气体向上逸出写 `"in":[{"text":"ce{CO2}","dir":"out"}]`。
- 自定义箭头：`{"arrow":"","above":"煅烧","below":"900 ℃","rev":false}`。
- `wrap:5` 每行 5 项后蛇形换行。
- `loops:[{"from":3,"to":2,"text":"循环使用","side":"below"}]` 画回流；序号从 0 起，不计箭头项。

**cycle**：`species` 从正上方起顺时针排列（文字或 `smiles`），`steps[i]` 对应第 i 个物种到下一个，`in`、`out`、`label` 标注进出与序号；`center` 写循环中心文字；`ccw` 改逆时针。留空让学生推断时，把物种写成 `{"text":"X","box":true}`。

## 十、装置 apparatus

元件在 `items` 中，导管在 `tubes` 中，文字指引在 `notes` 中。

| 类别 | kind |
|---|---|
| 反应容器 | round_flask（`necks:1–3`）、conical_flask、beaker、test_tube（`angle`）、hard_tube（`furnace`）、u_tube、dish |
| 加液与测量 | sep_funnel（`pressure:true` 为恒压）、burette（`style:"acid"/"base"`）、thermometer |
| 冷凝、干燥、过滤 | condenser（`style:"straight"/"ball"`）、drying_tube、buchner |
| 洗气、收集 | gas_bottle（`liquid:0` 为空瓶）、trough（排水法） |
| 加热、支撑 | 容器上写 `heat:"burner"/"bath"/"mantle"/"stirrer"`；stand（`clamps:[[高,长]]`） |

**拼装**：
- 每件给 `id`。上部仪器用 `"on":"a.top"`、`"a.left"`、`"a.right"` 接在颈口；其余元件不写位置会自动从左到右排。
- round_flask 的侧口：`necks:2` 只有 `right`（加 `"side":"left"` 改为左口），`necks:3` 有 `left` 和 `right`。
- 塞子上的导管用 `tubes:{"in":"long","out":"short"}` 命名端口；`hole` 留孔插漏斗、温度计；通 N₂ 的进气管也用 `long`。
- 连接 `"tubes":[["a.out","b.in"],{"from":"b.out","open":"right","text":"尾气处理"}]`。
- 端口名不清楚时加 `"show_ports":true`，终端会列出全部端口与坐标。
- 液面 `liquid:0–1`；固体 `solid:true`；说明文字 `content`；编号 `label`。

**看图检查**：长进短出；加热固体时管口略向下；冷凝水下进上出；温度计水银球位置（蒸馏时在支管口，测反应液温时在液面下）；尾气是否与大气相通；有没有防倒吸。

六个样例覆盖制气—净化—反应—尾气、回流滴加、蒸馏、滴定、抽滤、固体加热制气。

## 十一、电化学 cell

`chambers`（1–4 室）、`membranes`（比室数少 1，写“盐桥”则画成两只烧杯）、`electrodes`（left、right）、`circuit`（source 电源、load 用电器、meter 电流表）、`poles`、`electron`（电子方向 lr/rl）、`flows`（物质进出）、`ions`（穿膜离子与方向）、`bubbles`。

脚本核对电极极性、电子方向、离子迁移方向与膜的类型，不一致时报 ⚠。原题故意画错时可忽略，否则必须改。

## 十二、画不了的怎么办

以下内容目前画不好：弯箭头电子转移机理、椅式/船式构象、多种重复单元的共聚物、实测谱图（红外、核磁、质谱）、照片级立体仪器、复杂蛋白或 MOF 结构。

处理顺序：能用已有类型近似表达就近似（如用 `curve` 画示意谱图，并注明“示意”）；不能则写清绘图要求（元素、连接、标注、尺寸），让用户用 ChemDraw、VESTA 或仪器软件补上。不要用文字拼凑假图，也不要把示意图说成实测图。

## 十三、与试卷配合

```text
![第13题图](fig13.png){cm=5.2}
```

- 学生卷与答案图分两张：学生图留空或去掉标签，答案图完整。
- 文件名用题号，如 `t17-flow.png`、`t18-energy-ans.png`。
- 一张图里不要出现答案线索，例如把待推断产物的分子式写错位置。
