#!/usr/bin/env python3
"""教材与大学教材常数速查，多来源并列，存疑条目有提示。只用标准库，不联网。

  refdata.py Ksp AgCl            查一种物质；类别可写 Ka Kb pKa Ksp K稳 键能 燃烧热
  refdata.py Ka                  列出整类
  refdata.py E MnO4              查含某粒子的标准电极电势
  refdata.py cell "MnO4^-/Mn^2+" "Fe^3+/Fe^2+"     两电对比较，算 E° 与 K（298 K）
  refdata.py thermo CO2          查 ΔfH、ΔfG、S
  refdata.py rxn "N2(g)+3H2(g)=2NH3(g)" [--T 673]   由热力学表算 ΔH、ΔS、ΔG、K
  refdata.py find Cu             在全部表里找

化学式写法：SO4^2-、NH4^+、[Ag(NH3)2]^+；键写 C=O、N≡N、C-H。
这些数只作命题参考。写进题面时注明来源，同一题不混用来源；没有的数去查手册，不要估。"""
import argparse, csv, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chemcheck as cc

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'data')
R = 8.314462618e-3; F = 96.48533212
KINDS = {'ka': 'Ka', 'kb': 'Kb', 'pka': 'pKa', 'ksp': 'Ksp', 'k稳': 'K稳', '稳定常数': 'K稳', '键能': '键能', '键焓': '键能', '燃烧热': '燃烧热'}


def rows(f):
    with open(os.path.join(D, f), encoding='utf-8-sig', newline='') as h: return list(csv.DictReader(h))


def key(s):
    s = re.sub(r'</?su[bp]>', '', s) if '<sup>' not in s else re.sub(r'<sup>(.*?)</sup>', r'^\1', re.sub(r'</?sub>', '', s))
    s = re.sub(r"([⁰¹²³⁴⁵⁶⁷⁸⁹]*[⁺⁻])", r"^\1", s).translate(cc.SUB)
    return re.sub(r'\^(\d*)([+-])', r'^\1\2', s.replace('＝', '=').replace('—', '-').replace('•', '·').replace('[', '(').replace(']', ')').replace(' ', '')).replace('^1+', '^+').replace('^1-', '^-')


def core(s):          # 去掉最外层括号，[Ag(NH3)2]^+ 与 Ag(NH3)2^+ 视为相同
    k = key(s); m = re.fullmatch(r'\((.+)\)(\^\d*[+-])?', k)
    if m and m[1].count('(') == m[1].count(')') and not re.match(r'[^(]*\)', m[1]): k = m[1] + (m[2] or '')
    return k


def const(kind, name=None):
    L = [r for r in rows('constants.csv') if r['类别'] == kind]
    if name:
        k = core(name); x = [r for r in L if core(r['物质']) == k]
        if not x and kind == '键能': x = [r for r in L if key(r['物质']) == '-'.join(reversed(k.split('-')))]
        if not x and kind in ('Ka', 'Kb', 'pKa'):          # 三者互通
            x = [r for r in rows('constants.csv') if r['类别'] in ('Ka', 'Kb', 'pKa') and core(r['物质']) == k]
        if not x and kind == '燃烧热': x = [r for r in L if re.sub(r'\((g|l|s|石墨|金刚石)\)$', '', key(r['物质'])) == key(name)]
        if not x and kind == 'Ksp': x = [r for r in L if re.sub(r'\((α|β|γ|红)\)$', '', key(r['物质'])) == key(name)]
        L = x
    for r in L:
        v = float(r['数值']); ex = f"  pK = {-math.log10(v):.2f}" if r['类别'] in ('Ka', 'Kb', 'Ksp') else ''
        u = ' kJ/mol' if r['类别'] in ('键能', '燃烧热') else ''
        T = '' if r['类别'] in ('键能', '燃烧热') else f"  {r['温度/℃']} ℃"
        print(f"{r['类别']}  {r['物质']}{' ' + r['步骤'] if r['步骤'] else ''}  {r['数值']}{u}{ex}{T}  〔{r['来源']}〕" + (f"\n    ⚠ {r['备注']}" if r['备注'] else ''))
    g = {}
    for r in L: g.setdefault((r['类别'], r['物质'], r['步骤']), []).append(float(r['数值']))
    if name:
        for (c, s, st), v in g.items():
            if len(v) > 1 and (max(v) - min(v)) > 0.05 * abs(max(v, key=abs)): print(f'    ⚠ 两书取值不同（{min(v):g} 与 {max(v):g}），题面须给出所用数据')
    return bool(L)


def has(eq, sp):
    side = re.split(r'(?<!\^)(?<!\^\d)\+|=', key(eq)); k = key(sp)
    side = [re.sub(r'^\d+(?=[A-Z(])', '', s) for s in side]
    return any(core(s) == core(sp) or re.sub(r'\((aq|g|l|s)\)', '', s) == k or s.startswith(k) and not re.match(r'[a-z\d]', s[len(k):] or '^') for s in side)


def pot(name=None):
    L = [r for r in rows('potentials.csv') if not name or has(r['电极反应'], name)]
    for r in L: print(f"{float(r['E°/V']):+.3f} V  {r['电极反应'].replace('=', ' ⇌ ')}  〔{r['介质']}，{r['来源']}〕" + (f"\n    ⚠ {r['备注']}" if r['备注'] else ''))
    return bool(L)


def couple(s):
    a, _, b = s.partition('/'); L = []
    for r in rows('potentials.csv'):
        l, rr = r['电极反应'].split('=')
        if has(l, a) and has(rr, b): L.append(r)
    if not L: sys.exit(f'表中没有电对 {s}。用 refdata.py E 列出全部。')
    if len(L) > 1: print(f'{s} 有 {len(L)} 条，取第一条：' + '；'.join(x['电极反应'] for x in L))
    r = L[0]; n = int(re.search(r'(\d*)e\^-', r['电极反应'])[1] or 1); return r, float(r['E°/V']), n


def cell(a, b):
    x, y = couple(a), couple(b)
    if x[1] < y[1]: x, y = y, x
    n = x[2] * y[2] // math.gcd(x[2], y[2]); E = x[1] - y[1]
    print(f"氧化剂一方：{x[0]['电极反应']}  {x[1]:+.3f} V\n还原剂一方：{y[0]['电极反应']}  {y[1]:+.3f} V\nE° = {E:.3f} V，按转移 {n} 个电子计 ΔG° = {-n * F * E:.0f} kJ/mol，lg K = {n * E * F / (R * 298.15 * math.log(10)):.1f}")
    if x[0]['介质'] != y[0]['介质']: print('⚠ 两个电对分属酸性、碱性表，介质不同，不能直接相减。')
    print('只适用于标准态、298 K；说明方向和限度，不说明快慢。')


def thermo(name=None):
    st = re.search(r'\((aq|g|l|s)\)$', name or ''); k = core(re.sub(r'\((aq|g|l|s)\)$', '', name or ''))
    L = [r for r in rows('thermo.csv') if not name or core(r['物质']) == k and (not st or r['状态'] == st[1])]
    for r in L: print(f"{r['物质']}({r['状态']}){' ' + r['说明'] if r['说明'] else ''}  ΔfH {r['ΔfH/(kJ/mol)'] or '—'}  ΔfG {r['ΔfG/(kJ/mol)'] or '—'} kJ/mol  S {r['S/(J/mol/K)'] or '—'} J/(mol·K)  〔{r['原始出处（转引自普通化学原理第4版附录C.2）']}，转引自普通化学原理第4版附录C.2〕" + (f"\n    ⚠ {r['备注']}" if r['备注'] else ''))
    return bool(L)


def rxn(eq, T):
    eq = re.sub(r'⇌|→|⟶|==+', '=', eq).replace('＝', '=')
    if eq.count('=') != 1: sys.exit('方程式要有且只有一个等号')
    tab = rows('thermo.csv'); H = G = S = 0.0; warn = []; ok = True; bal = [{}, {}]; q = [0, 0]
    for i, side in enumerate(eq.split('=')):
        for t in re.split(r'(?<!\^)(?<!\^\d)\+', side.replace(' ', '')):
            m = re.match(r'(\d+/\d+|\d*\.?\d*)(.+?)\((aq|g|l|s)(?:,(.+?))?\)$', t)
            if not m: sys.exit(f'“{t}”要写明聚集状态，如 H2O(l)；离子写成 Na^+(aq)')
            c = eval_n(m[1]); f, st, nt = m[2], m[3], m[4]; at, z = cc.parse(f); q[i] += c * z
            for e, v in at.items(): bal[i][e] = bal[i].get(e, 0) + c * float(v)
            L = [r for r in tab if core(r['物质']) == core(f) and r['状态'] == st and (not nt or nt in r['说明'])]
            if not L: sys.exit(f'表中没有 {f}({st})。去查 CRC 手册或 NIST（lit.py nist），不要估。')
            if len(L) > 1: warn.append(f"{f}({st}) 有多条：{'、'.join(r['说明'] or '未注' for r in L)}，取“{L[0]['说明'] or '未注'}”；可写成 {f}({st},{L[1]['说明']}) 指定")
            r = L[0]; sg = 1 if i else -1
            if r['备注']: warn.append(f"{f}({st})：{r['备注']}")
            v = [r['ΔfH/(kJ/mol)'], r['ΔfG/(kJ/mol)'], r['S/(J/mol/K)']]
            if '' in v: sys.exit(f'{f}({st}) 数据不全')
            H += sg * c * float(v[0]); G += sg * c * float(v[1]); S += sg * c * float(v[2])
    if any(abs(bal[0].get(e, 0) - bal[1].get(e, 0)) > 1e-9 for e in {*bal[0], *bal[1]}) or abs(q[0] - q[1]) > 1e-9: sys.exit('方程式不守恒，先配平（chemcheck.py eq）')
    print(f'ΔH° = {H:+.1f} kJ/mol   ΔS° = {S:+.1f} J/(mol·K)   ΔG°(298 K) = {G:+.1f} kJ/mol')
    d = G - (H - 298.15 * S / 1000)
    if abs(d) > 2: warn.append(f'ΔG° 与 ΔH° − TΔS° 相差 {d:+.1f} kJ/mol，所用数据有不自洽的，逐条核对')
    lg = -G / (R * 298.15 * math.log(10)); print(f'lg K°(298 K) = {lg:.2f}')
    if abs(T - 298.15) > 1:
        g = H - T * S / 1000; print(f'{T:g} K 近似：ΔG° ≈ {g:+.1f} kJ/mol，lg K° ≈ {-g / (R * T * math.log(10)):.2f}（假定 ΔH°、ΔS° 不随温度变化，温差大时只看数量级）')
    if H * S > 0: print(f'ΔG° = 0 的温度约 {1000 * H / S:.0f} K（同一近似）')
    for w in dict.fromkeys(warn): print('⚠ ' + w)


def eval_n(s):
    if not s: return 1.0
    a, _, b = s.partition('/'); return float(a) / float(b or 1)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('kind'); p.add_argument('name', nargs='*'); p.add_argument('--T', type=float, default=298.15)
    a = p.parse_args(); k = a.kind.lower(); n = a.name[0] if a.name else None
    try:
        if k == 'rxn' and n: return rxn(n, a.T)
        if k == 'cell' and len(a.name) == 2: return cell(*a.name)
        if k in ('e', 'e°', '电极电势'): ok = pot(n)
        elif k == 'thermo': ok = thermo(n)
        elif k == 'find' and n:
            ok = False
            for c in ('Ka', 'Kb', 'pKa', 'Ksp', 'K稳', '键能', '燃烧热'):
                for r in rows('constants.csv'):
                    if r['类别'] == c and key(n) in key(r['物质']): print(f"{c}  {r['物质']} {r['步骤']} {r['数值']}  〔{r['来源']}〕"); ok = True
            for r in rows('potentials.csv'):
                if key(n) in key(r['电极反应']): print(f"E°  {r['电极反应']}  {r['E°/V']} V  〔{r['介质']}〕"); ok = True
            for r in rows('thermo.csv'):
                if key(n) in key(r['物质']): print(f"热力学  {r['物质']}({r['状态']}) {r['说明']}"); ok = True
        elif k in KINDS: ok = const(KINDS[k], n)
        else: p.error('类别应为 Ka Kb pKa Ksp K稳 键能 燃烧热 E thermo rxn cell find')
    except ValueError as e: sys.exit(str(e))
    if not ok: sys.exit(f'表中没有 {n}。去查手册或用 lit.py，不要凭记忆补。')


if __name__ == '__main__': main()
