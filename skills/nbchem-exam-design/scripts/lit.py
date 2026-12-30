#!/usr/bin/env python3
"""文献与化合物查证。联网只提交检索词或公开标识，文件留在本机。设 NBCHEM_OFFLINE=1 禁止联网。

  lit.py search "chalcopyrite leaching kinetics" [-n 8] [--from 2015] [--journal Hydrometallurgy]
  lit.py doi 10.1021/acs.jchemed.6b00623 [更多 DOI] [--abstract]
  lit.py check 试题.docx [--extract]   提取 DOI 并核题录（docx/pdf/md/txt/csv）。--extract 只在本机提取
  lit.py status                      查看离线模式、可用数据源与 OpenAlex 配置，不联网
  lit.py compound aspirin [--safety] 查 PubChem：分子式、相对分子质量、SMILES、可选 GHS（英文名、CAS 号或 SMILES）
  lit.py props ethanol [--only 沸点 熔点]   PubChem 收录的实验性质：熔点、沸点、密度、溶解度、pKa 等，逐条带数据来源
  lit.py formula C8H8O2 [-n 30]      PubChem 中同一分子式的已收录物质（核对同分异构体有没有漏、有没有怪结构）
  lit.py similar "CC(=O)Oc1ccccc1C(=O)O" [--sub]   相似结构或含此子结构的已收录物质
  lit.py nist 75-19-4               查 NIST WebBook 的生成焓、熵（CAS 号或英文名）
  lit.py oa "aluminum air battery anode" [--from 2019] [--abstract]   OpenAlex 检索开放获取线索，须另开原文
  lit.py cites 10.1021/ed8001286    这篇文献之后谁引用了它：后续研究、更正与评论
  lit.py cod TiO2 | rutile          晶体学开放数据库（COD）检索晶胞；--get 编号 -o 文件.cif 下载，交给 draw.py 的 crystal 画图

PubChem、OpenAlex 的用法参考并改写自 Google DeepMind Science Skills（Apache-2.0）中 pubchem_database 与 literature_search_openalex 两项，
文献查询不要求预先配置密钥。OpenAlex 限流时可设置 OPENALEX_API_KEY。COD 数据为公有领域。见 assets/licenses/NOTICE.md。

IUPAC 术语定义（Gold Book，goldbook.iupac.org）设有人机验证，不能由脚本读取，请在浏览器里打开核对。

检索词用英文。search 只给线索，数据和结论要打开原文核对后才能写进题目。
退出码：0 正常；1 有核验不通过的条目；2 网络或参数问题。"""
import argparse, concurrent.futures as cf, html, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nbenv
import urllib.error, urllib.parse, urllib.request, zipfile

UA = 'Mozilla/5.0 (compatible; chem-item-check/1.0)'
q = urllib.parse.quote


class Net(Exception):
    pass


def offline():
    # 关闭版本提醒与禁止文献查询是两个独立设置。
    return os.getenv("NBCHEM_OFFLINE", "").strip().lower() in ("1", "on", "true", "yes")


def online():
    if offline():
        raise Net("当前为离线模式，未发出请求。可用 check 文件 --extract 提取 DOI，或先读本地文献")


def status(a):
    print("本地文献读取和 DOI 提取可用。PDF 文字层需 PyMuPDF。")
    print("联网查询已关闭（NBCHEM_OFFLINE）" if offline() else "允许按需查询 Crossref、DOI 与 OpenAlex。尚未测试网络。")
    print("OpenAlex 密钥已配置" if os.getenv("OPENALEX_API_KEY", "").strip() else "OpenAlex 使用匿名额度，可能限流。")
    return 0


def get(url, raw=False, tries=3):
    online()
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
        except (OSError, json.JSONDecodeError) as e:
            if k < tries - 1:
                time.sleep(1.5 * (k + 1)); continue
            raise Net(f'{urllib.parse.urlsplit(url).netloc} 连接或响应异常（{type(e).__name__}）')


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
        out.append({'retraction': '【已撤稿】', 'withdrawal': '【已撤稿】', 'correction': '【有更正】', 'erratum': '【有勘误】', 'expression_of_concern': '【编辑关注】'}.get(t.replace('-', '_'), f'【{t}】'))
    if re.match(r'\s*(retracted|withdrawn)\s*[:：\[\-–—]', clean((m.get('title') or [''])[0]), re.I): out.append('【已撤稿】')
    if m.get("update-to"): out.append("【更新通知，核对原文】")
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
    if not d or not isinstance(d.get('message',{}).get('items'),list): raise Net('Crossref 未返回检索记录，无法核实')
    it = d['message']['items']
    if a.journal:
        it = [m for m in it if a.journal.lower() in clean((m.get('container-title') or [''])[0]).lower()]
    for i, m in enumerate(it[:a.n], 1):
        print(f"{i}. {flags(m)}{cite(m)}\n   https://doi.org/{m['DOI']}  被引 {m.get('is-referenced-by-count', 0)}")
    if not it: print('没有结果。换更通用的英文关键词，或去掉年份、期刊限制。')
    else: print('\n以上按相关度排列，只是线索。要用的条目再运行 lit.py doi <DOI> --abstract，并打开原文核对。')
    return 0


def one(doi):
    m = get('https://api.crossref.org/works/' + q(doi, safe='/'))
    if m is not None:
        data=m.get("message") if isinstance(m,dict) else None
        if not isinstance(data,dict) or not data.get("DOI") or data["DOI"].casefold()!=doi.casefold():
            raise Net("Crossref 返回的标识与请求不一致，需到出版页核对")
        return data, None
    r = get('https://doi.org/api/handles/' + q(doi, safe='/'))   # 中文期刊多在其他登记机构
    if r and r.get('responseCode') == 1:
        u = next((v['data']['value'] for v in r.get('values', []) if v.get('type') == 'URL'), '')
        return None, u or '已登记'
    if r is not None and r.get("responseCode") != 100: raise Net("DOI 登记服务响应异常")
    return None, None


DOI = re.compile(r'(?<![0-9])10\.\d{4,9}/[^\s"<>，。；、（）【】“”‘’：！？《》\u4e00-\u9fff]+',re.I)


def trim(d):
    d = d.rstrip('.,;:]}*_')
    while d.endswith(')') and d.count('(') < d.count(')'): d = d[:-1].rstrip('.,;:')
    return d


def normalize(value):
    d=re.sub(r"^doi\s*[:：]\s*", "", value.strip(), flags=re.I)
    if re.match(r"^(?:https?://)?(?:dx\.)?doi\.org/",d,re.I):
        d=urllib.parse.unquote(re.split(r"[?#]",re.sub(r"^(?:https?://)?(?:dx\.)?doi\.org/","",d,flags=re.I),maxsplit=1)[0])
    return trim(d)


def identifiers(text):
    """仅本机解析。保留首次出现的段落供题名和年份比对，大小写不同的同一 DOI 只查一次。"""
    found={}
    for line in text.splitlines():
        line=line.replace("\u200b","").replace("\xad","")
        for m in DOI.finditer(line):
            value=m[0]
            if re.search(r"(?:dx\.)?doi\.org/$",line[:m.start()],re.I):
                value="https://doi.org/"+value
            d=normalize(value)
            if DOI.fullmatch(d): found.setdefault(d.casefold(), (d,line))
    return {d:line for d,line in found.values()}


def lookup(d, want_abstract=False):
    """返回可供命题流程读取的题录状态。这里从不声称读过原文。"""
    d=normalize(d)
    record={"DOI":d,"状态":"未核","题录":"","提示":"","摘要":"","摘要来源":""}
    if not DOI.fullmatch(d):
        record.update(状态="格式有误",提示="请给出完整 DOI")
        return record
    try:
        m,u=one(d)
        if not m:
            if u: record.update(状态="仅登记",提示="DOI 有登记，尚无匹配题录",链接=u)
            else: record.update(状态="未查到",提示="Crossref 和 DOI 登记服务均未找到该标识")
            return record
        marker=flags(m)
        state="已撤稿" if "已撤稿" in marker else "需复核" if marker else "题录匹配"
        record.update(状态=state,题录=cite(m),题名=clean((m.get("title") or [""])[0]),年份=year(m),提示=marker)
        if not record["题名"] and state=="题录匹配": record.update(状态="仅登记",提示="题名缺失，请核对出版页")
        if want_abstract and state!="已撤稿":
            ab=clean(m.get("abstract"))
            if ab:
                record.update(摘要=ab,摘要来源="Crossref")
            else:
                try:
                    w=oa_get("https://api.openalex.org/works/doi:"+q(d,safe="/"))
                    if w and w.get("doi") and normalize(w["doi"]).casefold()!=d.casefold():
                        raise Net("OpenAlex 返回了其他论文")
                    if w and w.get("is_retracted"):
                        record.update(状态="已撤稿",提示=marker+"【OpenAlex 已撤稿】")
                    elif w and abstract(w):
                        record.update(摘要=abstract(w),摘要来源="OpenAlex")
                except Net as e:
                    record["摘要提示"]=str(e)
    except (Net,ValueError,TypeError,KeyError,AttributeError,IndexError) as e:
        record.update(状态="未核",提示=str(e) if isinstance(e,Net) else "题录数据不完整，请核对出版页")
    return record


def verify(dois, abstract=False, ctx=None, as_json=False):
    unique={}
    for value in dois:
        d=normalize(value)
        unique.setdefault(d.casefold(),d)
    with cf.ThreadPoolExecutor(4) as ex:
        results=list(ex.map(lambda d: lookup(d,abstract),unique.values()))
    rc=0
    for item in results:
        d=item["DOI"]; state=item["状态"]
        if state=="未核" or item.get("摘要提示"): rc=2
        elif state in ("已撤稿","格式有误","未查到"): rc=max(rc,1)
        if ctx and item.get("题名"):
            c=ctx.get(d,"").replace(d,""); y=item["年份"]
            ys=re.findall(r"(?<!\d)(?:19|20)\d\d(?!\d)",c)
            if ys and y and all(abs(int(x)-int(y))>1 for x in ys):
                item["提示"]+=f' 文中年份 {"、".join(dict.fromkeys(ys))} 与登记年份 {y} 不符。'
            words=set(re.findall(r'[a-z]{5,}',item["题名"].lower()))
            if re.search(r'[A-Za-z]{5,}(\s+[A-Za-z]{3,}){4}',c) and words and not any(x in c.lower() for x in words):
                item["提示"]+=" 文中题名与登记题名对不上，请核对。"
        if as_json: continue
        print(f'{d}  {state}  {item["题录"]} {item["提示"]} {item.get("链接","")}'.strip())
        if abstract and state in ("题录匹配","需复核","仅登记"):
            if item["摘要"]: print(f'   摘要（{item["摘要来源"]}）  {item["摘要"]}')
            else: print('   '+item.get("摘要提示","登记记录无摘要")+"。请打开 https://doi.org/"+d+" 核对正文。")
    if as_json: print(json.dumps(results,ensure_ascii=False,indent=2))
    elif results: print("上述结果仅核对题录。引用实验条件、图表和结论前请定位原文。")
    return rc


def check(a):
    file=str(a.file)
    if file.lower().endswith(".docx"):
        import xml.etree.ElementTree as ET
        chunks=[]
        with zipfile.ZipFile(file) as z:
            for n in z.namelist():
                if re.fullmatch(r'word/(document|footnotes|endnotes|header\d*|footer\d*)\.xml',n):
                    root=ET.fromstring(z.read(n))
                    for p in root.iter():
                        if p.tag.endswith("}p"): chunks.append("".join(p.itertext()))
                elif re.fullmatch(r'word/_rels/(document|footnotes|endnotes|header\d*|footer\d*)\.xml\.rels',n):
                    chunks.extend(el.get("Target","") for el in ET.fromstring(z.read(n)) if el.get("Type","").endswith("/hyperlink"))
        t="\n".join(chunks)
    elif file.lower().endswith('.pdf'):
        from readdoc import read
        t=re.sub(r'=== 第\d+页 ===','',read(file))
        if not t.strip(): print("PDF 没有可读取的文字层，须逐页查看或先识别文字。"); return 2
    elif file.lower().endswith((".txt",".md",".csv",".ris",".bib")):
        with open(file,encoding='utf-8-sig',errors='replace') as f: t=f.read()
    else:
        print("请提供 PDF、DOCX、TXT、MD、CSV、RIS 或 BIB 文件。"); return 2
    ctx=identifiers(t)
    if not ctx:
        print('没有提取到 DOI。无标识或扫描件需另核原文。'); return 0
    print(f'共 {len(ctx)} 个 DOI')
    if getattr(a,"extract",False):
        print("\n".join(ctx)); print("仅本地提取，未联网核对。"); return 0
    return verify(list(ctx),ctx=ctx)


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


PUG = 'https://pubchem.ncbi.nlm.nih.gov/rest/pug/'
VIEW = 'https://pubchem.ncbi.nlm.nih.gov/rest/pug_view/data/compound/'


def cid_of(x):
    """英文名、CAS 号或 SMILES → PubChem CID；查不到返回 None。"""
    smi = re.fullmatch(r'[A-Za-z0-9@+\-\[\]\(\)=#$%/\\.:*]+', x) and not re.search(r'[a-z]{3,}', x) and not re.fullmatch(r'\d+-\d+-\d', x)
    by = lambda k: get(PUG + ('compound/smiles/cids/JSON?smiles=' + q(x, safe='') if k else 'compound/name/' + q(x, safe='') + '/cids/JSON'))
    d = by(True) if smi else by(False)                      # 像 SMILES 的先按 SMILES 查：名称库里有叫 “CCO” 的条目，不是乙醇
    if d is None or not d.get('IdentifierList', {}).get('CID', [0])[0]: d = by(not smi)
    try: return d['IdentifierList']['CID'][0]
    except (TypeError, KeyError, IndexError): return None


def walk(rec):
    """PUG-View 记录 → [(小标题, 文字, 来源)]。"""
    src = {r['ReferenceNumber']: r.get('SourceName', '') for r in rec.get('Reference', [])}; out = []
    def go(sec):
        for x in sec.get('Section', []): go(x)
        for i in sec.get('Information', []):
            v = i.get('Value', {}); t = ' '.join(y.get('String', '') for y in v.get('StringWithMarkup', [])) or ' '.join(f"{n:g}" for n in v.get('Number', [])) + (' ' + v.get('Unit', '') if v.get('Unit') else '')
            if t.strip(): out.append((sec.get('TOCHeading', ''), t.strip(), src.get(i.get('ReferenceNumber'), '')))
    go(rec); return out


ZH = {'Physical Description': '物理状态', 'Color/Form': '颜色与状态', 'Odor': '气味', 'Boiling Point': '沸点', 'Melting Point': '熔点', 'Flash Point': '闪点', 'Solubility': '溶解度', 'Density': '密度',
      'Vapor Density': '蒸气密度', 'Vapor Pressure': '蒸气压', 'LogP': '辛醇-水分配系数', 'Decomposition': '分解', 'Dissociation Constants': '解离常数（pKa）', 'Refractive Index': '折射率', 'pH': 'pH',
      'Heat of Combustion': '燃烧热', 'Heat of Vaporization': '汽化热', 'Surface Tension': '表面张力', 'Viscosity': '黏度', 'Stability/Shelf Life': '稳定性', 'Autoignition Temperature': '自燃温度', 'Corrosivity': '腐蚀性', 'Other Experimental Properties': '其他'}


def props_of(x, only=None):
    c = cid_of(x)
    if c is None: return None, []
    d = get(VIEW + f'{c}/JSON?heading=Experimental+Properties')
    R = walk(d['Record']) if d else []
    if only: R = [r for r in R if ZH.get(r[0], r[0]) in only or r[0] in only]
    return c, R


def celsius(t):
    """从一条文字中取出摄氏度数值（°F、K 换算）。区间取两端平均。"""
    t = t.replace('−', '-').replace('–', '-'); V = []
    for a, b, u in re.findall(r'(-?\d+(?:\.\d+)?)(?:\s*(?:-|to)\s*(-?\d+(?:\.\d+)?))?\s*°?\s*(°C|deg C|°F|deg F|K)\b', t.replace('° C', '°C').replace('° F', '°F')):
        v = (float(a) + float(b)) / 2 if b else float(a); u = u.replace('deg ', '°')
        V.append(v if u == '°C' else (v - 32) / 1.8 if u == '°F' else v - 273.15)
    return V


def props(a):
    c, R = props_of(a.name, a.only)
    if c is None: print('PubChem 没有查到。英文名、CAS 号、SMILES 都可以试；同名多物时以 CAS 号为准。'); return 1
    print(f'PubChem CID {c}  https://pubchem.ncbi.nlm.nih.gov/compound/{c}#section=Experimental-Properties')
    if not R: print('  没有实验性质记录（或筛选后为空）。'); return 0
    G = {}
    for h, t, s in R: G.setdefault(h, []).append((t, s))
    for h, L in G.items():
        print(f'  【{ZH.get(h, h)}】')
        for t, s in L[:a.n]: print(f'    {t[:150]}　——{s}')
        if len(L) > a.n: print(f'    （另有 {len(L) - a.n} 条，用 -n 显示）')
    print('  同一性质各来源常不一致：写进题面时取教材数据；教材没有的，取一个来源并注明，不要混用。')
    return 0


def isomers(cnt):
    """元素计数 → PubChem 同分子式物质 [{'CID','SMILES','Title'}]。"""
    f = ''.join(f"{e}{cnt[e] if cnt[e] != 1 else ''}" for e in ['C', 'H'] + sorted(set(cnt) - {'C', 'H'}) if cnt.get(e))
    d = get(PUG + f'compound/fastformula/{f}/property/SMILES,Title/JSON?MaxRecords=20000')
    return d['PropertyTable']['Properties'] if d else []


def formula(a):
    from collections import Counter
    m = re.findall(r'([A-Z][a-z]?)(\d*)', a.fm); cnt = Counter()
    for e, n in m: cnt[e] += int(n or 1)
    L = isomers(cnt); print(f'PubChem 中分子式为 {a.fm} 的物质 {len(L)} 条（含离子对、同位素、混合物条目；按 CID 排序，CID 小的多为常见物质）')
    for x in sorted(L, key=lambda x: x['CID'])[:a.n]: print(f"  CID {x['CID']:<10} {x.get('Title', '')[:40]:<40} {x['SMILES']}")
    print('  只作对照：要列全中学范围的同分异构体，用 orgchem.py isomers。'); return 0


def similar(a):
    k = 'fastsubstructure' if a.sub else 'fastsimilarity_2d'
    d = get(PUG + f'compound/{k}/smiles/property/SMILES,Title,MolecularFormula/JSON?smiles={q(a.smiles, safe="")}&MaxRecords={a.n}' + ('' if a.sub else f'&Threshold={a.t}'))
    L = d['PropertyTable']['Properties'] if d else []
    print(f"{'含该子结构' if a.sub else f'相似度不低于 {a.t}% '}的已收录物质 {len(L)} 条（最多 {a.n} 条）")
    for x in L: print(f"  CID {x['CID']:<10} {x.get('MolecularFormula', ''):<12} {x.get('Title', '')[:36]:<36} {x['SMILES']}")
    return 0


def opsin(name):
    """英文系统名 → {'smiles','inchikey'}；读不懂返回 None。OPSIN 由欧洲生物信息研究所提供。"""
    name = re.sub(r'[‐‑‒–—]', '-', name).replace('′', "'").replace('α', 'alpha').replace('β', 'beta').replace('γ', 'gamma').strip()
    d = get('https://www.ebi.ac.uk/opsin/ws/' + q(name, safe='') + '.json')
    if not d or d.get('status') != 'SUCCESS': return None
    return {'smiles': d.get('smiles'), 'inchikey': d.get('stdinchikey')}


def oa_get(url):
    """OpenAlex 临时不可用时最多重试一次。过长的等待由调用方决定。"""
    online()
    if urllib.parse.urlsplit(url).scheme!="https" or urllib.parse.urlsplit(url).netloc!="api.openalex.org":
        raise Net("OpenAlex 地址有误")
    key=os.getenv("OPENALEX_API_KEY","").strip()
    if key: url+=("&" if "?" in url else "?")+urllib.parse.urlencode({"api_key":key})
    for k in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=25) as r: return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            if e.code in (429,500,502,503,504) and k == 0:
                try: w = max(1,int(e.headers.get("Retry-After") or json.loads(e.read()).get("retryAfter",20 if e.code==429 else 2)))
                except (ValueError,TypeError,AttributeError,OSError): w=20 if e.code==429 else 2
                if w>60: raise Net(f"OpenAlex 繁忙，服务端建议至少 {w} 秒后重试")
                print(f'（OpenAlex 繁忙，等 {w} 秒再试）', file=sys.stderr); time.sleep(w); continue
            if e.code==429: raise Net("OpenAlex 仍在限流，请稍后再试或配置 OPENALEX_API_KEY")
            if e.code in (401,403): raise Net("OpenAlex 暂不可访问，请核对访问权限和 OPENALEX_API_KEY")
            raise Net(f'api.openalex.org 返回 {e.code}')
        except (OSError, ValueError) as e: raise Net(f'OpenAlex 连接或响应异常（{type(e).__name__}）')
    raise Net('OpenAlex 一直繁忙')


def abstract(w):
    inv = w.get('abstract_inverted_index') or {}
    pos = sorted((i, t) for t, I in inv.items() for i in I); return ' '.join(t for _, t in pos)


def oa_line(i, w):
    loc = w.get('best_oa_location') or {}; src = ((w.get('primary_location') or {}).get('source') or {}).get('display_name') or ''
    au = [(x.get('author') or {}).get('display_name') or '佚名' for x in (w.get('authorships') or [])[:3]]
    fl = ('【已撤稿】' if w.get('is_retracted') else '') + ('【预印本】' if w.get('type') == 'preprint' else '')
    return (f"{i}. {fl}{', '.join(au)}{' 等' if len(w.get('authorships') or []) > 3 else ''}. {clean(w.get('display_name') or '')}. {src}, {w.get('publication_year')}.  被引 {w.get('cited_by_count', 0)}\n"
            f"   {w.get('doi') or w.get('id')}\n   原文入口（未核读） {loc.get('pdf_url') or loc.get('landing_page_url') or '无开放链接'}" + (f"（许可 {loc['license']}）" if loc.get('license') else ''))


SEL = 'id,doi,display_name,publication_year,cited_by_count,best_oa_location,primary_location,authorships,is_retracted,type,abstract_inverted_index'


def oa(a):
    f = ['type:article|review'] + ([] if a.all else ['is_oa:true']) + ([f'from_publication_date:{a.since}-01-01'] if a.since else [])
    try: d = oa_get('https://api.openalex.org/works?' + urllib.parse.urlencode({'search': a.words, 'filter': ','.join(f), 'per-page': a.n, 'select': SEL}))
    except Net as e:
        if offline(): raise
        raise Net(f"{e}。可另用 search 检索 Crossref，后者不保证开放获取")
    if not isinstance(d,dict) or not isinstance(d.get('results'),list): raise Net("OpenAlex 未返回有效结果")
    L = d['results']
    for i, w in enumerate(L, 1):
        print(oa_line(i, w))
        if a.abstract: print('   摘要：' + (abstract(w)[:600] or '无'))
    if not L: print('没有结果。换更通用的英文关键词，或加 --all 不限开放获取。')
    else: print('\n以上按相关度排列，只是线索。要用的条目再运行 lit.py doi <DOI> 核验，并打开全文核对数据。')
    return 0


def cites(a):
    doi = normalize(a.doi)
    if not DOI.fullmatch(doi): print("请提供完整 DOI"); return 2
    w = oa_get('https://api.openalex.org/works/doi:' + q(doi, safe='/'))
    if not w: print('OpenAlex 没有这条 DOI。'); return 1
    print(f"{clean(w.get('display_name') or '')}（{w.get('publication_year')}），被引 {w.get('cited_by_count', 0)} 次。下面是引用它的文献，按被引次数排列：")
    d = oa_get('https://api.openalex.org/works?' + urllib.parse.urlencode({'filter': 'cites:' + w['id'].rsplit('/', 1)[-1], 'sort': 'cited_by_count:desc', 'per-page': a.n, 'select': SEL}))
    for i, x in enumerate(d.get('results', []) if d else [], 1): print(oa_line(i, x))
    print('题目依据的结论若被后续研究修正，要按新结论改写或换素材。'); return 0


def cod(a):
    if a.get:
        t = get(f'https://www.crystallography.net/cod/{a.get}.cif', raw=True, tries=5)
        if not t or 'data_' not in t: print('没有这个编号。'); return 1
        out = a.o or f'COD-{a.get}.cif'
        with open(out, 'w', encoding='utf-8') as stream:
            stream.write(t)
        g = lambda k: (re.search(rf'^{k}\s+(.+)$', t, re.M) or [None, '—'])[1].strip().strip("'\"")
        print(f"已保存 {out}：{g('_chemical_formula_sum')}，{g('_chemical_name_mineral')}，空间群 {g('_symmetry_space_group_name_H-M')}，a={g('_cell_length_a')} b={g('_cell_length_b')} c={g('_cell_length_c')} Å")
        print(f'画图：说明书写 {{"type":"crystal","cif":"{out}"}}；数据出自 COD（公有领域），题中注明“晶体学开放数据库 COD {a.get}”。'); return 0
    m = re.findall(r'([A-Z][a-z]?)(\d*)', a.q) if re.fullmatch(r'([A-Z][a-z]?\d*)+', a.q) else None
    u = 'https://www.crystallography.net/cod/result?format=json&' + (urllib.parse.urlencode({'formula': ' '.join(f"{e}{n}" for e, n in sorted(m, key=lambda x: (x[0] != 'C', x[0] != 'H', x[0]) if any(y[0] == 'C' for y in m) else x[0]))}) if m else urllib.parse.urlencode({'text': a.q}))
    L = get(u, tries=5) or []
    key = lambda x: (str(x.get('mineral') or '').strip("'").lower() != a.q.lower(), -int(x.get('year') or 0))       # 矿物名正好对上的排在前面
    L = sorted(L, key=key)
    print(f'COD 中“{a.q}”的晶体结构 {len(L)} 条' + ('；矿物名相符的在前，其余按年份由近到远' if L else '。化学式按元素写，如 TiO2、CaTiO3；矿物名用英文，如 rutile、anatase。'))
    for x in L[:a.n]:
        print(f"  {x['file']}  {(x.get('mineral') or x.get('chemname') or '')[:24]:<24} {x.get('sg', ''):<14} a={x.get('a')} b={x.get('b')} c={x.get('c')} α={x.get('alpha')} β={x.get('beta')} γ={x.get('gamma')}  {x.get('year') or ''}")
    if L: print('  选一条：lit.py cod --get 编号 -o 文件.cif。同一物质有多条时，选较新的、室温常压的测定。')
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest='c', required=True)
    x = s.add_parser('search'); x.add_argument('words'); x.add_argument('-n', type=int, default=8); x.add_argument('--from', dest='since', type=int); x.add_argument('--journal'); x.add_argument('--all', action='store_true', help='包括图书、会议、预印本'); x.set_defaults(f=search)
    x = s.add_parser('doi'); x.add_argument('dois', nargs='+'); x.add_argument('--abstract', action='store_true')
    x.add_argument('--json',action='store_true'); x.set_defaults(f=lambda a: verify(a.dois,a.abstract,as_json=a.json))
    x = s.add_parser('check'); x.add_argument('file'); x.add_argument('--extract',action='store_true'); x.set_defaults(f=check)
    s.add_parser('status').set_defaults(f=status)
    x = s.add_parser('compound'); x.add_argument('name'); x.add_argument('--safety', action='store_true'); x.set_defaults(f=compound)
    x = s.add_parser('nist'); x.add_argument('name'); x.set_defaults(f=nist)
    x = s.add_parser('props'); x.add_argument('name'); x.add_argument('--only', nargs='*'); x.add_argument('-n', type=int, default=4); x.set_defaults(f=props)
    x = s.add_parser('formula'); x.add_argument('fm', metavar='分子式'); x.add_argument('-n', type=int, default=30); x.set_defaults(f=formula)
    x = s.add_parser('similar'); x.add_argument('smiles'); x.add_argument('--sub', action='store_true'); x.add_argument('-t', type=int, default=90); x.add_argument('-n', type=int, default=20); x.set_defaults(f=similar)
    x = s.add_parser('oa'); x.add_argument('words'); x.add_argument('-n', type=int, default=8); x.add_argument('--from', dest='since', type=int); x.add_argument('--abstract', action='store_true'); x.add_argument('--all', action='store_true', help='不限开放获取'); x.set_defaults(f=oa)
    x = s.add_parser('cites'); x.add_argument('doi'); x.add_argument('-n', type=int, default=10); x.set_defaults(f=cites)
    x = s.add_parser('cod'); x.add_argument('q', nargs='?', default=''); x.add_argument('--get'); x.add_argument('-o'); x.add_argument('-n', type=int, default=15); x.set_defaults(f=cod)
    a = p.parse_args()
    if hasattr(a,'n') and not 1<=a.n<=100: p.error("-n 请填 1 至 100")
    try: sys.exit(a.f(a))
    except Net as e: print(f'{e}。\n联网核验未完成，相关事实在命题档案里标为“未核”，不要凭记忆补。'); sys.exit(2)
    except FileNotFoundError as e: print(f'找不到文件：{e.filename}'); sys.exit(2)
    except (ValueError, OSError, RuntimeError, KeyError, TypeError, AttributeError, IndexError, zipfile.BadZipFile, SyntaxError, ImportError) as e:
        print(f'读取文件或查询响应异常（{type(e).__name__}）。本次未核，请检查格式或改用出版页。'); sys.exit(2)


if __name__ == '__main__':
    main()
