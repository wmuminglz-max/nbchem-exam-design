"""有机结构式、结构式网格、合成路线（RDKit 键线式，统一键长，ACS 比例）。"""
import csv, difflib, io, json, os, re
import numpy as np
from PIL import Image
from . import guard
from .common import Canvas, text_size

try:
    from rdkit import Chem, RDLogger
    from rdkit.Chem import AllChem, Draw, rdDepictor, rdAbbreviations
    from rdkit.Chem.Draw import rdMolDraw2D
    RDLogger.DisableLog("rdApp.*")                       # RDKit 的英文报错不显示，由下面的 parse() 给出中文说明
except ImportError:
    import nbenv
    nbenv.need("rdkit"); raise

PX = 6            # 每磅像素数（=432 dpi）
BOND = 14.4       # 键长（磅），ChemDraw ACS 模板值


def _font():
    from matplotlib import font_manager as fm
    for n in ("Times New Roman", "Times", "Liberation Serif", "Nimbus Roman", "STIX Two Text", "DejaVu Serif"):
        try:
            return fm.findfont(fm.FontProperties(family=n), fallback_to_default=False)
        except Exception:
            continue


FONT = _font()

# 中学/高考常用缩写：名称 → (不含连接点的 SMILES, 右向写法, 左向写法)
ABBR = {"NO2": ("[N+]([O-])=O", "NO<sub>2</sub>", "O<sub>2</sub>N"), "CF3": ("C(F)(F)F", "CF<sub>3</sub>", "F<sub>3</sub>C"),
        "SO3H": ("S(=O)(=O)O", "SO<sub>3</sub>H", "HO<sub>3</sub>S"), "COOH": ("C(=O)O", "COOH", "HOOC"),
        "CHO": ("C=O", "CHO", "OHC"), "CN": ("C#N", "CN", "NC"), "Ph": ("c1ccccc1", "Ph", "Ph"),
        "COOCH3": ("C(=O)OC", "COOCH<sub>3</sub>", "H<sub>3</sub>COOC"),
        "COOC2H5": ("C(=O)OCC", "COOC<sub>2</sub>H<sub>5</sub>", "H<sub>5</sub>C<sub>2</sub>OOC"),
        "OCH3": ("OC", "OCH<sub>3</sub>", "H<sub>3</sub>CO"), "OAc": ("OC(C)=O", "OAc", "AcO"),
        "NHAc": ("NC(C)=O", "NHAc", "AcHN"), "Boc": ("C(=O)OC(C)(C)C", "Boc", "Boc"),
        "Cbz": ("C(=O)OCc1ccccc1", "Cbz", "Cbz"), "Ts": ("S(=O)(=O)c1ccc(C)cc1", "Ts", "Ts"),
        "tBu": ("C(C)(C)C", "C(CH<sub>3</sub>)<sub>3</sub>", "(H<sub>3</sub>C)<sub>3</sub>C"),
        "CH3": ("C", "CH<sub>3</sub>", "H<sub>3</sub>C"), "C2H5": ("CC", "C<sub>2</sub>H<sub>5</sub>", "H<sub>5</sub>C<sub>2</sub>")}
DEFAULT_ABBR = ["NO2", "CF3", "SO3H"]


BOOK = {}


def book():
    """常见有机物：名称 → SMILES。"""
    if not BOOK:
        f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "data", "molecules.csv")
        with open(f, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                for n in r["名称"].split("|"): BOOK[n] = r["SMILES"]
    return BOOK


def smiles_of(item):
    """取 SMILES：直接写 smiles，或写“名称”由内置表查出。"""
    if isinstance(item, str): item = {"smiles": item}
    s, n = item.get("smiles"), item.get("名称")
    if not s and not n: raise ValueError("每个分子要写 smiles，或写“名称”（常见有机物的中文名）")
    if not s or any("\u4e00" <= c <= "\u9fff" for c in s):
        k = str(s or n).replace(",", "_").replace("，", "_").replace(" ", ""); B = book()
        if k not in B:
            near = difflib.get_close_matches(k, B, 3, .5)
            raise ValueError(f"内置表里没有“{s or n}”" + (f"，相近的有：{'、'.join(x.replace('_', ',') for x in near)}" if near else "") + "。请写 smiles，并写上“分子式”供程序核对")
        s = B[k]
    return s


HINT = {"C": "碳最多连 4 个键", "N": "中性氮连 3 个键，硝基写 [N+](=O)[O-]，铵写 [NH3+]", "O": "中性氧连 2 个键，酚氧负离子、羧酸根写 [O-]"}


def parse(smi):
    """解析 SMILES；写错时指出错在哪个原子。"""
    m = Chem.MolFromSmiles(smi, sanitize=False)
    if m is None: raise ValueError(f"SMILES 有语法错误：{smi}。检查括号是否成对、成环数字是否成对出现、有没有写成结构简式（CH3COOH 应写 CC(O)=O）")
    for p in Chem.DetectChemistryProblems(m):
        if p.GetType() == "AtomValenceException":
            a = m.GetAtomWithIdx(p.GetAtomIdx()); e = a.GetSymbol()
            raise ValueError(f"SMILES 价态不对：{smi} 中第 {a.GetIdx() + 1} 个原子 {e} 连的键太多。{HINT.get(e, '')}")
        if "Kekul" in p.GetType(): raise ValueError(f"SMILES 的芳香环写法不对：{smi}。吡咯、吲哚、咪唑类的氮要写 [nH]；不是芳香环就用大写字母并写出双键")
    m = Chem.MolFromSmiles(smi)
    if m is None: raise ValueError(f"SMILES 无法解析：{smi}")
    return m


def verify(item, m):
    """说明书写了“分子式”就核对。"""
    f = item.get("分子式") if isinstance(item, dict) else None
    if not f: return
    from chemcheck import parse as P, norm
    from rdkit.Chem.rdMolDescriptors import CalcMolFormula
    got = CalcMolFormula(m)
    if {k: int(v) for k, v in P(norm(str(f)))[0].items()} != {a: n for a, n in _count(m).items() if a != "*"}: guard.issue(f"{item.get('label') or item.get('名称') or item.get('smiles')} 的 SMILES 算得 {got}，与所写分子式 {f} 不符，两处至少有一处错")


def _count(m):
    c = {}
    for a in Chem.AddHs(m).GetAtoms(): c[a.GetSymbol()] = c.get(a.GetSymbol(), 0) + 1
    return c


ALK = {3: "Li", 11: "Na", 19: "K"}


def salt(m):
    """钠盐按教材写成 —ONa、—COONa，氢氧化钠写成 NaOH：碱金属不画成 O—Na 键或游离的 Na+，并进相连氧原子的标签。
    [Na]O、[Na+].[OH-]、[O-]c1ccccc1.[Na+] 都可以。其他写法照原样画。只改画法，分子式仍按 SMILES 计算。"""
    M = [a for a in m.GetAtoms() if a.GetAtomicNum() in ALK]
    if not M: return m
    bound = [(a.GetIdx(), a.GetNeighbors()[0].GetIdx()) for a in M if a.GetDegree() == 1 and a.GetFormalCharge() == 0 and a.GetNeighbors()[0].GetAtomicNum() == 8]
    free = [a.GetIdx() for a in M if a.GetDegree() == 0 and a.GetFormalCharge() == 1]
    anion = [a.GetIdx() for a in m.GetAtoms() if a.GetAtomicNum() == 8 and a.GetFormalCharge() == -1 and not any(n.GetAtomicNum() in ALK for n in a.GetNeighbors())]
    if len(bound) + len(free) != len(M) or len(free) != len(anion): return m
    rw = Chem.RWMol(m); tag = {}
    for k, o in bound + list(zip(free, anion)):
        a = rw.GetAtomWithIdx(o); h = a.GetTotalNumHs(); el = ALK[rw.GetAtomWithIdx(k).GetAtomicNum()]
        heavy = [n for n in a.GetNeighbors() if n.GetAtomicNum() not in ALK]
        tag[o] = (el + "O" + "H" * h, el + "O" + "H" * h) if not heavy else ("O" + el, el + "O")
        a.SetFormalCharge(0); a.SetNoImplicit(True); a.SetNumExplicitHs(0); a.SetNumRadicalElectrons(0)
    for k, o in tag.items():
        rw.GetAtomWithIdx(k).SetProp("_displayLabel", o[0]); rw.GetAtomWithIdx(k).SetProp("_displayLabelW", o[1])
    for k in sorted([i for i, _ in bound] + free, reverse=True): rw.RemoveAtom(k)
    out = rw.GetMol(); out.UpdatePropertyCache(strict=False); return out


def load(item, core=None, mol=None):
    """item: SMILES 字符串或 {smiles 或 名称, 分子式, labels:{原子序号:文字}, abbr:bool, rotate:度, core:子结构, flip:bool}；mol：已解析好的分子（机理图保留氢原子时用）"""
    if isinstance(item, str):
        item = {"smiles": item}
    m = mol if mol is not None else parse(smiles_of(item)); verify(item, m)
    if mol is None and not item.get("labels") and not item.get("numbers"): m = salt(m)
    for k, v in (item.get("labels") or {}).items():
        m.GetAtomWithIdx(int(k)).SetProp("_displayLabel", v)
        m.GetAtomWithIdx(int(k)).SetProp("_displayLabelW", v)
    want = item.get("abbr", DEFAULT_ABBR)
    if want is True:
        want = [k for k in ABBR if k not in ("CH3", "C2H5")]
    if want:
        bad = [w for w in want if w not in ABBR]
        if bad:
            raise ValueError(f"abbr 不认识 {bad}，可用：{list(ABBR)}")
        ab = rdAbbreviations.ParseAbbreviations("\n".join("%s %s %s %s" % ((w,) + ABBR[w]) for w in want) + "\n")
        m = rdAbbreviations.CondenseMolAbbreviations(m, ab, maxCoverage=1.0)
    rdDepictor.SetPreferCoordGen(False)
    c = item.get("core", core)
    done = False
    if c:
        t = Chem.MolFromSmiles(c)
        if t is None:
            raise ValueError(f"core 无法解析：{c}")
        rdDepictor.Compute2DCoords(t)
        rdDepictor.StraightenDepiction(t)
        if m.HasSubstructMatch(t):
            AllChem.GenerateDepictionMatching2DStructure(m, t)
            done = True
    if not done:
        rdDepictor.Compute2DCoords(m)
        rdDepictor.StraightenDepiction(m)
    conf = m.GetConformer()
    rot = item.get("rotate", 0)
    if item.get("polymer"):                  # 令两个连接点水平
        e = [conf.GetAtomPosition(a.GetIdx()) for a in m.GetAtoms() if a.GetAtomicNum() == 0]
        if len(e) != 2:
            raise ValueError("polymer 需要重复单元恰有两个 * 作连接点，如 *CC(*)c1ccccc1")
        rot -= np.degrees(np.arctan2(e[1].y - e[0].y, e[1].x - e[0].x))
        ends = item.get("ends", ["", ""])        # 端基，按 SMILES 中两个 * 的先后
        for a, t in zip([a for a in m.GetAtoms() if a.GetAtomicNum() == 0], ends):
            t = {"": " "}.get(t, t)
            a.SetProp("_displayLabel", t); a.SetProp("_displayLabelW", t)
    if rot or item.get("flip"):
        a = np.deg2rad(rot)
        for i in range(m.GetNumAtoms()):
            p = conf.GetAtomPosition(i)
            x, y = p.x * np.cos(a) - p.y * np.sin(a), p.x * np.sin(a) + p.y * np.cos(a)
            conf.SetAtomPosition(i, (-x if item.get("flip") else x, y, 0.0))
    if item.get("polymer"):                  # 伸出括号的键拉长并放平
        L = Draw.MeanBondLength(m); E = [a for a in m.GetAtoms() if a.GetAtomicNum() == 0]
        E.sort(key=lambda a: conf.GetAtomPosition(a.GetIdx()).x)
        for a, sg in zip(E, (-1, 1)):
            nb = conf.GetAtomPosition(a.GetNeighbors()[0].GetIdx())
            old = conf.GetAtomPosition(a.GetIdx()); n0 = a.GetNeighbors()[0]
            others = [conf.GetAtomPosition(b.GetIdx()) for b in n0.GetNeighbors() if b.GetIdx() != a.GetIdx()]
            if any(abs(q.y - nb.y) < .25 * L and (q.x - nb.x) * sg < 0 for q in others):      # 会与主链共线，保留折线方向
                conf.SetAtomPosition(a.GetIdx(), (nb.x + 1.5 * (old.x - nb.x), nb.y + 1.5 * (old.y - nb.y), 0.0))
            else: conf.SetAtomPosition(a.GetIdx(), (nb.x + sg * 1.6 * L, nb.y, 0.0))
    return m


def image(m, item=None):
    """画成裁好边的位图，返回 (RGB数组, 宽磅, 高磅)。"""
    p = picture(m, item); return p["a"], p["w"], p["h"]


def picture(m, item=None):
    """同上，另给出每个原子、括号相对图中心的位置（磅，纵轴向上），供画弯箭头和导出可编辑文件。"""
    item = item if isinstance(item, dict) else {}
    if item.get("ion"):                    # 配离子：方括号外标电荷，括号内不再重复标金属的电荷
        m = Chem.Mol(m)
        for a in m.GetAtoms():
            if a.GetFormalCharge() and any(b.GetBondType() == Chem.BondType.DATIVE and b.GetEndAtomIdx() == a.GetIdx() for b in a.GetBonds()): a.SetProp("_displayLabel", a.GetSymbol()); a.SetProp("_displayLabelW", a.GetSymbol())
    try:
        Chem.Kekulize(m, clearAromaticFlags=False)
    except Exception:
        pass
    mm = rdMolDraw2D.PrepareMolForDrawing(m, kekulize=True, addChiralHs=False, wedgeBonds=True)
    d = rdMolDraw2D.MolDraw2DCairo(-1, -1)
    o = d.drawOptions()
    cf = mm.GetConformer()
    L = [(cf.GetAtomPosition(b.GetBeginAtomIdx()) - cf.GetAtomPosition(b.GetEndAtomIdx())).Length() for b in mm.GetBonds()
         if not (item.get("polymer") and 0 in (b.GetBeginAtom().GetAtomicNum(), b.GetEndAtom().GetAtomicNum()))]
    mean = float(np.mean(L)) if L else 1.5
    Draw.SetACS1996Mode(o, mean)
    o.scalingFactor = o.fixedBondLength = PX * BOND / mean
    o.maxFontSize = 40 * PX
    o.fixedFontSize = int(10.5 * PX)
    # 乙烯、乙烷只剩一两条短线，会被看成等号或减号，两端写出氢
    if mm.GetNumAtoms() == 2 and mm.GetNumBonds() == 1 and all(a.GetAtomicNum() == 6 for a in mm.GetAtoms()) and hasattr(o, "explicitMethyl"): o.explicitMethyl = True
    o.annotationFontScale = 0.7
    o.bondLineWidth = 0.75 * PX
    o.padding = 0.03
    if FONT:
        o.fontFile = FONT
    if item.get("numbers"):
        o.addAtomIndices = True
    if item.get("stereo"):
        o.addStereoAnnotation = True
    d.DrawMolecule(mm)
    d.FinishDrawing()
    im = Image.open(io.BytesIO(d.GetDrawingText())).convert("RGB"); mg, ex = 0, []
    if item.get("polymer"):
        im, mg, ex = _brackets(im, d, mm, item["polymer"])
    elif item.get("ion"):
        im, mg, ex = _ion(im, str(item["ion"]))
    a = np.array(im)
    ys, xs = np.where(a.min(axis=2) < 250); x0, y0 = 0, 0
    if len(xs):                           # 裸 C 没有笔画，不裁
        x0, y0 = xs.min(), ys.min(); a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    H, W = a.shape[:2]; f = lambda u, v: ((u - x0 - W / 2) / PX, (y0 + H / 2 - v) / PX)
    xy = [f(q.x + mg, q.y + mg) for q in (d.GetDrawCoords(i) for i in range(mm.GetNumAtoms()))]
    return dict(a=a, w=W / PX, h=H / PX, xy=xy, extra=[(k, [f(*q) for q in P], *r) for k, P, *r in ex], mol=m)


def _ion(im, q):
    """整个结构外加方括号，右上角标电荷，如 [Cu(NH3)4]2+。"""
    from PIL import ImageDraw, ImageFont
    from matplotlib import font_manager as fm
    from .common import EN
    M = 20 * PX; a = np.array(im); ys, xs = np.where(a.min(axis=2) < 250); big = Image.new("RGB", (im.width + 2 * M, im.height + 2 * M), "white"); big.paste(im, (M, M)); g = ImageDraw.Draw(big)
    l, r, t, b = xs.min() + M - 5 * PX, xs.max() + M + 5 * PX, ys.min() + M - 4 * PX, ys.max() + M + 4 * PX; T = 3.5 * PX; ex = []
    for x, s in ((l, 1), (r, -1)):
        L = [(x + s * T, t), (x, t), (x, b), (x + s * T, b)]; g.line(L, fill="black", width=int(.75 * PX), joint="curve"); ex.append(("line", L))
    q = q.replace("-", "−"); g.text((r + 2 * PX, t - 3 * PX), q, fill="black", font=ImageFont.truetype(fm.findfont(fm.FontProperties(family=EN)), int(8.5 * PX))); ex.append(("text", [(r + 2 * PX, t + 4.4 * PX)], q, 8.5))
    return big, M, ex


def _brackets(im, d, m, n):
    """在连到 * 的键的中点画竖直方括号，右下角标聚合度。"""
    from PIL import ImageDraw, ImageFont
    from matplotlib import font_manager as fm
    from .common import EN
    M = 12 * PX
    big = Image.new("RGB", (im.width + 4 * M, im.height + 2 * M), "white"); big.paste(im, (M, M)); im = big
    g = ImageDraw.Draw(im); lw, H, T = int(0.75 * PX), 9.5 * PX, 3 * PX
    P = []
    for b in m.GetBonds():
        for x, y in ((b.GetBeginAtom(), b.GetEndAtom()), (b.GetEndAtom(), b.GetBeginAtom())):
            if x.GetAtomicNum() == 0:
                p, q = d.GetDrawCoords(x.GetIdx()), d.GetDrawCoords(y.GetIdx())
                P.append(((p.x + q.x) / 2 + M, (p.y + q.y) / 2 + M))
    P.sort(); (xl, yl), (xr, yr) = P; ex = []
    for x, y, s in ((xl, yl, 1), (xr, yr, -1)):
        L = [(x + s * T, y - H), (x, y - H), (x, y + H), (x + s * T, y + H)]; g.line(L, fill="black", width=lw, joint="curve"); ex.append(("line", L))
    f = ImageFont.truetype(fm.findfont(fm.FontProperties(family=EN, style="italic")), int(9 * PX))
    g.text((xr + 2 * PX, yr + H - 5 * PX), n if isinstance(n, str) else "n", fill="black", font=f)
    ex.append(("text", [(xr + 2 * PX, yr + H + 3 * PX)], f"<i>{n if isinstance(n, str) else 'n'}</i>", 9)); return im, M, ex


def put(cv, a, x, y, w, h, pic=None):
    """以 (x, y) 为中心贴图。pic：picture() 的结果，记入绘图记录。"""
    if pic:
        X, Y = zip(*pic["xy"]); cv.log.append(("mol", pic["mol"], x + (min(X) + max(X)) / 2, y + (min(Y) + max(Y)) / 2))
        for k, P, *r in pic["extra"]:
            P = [(u + x, v + y) for u, v in P]
            if k == "line": cv.log.append(("line", [u for u, _ in P], [v for _, v in P], False))
            else: cv.log.append(("text", P[0][0], P[0][1], r[0], r[1], "left", "bottom"))
    cv.ax.imshow(a, extent=(x - w / 2, x + w / 2, y - h / 2, y + h / 2), aspect="auto", zorder=4, interpolation="antialiased")
    cv.grow((x - w / 2, y - h / 2), (x + w / 2, y + h / 2))


def facts(item):
    """由原始 SMILES（未缩写）计算核对信息。"""
    m = Chem.MolFromSmiles(smiles_of(item))
    from rdkit.Chem.rdMolDescriptors import CalcMolFormula
    from rdkit.Chem.Descriptors import MolWt
    d = {"SMILES": Chem.MolToSmiles(m), "分子式": CalcMolFormula(m), "相对分子质量": round(MolWt(m), 2)}
    ct = {}
    for a in Chem.AddHs(m).GetAtoms(): ct[a.GetSymbol()] = ct.get(a.GetSymbol(), 0) + 1
    if ct.get("C") and not set(ct) - set("C H O N S F Cl Br I".split()) and Chem.GetFormalCharge(m) == 0 and len(Chem.GetMolFrags(m)) == 1:
        d["不饱和度"] = (2 * ct["C"] + 2 + ct.get("N", 0) - sum(ct.get(x, 0) for x in ("H", "F", "Cl", "Br", "I"))) // 2
    rk = list(Chem.CanonicalRankAtoms(Chem.AddHs(m), breakTies=False))
    mh = Chem.AddHs(m)
    env = {}
    for at in mh.GetAtoms():
        if at.GetAtomicNum() == 1:
            env[rk[at.GetIdx()]] = env.get(rk[at.GetIdx()], 0) + 1
    d["氢原子环境数(拓扑)"] = len(env)
    d["各环境氢数"] = sorted(env.values(), reverse=True)
    d["手性碳数"] = len(Chem.FindMolChiralCenters(m, includeUnassigned=True, useLegacyImplementation=False))
    return d


def export(spec, root):
    """导出可继续编辑的文件，返回文件列表。结构式、路线、机理给整张图的 .cdxml（ChemDraw）和每个分子的 .mol（KingDraw、MarvinSketch 等也能开）；球棍模型给三维 .mol。"""
    t = spec["type"]; F = []; plain = json.loads(json.dumps(spec))
    M = [x for r in plain["rows"] for x in r] if t == "scheme" else [x for s in plain["states"] for x in s["mols"]] if t == "mechanism" else plain["items"] if t == "ballstick" else plain.get("mols") or [plain]
    M = [{"smiles": x} if isinstance(x, str) else x for x in M]; M = [x for x in M if x.get("smiles") or x.get("名称")]; seen = {}
    for k, x in enumerate(M):
        if t == "ballstick": m = model3d(x)
        else:
            m = load({**{a: b for a, b in x.items() if a in ("smiles", "名称", "rotate", "flip")}, "abbr": []}, spec.get("core"))
            for a in m.GetAtoms(): a.SetAtomMapNum(0)
        B = Chem.MolToMolBlock(m); c = Chem.MolToSmiles(m)
        if c in seen: continue                                                        # 同一物质只导出一次
        n = re.sub(r"<[^>]*>|[\\/:*?\"<>|\s{}^_]+", "", str(x.get("label") or x.get("name") or x.get("名称") or k + 1).split("\n")[0]) or str(k + 1)
        p = f"{root}.mol" if len(M) == 1 else f"{root}-{n}.mol"
        if p in F: p = f"{root}-{n}-{k + 1}.mol"
        with open(p, "w", encoding="utf-8") as stream:
            stream.write(B)
        F.append(p)
        seen[c] = p
    if t == "ballstick": return F
    import importlib, tempfile                                                        # 缩写在 ChemDraw 中不能识别，按全部展开的结构重排一次再写
    from . import editable
    def full(v):
        if isinstance(v, dict): return {**{a: full(b) for a, b in v.items()}, **({"abbr": []} if v.get("smiles") or v.get("名称") else {})}
        if isinstance(v, list): return [full(x) if isinstance(x, (dict, list)) else x for x in v]
        return v
    p2 = full(plain); keep = len(guard.ISSUES), len(guard.NOTES)
    for k in ("rows", "mols"):
        if k in p2: p2[k] = [[{"smiles": x, "abbr": []} if isinstance(x, str) else x for x in r] if isinstance(r, list) else {"smiles": r, "abbr": []} if isinstance(r, str) else r for r in p2[k]]
    with tempfile.TemporaryDirectory() as d: (importlib.import_module("nbdraw.mechanism").draw_mechanism if t == "mechanism" else draw_scheme if t == "scheme" else draw_grid)(guard.wrap(p2), os.path.join(d, "a.png"))
    del guard.ISSUES[keep[0]:], guard.NOTES[keep[1]:]
    editable.write(Canvas.LAST, root + ".cdxml"); return [root + ".cdxml"] + F


def model3d(it):
    """带氢的三维模型（力场优化）。写 "mol": 文件.mol 时直接用文件里的三维坐标（orgchem.py conf 写出的构象、COD 或文献给的结构）。"""
    if it.get("mol"):
        f = it["mol"]
        if not os.path.isfile(f): raise ValueError(f"找不到三维结构文件 {f}")
        m = Chem.MolFromMolFile(f, removeHs=False)
        if m is None or m.GetNumConformers() == 0 or not m.GetConformer().Is3D(): raise ValueError(f"{f} 不是带三维坐标的 .mol 文件")
        verify(it, m); return m
    m = parse(smiles_of(it)); verify(it, m); m = Chem.AddHs(m) if it.get("hs", True) else m
    if AllChem.EmbedMolecule(m, randomSeed=it.get("seed", 7)) < 0: raise ValueError(f"无法生成三维构象：{smiles_of(it)}")
    try: AllChem.MMFFOptimizeMolecule(m)
    except Exception: pass
    return m


def draw_grid(spec, out):
    """type=structure：{"mols":[{smiles,label}...], "cols":4, "gap":30}；单个分子也用它。"""
    items = spec.get("mols") or [spec]
    cols = spec.get("cols", min(4, len(items)))
    gap, fs = spec.get("gap", 30), spec.get("fontsize", 10.5)
    cv = Canvas(); R = []
    for it in items:
        it = {"smiles": it} if isinstance(it, str) else it
        m = load(it, spec.get("core"))
        p = picture(m, it)
        R.append((it, p["a"], p["w"], p["h"], it, p))
    cw = max(max(r[2], text_size(r[0].get("label", ""), fs)[0]) for r in R) + gap
    y = 0
    for r0 in range(0, len(R), cols):
        row = R[r0:r0 + cols]; H = max(r[3] for r in row)
        for i, (it, a, w, h, m, p) in enumerate(row):
            put(cv, a, i * cw, y - H / 2, w, h, p)
            if it.get("label"):
                cv.text(i * cw, y - H - 8, it["label"], fs, va="top")
        y -= H + 8 + fs * 1.4 * (1 + max(str(it.get("label", "")).count("\n") for it, *_ in row)) + 12
    size = cv.save(out, spec.get("dpi", 400))
    return size, [dict(label=r[0].get("label"), **facts(r[4])) for r in R]


def draw_scheme(spec, out):
    """type=scheme：合成路线。
    rows: [[项, 项, ...], ...]；项为
      {"smiles":..,"label":"A","sub":"C_{8}H_{8}O"} 结构；{"box":"B","sub":"分子式"} 待推断的方框；{"text":"..."} 文字；{"plus":1}
      {"arrow":["上行1","上行2"],"below":["下行"],"rev":true(可逆),"len":最短长度} 箭头
    turns: [{"arrow":["上方试剂"],"below":["下方条件"]}, ...] 行与行之间的一步。默认像高考卷那样逐行从左往右读：
      这一步画在上一行末尾，下一行从左端的产物写起；写 "位置":"行首" 时画在下一行开头。
    排法="折返"（或 directions 里有 "rl"）时偶数行从右往左，行间画竖直箭头，right/left 写在竖箭头两侧。
    """
    cv = Canvas(); fs = spec.get("fontsize", 9.5); gap = spec.get("gap", 7); info = []
    rows, dirs = spec["rows"], list(spec.get("directions", []))
    turns = given = spec.get("turns", [])
    snake = spec.get("排法") == "折返" or "rl" in dirs
    if not snake: dirs = ["lr"] * len(rows)
    laid = []
    for r, row in enumerate(rows):
        its = []
        for it in row:
            it = {"smiles": it} if isinstance(it, str) else dict(it)
            if "smiles" in it or "名称" in it:
                m = load(it, spec.get("core")); p = picture(m, it)
                info.append(dict(label=it.get("label"), **facts(it)))
                co = str(it["系数"]) if it.get("系数") else ""; cw = text_size(co, fs + 1)[0] + 0.8 if co else 0      # 方程式中的化学计量数
                it.update(kind="mol", a=p["a"], w=p["w"] + cw, h=p["h"], pic=p, co=co, cw=cw)
            elif "box" in it:
                it.update(kind="box", w=it.get("w", 40), h=it.get("h", 34))
            elif "arrow" in it:
                L = it["arrow"] if isinstance(it["arrow"], list) else [it["arrow"]]
                B = it.get("below", []); B = B if isinstance(B, list) else [B]
                tw = max([text_size(s, fs)[0] for s in L + B if s] + [0])
                it.update(kind="arrow", L=[s for s in L if s], B=B, w=max(it.get("len", 44), tw + 14), h=0)
            else:
                t = "+" if "plus" in it else it["text"]
                w, h = text_size(t, fs + (3 if "plus" in it else 0))
                it.update(kind="text", t=t, w=w, h=h)
            its.append(it)
        laid.append(its)
    if not snake:           # 行间这一步改成横箭头，接在上一行末尾或下一行开头
        for r, t in enumerate(turns[:len(laid) - 1]):
            if not t: continue
            L = t.get("arrow", t.get("right", [])); B = t.get("below", t.get("left", []))
            L = [s for s in (L if isinstance(L, list) else [L]) if s]; B = [s for s in (B if isinstance(B, list) else [B]) if s]
            tw = max([text_size(s, fs)[0] for s in L + B] + [0])
            a = dict(kind="arrow", L=L, B=B, w=max(t.get("len", 44), tw + 14), h=0, rev=t.get("rev"))
            if t.get("位置") == "行首": laid[r + 1].insert(0, a)
            else: laid[r].append(a)
        turns = []

    def foot(it):   # 结构下方标签高度
        n = (1 if it.get("label") else 0) + (str(it.get("sub")).count("\n") + 1 if it.get("sub") else 0)
        return n * fs * 1.35 + (5 if n else 0)

    y, prev_end = 0, None
    for r, its in enumerate(laid):
        d = dirs[r] if r < len(dirs) else "lr"
        tot = sum(i["w"] for i in its) + gap * (len(its) - 1)
        up = max([i["h"] / 2 for i in its] + [len(i.get("L", [])) * fs * 1.35 + 3 for i in its])
        dn = max([i["h"] / 2 + foot(i) for i in its] + [len(i.get("B", [])) * fs * 1.35 + 3 for i in its])
        turn = turns[r - 1] if r and r - 1 < len(turns) else None
        if r:
            y -= (spec.get("turn_len", 34) if turn else spec.get("row_gap", 14))
        cy = y - up
        if r and turn and prev_end:       # 竖直箭头落在上一行末项正下方
            f = its[0]
            x = prev_end[0] - f["w"] / 2 if d == "lr" else prev_end[0] + f["w"] / 2
        else:
            x = 0 if d == "lr" else tot
        for it in its:
            w = it["w"]; cx = x + w / 2 if d == "lr" else x - w / 2
            if it["kind"] == "mol":
                cw = it["cw"]; put(cv, it["a"], cx + cw / 2, cy, w - cw, it["h"], it["pic"])
                if cw: cv.text(cx - w / 2 + (cw - 0.8) / 2, cy, it["co"], fs + 1)
            elif it["kind"] == "box":
                import matplotlib.pyplot as plt
                cv.patch(plt.Rectangle((cx - w / 2, cy - it["h"] / 2), w, it["h"], fill=False, lw=0.9, ls="--" if it.get("dashed", True) else "-"),
                         [(cx - w / 2, cy - it["h"] / 2), (cx + w / 2, cy + it["h"] / 2)])
                h2 = it["h"] / 2; cv.log.append(("line", [cx - w / 2, cx + w / 2, cx + w / 2, cx - w / 2, cx - w / 2], [cy - h2, cy - h2, cy + h2, cy + h2, cy - h2], it.get("dashed", True)))
                if it["box"]:
                    cv.text(cx, cy, it["box"], fs + 1)
            elif it["kind"] == "text":
                cv.text(cx, cy, it["t"], fs + (3 if "plus" in it else 0))
            else:
                a, b = (cx - w / 2, cy), (cx + w / 2, cy)
                if d == "rl":
                    a, b = b, a
                cv.arrow(a, b, dbl=bool(it.get("rev")))
                for k, s in enumerate(reversed(it["L"])):
                    cv.text(cx, cy + 3.5 + k * fs * 1.3, s, fs, va="bottom")
                for k, s in enumerate(it["B"]):
                    cv.text(cx, cy - 4 - k * fs * 1.3, s, fs, va="top")
            ty = cy - it["h"] / 2 - 5
            if it.get("label"):
                cv.text(cx, ty, f"<b>{it['label']}</b>", fs + 0.5, va="top"); ty -= fs * 1.35
            if it.get("sub"):
                cv.text(cx, ty, it["sub"], fs - 0.5, va="top")
            it["cx"], it["top"], it["bot"] = cx, cy + it["h"] / 2, cy - it["h"] / 2 - foot(it)
            x += (w + gap) if d == "lr" else -(w + gap)
        if r and turn and prev_end:
            p, q = (prev_end[0], prev_end[1] - 4), (its[0]["cx"], its[0]["top"] + 4)
            cv.arrow(p, q)
            for side in ("left", "right"):
                S = turn.get(side) or []
                S = S if isinstance(S, list) else [S]
                for k, s in enumerate(S):
                    cv.text(p[0] + (5 if side == "right" else -5), (p[1] + q[1]) / 2 + (len(S) / 2 - k - .5) * fs * 1.3, s, fs,
                            ha="left" if side == "right" else "right")
        prev_end = (its[-1]["cx"], its[-1]["bot"])
        y = cy - dn
    import orgchem
    return cv.save(out, spec.get("dpi", 400)), info + orgchem.route(rows, given)
