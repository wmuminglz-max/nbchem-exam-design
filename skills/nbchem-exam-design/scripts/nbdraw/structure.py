"""有机结构式、结构式网格、合成路线（RDKit 键线式，统一键长，ACS 比例）。"""
import io, sys
import numpy as np
from PIL import Image
from .common import Canvas, text_size

try:
    from rdkit import Chem, RDLogger
    from rdkit.Chem import AllChem, Draw, rdDepictor, rdAbbreviations
    from rdkit.Chem.Draw import rdMolDraw2D
    RDLogger.DisableLog("rdApp.info")
except ImportError:
    sys.exit("缺少 RDKit：请运行  pip install rdkit")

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


def load(item, core=None):
    """item: SMILES 字符串或 {smiles, labels:{原子序号:文字}, abbr:bool, rotate:度, core:子结构, flip:bool}"""
    if isinstance(item, str):
        item = {"smiles": item}
    smi = item["smiles"]
    m = Chem.MolFromSmiles(smi)
    if m is None:
        raise ValueError(f"SMILES 无法解析（价态或语法错误）：{smi}")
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
    """画成透明边裁好的位图，返回 (RGB数组, 宽磅, 高磅)。"""
    item = item if isinstance(item, dict) else {}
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
    im = Image.open(io.BytesIO(d.GetDrawingText())).convert("RGB")
    if item.get("polymer"):
        im = _brackets(im, d, mm, item["polymer"])
    a = np.array(im)
    ys, xs = np.where(a.min(axis=2) < 250)
    if len(xs) == 0:                      # 如裸 C
        return a, a.shape[1] / PX, a.shape[0] / PX
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return a, a.shape[1] / PX, a.shape[0] / PX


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
    P.sort(); (xl, yl), (xr, yr) = P
    for x, y, s in ((xl, yl, 1), (xr, yr, -1)):
        g.line([(x + s * T, y - H), (x, y - H), (x, y + H), (x + s * T, y + H)], fill="black", width=lw, joint="curve")
    f = ImageFont.truetype(fm.findfont(fm.FontProperties(family=EN, style="italic")), int(9 * PX))
    g.text((xr + 2 * PX, yr + H - 5 * PX), n if isinstance(n, str) else "n", fill="black", font=f)
    return im


def put(cv, a, x, y, w, h):
    """以 (x, y) 为中心贴图。"""
    cv.ax.imshow(a, extent=(x - w / 2, x + w / 2, y - h / 2, y + h / 2), aspect="auto", zorder=4, interpolation="antialiased")
    cv.grow((x - w / 2, y - h / 2), (x + w / 2, y + h / 2))


def facts(item):
    """由原始 SMILES（未缩写）计算核对信息。"""
    m = Chem.MolFromSmiles(item if isinstance(item, str) else item["smiles"])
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


def draw_grid(spec, out):
    """type=structure：{"mols":[{smiles,label}...], "cols":4, "gap":30}；单个分子也用它。"""
    items = spec.get("mols") or [spec]
    cols = spec.get("cols", min(4, len(items)))
    gap, fs = spec.get("gap", 30), spec.get("fontsize", 10.5)
    cv = Canvas(); R = []
    for it in items:
        it = {"smiles": it} if isinstance(it, str) else it
        m = load(it, spec.get("core"))
        a, w, h = image(m, it)
        R.append((it, a, w, h, it))
    cw = max(max(r[2], text_size(r[0].get("label", ""), fs)[0]) for r in R) + gap
    y = 0
    for r0 in range(0, len(R), cols):
        row = R[r0:r0 + cols]; H = max(r[3] for r in row)
        for i, (it, a, w, h, m) in enumerate(row):
            put(cv, a, i * cw, y - H / 2, w, h)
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
    directions: ["lr","rl",...] 每行方向（书写顺序始终按反应先后）；turns: [{"right":["试剂"]}, null] 行间竖直箭头。
    """
    cv = Canvas(); fs = spec.get("fontsize", 9.5); gap = spec.get("gap", 7); info = []
    rows, dirs = spec["rows"], spec.get("directions", [])
    turns = spec.get("turns", [])
    laid = []
    for r, row in enumerate(rows):
        its = []
        for it in row:
            it = {"smiles": it} if isinstance(it, str) else dict(it)
            if "smiles" in it:
                m = load(it, spec.get("core")); a, w, h = image(m, it)
                info.append(dict(label=it.get("label"), **facts(it)))
                it.update(kind="mol", a=a, w=w, h=h)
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
            y -= (spec.get("turn_len", 34) if turn else 16)
        cy = y - up
        if r and turn and prev_end:       # 竖直箭头落在上一行末项正下方
            f = its[0]
            x = prev_end[0] - f["w"] / 2 if d == "lr" else prev_end[0] + f["w"] / 2
        else:
            x = 0 if d == "lr" else tot
        for it in its:
            w = it["w"]; cx = x + w / 2 if d == "lr" else x - w / 2
            if it["kind"] == "mol":
                put(cv, it["a"], cx, cy, w, it["h"])
            elif it["kind"] == "box":
                import matplotlib.pyplot as plt
                cv.patch(plt.Rectangle((cx - w / 2, cy - it["h"] / 2), w, it["h"], fill=False, lw=0.9, ls="--" if it.get("dashed", True) else "-"),
                         [(cx - w / 2, cy - it["h"] / 2), (cx + w / 2, cy + it["h"] / 2)])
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
    return cv.save(out, spec.get("dpi", 400)), info
