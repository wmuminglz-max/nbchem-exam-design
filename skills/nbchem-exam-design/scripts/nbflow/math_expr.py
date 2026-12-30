"""受限的行内数学语法。Word、浏览器与校验共用同一棵树，不运行 TeX 或外部程序。"""
from dataclasses import dataclass
from html import escape
import re

FONT = "Cambria Math"
SPACE = "\u2009"
UNITS = ("pm", "nm", "μm", "mm", "cm", "km", "m", "ng", "μg", "mg", "kg", "g",
         "ms", "s", "min", "h", "mmol", "μmol", "mol", "mL", "μL", "L", "dm",
         "Pa", "kPa", "MPa", "atm", "kJ", "J", "eV", "K", "℃", "Hz", "V", "A", "C", "W")
_UNIT = "(?:" + "|".join(sorted(UNITS, key=len, reverse=True)) + ")"
UNIT = re.compile(_UNIT + r"(?:[·/]" + _UNIT + r")*(?![a-zA-Z])")
NUMBER = r"(?:\d+(?:\.\d+)?|\.\d+)"
LETTER = r"[a-zA-Zα-ωΑ-Ω]"
OPERATORS = "=≈≠><≤≥+−±×÷·∝∶,，:;%‰∞→"
COMMANDS = dict(times="×", cdot="·", div="÷", approx="≈", le="≤", ge="≥",
                leq="≤", geq="≥", ne="≠", neq="≠", pm="±", to="→", infty="∞",
                propto="∝", **dict(zip(
                    "alpha beta gamma delta epsilon theta lambda mu nu pi rho sigma tau phi omega Delta".split(),
                    "αβγδεθλμνπρστφωΔ")))
ROMAN = {"lg", "ln", "log", "sin", "cos", "tan", "exp", "max", "min", "pH", "Δ"}


class FormulaError(ValueError):
    pass


@dataclass(frozen=True)
class Expr:
    kind: str
    value: str = ""
    parts: tuple = ()

    def width(self):
        """按公式各层的实际排列估宽。分子、分母只取较宽的一层。"""
        w = [p.width() for p in self.parts]
        if self.kind == "row": return sum(w)
        if self.kind == "f": return max(w) + .55
        if self.kind == "rad": return w[-1] + .95 + (w[0] * .4 if len(w) > 1 else 0.)
        if self.kind == "d": return w[0] + .95
        if self.kind in ("sSup", "sSub", "sSubSup"): return w[0] + .7 * max(w[1:])
        return sum(1 if ord(c) > 0x2E00 else .22 if c.isspace() else .8 if c in OPERATORS else .58
                   for c in self.value)


def row(parts):
    return Expr("row", parts=tuple(parts))


class Parser:
    def __init__(self, text):
        if len(text) > 4096:
            raise FormulaError("单个公式太长，请按推导步骤分行")
        self.text = text.replace(r"\left(", "(").replace(r"\right)", ")").translate(
            str.maketrans("＝＋－-／（）", "=+−−/()"))
        self.pos = 0

    def match(self, pattern):
        m = re.compile(pattern).match(self.text, self.pos)
        if m:
            self.pos = m.end()
            return m[0]
        return ""

    def error(self, why):
        raise FormulaError(f"公式“{self.text[:80]}”第 {self.pos+1} 字附近{why}")

    def group(self, depth, *, script=False, lower=False):
        self.match(r"\s+")
        if self.match(r"\{"): return self.parse("}", depth+1, lower)
        if script and (v := self.match(LETTER + r"|\d")):
            return Expr("var" if not lower and v.isalpha() else "plain", v)
        self.error("缺少一对花括号或有效参数")

    def atom(self, depth, lower, after_space):
        if value := self.match(NUMBER):
            return Expr("plain", value)
        if self.match(r"\("): return Expr("d", parts=(self.parse(")", depth+1, lower),))
        if self.match(r"\{"): return self.parse("}", depth+1, lower)
        if self.match(r"\\(?:d?frac)\b"):
            return Expr("f", parts=(self.group(depth), self.group(depth)))
        if self.match(r"\\sqrt\b|√"):
            degree = (self.parse("]", depth+1),) if self.match(r"\[") else ()
            return Expr("rad", parts=degree+(self.group(depth),))
        style = self.match(r"\\(?:mathrm|text|mathit|operatorname)\b")
        if style:
            word = self.match(r"\{[^{}\\\n]+\}")
            if not word or not word[1:-1].strip() or "√" in word:
                self.error("正斜体标记只接受文字，指数等结构放在标记外")
            return Expr("var" if style == r"\mathit" else "normal", word[1:-1])
        if cmd := self.match(r"\\[A-Za-z]+"):
            name = cmd[1:]
            if name in ROMAN: return Expr("normal", name)
            if name not in COMMANDS: self.error(f"不支持 {cmd}，请改用排版规范列出的写法")
            v = COMMANDS[name]
            return Expr("var" if v.isalpha() and v not in ROMAN and not lower else "plain", v)
        if v := self.match("[" + re.escape(OPERATORS) + "]"):
            return Expr("plain", v)
        unit = UNIT.match(self.text, self.pos)
        if unit and (after_space or len(unit[0]) > 1):
            self.pos = unit.end()
            return Expr("normal", unit[0])
        if v := self.match(r"(?:lg|ln|log|sin|cos|tan|exp|max|min|pH)(?![a-zA-Z])|Δ"):
            return Expr("normal", v)
        if v := self.match(LETTER):
            return Expr("normal" if lower else "var", v)
        self.error("有无法识别的符号，请显式写明根号、分数和指数范围")

    def parse(self, end="", depth=0, lower=False):
        if depth > 32: self.error("嵌套过深")
        out, numerator, start = [], None, 0

        def divide():
            nonlocal numerator
            if numerator is not None:
                if len(out) == start: self.error("缺少分母")
                out[start:] = [Expr("f", parts=(numerator, row(out[start:])))]
                numerator = None

        while self.pos < len(self.text):
            if self.match(r"(?:\s|\\[,; ])+"):
                if out and not out[-1].value.isspace() and UNIT.match(self.text, self.pos):
                    out.append(Expr("plain", SPACE))
                continue
            if end and self.text[self.pos] == end: break
            if self.match("/"):
                if numerator or len(out) == start:
                    self.error(r"斜杠范围不清，请用 \frac{分子}{分母}")
                numerator = row(out[start:])
                del out[start:]
                continue
            prev = out[-1] if out else None
            follows = prev and (prev.value.isspace() or prev.value[-1:].isdigit() or
                                prev.kind in ("rad", "sSup", "f"))
            obj = self.atom(depth, lower, prev and prev.value.isspace())
            if obj.value and obj.value in OPERATORS and obj.value not in "%‰∞":
                divide()
                start = len(out)+1
            elif obj.kind == "normal" and follows and not prev.value.isspace() and UNIT.fullmatch(obj.value):
                out.append(Expr("plain", SPACE))
            sub = sup = None
            while op := self.match(r"\s*[\^_]"):
                if op[-1] == "_":
                    if sub: self.error("同一基字有两个下标")
                    sub = self.group(depth, script=True, lower=True)
                else:
                    if sup: self.error("同一基字有两个指数")
                    sup = self.group(depth, script=True)
            if sub or sup:
                kind = "sSubSup" if sub and sup else "sSub" if sub else "sSup"
                obj = Expr(kind, parts=tuple(x for x in (obj, sub, sup) if x))
            out.append(obj)
        divide()
        if not out: self.error("缺少内容")
        if end:
            if not self.match(re.escape(end)): self.error(f"缺少 {end}")
        return row(out)


def parse(text):
    return Parser(text).parse()


def mathml(expr):
    """供离线浏览器排 PDF，禁用 HTML 注入，不依赖网络字体或远程脚本。"""
    def emit(obj):
        kind, text = obj.kind, escape(obj.value)
        if kind == "var": return '<mi mathvariant="italic">'+text+'</mi>'
        if kind == "normal": return '<mtext>'+text+'</mtext>'
        if kind == "plain":
            if obj.value.isspace(): return '<mspace width="0.17em"></mspace>'
            tag = "mo" if obj.value in OPERATORS else "mn"
            return f"<{tag}>{text}</{tag}>"
        kids = [emit(x) for x in obj.parts]
        if kind == "d": return "<mrow><mo>(</mo>"+kids[0]+"<mo>)</mo></mrow>"
        if kind == "rad":
            tag = "msqrt" if len(kids) == 1 else "mroot"
            kids.reverse()
        else:
            tag = {"row":"mrow", "f":"mfrac", "sSup":"msup", "sSub":"msub", "sSubSup":"msubsup"}[kind]
        return "<"+tag+">"+"".join(kids)+"</"+tag+">"
    return '<math xmlns="http://www.w3.org/1998/Math/MathML">'+emit(expr)+'</math>'


def omml(parent, expr, size, state):
    """行内 m:oMath，不把根号、除号或指数降为普通文本。"""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    def put(dst, name, **attrs):
        prefix = name.partition(":")[0]
        node = OxmlElement(name)
        for k, v in attrs.items():
            node.set(qn(prefix+":"+k), str(v))
        dst.append(node)
        return node

    def font(dst):
        pr = put(dst, "w:rPr")
        put(pr, "w:rFonts", ascii=FONT, hAnsi=FONT, cs=FONT, eastAsia="宋体")
        if state.get("b"): put(pr, "w:b")
        put(pr, "w:sz", val=round(2*size))

    def emit(dst, obj):
        k = obj.kind
        if k == "row":
            for c in obj.parts: emit(dst, c)
        elif k in ("plain", "normal", "var"):
            r = put(dst, "m:r")
            props = put(r, "m:rPr")
            if k == "normal": put(props, "m:nor")
            else: put(props, "m:sty", val=("i" if k == "var" else "p"))
            font(r)
            t = put(r, "m:t")
            t.text = obj.value
            if obj.value != obj.value.strip(): t.set(qn("xml:space"), "preserve")
        else:
            node = put(dst, "m:"+k)
            pr = put(node, "m:"+k+"Pr")
            if k == "rad": put(pr, "m:degHide", val=int(len(obj.parts) == 1))
            if k == "f": put(pr, "m:type", val="bar")
            if k == "sSubSup": put(pr, "m:alnScr", val=1)
            font(put(pr, "m:ctrlPr"))
            children = {"rad":("deg","e"), "f":("num","den"), "d":("e",),
                        "sSub":("e","sub"), "sSup":("e","sup"), "sSubSup":("e","sub","sup")}[k]
            parts = (None,)+obj.parts if k == "rad" and len(obj.parts) == 1 else obj.parts
            for tag, part in zip(children, parts):
                dest = put(node, "m:"+tag)
                if part: emit(dest, part)
    emit(put(parent, "m:oMath"), expr)


# 旧稿只收边界明确的短式。保留“打√”、单位、图路径、日期、化学式和条件。
EXPLICIT = re.compile(r"\$([^$\n]+)\$|\\\((.+?)\\\)")
ITALIC = rf"<i>{LETTER}</i>"
POWER = r"\^(?:\{[+−-]?\d+\}|\d)"
ROOT = rf"√\s*(?:{NUMBER}|[(（{{][\dA-Za-zα-ωΑ-Ω.+＋−×·^ /-]+[)）}}]|{ITALIC}|{LETTER})"
FACTOR = rf"(?:{ITALIC}|[a-zα-ω])"
RATIO = rf"(?:{NUMBER}|{FACTOR})\s*[/／]\s*(?:{NUMBER}|{FACTOR})"
POWER_BASE = rf"(?:{NUMBER}|{ITALIC}|[a-zα-ω])"
LEGACY = re.compile(
    rf"(?<![A-Za-z0-9_/\\.])(?:(?:{ITALIC}|[a-zα-ω]|[A-Z]{{2}})\s*[=＝≈]\s*)?"
    rf"(?:(?:{NUMBER})?{ROOT}(?:{FACTOR}(?:{POWER})?)?(?:\s*[/／]\s*(?:{NUMBER}|{FACTOR}))?"
    rf"|{RATIO}|{POWER_BASE}{POWER})"
    rf"(?P<unit>\s+{UNIT.pattern}(?![_^]))?(?![a-zA-Z0-9_/])")
BARE_ROOT = re.compile(r"√(?=\s*(?:[\[({（]\s*(?:\d|[a-zA-Zα-ωΑ-Ω])|\d|[a-zA-Zα-ωΑ-Ω]|<i>))")
IMAGE = re.compile(r"!\[((?:[^\[\]\n]|\[\d+\])*)\]\(([^)]+)\)(?:\{cm=([\d.]+)\})?")
PLACEHOLDER = r"\ue000(\d+)\ue001"
SKIP = re.compile(r"ce\{(?:[^{}]|\{[^}]*\})*\}|(?:https?://|www\.)[^\s，。；]+|[=→⇌]\[[^\]]*\][=→⇌]")


def tick(text,pos):
    return (not re.match(r"√\s*(?:\d|[（({]|<i>)",text[pos:])
            and bool(re.search(r"(?:打|画|填|勾|选|标|记|用|写|正确|对的|正误)\s*[“‘「『（(]?\s*$",text[:pos])))


def roots(text):
    return (m for m in BARE_ROOT.finditer(text) if not tick(text,m.start()))


def legacy(text):
    """标出可迁移的短式。单位里的斜杠、轴名和文件路径保持原意。"""
    for m in LEGACY.finditer(text):
        raw = m[0].removesuffix(m["unit"] or "")
        if "√" in raw and tick(text,m.start()+raw.index("√")): continue
        flat = re.sub(r"</?i>|\s", "", raw)
        if "/" in flat and re.search(r"(?:第|日期|题号|页码)[：:\s]*$",text[:m.start()]): continue
        if UNIT.fullmatch(flat) or re.fullmatch(r"[a-z]/[A-Z]", flat):
            continue
        if "/" in flat and not "√" in flat and not "<i>" in raw:
            a, b = flat.split("/", 1)
            if UNIT.fullmatch(b) and not a.isdigit(): continue
        yield m


def legacy_expr(raw, unit=None):
    # 原斜体标签界定变量的边界。√3<i>a</i> 的 a 永远在根线以外。
    def root(m):
        arg = m[0][1:].strip()
        if arg.startswith(("(", "（", "{")): arg = arg[1:-1]
        return r"\sqrt{" + arg + "}"
    if unit: raw=raw.removesuffix(unit)
    raw = re.sub(ROOT, root, raw)
    raw = re.sub(rf"<i>({LETTER})</i>", lambda m: r"\mathit{"+m[1]+"}", raw)
    expr=parse(raw)
    if unit: return row([expr,Expr("plain",SPACE),Expr("normal",unit.strip())])
    return expr


def protect(text, image):
    """暂存图片和数学，避免旧的 ce 展开、自动斜体和上下标分词拆开数学作用域。"""
    pieces = []

    def save(kind, obj):
        pieces.append((kind, obj))
        return "\ue000"+str(len(pieces)-1)+"\ue001"

    def formula(m): return save("math", parse(m[1] or m[2]))

    def convert(part):
        pos, out = 0, []
        for m in legacy(part):
            out.extend([part[pos:m.start()], save("math", legacy_expr(m[0],m["unit"]))])
            pos = m.end()
        out.append(part[pos:])
        return "".join(out)

    if "\ue000" in text or "\ue001" in text:
        raise FormulaError("原稿含排版器保留字符，请清除私用区标记")
    masked = image.sub(lambda m: save("img", m.groups()), text)
    masked = EXPLICIT.sub(formula, masked)
    if "$" in masked or re.search(r"\\(?:sqrt|d?frac|mathrm|mathit)\b|\\[()]", masked):
        raise FormulaError("公式标记不完整，请用一对 $ 包住数学式并核对花括号")
    pos, out = 0, []
    for m in SKIP.finditer(masked):
        out.extend([convert(masked[pos:m.start()]), m[0]])
        pos = m.end()
    out.append(convert(masked[pos:]))
    return "".join(out), pieces


def warnings(text):
    """对没有明示根号范围的旧稿给出可定位提示，正误标志不属于根式。"""
    for no, line in enumerate(text.splitlines(), 1):
        s = EXPLICIT.sub("", line)
        for m in roots(s):
            tail = s[m.end():].lstrip()
            if tail.startswith(("{", "(", "（")) or re.match(r"<i>.\s*</i>(?![+\-−a-zA-Z])", tail):
                continue
            if re.match(NUMBER+r"(?![\d.])(?=\s*(?:<i>|[，。；、≈＝=)）|」]|$))", tail):
                continue
            if re.match(NUMBER+r"\s+"+UNIT.pattern, tail): continue
            yield f"第 {no} 行有旧式“{s[m.start():m.start()+16]}”，请复核根号范围，用 $\\sqrt{{3}}a$ 或 $\\sqrt{{3a}}$ 明确。"


def has_math(s):
    return bool(EXPLICIT.search(s) or re.search(r"\\(?:sqrt|d?frac)\b",s)
                or next(roots(s),None) or next(legacy(s), None))
