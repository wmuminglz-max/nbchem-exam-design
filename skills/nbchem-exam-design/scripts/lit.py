#!/usr/bin/env python3
"""文献与化合物查证。只用标准库；不发送任何个人信息。

  lit.py search "chalcopyrite leaching kinetics" [-n 8] [--from 2015] [--journal Hydrometallurgy]
  lit.py doi 10.1021/acs.jchemed.6b00623 [更多 DOI] [--abstract]
  lit.py check 试题.docx            抽出文件里的全部 DOI 逐个核验（docx/md/txt/csv）
  lit.py compound aspirin [--safety] 查 PubChem：分子式、相对分子质量、SMILES、可选 GHS
  lit.py nist 75-19-4               查 NIST WebBook 的生成焓、熵（CAS 号或英文名）

IUPAC 术语定义（Gold Book，goldbook.iupac.org）设有人机验证，不能由脚本读取，请在浏览器里打开核对。

检索词用英文。search 只给线索，数据和结论要打开原文核对后才能写进题目。
退出码：0 正常；1 有核验不通过的条目；2 网络或参数问题。"""
import argparse, concurrent.futures as cf, html, json, re, sys, time
import urllib.error, urllib.parse, urllib.request, zipfile

UA = 'Mozilla/5.0 (compatible; chem-item-check/1.0)'
q = urllib.parse.quote


class Net(Exception):
    pass


def get(url, raw=False, tries=3):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=20) as r:
                b = r.read()
            return b.decode('utf-8', 'replace') if raw else json.loads(b)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code in (429, 500, 502, 503, 504) and k < tries - 1:
                time.sleep(1.5 * (k + 1)); continue
            raise Net(f'{urllib.parse.urlsplit(url).netloc} 返回 {e.code}')
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as e:
            if k < tries - 1:
                time.sleep(1); continue
            raise Net(f'连不上 {urllib.parse.urlsplit(url).netloc}（{e}）')


def clean(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', s or ''))).strip()


def year(m):
    for k in ('published-print', 'issued', 'published-online', 'published'):
        p = (m.get(k) or {}).get('date-parts') or [[None]]
        if p[0] and p[0][0]:
            return p[0][0]


def cite(m):
    a = m.get('author') or []
    who = ', '.join(clean(' '.join(filter(None, [x.get('given'), x.get('family') or x.get('name')]))) for x in a[:3]) + (' 等' if len(a) > 3 else '')
    j = clean((m.get('container-title') or [''])[0])
    v = m.get('volume') or ''
    if m.get('issue'): v += f"({m['issue']})"
    pg = m.get('page') or m.get('article-number') or ''
    return f"{who or '（无作者信息）'}. {clean((m.get('title') or ['（无题名）'])[0])}. {j or m.get('publisher', '')}, {year(m) or '年份不详'}{', ' + v if v else ''}{': ' + pg if pg else ''}."


def flags(m):
    out = []
    for u in m.get('updated-by') or []:
        t = u.get('type', '')
        out.append({'retraction': '【已撤稿】', 'correction': '【有更正】', 'erratum': '【有勘误】', 'expression_of_concern': '【编辑关注】'}.get(t, f'【{t}】'))
    if re.match(r'\s*(retracted|withdrawn)', clean((m.get('title') or [''])[0]), re.I): out.append('【已撤稿】')
    if m.get('type') == 'posted-content': out.append('【预印本，未经同行评议】')
    return ''.join(dict.fromkeys(out))


def search(a):
    p = {'query.bibliographic': a.words, 'rows': a.n * 2 if a.journal else a.n}
    f = []
    if a.since: f.append(f'from-pub-date:{a.since}')
    if not a.all: f.append('type:journal-article')
    if f: p['filter'] = ','.join(f)
    if a.journal: p['query.container-title'] = a.journal
    d = get('https://api.crossref.org/works?' + urllib.parse.urlencode(p))
    it = d['message']['items']
    if a.journal:
        it = [m for m in it if a.journal.lower() in clean((m.get('container-title') or [''])[0]).lower()] or it
    for i, m in enumerate(it[:a.n], 1):
        print(f"{i}. {flags(m)}{cite(m)}\n   https://doi.org/{m['DOI']}  被引 {m.get('is-referenced-by-count', 0)}")
    if not it: print('没有结果。换更通用的英文关键词，或去掉年份、期刊限制。')
    else: print('\n以上按相关度排列，只是线索。要用的条目再运行 lit.py doi <DOI> --abstract，并打开原文核对。')
    return 0


def one(doi):
    m = get('https://api.crossref.org/works/' + q(doi, safe='/'))
    if m: return m['message'], None
    r = get('https://doi.org/api/handles/' + q(doi, safe='/'))   # 中文期刊多在其他登记机构
    if r and r.get('responseCode') == 1:
        u = next((v['data']['value'] for v in r.get('values', []) if v.get('type') == 'URL'), '')
        return None, u or '已登记'
    return None, None


def verify(dois, abstract=False, ctx=None):
    bad = 0
    with cf.ThreadPoolExecutor(4) as ex:
        fs = {d: ex.submit(one, d) for d in dois}
    for d in dois:
        try: m, u = fs[d].result()
        except Net as e: print(f'？ {d}  {e}，未能核验'); bad += 1; continue
        if m:
            fl = flags(m); print(f"{'×' if '撤稿' in fl else '√'} {d}  {fl}{cite(m)}")
            if '撤稿' in fl: bad += 1
            if ctx:
                c = ctx.get(d, ''); y = year(m); ys = re.findall(r'(?<!\d)(?:19|20)\d\d(?!\d)', c.replace(d, ''))
                if ys and y and all(abs(int(x) - y) > 1 for x in ys): print(f'   注意：文中写的年份 {"、".join(dict.fromkeys(ys))} 与登记年份 {y} 不符')
                w = {x for x in re.findall(r'[a-z]{5,}', clean((m.get('title') or [''])[0]).lower())}
                if re.search(r'[A-Za-z]{5,}(\s+[A-Za-z]{3,}){4}', c.replace(d, '')) and w and not any(x in c.lower() for x in w): print('   注意：文中题名与登记题名对不上，请核对')
            if abstract: print('   摘要：' + (clean(m.get('abstract')) or '登记信息中没有摘要，请打开 https://doi.org/' + d))
        elif u: print(f'√ {d}  DOI 有效，不在 Crossref 登记，题录须在此核对：{u}')
        else: print(f'× {d}  查无此 DOI'); bad += 1
    return 1 if bad else 0


DOI = re.compile(r'10\.\d{4,9}/[^\s"<>，。；、（）【】”’]+')


def trim(d):
    d = d.rstrip('.,;:]}*_')
    while d.endswith(')') and d.count('(') < d.count(')'): d = d[:-1].rstrip('.,;:')
    return d


def check(a):
    if a.file.lower().endswith('.docx'):
        z = zipfile.ZipFile(a.file); x = ''
        for n in z.namelist():
            if re.match(r'word/(document|footnotes|endnotes|header\d*|footer\d*|_rels/document\.xml)', n): x += re.sub(r'</w:p>', '\n', z.read(n).decode('utf-8', 'replace'))
        t = html.unescape(re.sub(r'<(?!Relationship)[^>]+>', '', x))
    elif a.file.lower().endswith('.pdf'):
        print('PDF 请先用 readdoc.py 转成文本再核验。'); return 2
    else: t = open(a.file, encoding='utf-8', errors='replace').read()
    ctx = {}
    for ln in t.split('\n'):
        for m in DOI.finditer(ln): ctx.setdefault(trim(m[0]), ln)
    if not ctx: print('文件里没有 DOI。注明出处的文献没有 DOI 时，要另行人工核对。'); return 0
    print(f'共 {len(ctx)} 个 DOI'); return verify(list(ctx), ctx=ctx)


def compound(a):
    b = 'https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/'
    P = '/property/Title,IUPACName,MolecularFormula,MolecularWeight,SMILES,InChIKey,Charge/JSON'
    d = get(b + 'name/' + q(a.name, safe='') + P)
    if d is None: print('PubChem 没有查到。改用英文名、CAS 号；同一俗名对应多种物质时以 CAS 号为准。'); return 1
    L = d['PropertyTable']['Properties']
    if len(L) > 1: print(f'该名称对应 {len(L)} 条记录，请确认是哪一种。')
    for x in L[:3]:
        print(f"{x.get('Title')}  CID {x['CID']}\n  分子式 {x.get('MolecularFormula')}  相对分子质量 {x.get('MolecularWeight')}  电荷 {x.get('Charge', 0)}\n  系统命名 {x.get('IUPACName', '—')}\n  SMILES {x.get('SMILES', '—')}\n  https://pubchem.ncbi.nlm.nih.gov/compound/{x['CID']}")
    if a.safety:
        g = get(f"https://pubchem.ncbi.nlm.nih.gov/rest/pug_view/data/compound/{L[0]['CID']}/JSON?heading=GHS+Classification")
        H = {}
        for h in re.findall(r'"String":\s*"(H\d{3}[^"]*)"', json.dumps(g or {}, ensure_ascii=False)):
            c = re.match(r'(H\d{3}\w*)\s*(?:\(([\d.]+)%\))?:?\s*([^\[]*)', h)
            if not c[2] or float(c[2]) >= 50: H.setdefault(c[1], c[3].strip())
        print('  GHS（半数以上申报者采用的危险说明）：' + ('；'.join(f'{k} {v}' for k, v in sorted(H.items())) if H else '无记录'))
    print('  相对分子质量按现行原子量计算，与教材所给取值可能有小差别。')
    return 0


def nist(a):
    k = 'ID=C' + a.name.replace('-', '') if re.fullmatch(r'\d+-\d\d-\d', a.name) else 'Name=' + urllib.parse.quote_plus(a.name)
    u = 'https://webbook.nist.gov/cgi/cbook.cgi?' + k + '&Units=SI&Mask=7'
    t = get(u, raw=True) or ''
    ti = re.search(r'<title>(.*?)</title>', t, re.S); ti = clean(ti[1]) if ti else ''
    if not t or 'Not Found' in ti: print('NIST WebBook 没有该物质。'); return 1
    print(ti, '\n ', u); n = 0
    for r in re.findall(r'<tr[^>]*>(.*?)</tr>', t, re.S):
        c = [clean(x) for x in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', r, re.S)]
        if len(c) >= 3 and re.match(r'(Δf\s*H|S)°', c[0]) and re.search(r'\d', c[1]):
            print('  ' + '  '.join(c[:5])); n += 1
    if not n: print('  该页没有生成焓或熵数据（无机固体常缺），请打开页面或查 CRC 手册。')
    else: print('  同一物理量有多个值时，优先取注明 Review 或 AVG 的评估值。')
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest='c', required=True)
    x = s.add_parser('search'); x.add_argument('words'); x.add_argument('-n', type=int, default=8); x.add_argument('--from', dest='since', type=int); x.add_argument('--journal'); x.add_argument('--all', action='store_true', help='包括图书、会议、预印本'); x.set_defaults(f=search)
    x = s.add_parser('doi'); x.add_argument('dois', nargs='+'); x.add_argument('--abstract', action='store_true')
    x.set_defaults(f=lambda a: verify([trim(re.sub(r'^(https?://(dx\.)?doi\.org/|doi:\s*)', '', d, flags=re.I)) for d in a.dois], a.abstract))
    x = s.add_parser('check'); x.add_argument('file'); x.set_defaults(f=check)
    x = s.add_parser('compound'); x.add_argument('name'); x.add_argument('--safety', action='store_true'); x.set_defaults(f=compound)
    x = s.add_parser('nist'); x.add_argument('name'); x.set_defaults(f=nist)
    a = p.parse_args()
    try: sys.exit(a.f(a))
    except Net as e: print(f'{e}。\n联网核验未完成，相关事实在命题档案里标为“未核”，不要凭记忆补。'); sys.exit(2)
    except FileNotFoundError as e: print(f'找不到文件：{e.filename}'); sys.exit(2)


if __name__ == '__main__':
    main()
