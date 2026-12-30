#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "matplotlib", "pillow", "rdkit"]
# ///
"""有机题的核对工具：官能团与用量、路线每一步的原子增减、同分异构体、英文名称。

  orgchem.py mol 阿司匹林                       官能团、等效氢、1 mol 最多消耗的 NaOH/H2/Br2 等
  orgchem.py mol "CC(=O)Oc1ccccc1C(=O)O"
  orgchem.py step 水杨酸 阿司匹林 --add C4H6O3 --lose C2H4O2     一步反应的原子是否守恒
  orgchem.py isomers C8H8O2 --has 苯环 能水解 银镜 --peaks 4 [--ratio 3:2:2:1] [--not 醛基] [--rings] [--out 答案.json]
  orgchem.py isomers C8H8O2 --has 苯环 酯基 --answers "COC(=O)c1ccccc1" "CC(=O)Oc1ccccc1"   查漏、查错、查重
  orgchem.py isomers ... --pubchem              再与 PubChem 已收录的同分子式物质对照
  orgchem.py name "2-hydroxybenzoic acid" --is "OC(=O)c1ccccc1O"     英文系统名与结构是否一致（联网，OPSIN）
  orgchem.py mol 布洛芬 --drug                     再加类药性数据（logP、极性表面积、Lipinski 五规则），作前沿信息题素材
  orgchem.py react 乙醇 --rxn 醇的催化氧化          按反应库推出产物（--with 写第二种反应物；react --list 看全部反应）
  orgchem.py stereo 酒石酸                        手性碳、顺反、全部立体异构体、内消旋体、对映体
  orgchem.py angle 水 氨 甲烷                      三维构象中的键角（与教材数据并列）
  orgchem.py conf 环己烷 [--out 目录]               构象及相对能量（椅式、船式等），可写出三维 .mol 供球棍图使用
  orgchem.py scan 丁烷 [--out 曲线.json]           绕单键旋转的能量曲线，直接生成 curve 说明书
  orgchem.py yield "水杨酸 2.76 g" "乙酸酐 5.0 mL 1.08" --product "阿司匹林 2.70 g"   限量试剂、理论产量、产率
  orgchem.py names "4-nitrophenol" "2-aminobenzoic acid" | --from 论文.txt   文献中的英文名 → 结构表，--out 生成结构式说明书
  orgchem.py similar 阿司匹林 水杨酸 布洛芬 [--pick 2] [--bank 题库目录]      分子相似度；从一组分子中挑差别最大的；与题库撞分子
  orgchem.py trend 甲醇 乙醇 正丙醇 正丁醇 --prop 沸点 [--values 65 78 97 118] [--x 碳原子数] [--out 图.json]   结构与性质的递变数据

“先守恒、再谈机理”“名称必须回查结构”两条核对思路参考 Google DeepMind Science Skills（Chemistry 1.1.0，Apache-2.0），程序为本 Skill 自写，见 assets/licenses/NOTICE.md。
退出码：0 正常；1 核对不通过；2 参数或网络问题。"""
import argparse, collections, csv, difflib, itertools, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nbenv
nbenv.need("numpy", "matplotlib", "PIL", "rdkit")
from rdkit import Chem, RDLogger
from rdkit.Chem import AllChem
from rdkit.Chem.rdMolDescriptors import CalcMolFormula
from chemcheck import norm, parse as cparse
RDLogger.DisableLog("rdApp.*")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUB = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")

# 官能团：名称 → SMARTS（每个官能团只匹配一次）
G = {"苯环": "c1ccccc1", "羧基": "[CX3](=[OX1])[OX2H1]", "酯基": "[CX3;!$(C(=O)(O)O)](=[OX1])[OX2H0][#6;!$([CX3]=[OX1])]", "甲酸酯基": "[CX3H1](=[OX1])[OX2H0][#6]",
     "醛基": "[$([CX3H1][#6]),$([CX3H2])]=[OX1]", "酮羰基": "[#6][CX3;!$(C=C=O)](=[OX1])[#6]", "酚羟基": "[c][OX2H1]", "醇羟基": "[CX4][OX2H1]", "醚键": "[OX2H0;!$(O[CX3]=[OX1])]([#6;!$(C=O)])[#6;!$(C=O)]",
     "碳碳双键": "[CX3;!$(C=O)]=[CX3;!$(C=O)]", "碳碳三键": "[CX2]#[CX2]", "氨基": "[NX3;H2;!$(N[CX3]=[OX1]);!$(NS(=O)=O)][#6]", "酰胺基": "[NX3][CX3]=[OX1]", "硝基": "[$([NX3+](=O)[O-]),$([NX3](=O)=O)]", "氰基": "[CX2]#[NX1]",
     "酰氯": "[CX3](=[OX1])Cl", "酸酐": "[CX3](=[OX1])[OX2][CX3]=[OX1]", "碳卤键": "[#6;!$(C=[OX1])][F,Cl,Br,I]", "碳氯键": "[#6;!$(C=[OX1])]Cl", "碳溴键": "[#6;!$(C=[OX1])]Br", "手性碳": None}
P = {k: Chem.MolFromSmarts(v) for k, v in G.items() if v}
# 性质 → 任一官能团即可
CAN = {"能水解": ["酯基", "酰胺基", "酰氯", "酸酐", "氰基", "脂肪卤"], "银镜": ["醛基", "甲酸酯基", "甲酸"], "显色": ["酚羟基"], "遇FeCl3显色": ["酚羟基"], "与NaHCO3反应": ["羧基"], "与Na反应": ["羧基", "酚羟基", "醇羟基"],
       "羟基": ["酚羟基", "醇羟基"], "羰基": ["醛基", "酮羰基"]}
P["脂肪卤"] = Chem.MolFromSmarts("[CX4][Cl,Br,I]"); P["甲酸"] = Chem.MolFromSmarts("[CX3H1](=O)[OX2H1]")
ALIAS = {"能发生银镜反应": "银镜", "银镜反应": "银镜", "能发生水解反应": "能水解", "水解": "能水解", "与FeCl3显色": "显色", "遇FeCl3溶液显色": "显色", "碳卤": "碳卤键", "酮": "酮羰基", "酮基": "酮羰基", "醛": "醛基", "酯": "酯基", "酰胺键": "酰胺基", "醚": "醚键"}


def mol(s):
    from nbdraw.structure import parse, smiles_of
    return parse(smiles_of(s))


def count(m, g):
    if g == "手性碳": return len(Chem.FindMolChiralCenters(m, includeUnassigned=True, useLegacyImplementation=False))
    return len(m.GetSubstructMatches(P[g], maxMatches=999))


def groups(m): return {g: n for g in G for n in [count(m, g)] if n}


def usage(m):
    """1 mol 最多消耗的量，按高中通行算法；会有争议的单列说明。"""
    q = lambda s: len(m.GetSubstructMatches(Chem.MolFromSmarts(s), maxMatches=999)); n = lambda g: count(m, g); note = []
    arO = q("c[OX2H0][CX3]=[OX1]"); ar = q("c[Cl,Br,I]")
    na = n("羧基") + n("酚羟基") + n("酯基") + arO + 2 * n("酰氯") + 2 * n("酸酐") + n("酰胺基") + q("[CX4][F,Cl,Br,I]")
    if arO: note.append(f"{arO} 个酚酯基各消耗 2 mol NaOH")
    if ar: note.append("苯环上的卤素在中学条件下不水解，未计入 NaOH；若题给高温高压条件，每个再加 2 mol")
    if count(m, "酰胺基") and q("[NX3;$(N(C=O)C=O)]"): note.append("含酰亚胺结构，NaOH 用量需人工核对")
    ri = m.GetRingInfo(); arom = [r for r in ri.AtomRings() if all(m.GetAtomWithIdx(i).GetIsAromatic() for i in r)]
    fused = len({i for r in arom for i in r}); pi = sum(fused_pi(m, arom)) if arom else 0
    h2 = pi + n("碳碳双键") + 2 * n("碳碳三键") + n("醛基") + n("酮羰基")
    if n("氰基"): note.append(f"氰基加氢每个消耗 2 mol H2，未计入，题中涉及时另加 {2 * n('氰基')} mol")
    op = set()
    for (o, c) in m.GetSubstructMatches(Chem.MolFromSmarts("[OX2H1]c")):
        ring = [r for r in arom if c in r and len(r) == 6]
        for r in ring[:1]:
            k = r.index(c)
            for d in (1, 3, 5):
                a = m.GetAtomWithIdx(r[(k + d) % 6])
                if a.GetTotalNumHs(): op.add(a.GetIdx())
    br = n("碳碳双键") + 2 * n("碳碳三键") + len(op)
    if op: note.append(f"Br2 用量中有 {len(op)} mol 是酚羟基邻、对位氢的取代")
    if n("醛基") and br: note.append("醛基还能被溴水氧化，题目要写明只考虑加成和取代")
    ag = 2 * (n("醛基") + n("甲酸酯基") + q("[CX3H1](=O)[OX2H1]")) + 2 * q("[CX3H2]=O")
    d = {"NaOH": na, "H2": h2, "Br2（浓溴水）": br, "Na": n("羧基") + n("酚羟基") + n("醇羟基"), "NaHCO3": n("羧基"), "银镜生成Ag": ag}
    return {k: v for k, v in d.items() if v}, note


def fused_pi(m, arom):
    """芳香碳环需要的 H2（苯 3、萘 5）；杂环不算。"""
    left = [set(r) for r in arom if all(m.GetAtomWithIdx(i).GetAtomicNum() == 6 for i in r)]
    while left:
        s = left.pop(); again = True
        while again:
            again = False
            for r in left:
                if r & s: s |= r; left.remove(r); again = True; break
        yield len(s) // 2


def hydrogens(m):
    """等效氢（中学口径：只看连接方式）→ 从多到少的个数；第二项指出实际谱图会更复杂的情况。"""
    h = Chem.AddHs(m); rk = list(Chem.CanonicalRankAtoms(h, breakTies=False)); c = collections.Counter(rk[a.GetIdx()] for a in h.GetAtoms() if a.GetAtomicNum() == 1)
    base = Chem.Mol(m); Chem.RemoveStereochemistry(base); w = []; H = Chem.AddHs(base); done = set()
    for a in base.GetAtoms():
        if a.GetAtomicNum() != 6 or a.GetTotalNumHs() != 2: continue
        x = next(b.GetIdx() for b in H.GetAtomWithIdx(a.GetIdx()).GetNeighbors() if b.GetAtomicNum() == 1)
        if rk[x] in done: continue
        done.add(rk[x]); y = Chem.Mol(H); y.GetAtomWithIdx(x).SetIsotope(2); z = Chem.FindPotentialStereo(y)         # 换一个 H 为 D：出现两个以上立体单元，或成为有顺反的双键，两个 H 就不等价
        if len(z) >= 2 or any(s.type == Chem.StereoType.Bond_Double for s in z): w.append("=CH2" if a.GetHybridization() == Chem.HybridizationType.SP2 else "CH2")
    return sorted(c.values(), reverse=True), sorted(set(w))


def fm(c): return "".join(f"{e}{c[e] if c[e] != 1 else ''}" for e in ["C", "H"] + sorted(set(c) - {"C", "H"}) if c.get(e))


def atoms(x):
    """分子（RDKit）或化学式 → 元素计数。"""
    if isinstance(x, Chem.Mol):
        c = collections.Counter(a.GetSymbol() for a in Chem.AddHs(x).GetAtoms()); c.pop("*", None); return c
    f = norm(str(x)); f = re.sub(r"\^\{?\d*[+\-]\}?$", "", f); return collections.Counter({k: int(v) for k, v in cparse(f)[0].items()})


# 分子式变化 → 可能的反应；正反两向通用
D = {"O": ("加一个氧（醛→羧酸、烯→环氧化物）", "失去一个氧"), "H2": ("加氢或还原（C=C、C=O 与 H2）", "脱氢（醇→醛、酮，或成环、成双键）"), "H2O": ("加水（水化、水解开环）", "脱水（消去、成环、分子内酯化）"),
     "O-H2": ("CH2→C=O，或伯醇→羧酸", "C=O→CH2，或羧酸→伯醇"), "NO2-H": ("硝化", "脱去硝基"), "H2-O2": ("硝基还原为氨基，或羧酸酯类的深度还原", "氨基氧化为硝基"), "Cl-H": ("氯代", "脱氯（C—Cl→C—H）"), "Br-H": ("溴代", "脱溴（C—Br→C—H）"), "I-H": ("碘代", "脱碘"),
     "Cl-HO": ("羟基被氯取代（SOCl2、HCl 等）", "氯代物水解为醇、酚，或酰氯水解"), "Br-HO": ("羟基被溴取代（HBr、PBr3 等）", "溴代物水解"), "HCl": ("加 HCl", "消去 HCl"), "HBr": ("加 HBr", "消去 HBr"), "Cl2": ("加 Cl2", "脱 Cl2"), "Br2": ("加 Br2", "脱 Br2"),
     "CH2": ("甲基化，或与甲醇酯化", "去甲基，或甲酯水解"), "C2H4": ("乙基化，或与乙醇酯化", "去乙基，或乙酯水解"), "C2H2O": ("乙酰化", "脱乙酰基"), "CHN": ("加 HCN", "脱 HCN"), "CN-Cl": ("氯被氰基取代", "氰基换成氯"), "CN-Br": ("溴被氰基取代", "氰基换成溴"),
     "CO2": ("引入羧基（加 CO2）", "脱羧"), "SO3": ("磺化", "脱磺酸基"), "H3O2-N": ("氰基水解为羧基（经两次加水、脱 NH3）", None), "H2O-HN": ("亚胺或酰胺的氮换成氧", "羰基与胺缩合为亚胺"), "HN-O": ("羟基换成氨基，或羰基与氨缩合为亚胺", "氨基换成羟基"), "CHO-Cl": ("—", "—")}


def key(d):
    o = lambda s: "".join(f"{e}{abs(d[e]) if abs(d[e]) > 1 else ''}" for e in sorted(d, key=lambda e: (e != "C", e != "H", e)) if d[e] * s > 0)
    return o(1), o(-1)


NAMES = {}
for _k, _v in D.items():
    _p, _, _n = _k.partition("-"); _c = atoms(_p) if _p else collections.Counter(); _d = {e: n for e, n in _c.items()}
    for e, n in (atoms(_n) if _n else {}).items(): _d[e] = _d.get(e, 0) - n
    _d = {e: n for e, n in _d.items() if n}
    if _v[0] != "—": NAMES[key(_d)] = _v[0]; NAMES[key({e: -n for e, n in _d.items()})] = _v[1]


def change(a, b):
    """反应物侧 a、生成物侧 b（元素计数）→ (变化文字, 可能的反应 或 None)。"""
    d = {e: b.get(e, 0) - a.get(e, 0) for e in set(a) | set(b)}; d = {e: n for e, n in d.items() if n}
    if not d: return "分子式不变", "异构化或重排"
    p, n = key(d); nm = NAMES.get((p, n)); t = " ".join(x for x in (f"增 {p}" if p else "", f"减 {n}" if n else "") if x)
    return t, nm


def route(rows, turns=()):
    """合成路线逐步核对：返回核对信息；箭头写了 加/减 的，不守恒时给 ⚠。"""
    from nbdraw import guard
    L = []
    for r, row in enumerate(rows):
        if r and r - 1 < len(turns) and turns[r - 1]: L.append({"arrow": 1, **{k: turns[r - 1][k] for k in ("加", "减", "反应", "与") if k in turns[r - 1]}})
        elif r and not (L and isinstance(L[-1], dict) and "arrow" in L[-1]): L.append(None)
        L += row
    seg, out = [[]], []; ar = []
    for x in L:
        if isinstance(x, dict) and "arrow" in x: ar.append(x); seg.append([])
        elif x is None: ar.append(None); seg.append([])
        elif not (isinstance(x, dict) and "plus" in x): seg[-1].append(x)
    def total(S):
        c = collections.Counter(); names = []
        for x in S:
            f = x.get("分子式") if isinstance(x, dict) else None
            if isinstance(x, str) or x.get("smiles") or x.get("名称"): c.update({k: v * (x.get("n", 1) if isinstance(x, dict) else 1) for k, v in atoms(mol(x if isinstance(x, str) else x.get("smiles") or x["名称"])).items()})
            elif f: c.update(atoms(f))
            else: return None, None
            names.append(re.sub("<[^>]*>", "", str((x.get("label") or x.get("box") or x.get("名称") or "") if isinstance(x, dict) else "")))
        return (c, "+".join(n or "?" for n in names)) if S else (None, None)
    known = {}
    for i, a in enumerate(ar):
        if a is None: continue
        # A → B + C → D 中 C 是下一步共反应物，最后一个箭头才允许列出多个产物。
        products = seg[i+1][:1] if i+1<len(ar) and ar[i+1] is not None else seg[i+1]
        (p, pn), (q, qn) = total(seg[i]), total(products)
        if a.get("反应"):
            nm = lambda S: "+".join(re.sub("<[^>]*>", "", str(x.get("label") or x.get("box") or x.get("名称") or "?")) for x in S if isinstance(x, dict))
            ok, bad = check_arrow(a, seg[i], products, f"{nm(seg[i]) or '左'}→{nm(products) or '右'}", known)
            if bad: guard.issue(bad)
            if ok: out.append(ok)
            if not (a.get("加") or a.get("减")): continue
        if p is None or q is None: continue
        w = f"{pn or '左'}→{qn or '右'}"; ad, lo = a.get("加") or [], a.get("减") or []
        ad, lo = ([x] if isinstance(x, str) else x for x in (ad, lo))
        if ad or lo:
            l = p + sum((atoms(x) for x in ad), collections.Counter()); r = q + sum((atoms(x) for x in lo), collections.Counter())
            if l != r: guard.issue(f"路线 {w} 原子不守恒：左边加 {'、'.join(ad) or '无'} 后为 {fm(l)}，右边加 {'、'.join(lo) or '无'} 后为 {fm(r)}")
            else: out.append(f"{w}：原子守恒（加 {'、'.join(ad) or '无'}，减 {'、'.join(lo) or '无'}）")
        else:
            t, nm = change(p, q); out.append(f"{w}：{t}" + (f"，相当于{nm}，看与箭头上的试剂是否一致" if nm else "，不属于常见的单步变化。在这个箭头写上 \"加\":[\"…\"], \"减\":[\"…\"] 再核对一次"))
    return out


# ---------- 同分异构体 ----------
VAL = {"C": 4, "N": 3, "O": 2, "S": 2, "F": 1, "Cl": 1, "Br": 1, "I": 1}
BAD = {"—O—O—": "[OX2][OX2]", "N—O（硝基除外）": "[NX3;!$([N+](=O)[O-])][OX2]", "N—N": "[NX3][NX3]", "同一碳上两个羟基": "[CX4]([OX2H1])[OX2H1]", "同一碳上羟基和卤素": "[CX4]([OX2H1])[F,Cl,Br,I]", "烯醇": "[CX3;!$(C=O)]=[CX3][OX2H1]", "炔醇": "C#C[OX2H1]",
       "累积双键": "[#6]=[#6]=[#6]", "烯酮": "C=C=O", "过碳酸类 —O—COOH": "[OX2][CX3](=O)[OX2H1]", "O—X、N—X": "[O,N][F,Cl,Br,I]", "C=N—H、C=N—O": "[CX3]=[NX2]", "三元环内双键": "[C;r3]=[C;r3]", "小环炔": "[C;r]#[C;r]", "烯胺": "[CX3;!$(C=O)]=[CX3][NX3;H2,H1]"}
BADP = {k: Chem.MolFromSmarts(v) for k, v in BAD.items()}


class TooMany(Exception): pass


def enumerate_isomers(f, ring=True, rings=False, nitro=None, limit=50):
    """列出分子式的全部构造异构体。ring：含一个苯环；rings：除苯环外还允许再成环；nitro：硝基数。返回 {SMILES: Mol}。"""
    c = {e: n for e, n in atoms(f).items()}; X = sum(c.get(e, 0) for e in ("F", "Cl", "Br", "I")); H = c.get("H", 0)
    if set(c) - set(VAL) - {"H"}: raise ValueError(f"只支持 C、H、O、N、S 和卤素：{f}")
    u2 = 2 * c.get("C", 0) + 2 + c.get("N", 0) - H - X
    if u2 < 0 or u2 % 2: raise ValueError(f"分子式 {f} 不成立：不饱和度为 {u2 / 2:g}")
    u = u2 // 2; nitro = nitro or 0; left = collections.Counter({e: n for e, n in c.items() if e != "H" and n})
    if ring: left["C"] -= 6; u -= 4
    left["N"] -= nitro; left["O"] -= 2 * nitro; u -= nitro
    if min(left.values()) < 0 or u < 0: raise ValueError(f"{f} 不够组成" + ("苯环" if ring else "") + ("和硝基" if nitro else "") + "（看不饱和度和原子数）")
    if not ring:
        if not left["C"]: raise ValueError("没有碳原子")
        left["C"] -= 1
    left["NO2"] = nitro; left = +left; t0 = time.time()
    start = Chem.MolFromSmiles("c1ccccc1" if ring else "C"); level = {Chem.MolToSmiles(start): (start, left)}
    stop = [Chem.MolFromSmarts(s) for s in ("[OX2][OX2]", "[OX2][NX3]", "[NX3][NX3]", "[O,N][F,Cl,Br,I]")]
    for _ in range(sum(left.values())):
        nxt = {}
        for m, rest in level.values():
            rk = list(Chem.CanonicalRankAtoms(m, breakTies=False)); seen = set()
            for a in m.GetAtoms():
                i = a.GetIdx()
                if a.GetTotalNumHs() < 1 or rk[i] in seen: continue
                seen.add(rk[i])
                for e in rest:
                    if a.GetSymbol() != "C" and e != "C": continue                          # O—O、O—N、N—X 等不接
                    w = Chem.RWMol(m)
                    if e == "NO2": n = w.AddAtom(Chem.Atom("N")); o1 = w.AddAtom(Chem.Atom("O")); o2 = w.AddAtom(Chem.Atom("O")); w.GetAtomWithIdx(n).SetFormalCharge(1); w.GetAtomWithIdx(o2).SetFormalCharge(-1); w.AddBond(n, o1, Chem.BondType.DOUBLE); w.AddBond(n, o2, Chem.BondType.SINGLE)
                    else: n = w.AddAtom(Chem.Atom(e))
                    w.AddBond(i, n, Chem.BondType.SINGLE); q = w.GetMol(); Chem.SanitizeMol(q); s = Chem.MolToSmiles(q)
                    if s not in nxt: r = collections.Counter(rest); r[e] -= 1; nxt[s] = (q, +r)
            if time.time() - t0 > limit: raise TooMany()
        level = nxt
    level = {s: m for s, (m, _) in level.items()}
    for _ in range(u):
        nxt = {}
        for m in level.values():
            for b in m.GetBonds():
                x, y = b.GetBeginAtom(), b.GetEndAtom()
                if b.GetIsAromatic() or x.GetTotalNumHs() < 1 or y.GetTotalNumHs() < 1 or b.GetBondTypeAsDouble() > 2: continue
                w = Chem.RWMol(m); w.GetBondBetweenAtoms(x.GetIdx(), y.GetIdx()).SetBondType(Chem.BondType.DOUBLE if b.GetBondTypeAsDouble() == 1 else Chem.BondType.TRIPLE); add(w, nxt)
            if rings:
                A = [a.GetIdx() for a in m.GetAtoms() if a.GetTotalNumHs() > 0]
                for i, j in itertools.combinations(A, 2):
                    if m.GetBondBetweenAtoms(i, j) or (m.GetAtomWithIdx(i).GetSymbol() != "C" and m.GetAtomWithIdx(j).GetSymbol() != "C"): continue
                    if m.GetAtomWithIdx(i).GetIsAromatic() and m.GetAtomWithIdx(j).GetIsAromatic(): continue
                    w = Chem.RWMol(m); w.AddBond(i, j, Chem.BondType.SINGLE); add(w, nxt)
            if time.time() - t0 > limit: raise TooMany()
        level = nxt
    return level


def add(w, d):
    try: q = w.GetMol(); Chem.SanitizeMol(q)
    except Exception: return
    d.setdefault(Chem.MolToSmiles(q), q)


def fits(m, has=(), no=(), peaks=None, ratio=None):
    """不符合时返回原因。"""
    for g in has:
        g, n = (g.split("=") + [None])[:2]; g = ALIAS.get(g, g); k = sum(count(m, x) for x in CAN[g]) if g in CAN else count(m, g)
        if n and k != int(n): return f"{g}有 {k} 个，要求 {n} 个"
        if not n and not k: return f"不满足“{g}”"
    for g in no:
        g = ALIAS.get(g, g); k = sum(count(m, x) for x in CAN[g]) if g in CAN else count(m, g)
        if k: return f"含有不允许的“{g}”"
    if peaks or ratio:
        h = hydrogens(m)[0]
        if peaks and len(h) != peaks: return f"核磁共振氢谱有 {len(h)} 组峰（{':'.join(map(str, h))}），要求 {peaks} 组"
        if ratio and sorted(h) != sorted(ratio): return f"峰面积比为 {':'.join(map(str, h))}，要求 {':'.join(map(str, ratio))}"


def unstable(m): return next((k for k, p in BADP.items() if m.HasSubstructMatch(p)), None)


def flat(m): m = Chem.Mol(m); Chem.RemoveStereochemistry(m); return Chem.MolToSmiles(m)


def c_mol(a):
    m = mol(a.x); h, w = hydrogens(m); u, note = usage(m); ct = atoms(m)
    print(f"{a.x}\n  分子式 {CalcMolFormula(m).translate(SUB)}   SMILES {Chem.MolToSmiles(m)}")
    print("  官能团与结构：" + ("、".join(f"{g}×{n}" for g, n in groups(m).items()) or "无"))
    print(f"  核磁共振氢谱：{len(h)} 组峰，面积比 {':'.join(map(str, h))}（中学口径，只看连接方式）")
    if w: print(f"  注意：{'、'.join(w)} 上两个氢实际并不等价，真实谱图更复杂。考氢谱时尽量换物质")
    print("  1 mol 最多消耗或生成（mol）：" + ("，".join(f"{k} {v}" for k, v in u.items()) or "—"))
    for x in note: print("  说明：" + x)
    if a.drug:
        from rdkit.Chem import Crippen, Descriptors, Lipinski, rdMolDescriptors as D
        v = dict(mw=Descriptors.MolWt(m), logp=Crippen.MolLogP(m), tpsa=D.CalcTPSA(m), hbd=Lipinski.NumHDonors(m), hba=Lipinski.NumHAcceptors(m), rot=D.CalcNumRotatableBonds(m))
        bad = [t for t, ok in (("相对分子质量 > 500", v["mw"] <= 500), ("logP > 5", v["logp"] <= 5), ("氢键供体 > 5", v["hbd"] <= 5), ("氢键受体 > 10", v["hba"] <= 10)) if not ok]
        print(f"  类药性（Lipinski 五规则）：相对分子质量 {v['mw']:.1f}，logP {v['logp']:.2f}（Crippen 估算），氢键供体 {v['hbd']}，受体 {v['hba']}，极性表面积 {v['tpsa']:.1f} Å²，可旋转键 {v['rot']}")
        print("  " + ("符合五规则" if not bad else f"不符合：{'、'.join(bad)}") + "。这是药物化学的经验规则，属大学和前沿内容；题中用到须给出定义，只能作信息题素材")
    return 0


def c_step(a):
    sm = lambda L: sum((atoms(mol(x)) for x in L), collections.Counter()); p, q = sm(a.a.split("+") if not re.search(r"\+\]", a.a) else [a.a]), sm(a.b.split("+") if not re.search(r"\+\]", a.b) else [a.b]); print(f"  {fm(p)} → {fm(q)}")
    if a.add or a.lose:
        l = p + sum((atoms(x) for x in a.add), collections.Counter()); r = q + sum((atoms(x) for x in a.lose), collections.Counter()); ok = l == r
        print(f"  {'√ 守恒' if ok else '× 不守恒'}：{fm(l)} {'=' if ok else '≠'} {fm(r)}"); return 0 if ok else 1
    t, n = change(p, q); print(f"  {t}" + (f"，相当于{n}" if n else "，不是常见的单步变化，请用 --add、--lose 写明进出的物质")); return 0


def known(g):
    b = ALIAS.get(g.split("=")[0], g.split("=")[0])
    if b not in G and b not in CAN: sys.exit(f"不认识的条件“{g}”。可用：{'、'.join(list(G) + list(CAN))}；指定个数写成 酚羟基=2")
    return g


def c_isomers(a):
    has, no = [known(g) for g in a.has], [known(g) for g in a.no]; ratio = [int(x) for x in re.split("[:：]", a.ratio)] if a.ratio else None
    ring = any(ALIAS.get(g.split("=")[0], g.split("=")[0]) in ("苯环", "酚羟基", "显色", "遇FeCl3显色") for g in has); nn = atoms(a.formula).get("N", 0)
    N = next((int(g.split("=")[1]) if "=" in g else 1 for g in has if g.split("=")[0] == "硝基"), 0); L = {}; full = True
    try:
        for k in ([N] if N else range(0, nn + 1)):
            try: L.update(enumerate_isomers(a.formula, ring, a.rings, k, a.limit))
            except ValueError:
                if k == N: raise
    except TooMany: full = False; print(f"结构太多，{a.limit} 秒内没有列完。下面不能证明答案齐全；可加条件、加 --limit，或用 --pubchem 对照。")
    drop = collections.Counter(); ok = {}
    for s, m in L.items():
        if fits(m, has, no, a.peaks, ratio): continue
        b = unstable(m)
        if b: drop[b] += 1
        else: ok[s] = m
    if full:
        print(f"{a.formula.translate(SUB)}：符合条件的同分异构体共 {len(ok)} 种（不含立体异构；范围：{'含一个苯环，' if ring else '不含苯环，'}{'除苯环外允许成环' if a.rings else '除苯环外不再成环'}）" if ring else f"{a.formula}：符合条件的同分异构体共 {len(ok)} 种（不含立体异构；{'允许成环' if a.rings else '只含链状结构，要含环的加 --rings'}）")
        if drop: print("  已去掉不稳定或中学不讨论的结构：" + "、".join(f"{k} {v} 种" for k, v in drop.most_common()))
        st = [s for s, m in ok.items() if any(x.type == Chem.StereoType.Bond_Double for x in Chem.FindPotentialStereo(m))]
        if st: print(f"  其中 {len(st)} 种有顺反异构，题目要写明是否考虑立体异构")
        for i, (s, m) in enumerate(sorted(ok.items(), key=lambda x: x[0])[:a.show], 1): print(f"  {i}. {s}   氢谱 {':'.join(map(str, hydrogens(m)[0]))}")
        if len(ok) > a.show: print(f"  其余 {len(ok) - a.show} 种未列出，用 --show 调整")
    if a.out and ok:
        with open(a.out, "w", encoding="utf-8") as stream:
            json.dump({"type": "structure", "cols": 4, "mols": [{"smiles": s, "label": str(i)} for i, s in enumerate(sorted(ok), 1)]}, stream, ensure_ascii=False, indent=1)
        print(f"  已写成绘图说明书 {a.out}，用 draw.py 画出即可核对")
    bad = 0; got = {}
    for x in a.answers:
        m = mol(x); s = flat(m); w = None
        if atoms(m) != atoms(a.formula): w = f"分子式是 {CalcMolFormula(m)}"
        elif s in got: w = f"与答案 {got[s]} 是同一物质"
        else: w = fits(m, has, no, a.peaks, ratio)
        got.setdefault(s, x); b = unstable(m)
        if w: bad = 1
        print(f"  {'×' if w else '√'} {x}" + (f"  {w}" if w else "") + (f"  注意：含{b}" if b else ""))
    if a.answers and full:
        miss = [s for s in ok if s not in got]
        if miss and a.all: bad = 1; print(f"  × 漏写 {len(miss)} 种：" + "、".join(miss[:12]))
        elif miss: print(f"  另有 {len(miss)} 种也符合条件，答案应写“任写…种”或给出总数 {len(ok)}")
    if a.pubchem:
        import lit
        T = lit.isomers(atoms(a.formula)); z = collections.OrderedDict()
        for t in T:
            m = Chem.MolFromSmiles(t["SMILES"])
            if m is None or len(Chem.GetMolFrags(m)) > 1 or any(x.GetIsotope() for x in m.GetAtoms()) or fits(m, has, no, a.peaks, ratio): continue
            z.setdefault(flat(m), t)
        ref = set(ok) if full else set(got); new = [(s, t) for s, t in z.items() if s not in ref]
        print(f"  PubChem 收录同分子式物质 {len(T)} 条，其中符合条件的 {len(z)} 种；" + (f"有 {len(new)} 种不在{'上面的名单' if full else '答案'}里：" if new else f"都在{'上面的名单' if full else '答案'}里"))
        for s, t in new[:10]: print(f"    CID {t['CID']} {t.get('Title', '')}  {s}")
    return bad


def c_name(a):
    import lit
    r = lit.opsin(a.x)
    if not r: print("OPSIN 读不出这个名称。检查位次、连字符和空格；俗名改用 lit.py compound 查询。"); return 1
    m = Chem.MolFromSmiles(r["smiles"]); print(f"  {a.x}\n  SMILES {Chem.MolToSmiles(m)}   分子式 {CalcMolFormula(m).translate(SUB)}")
    if not a.same: return 0
    k = mol(a.same)
    if Chem.MolToSmiles(k) == Chem.MolToSmiles(m): print("  √ 名称与结构一致"); return 0
    if flat(k) == flat(m): print("  √ 连接方式一致；立体标记有一方没有写或不同，请核对"); return 0
    print(f"  × 不一致：所给结构为 {Chem.MolToSmiles(k)}"); return 1



# ---------- 反应库 ----------
RX = {}


def rxns():
    if not RX:
        with open(os.path.join(ROOT, "assets", "data", "reactions.csv"), encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                r["名"] = r["名称"].split("|")[0]
                for n in r["名称"].split("|"): RX[rk(n)] = r
    return RX


def rk(n): return re.sub(r"\s", "", str(n)).replace("，", "_").replace(",", "_")


def find_rxn(n):
    R = rxns()
    if rk(n) in R: return R[rk(n)]
    near = list(dict.fromkeys(R[k]["名"] for k in difflib.get_close_matches(rk(n), R, 5, .35)))
    raise ValueError(f"反应库里没有“{n}”" + (f"，相近的有：{'、'.join(near)}" if near else "") + "。运行 orgchem.py react --list 查看全部；库里没有的反应，在路线箭头上写 \"加\"、\"减\" 核对原子守恒")


def canon(m): return Chem.MolToSmiles(m)


def once(rx, ms):
    out = set()
    for ps in rx.RunReactants(tuple(ms)):
        try:
            for p in ps: Chem.SanitizeMol(p)
            out.add(".".join(sorted(canon(p) for p in ps)))
        except Exception: pass
    return {Chem.MolToSmiles(Chem.MolFromSmiles(x)) for x in out if Chem.MolFromSmiles(x)}


def saturate(fn, smis, limit=8):
    """反复作用到各组分上，直到不再变化（过量试剂）。fn: Mol → set(SMILES)。"""
    cur = set(smis)
    for _ in range(limit):
        nxt = set()
        for s in cur:
            P = s.split("."); hit = False
            for i, p in enumerate(P):
                r = fn(Chem.MolFromSmiles(p))
                if r:
                    for x in r: nxt.add(Chem.MolToSmiles(Chem.MolFromSmiles(".".join(P[:i] + [x] + P[i + 1:]))))
                    hit = True; break
            if not hit: nxt.add(s)
        if nxt == cur: break
        cur = nxt
    return cur


def T(smarts): rx = AllChem.ReactionFromSmarts(smarts); return lambda m: once(rx, (m,))


def f_arene_h2(m):
    w = Chem.RWMol(m); ok = False
    for ring in m.GetRingInfo().AtomRings():
        if all(m.GetAtomWithIdx(i).GetIsAromatic() and m.GetAtomWithIdx(i).GetAtomicNum() == 6 for i in ring):
            ok = True
            for i in ring: a = w.GetAtomWithIdx(i); a.SetIsAromatic(False); a.SetNoImplicit(False); a.SetNumExplicitHs(0)
            for k in range(len(ring)): b = w.GetBondBetweenAtoms(ring[k], ring[(k + 1) % len(ring)]); b.SetBondType(Chem.BondType.SINGLE); b.SetIsAromatic(False)
    if not ok: return set()
    q = w.GetMol(); Chem.SanitizeMol(q); return {canon(q)}


def f_side_chain_ox(m):
    w = Chem.RWMol(m); rem, tg = set(), []
    for c, ar in m.GetSubstructMatches(Chem.MolFromSmarts("[CX4;!H0]-c")):
        seen, st, cyc = {c}, [c], False
        while st and not cyc:
            x = st.pop()
            for nb in m.GetAtomWithIdx(x).GetNeighbors():
                j = nb.GetIdx()
                if x == c and j == ar: continue
                if nb.GetIsAromatic(): cyc = True; break
                if j not in seen: seen.add(j); st.append(j)
        if not cyc and c not in rem: tg.append(c); rem |= seen - {c}
    if not tg: return set()
    for c in tg: o1, o2 = w.AddAtom(Chem.Atom(8)), w.AddAtom(Chem.Atom(8)); w.AddBond(c, o1, Chem.BondType.DOUBLE); w.AddBond(c, o2, Chem.BondType.SINGLE)
    for i in sorted(rem, reverse=True): w.RemoveAtom(i)
    q = w.GetMol(); Chem.SanitizeMol(q); return {canon(q)}


def f_alcohol_strong_ox(m):
    S = saturate(T("[CX4;H2,H3:1]-[OX2H1:2]>>[C:1](=[O:2])O"), {canon(m)})
    S = saturate(T("[CX4H1:1](-[#6:3])(-[#6:4])-[OX2H1:2]>>[C:1](-[#6:3])(-[#6:4])=[O:2]"), S)
    return set() if S == {canon(m)} else S


def f_phenol_br(m):
    w = Chem.RWMol(m); done = set()
    for o, c in m.GetSubstructMatches(Chem.MolFromSmarts("[OX2H1,OX1-]-c")):
        for ring in m.GetRingInfo().AtomRings():
            if c in ring and len(ring) == 6 and all(m.GetAtomWithIdx(i).GetIsAromatic() for i in ring):
                k = ring.index(c)
                for d in (1, 5, 3):
                    j = ring[(k + d) % 6]
                    if j not in done and m.GetAtomWithIdx(j).GetTotalNumHs(): b = w.AddAtom(Chem.Atom(35)); w.AddBond(j, b, Chem.BondType.SINGLE); done.add(j)
    if not done: return set()
    q = w.GetMol(); Chem.SanitizeMol(q); return {canon(q)}


def f_alkene_cleave(m):
    S = saturate(T("[C:1]=[C:2]>>[C:1]=O.[C:2]=O"), {canon(m)})
    if S == {canon(m)}: return set()
    S = saturate(T("[CX3H1:1](=[O:2])-[#6:3]>>[C:1](=[O:2])(O)-[#6:3]"), S)
    return {".".join(sorted("O=C=O" if p == "C=O" else p for p in s.split("."))) for s in S}


def f_acidify(m):
    s = canon(m); n = neutral(s)
    return set() if n == {s} or not n else {".".join(sorted(n))}


FUNCS = {"acidify": f_acidify, "arene_h2": f_arene_h2, "side_chain_ox": f_side_chain_ox, "alcohol_strong_ox": f_alcohol_strong_ox, "phenol_br": f_phenol_br, "alkene_cleave": f_alkene_cleave}
BASE = [T("[CX3:1](=[O:2])-[OX2H1:3]>>[C:1](=[O:2])-[O-:3].[Na+]"), T("[c:1]-[OX2H1:2]>>[c:1]-[O-:2].[Na+]")]


def react(r, mols):
    """按反应库条目作用于反应物，返回可能结果的集合（每个结果是用“.”连接的 SMILES）。"""
    t = r["模板"]; full = r["次数"] == "全部"
    if t.startswith("func:"):
        out = set()
        for m in mols: out |= FUNCS[t[5:]](m)
    else:
        rx = AllChem.ReactionFromSmarts(t); n = rx.GetNumReactantTemplates()
        if n == 2:
            if len(mols) < 2: raise ValueError(f"“{r['名']}”需要两种反应物：用 --with 写第二种；同一种物质反应（如成醚）就写两次")
            out = once(rx, (mols[0], mols[1])) | once(rx, (mols[1], mols[0]))
        else:
            out = set()
            for m in mols: out |= (saturate(lambda x: once(rx, (x,)), {canon(m)}) - {canon(m)}) if full else once(rx, (m,))
    if r["后处理"] == "碱性":
        for f in BASE: out = saturate(f, out)
    return out


def neutral(s):
    """结果 → 中性有机组分的集合（去掉钠离子，酸根、酚氧负离子补成中性）。"""
    out = set()
    for p in s.split("."):
        m = Chem.MolFromSmiles(p)
        if m is None or not any(a.GetAtomicNum() == 6 for a in m.GetAtoms()) or p in ("O=C=O", "C(=O)=O"): continue
        w = Chem.RWMol(m)
        for a in w.GetAtoms():
            # 酸根中和时，硝基、N-氧化物这类电荷分离结构的 O− 不能加氢
            if a.GetFormalCharge() == -1 and a.GetSymbol() == "O" and not any(n.GetFormalCharge() > 0 for n in a.GetNeighbors()): a.SetFormalCharge(0); a.SetNumExplicitHs(1)
        q = w.GetMol(); Chem.SanitizeMol(q); out.add(canon(q))
    return out


NAMEOF = {}


def name_of(smi):
    if not NAMEOF:
        from nbdraw.structure import book
        for n, x in book().items():
            m = Chem.MolFromSmiles(x)
            if m is not None: NAMEOF.setdefault(canon(m), n)
    return NAMEOF.get(smi, "").replace("_", ",")


SUP = str.maketrans("0123456789+-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")


def ff(p):
    """分子式排版：下标、电荷上标；聚合物的连接点 * 不计入。"""
    f = re.sub(r"\*\d*", "", CalcMolFormula(Chem.MolFromSmiles(p))); c = re.search(r"([+-])(\d*)$", f)
    if c: f = f[:c.start()]; return f.translate(SUB) + (c[2] + c[1]).translate(SUP)
    return f.translate(SUB)


def show(s):
    P = s.split("."); na = P.count("[Na+]"); P = [p for p in P if p != "[Na+]"]
    out = "　+　".join((f"{name_of(p)}（{p}，{ff(p)}）" if name_of(p) else f"{p}（{'重复单元 ' if '*' in p else ''}{ff(p)}）") for p in P)
    return out + (f"　+　{na if na > 1 else ''}Na⁺" if na else "")


def c_react(a):
    if a.list or not a.x:
        last = None
        for r in sorted({id(r): r for r in rxns().values()}.values(), key=lambda r: r["类别"]):
            if r["类别"] != last: print(f"【{r['类别']}】"); last = r["类别"]
            al = r["名称"].split("|")[1:]; print(f"  {r['名']}" + (f"（又名 {'、'.join(al)}）" if al else "") + f"　{re.sub('<[^>]+>', '', r['条件'])}　{r['教材']}")
        return 0
    r = find_rxn(a.rxn); M = [mol(x) for x in [a.x] + a.with_]
    out = react(r, M)
    for k in range(1, a.times):                                                    # 第二种反应物过量：产物继续与它反应
        new = set()
        for s in out:
            for p in s.split("."):
                if "C" in p and len(M) > 1 and p != canon(M[1]): new |= {".".join(sorted(s.split(".")[:0] + x.split("."))) for x in react(r, [Chem.MolFromSmiles(p), M[1]])}
        out = new or out
    print(f"{' + '.join([a.x] + a.with_)} —[{r['名']}：{re.sub('<[^>]+>', '', r['条件'])}]→")
    if not out: print("  不能发生这个反应。" + ({"醇的催化氧化": "叔醇（与羟基相连的碳上没有氢）不能被催化氧化。", "醇的消去": "与羟基相连碳的邻位碳上没有氢时不能消去。", "卤代烃消去": "β 位碳上没有氢时不能消去。", "侧链氧化": "与苯环相连的碳上没有氢时不被氧化。"}.get(r["名"], "检查官能团是否符合反应要求。"))); return 1
    for i, s in enumerate(sorted(out), 1): print(f"  {i}. {show(s)}")
    if len(out) > 1: print(f"  共 {len(out)} 种可能结果" + ("；" + r["说明"] if r["说明"] else "。题目要指明位置或给出信息"))
    elif r["说明"]: print("  说明：" + re.sub("<[^>]+>", "", r["说明"]))
    print(f"  教材：{r['教材']}")
    if a.to:
        k = neutral(Chem.MolToSmiles(mol(a.to))); ok = any(k <= neutral(s) for s in out)
        print(f"  {'√' if ok else '×'} {a.to} {'在' if ok else '不在'}上述产物中"); return 0 if ok else 1
    return 0


def chain(names, M, co=()):
    """一个箭头上依次进行的反应（如 ["酯的碱性水解", "酸化"]）→ (中性有机产物集合, 出问题的那一步或 None)。
    M 为箭头左边的结构；co 为第二反应物（箭头的 "与"），双分子反应缺第二反应物时用左边的另一种结构或自身。"""
    cur = [canon(m) for m in M]; co = [mol(c) for c in co]
    for n in names:
        r = find_rxn(n); mols = [Chem.MolFromSmiles(x) for x in cur]
        two = not r["模板"].startswith("func:") and AllChem.ReactionFromSmarts(r["模板"]).GetNumReactantTemplates() == 2
        if two and co: out = set().union(*(react(r, [x, y]) for x in mols for y in co)); co = []
        elif two: out = set().union(*(react(r, [x, y]) for x in mols for y in mols))
        else: out = set().union(*(react(r, [x]) for x in mols))
        if not out: return set(), r
        cur = sorted({p for s in out for p in s.split(".") if (lambda q: q is not None and any(t.GetAtomicNum() == 6 for t in q.GetAtoms()) and p not in ("O=C=O",))(Chem.MolFromSmiles(p))})
    return set().union(*(neutral(x) for x in cur)), None


def check_arrow(a, left, right, w, known=None):
    """箭头写了 "反应" 时，按反应库推出产物，与右边的结构或方框分子式比较。返回 (信息, 问题)。
    known：前面箭头已推出的方框 {方框名: SMILES}，方框作反应物时用它。推出的方框写回 known。"""
    names = a["反应"] if isinstance(a["反应"], list) else [a["反应"]]; known = {} if known is None else known
    L = [x if isinstance(x, str) else x.get("smiles") or x.get("名称") or known.get(x.get("box")) for x in left]; L = [mol(x) for x in L if x]
    if not L: return None, None
    co = a.get("与") or []; co = [co] if isinstance(co, str) else co
    try: P, bad = chain(names, L, co)
    except ValueError as e: return None, f"路线 {w}：{e}"
    tag = "→".join(names)
    if bad is not None: return None, f"路线 {w}：箭头上的“{bad['名']}”不能作用于左边的物质。" + ({"醇的催化氧化": "叔醇不能被催化氧化。", "醇的消去": "邻位碳上没有氢，不能消去。", "卤代烃消去": "β 位碳上没有氢，不能消去。", "侧链氧化": "与苯环相连的碳上没有氢。"}.get(bad["名"], "检查官能团。"))
    pn = "、".join(f"{name_of(x) or x}" for x in sorted(P))
    R = [x for x in right if isinstance(x, str) or x.get("smiles") or x.get("名称")]
    if R:
        want = set().union(*(neutral(canon(mol(x if isinstance(x, str) else x.get("smiles") or x["名称"]))) for x in R))
        if want & P: return f"{w}：按“{tag}”推出 {pn}，与图一致", None
        return None, f"路线 {w}：按“{tag}”应得到 {pn}，图中画的是 {'、'.join(name_of(x) or x for x in sorted(want))}。检查结构或箭头上的反应"
    box = [x for x in right if isinstance(x, dict) and x.get("box")]
    f = next((re.sub(r"ce\{|[{}_<>/sub]", "", str(x.get("sub") or x.get("分子式") or "")) for x in box if x.get("sub") or x.get("分子式")), None)
    if f:
        hit = [x for x in P if atoms(Chem.MolFromSmiles(x)) == atoms(f)]
        if len(hit) == 1: known[box[0]["box"]] = hit[0]
        if len(hit) == 1: return f"{w}：按“{tag}”推出方框 {box[0]['box']} 为 {name_of(hit[0]) or hit[0]}（{hit[0]}），分子式 {f} 相符", None
        if hit: return f"{w}：按“{tag}”方框 {box[0]['box']} 有 {len(hit)} 种可能：{'、'.join(hit)}。题目要给信息确定是哪一种", None
        return None, f"路线 {w}：按“{tag}”推出 {pn}，分子式都不是方框给的 {f}"
    if box and len(P) == 1: known[box[0]["box"]] = next(iter(P)); return f"{w}：按“{tag}”推出方框 {box[0]['box']} 为 {pn}（{known[box[0]['box']]}）", None
    return f"{w}：按“{tag}”推出 {pn}", None


# ---------- 立体异构 ----------
def c_stereo(a):
    import warnings; warnings.filterwarnings("ignore", category=DeprecationWarning)
    from rdkit.Chem import rdCIPLabeler
    from rdkit.Chem.EnumerateStereoisomers import EnumerateStereoisomers, StereoEnumerationOptions
    m = mol(a.x); base = Chem.Mol(m); Chem.RemoveStereochemistry(base)
    info = Chem.FindPotentialStereo(base); C = [x for x in info if x.type == Chem.StereoType.Atom_Tetrahedral]; D = [x for x in info if x.type == Chem.StereoType.Bond_Double]
    bd = lambda i: (lambda b: f"{b.GetBeginAtom().GetSymbol()}{b.GetBeginAtomIdx() + 1}={b.GetEndAtom().GetSymbol()}{b.GetEndAtomIdx() + 1}")(base.GetBondWithIdx(i))
    hb = Chem.AddHs(base); rank = list(Chem.CanonicalRankAtoms(hb, breakTies=False))
    true = [x for x in C if len({rank[n.GetIdx()] for n in hb.GetAtomWithIdx(x.centeredOn).GetNeighbors()}) == 4]     # 中学定义：连有四个不同的原子或原子团
    ring = [x for x in C if x not in true]
    print(f"{a.x}　{Chem.MolToSmiles(base)}（原子按此式书写顺序编号：{Chem.MolToSmiles(base, canonical=False)}）")
    print(f"  手性碳 {len(true)} 个" + (f"：{'、'.join(base.GetAtomWithIdx(x.centeredOn).GetSymbol() + str(x.centeredOn + 1) for x in true)}" if true else ""))
    if ring: print(f"  环上另有 {len(ring)} 个立体中心（{'、'.join(base.GetAtomWithIdx(x.centeredOn).GetSymbol() + str(x.centeredOn + 1) for x in ring)}），连的两段环相同，不是手性碳；取代基在环同侧、异侧形成顺反异构")
    print(f"  有顺反异构的双键 {len(D)} 个" + (f"：{'、'.join(bd(x.centeredOn) for x in D)}" if D else ""))
    if not C and not D: print("  没有立体异构体。"); return 0
    C = true + ring
    L = {canon(x): x for x in EnumerateStereoisomers(base, options=StereoEnumerationOptions(unique=True, onlyUnassigned=True))}
    def lab(x):
        y = Chem.Mol(x); rdCIPLabeler.AssignCIPLabels(y)
        A = [f"{t.GetSymbol()}{t.GetIdx() + 1} {t.GetProp('_CIPCode')}" for t in y.GetAtoms() if t.HasProp("_CIPCode") and t.GetProp("_CIPCode").isupper()]
        if ring: A.append(side(x))
        B = [f"{b.GetBeginAtomIdx() + 1}={b.GetEndAtomIdx() + 1} {dict(E='反式', Z='顺式').get(b.GetProp('_CIPCode'), b.GetProp('_CIPCode'))}" for b in y.GetBonds() if b.HasProp("_CIPCode")]
        return "，".join(A + B)
    def side(x):
        """环上两个取代基在同侧还是异侧：生成三维结构，比较取代基到环平均平面的符号距离。"""
        import numpy as np
        h = Chem.AddHs(x); AllChem.EmbedMolecule(h, randomSeed=7); P = h.GetConformer().GetPositions(); out = []
        for R in x.GetRingInfo().AtomRings():
            cs = [c.centeredOn for c in ring if c.centeredOn in R]
            if len(cs) < 2: continue
            Q = P[list(R)]; c0 = Q.mean(0); nrm = np.linalg.svd(Q - c0)[2][2]
            sg = [np.sign((P[next(n.GetIdx() for n in x.GetAtomWithIdx(c).GetNeighbors() if n.GetIdx() not in R)] - c0) @ nrm) for c in cs]
            out.append(("顺式，两取代基在环同侧" if sg[0] == sg[1] else "反式，两取代基在环两侧"))
        return "，".join(out)
    def mirror(x):
        y = Chem.Mol(x)
        for t in y.GetAtoms():
            if t.GetChiralTag() in (Chem.ChiralType.CHI_TETRAHEDRAL_CW, Chem.ChiralType.CHI_TETRAHEDRAL_CCW): t.InvertChirality()
        return canon(y)
    seen, pairs, achiral = set(), [], []
    for s, x in L.items():
        if s in seen: continue
        t = mirror(x); seen |= {s, t}
        (achiral if t == s else pairs).append((s, t))
    print(f"  立体异构体共 {len(L)} 种" + (f"：对映异构体 {len(pairs)} 对" if pairs else "") + (f"{'，' if pairs else '：'}{'内消旋体' if true else '顺反异构体'} {len(achiral)} 种" if achiral else ""))
    for s, t in pairs: print(f"    {s}（{lab(L[s])}）与 {t}（{lab(L[t])}）互为对映体")
    for s, _ in achiral: print(f"    {s}（{lab(L[s])}）" + ("：有手性碳，但分子内有对称面，整体没有手性" if true else ""))
    if len(L) < 2 ** (len(C) + len(D)): print(f"  按 2ⁿ 估算为 {2 ** (len(C) + len(D))} 种，实际 {len(L)} 种：分子有对称性，有的构型是同一种")
    print("  R/S、E/Z 按 CIP 规则给出，供命题人核对；中学要求判断手性碳和顺反异构，不要求标 R/S")
    return 0


# ---------- 三维构象 ----------
def embed(m, n=1, seed=7):
    h = Chem.AddHs(m); ps = AllChem.ETKDGv3(); ps.randomSeed = seed
    ids = list(AllChem.EmbedMultipleConfs(h, n, ps)) if n > 1 else [AllChem.EmbedMolecule(h, ps)]
    if not ids or ids[0] < 0: raise ValueError("无法生成三维构象")
    if AllChem.MMFFHasAllMoleculeParams(h): E = [e for _, e in AllChem.MMFFOptimizeMoleculeConfs(h, maxIters=5000)]; ff = "MMFF94"
    else: E = [e for _, e in AllChem.UFFOptimizeMoleculeConfs(h, maxIters=5000)]; ff = "UFF（缺 MMFF 参数，误差更大）"
    return h, E, ff


TEXT = {"C": "109°28′", "N": "107°", "O": "105°", "O=C=O": "180°"}       # 人教版选择性必修2 第二章第二节：CH4、NH3、H2O、CO2


def c_angle(a):
    from rdkit.Chem import rdMolTransforms as MT
    for x in a.x:
        m = mol(x); h, E, ff = embed(m); cf = h.GetConformer(); s = canon(m)
        if a.atoms:
            I = [int(t) - 1 for t in re.split("[,，]", a.atoms)]
            v = MT.GetAngleDeg(cf, *I) if len(I) == 3 else MT.GetDihedralDeg(cf, *I)
            print(f"{x}：{'键角' if len(I) == 3 else '二面角'} {'-'.join(str(i + 1) for i in I)} = {v:.1f}°（{ff}）"); continue
        R = {}
        for c in h.GetAtoms():
            nb = [n.GetIdx() for n in c.GetNeighbors()]
            if c.GetAtomicNum() == 1 or len(nb) < 2: continue
            for i, j in itertools.combinations(nb, 2):
                k = (c.GetSymbol(), tuple(sorted((h.GetAtomWithIdx(i).GetSymbol(), h.GetAtomWithIdx(j).GetSymbol()))), c.GetHybridization()); R.setdefault(k, []).append(MT.GetAngleDeg(cf, i, c.GetIdx(), j))
        print(f"{x}（{CalcMolFormula(m).translate(SUB)}）　力场 {ff}")
        for (c, (p, q), hy), V in sorted(R.items(), key=lambda t: t[0][0]):
            print(f"  ∠{p}—{c}—{q}　{sum(V) / len(V):.1f}°" + (f"（{len(V)} 个，{min(V):.1f}～{max(V):.1f}）" if len(V) > 1 and max(V) - min(V) > .6 else "") + f"　中心原子 {str(hy).replace('SP3', 'sp³').replace('SP2', 'sp²').replace('SP', 'sp')}")
        tb = TEXT.get(s) if s in ("O=C=O",) else TEXT.get(s) if s in ("C", "N", "O") else None
        if tb: print(f"  教材数据：{tb}（人教版选择性必修2 第二章第二节）")
    print("力场值只用来比较大小、看趋势，与实验值可能差 1°～3°，对 SO₂、BF₃ 等无机分子偏差更大。写进题面的数值用教材或文献数据。")
    return 0


def ring_shape(cf, ring):
    from rdkit.Chem import rdMolTransforms as MT
    t = [MT.GetDihedralDeg(cf, ring[i], ring[(i + 1) % 6], ring[(i + 2) % 6], ring[(i + 3) % 6]) for i in range(6)]
    sg = [1 if x > 15 else -1 if x < -15 else 0 for x in t]
    if all(sg[i] == -sg[(i + 1) % 6] for i in range(6)) and 0 not in sg: return "椅式"
    if sg.count(0) == 2: return "船式"
    return "扭船式" if 0 not in sg else "半椅式"


def c_conf(a):
    m = mol(a.x); h, E, ff = embed(m, a.n); e0 = min(E); seen = []
    rings = [r for r in m.GetRingInfo().AtomRings() if len(r) == 6 and not any(m.GetAtomWithIdx(i).GetIsAromatic() for i in r)]
    from rdkit.Chem import rdMolAlign
    hv = Chem.RemoveHs(h)
    shape = lambda i: "、".join(ring_shape(h.GetConformer(i), r) for r in rings)
    for i in sorted(range(len(E)), key=lambda i: E[i]):
        if any(abs(E[i] - E[j]) < .05 and (shape(i) == shape(j) if rings else True) or rdMolAlign.GetBestRMS(hv, hv, j, i) < .3 for j in seen): continue    # 能量相同、环形状相同的视为同一种（含镜像）
        seen.append(i)
    print(f"{a.x}：{len(E)} 次随机起点优化后得到 {len(seen)} 种不同构象（{ff}；能量为相对值，kJ/mol）")
    keep = []
    for k, i in enumerate(seen[:a.show], 1):
        cf = h.GetConformer(i); shp = "、".join(ring_shape(cf, r) for r in rings)
        print(f"  {k}. 相对能量 {(E[i] - e0) * 4.184:5.1f}" + (f"　六元环：{shp}" if shp else "")); keep.append((k, i, shp))
    if a.out:
        os.makedirs(a.out, exist_ok=True); items = []
        for k, i, shp in keep:
            f = os.path.join(a.out, f"构象{k}.mol"); Chem.MolToMolFile(h, f, confId=i); items.append({"mol": os.path.abspath(f), "name": shp or f"构象{k}", "rot": [72, 0, 8] if shp else [22, -18, 0]})
        with open(os.path.join(a.out, "球棍图.json"), "w", encoding="utf-8") as stream:
            json.dump({"type": "ballstick", "items": items[:3]}, stream, ensure_ascii=False, indent=1)
        print(f"  已写出 {len(keep)} 个 .mol 和 {os.path.join(a.out, '球棍图.json')}（draw.py 可直接画）")
    print("  力场能量只作定性比较；教材不要求构象能量，用到时作为信息给出。")
    return 0


def c_scan(a):
    from rdkit.Chem import rdMolTransforms as MT
    m = mol(a.x); h, _, ff = embed(m)
    if a.torsion: I = [int(t) - 1 for t in re.split("[,，]", a.torsion)]
    else:
        B = [b for b in m.GetBonds() if b.GetBondType() == Chem.BondType.SINGLE and not b.IsInRing() and b.GetBeginAtom().GetDegree() > 1 and b.GetEndAtom().GetDegree() > 1]
        if not B: raise ValueError("没有可旋转的、两端都连有重原子的单键；用 --torsion 指定四个原子序号")
        b = min(B, key=lambda b: abs(b.GetBeginAtomIdx() + b.GetEndAtomIdx() - m.GetNumAtoms() + 1)); j, k = b.GetBeginAtomIdx(), b.GetEndAtomIdx()
        i = max((n.GetIdx() for n in m.GetAtomWithIdx(j).GetNeighbors() if n.GetIdx() != k), key=lambda t: m.GetAtomWithIdx(t).GetAtomicNum())
        l = max((n.GetIdx() for n in m.GetAtomWithIdx(k).GetNeighbors() if n.GetIdx() != j), key=lambda t: m.GetAtomWithIdx(t).GetAtomicNum()); I = [i, j, k, l]
    p = AllChem.MMFFGetMoleculeProperties(h); X, Y = [], []
    from rdkit.Geometry import Point3D
    cf = h.GetConformer(); start = cf.GetPositions(); prev = start
    def put(P):
        for k, q in enumerate(P): cf.SetAtomPosition(k, Point3D(*q))
    A = list(range(0, 361, a.step)); B = {}
    def go(ang, starts):
        t = ang % 360 if ang % 360 <= 180 else ang % 360 - 360
        for P0 in starts:
            put(P0); MT.SetDihedralDeg(cf, *I, float(t))
            ff2 = AllChem.MMFFGetMoleculeForceField(h, p); ff2.MMFFAddTorsionConstraint(*I, False, t, t, 1e4); ff2.Minimize(maxIts=10000)
            e = AllChem.MMFFGetMoleculeForceField(h, p).CalcEnergy()                     # 不含约束项的能量
            if ang not in B or e < B[ang][0] - 1e-6: B[ang] = (e, cf.GetPositions())
        return B[ang][1]
    for ang in A: prev = go(ang, (start, prev))                                            # 正向扫一遍，再反向扫一遍，每点取能量低的，避免卡在局部极小
    for ang in A[::-1]: prev = go(ang, (prev,))
    for k in (0, 360):
        if k in B and (360 - k) in B and B[360 - k][0] < B[k][0]: B[k] = B[360 - k]            # 0° 与 360° 是同一构象
    X = A; Y = [B[x][0] for x in A]
    y0 = min(Y); Y = [round((y - y0) * 4.184, 1) for y in Y]
    print(f"{a.x}：绕 {I[1] + 1}—{I[2] + 1} 键旋转，二面角 {'-'.join(str(i + 1) for i in I)}（{ff}，kJ/mol）")
    print("  " + "  ".join(f"{x}°:{y}" for x, y in zip(X, Y)))
    lo = [x for x, y in zip(X, Y) if y == 0]; print(f"  最低点在 {'、'.join(f'{x}°' for x in lo)}；最高 {max(Y)} kJ/mol（{X[Y.index(max(Y))]}°）")
    if 180 not in lo and m.HasSubstructMatch(Chem.MolFromSmarts("[OX2H1,NX3;!H0]")): print("  最低点不在 180°：两端基团之间可能形成分子内氢键，使邻位交叉式更稳定。这一点可以设问，但须给出信息")
    if a.out:
        with open(a.out, "w", encoding="utf-8") as stream:
            json.dump({"type": "curve", "xlabel": "二面角/(°)", "ylabel": "相对能量/(kJ·mol^{−1})", "xlim": [0, 360], "xticks": list(range(0, 361, 60)), "series": [{"x": X, "y": Y, "smooth": True}], "说明": f"MMFF94 力场计算，{a.x}"}, stream, ensure_ascii=False, indent=1)
        print(f"  已写出 {a.out}，用 draw.py 画成曲线；题中注明“计算值”")
    return 0


# ---------- 产率 ----------
def amount(t):
    """'水杨酸 2.76 g' / '乙酸酐 5.0 mL 1.08' / 'C7H6O3 0.02 mol' → (名称, 物质的量, 摩尔质量, 说明)。"""
    w = t.split(); name = w[0]; nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", " ".join(w[1:]))]
    try: m = mol(name); M = sum(n * cmass(e) for e, n in atoms(m).items())
    except ValueError: M = sum(n * cmass(e) for e, n in atoms(name).items())
    if "mol" in t and "mL" not in t and "g/" not in t: return name, nums[0], M, f"{nums[0]:g} mol"
    if "mL" in t or "L" in t.split()[1:2]:
        if len(nums) < 2: raise ValueError(f"“{t}”给了体积，还要写密度（g/mL），如 “乙酸酐 5.0 mL 1.08”")
        v = nums[0] * (1000 if re.search(r"\d\s*L\b", t) and "mL" not in t else 1); g = v * nums[1]; return name, g / M, M, f"{v:g} mL × {nums[1]:g} g/mL = {g:.3g} g"
    return name, nums[0] / M, M, f"{nums[0]:g} g"


def cmass(e):
    from chemcheck import mass
    return mass(e)


def c_yield(a):
    eq = [float(x) for x in re.split("[:：]", a.eq)] if a.eq else [1] * (len(a.r) + 1)
    if len(eq) != len(a.r) + 1: raise ValueError("--eq 依次写各反应物和产物的系数，如 1:1:1")
    R = [amount(t) for t in a.r]; P = amount(a.product)
    print("反应物：")
    for (n, x, M, d), k in zip(R, eq): print(f"  {n}：{d}，M = {M:g} g/mol，n = {x:.4g} mol，按系数 {k:g} 折算 {x / k:.4g}")
    lim = min(range(len(R)), key=lambda i: R[i][1] / eq[i]); th = R[lim][1] / eq[lim] * eq[-1] * P[2]
    print(f"  限量试剂：{R[lim][0]}")
    print(f"产物 {P[0]}：M = {P[2]:g} g/mol，理论产量 {th:.4g} g；实际 {P[3]}，产率 {P[1] * P[2] / th * 100:.1f}%")
    print("  相对原子质量取中学常用值（H 1，C 12，N 14，O 16 …）；题中给出的数据不同时以题为准。")
    return 0


# ---------- 文献中的名称 ----------
CAND = re.compile(r"(?:(?:methyl|ethyl|propyl|isopropyl|butyl|tert-butyl|phenyl|benzyl|vinyl|allyl|sodium|potassium|calcium)\s+)?(?:\(?[RSEZ±,0-9′']+\)?-)?(?:[0-9,′']+-)?(?:[a-z]+[-()0-9,′']*)*(?:ane|ene|yne|anol|enol|ol|al|one|oic acid|ic acid|amine|amide|nitrile|benzene|phenol|aniline|toluene|ate|ide|ether|ester|quinone|furan|pyridine|indole|imidazole|ketone|aldehyde)\b(?: acid)?", re.I)


def c_names(a):
    import lit
    L = list(a.x)
    if a.src:
        with open(a.src, encoding="utf-8", errors="replace") as stream:
            t = stream.read()
        t = re.sub(r"[‐‑‒–—]", "-", t)
        def tidy(x):
            x = x.strip(" ,.;")
            while x.count("(") > x.count(")") and x.startswith("(") is False and "(" in x: x = x[:x.rindex("(")].strip(" -")
            while x.endswith(")") and x.count(")") > x.count("("): x = x[:-1]
            while x.startswith("(") and x.count("(") > x.count(")"): x = x[1:]
            return x
        L += [tidy(x) for x in CAND.findall(t) if len(x) > 5 and (not re.fullmatch(r"[a-z]+(?:ate|ide|one|al|ol|ene|ane)", x.lower()) or "-" in x)]
        L = list(dict.fromkeys(L))
    if not L: raise ValueError("写出名称，或用 --from 指定文本文件")
    rows, bad = [], []
    for n in L:
        r = lit.opsin(n); how = "OPSIN"
        if not r:
            c = lit.cid_of(n); how = "PubChem"
            if c:
                d = lit.get(lit.PUG + f"compound/cid/{c}/property/SMILES/JSON"); r = {"smiles": d["PropertyTable"]["Properties"][0]["SMILES"]} if d else None
        if not r: bad.append(n); continue
        m = Chem.MolFromSmiles(r["smiles"]); rows.append((n, canon(m), CalcMolFormula(m), how))
    for n, s, f, h in rows: print(f"  {n}\n    {s}　{f.translate(SUB)}　（{h}）" + (f"　中文名：{name_of(s)}" if name_of(s) else ""))
    if bad: print("  读不出：" + "；".join(bad) + "。检查拼写；商品名、缩写请查原文给出的结构")
    if a.out and rows:
        with open(a.out, "w", encoding="utf-8") as stream:
            json.dump({"type": "structure", "cols": 4, "mols": [{"smiles": s, "label": name_of(s) or n} for n, s, f, h in rows]}, stream, ensure_ascii=False, indent=1)
        print(f"  已写出结构式说明书 {a.out}")
    print("  名称由程序解析，写进题目前要与原文的结构图对照一遍；文中结构以原文图为准。")
    return 1 if bad else 0


# ---------- 相似度 ----------
def fp(m):
    from rdkit.Chem import rdFingerprintGenerator
    return rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048).GetFingerprint(m)


def bank_smiles(d):
    out = []
    for root, _, F in os.walk(d):
        for f in F:
            if not f.endswith((".json", ".md", ".txt")): continue
            with open(os.path.join(root, f), encoding="utf-8", errors="ignore") as stream:
                t = stream.read()
            for s in re.findall(r'"smiles"\s*:\s*"([^"]+)"', t) + re.findall(r'"名称"\s*:\s*"([^"]+)"', t):
                try: out.append((mol(s), os.path.relpath(os.path.join(root, f), d), s))
                except Exception: pass
    return out


def wide(x): return sum(2 if ord(c) > 0x2e80 else 1 for c in x)


def c_similar(a):
    from rdkit import DataStructs
    M = [(x, mol(x)) for x in a.x]; F = [fp(m) for _, m in M]
    if len(M) > 1:
        w = max(wide(x) for x, _ in M) + 3
        print("相似度（Tanimoto，0～1；0.85 以上可视为几乎同一骨架）")
        print(" " * w + "".join(f"{i + 1:>6}" for i in range(len(M))))
        for i, (x, _) in enumerate(M): t = f"{i + 1}.{x}"; print(t + " " * (w - wide(t)) + "".join(f"{DataStructs.TanimotoSimilarity(F[i], F[j]):6.2f}" for j in range(len(M))))
    if a.pick:
        from rdkit.SimDivFilters import rdSimDivPickers
        I = list(rdSimDivPickers.MaxMinPicker().LazyBitVectorPick(F, len(F), min(a.pick, len(F)), seed=7)); print(f"差别最大的 {len(I)} 个：" + "、".join(M[i][0] for i in I))
    if a.bank:
        B = bank_smiles(a.bank); hit = 0
        for (x, _), f in zip(M, F):
            S = sorted(((DataStructs.TanimotoSimilarity(f, fp(m)), p, s) for m, p, s in B), reverse=True)[:3]
            for v, p, s in S:
                if v >= a.t: print(f"  {x} 与题库 {p} 中的 {s} 相似度 {v:.2f}"); hit += 1
        print(f"与题库比对：{len(B)} 个分子，" + (f"{hit} 处相似度不低于 {a.t}，确认不是同一素材的改写" if hit else f"没有相似度不低于 {a.t} 的"))
    return 0


# ---------- 结构与性质 ----------
DESC = {"碳原子数": lambda m: sum(a.GetAtomicNum() == 6 for a in m.GetAtoms()), "相对分子质量": lambda m: round(sum(n * cmass(e) for e, n in atoms(m).items()), 1),
        "支链数": lambda m: sum(max(0, sum(n.GetAtomicNum() == 6 for n in a.GetNeighbors()) - 2) for a in m.GetAtoms() if a.GetAtomicNum() == 6),
        "羟基数": lambda m: count(m, "醇羟基") + count(m, "酚羟基"), "卤素原子序数": lambda m: max([a.GetAtomicNum() for a in m.GetAtoms() if a.GetAtomicNum() in (9, 17, 35, 53)] or [0])}
PROP = {"沸点": ("Boiling Point", "沸点/℃"), "熔点": ("Melting Point", "熔点/℃")}


def c_trend(a):
    import numpy as np
    M = [mol(x) for x in a.x]; V = a.values
    if not V:
        import lit
        if a.prop not in PROP: raise ValueError(f"能自动查的性质：{'、'.join(PROP)}；其他性质用 --values 给出数据")
        V, src = [], []
        for x, m in zip(a.x, M):
            c, R = lit.props_of(canon(m), [PROP[a.prop][0]]); vals = [(v, s) for _, t, s in R for v in lit.celsius(t)]
            if not vals: raise ValueError(f"PubChem 没有 {x} 的{a.prop}，请用 --values 给出全部数据")
            vs = sorted(v for v, _ in vals); med = vs[len(vs) // 2]; s = next(s for v, s in vals if abs(v - med) < 1e-6); V.append(round(med, 1)); src.append(s)
        print("数据取 PubChem 各来源的中位值：" + "；".join(f"{x} {v}（{s}）" for x, v, s in zip(a.x, V, src)))
    if len(V) != len(M): raise ValueError("--values 的个数与物质个数不同")
    X = [DESC[a.xd](m) for m in M]; k, b = np.polyfit(X, V, 1); pred = np.polyval([k, b], X); r2 = 1 - ((np.array(V) - pred) ** 2).sum() / (((np.array(V) - np.mean(V)) ** 2).sum() or 1)
    print(f"{a.prop} 与 {a.xd}：")
    for x, xv, v, p in zip(a.x, X, V, pred): print(f"  {x:<10} {a.xd} {xv:<6} {a.prop} {v:<8} 偏离直线 {v - p:+.1f}")
    print(f"  线性拟合 {a.prop} = {k:.3g}×{a.xd} {b:+.3g}，R² = {r2:.3f}" + ("；偏离大的点往往有氢键、对称性或支链的影响，正是可以设问的地方" if r2 < .98 else ""))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as stream:
            json.dump({"type": "curve", "xlabel": a.xd, "ylabel": PROP.get(a.prop, (0, a.prop))[1], "xticks": sorted(set(X)), "series": [{"x": X, "y": V, "marker": "o", "ls": "-" if a.xd == "碳原子数" else "none"}], "说明": "数据来源须在题中注明"}, stream, ensure_ascii=False, indent=1)
        print(f"  已写出 {a.out}")
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="c", required=True)
    x = s.add_parser("mol"); x.add_argument("x"); x.add_argument("--drug", action="store_true", help="类药性：logP、极性表面积、氢键供体受体"); x.set_defaults(f=c_mol)
    x = s.add_parser("step"); x.add_argument("a"); x.add_argument("b"); x.add_argument("--add", nargs="*", default=[]); x.add_argument("--lose", nargs="*", default=[]); x.set_defaults(f=c_step)
    x = s.add_parser("isomers"); x.add_argument("formula"); x.add_argument("--has", nargs="*", default=[]); x.add_argument("--not", dest="no", nargs="*", default=[]); x.add_argument("--peaks", type=int); x.add_argument("--ratio")
    x.add_argument("--rings", action="store_true", help="除苯环外还允许成环"); x.add_argument("--answers", nargs="*", default=[]); x.add_argument("--all", action="store_true", help="答案应当写全"); x.add_argument("--pubchem", action="store_true")
    x.add_argument("--show", type=int, default=30); x.add_argument("--limit", type=int, default=50); x.add_argument("--out"); x.set_defaults(f=c_isomers)
    x = s.add_parser("name"); x.add_argument("x"); x.add_argument("--is", dest="same"); x.set_defaults(f=c_name)
    x = s.add_parser("react"); x.add_argument("x", nargs="?"); x.add_argument("--rxn"); x.add_argument("--with", dest="with_", nargs="*", default=[]); x.add_argument("--to"); x.add_argument("--times", type=int, default=1); x.add_argument("--list", action="store_true"); x.set_defaults(f=c_react)
    x = s.add_parser("stereo"); x.add_argument("x"); x.set_defaults(f=c_stereo)
    x = s.add_parser("angle"); x.add_argument("x", nargs="+"); x.add_argument("--atoms", help="三个原子序号为键角，四个为二面角，如 2,1,3"); x.set_defaults(f=c_angle)
    x = s.add_parser("conf"); x.add_argument("x"); x.add_argument("-n", type=int, default=60); x.add_argument("--show", type=int, default=5); x.add_argument("--out"); x.set_defaults(f=c_conf)
    x = s.add_parser("scan"); x.add_argument("x"); x.add_argument("--torsion"); x.add_argument("--step", type=int, default=15); x.add_argument("--out"); x.set_defaults(f=c_scan)
    x = s.add_parser("yield"); x.add_argument("r", nargs="+"); x.add_argument("--product", required=True); x.add_argument("--eq"); x.set_defaults(f=c_yield)
    x = s.add_parser("names"); x.add_argument("x", nargs="*"); x.add_argument("--from", dest="src"); x.add_argument("--out"); x.set_defaults(f=c_names)
    x = s.add_parser("similar"); x.add_argument("x", nargs="+"); x.add_argument("--pick", type=int); x.add_argument("--bank"); x.add_argument("-t", type=float, default=.85); x.set_defaults(f=c_similar)
    x = s.add_parser("trend"); x.add_argument("x", nargs="+"); x.add_argument("--prop", required=True); x.add_argument("--values", nargs="*", type=float); x.add_argument("--x", dest="xd", default="碳原子数", choices=list(DESC)); x.add_argument("--out"); x.set_defaults(f=c_trend)
    a = p.parse_args()
    try: sys.exit(a.f(a))
    except ValueError as e: print(f"没有完成：{e}"); sys.exit(2)
    except Exception as e:
        if type(e).__name__ == "Net": print(f"{e}。联网核验没有完成，相关说法标为“未核”。"); sys.exit(2)
        raise


if __name__ == "__main__":
    main()
