"""按已画出的主产物连接路线。共用反应只计一次，汇合处计最长一条输入路径。
不推断未画出的步骤。两种方法、循环或旁产物有歧义时不猜测总数。"""
from collections import defaultdict
from .store import load_json

class Ambiguous(ValueError):
    """可能有多种合理解释，必须另核。"""


def edges(raw):
    from rdkit import Chem
    from nbdraw.structure import parse, smiles_of
    from draw import versions
    spec=versions(raw,True)[0]
    seq=[]
    for i,row in enumerate(spec.get("rows",[])):
        if i: seq.append({"arrow":True})
        seq.extend(row)
    pending=[]; before=None; out=[]
    for node in seq:
        if "arrow" in node:
            if not pending or before is not None: raise ValueError("路线箭头两边需要结构")
            before=tuple(sorted(pending)); pending=[]
        elif "plus" not in node:
            mol=parse(smiles_of(node))
            for atom in mol.GetAtoms(): atom.SetAtomMapNum(0)
            current=Chem.MolToSmiles(mol,isomericSmiles=True)
            if before is not None:
                out.append((before,current)); before=None
            pending.append(current)
    if not out or before is not None: raise ValueError("路线缺少反应或主产物")
    if len(pending)>1: raise Ambiguous("最后一步有多个产物，需确认主产物及支路")
    return out


def count(pieces):
    by_product={}
    for _,steps in pieces:
        for inputs,product in steps:
            if product in by_product and by_product[product]!=inputs:
                raise Ambiguous("同一中间体有多条生成路径，请为独立方案分别写路线组")
            by_product[product]=inputs
    depth={}; active=set()
    def length(x):
        if x not in by_product: return 0
        if x in depth: return depth[x]
        if x in active: raise Ambiguous("有循环或重复使用的结构，请核对原料和中间体")
        active.add(x)
        depth[x]=1+max(length(y) for y in by_product[x])
        active.remove(x)
        return depth[x]
    longest=max(length(x) for x in by_product)
    sinks=set(by_product)-{s for nodes in by_product.values() for s in nodes}
    if len(sinks)>1: raise Ambiguous("有多个末端产物，请核对是否缺汇合图或相邻两幅图的结构不一致")
    return longest,len(by_product)


def analyse(specifications):
    """[(文件名, 图配置)] → [(路线名称, 最长路径, 总转化数)]。只分析具体合成，排除完整方程式。"""
    groups=defaultdict(list)
    for name,data in specifications:
        if not isinstance(data,dict) or data.get("type")!="scheme" or data.get("方程式"): continue
        if data.get("通式") or data.get("故意"):
            raise Ambiguous(name+" 为特殊图，请另核计步范围")
        group=data.get("路线组","")
        if not isinstance(group,str) or len(group)>60:
            raise ValueError(name+" 的路线组请写简短的文字编号")
        steps=edges(data)
        if len(steps)!=len(set(steps)): raise Ambiguous(name+" 重复出现同一步转化，请核对计步")
        groups[group.strip()].append((name,steps))
    result=[]
    for label,group in groups.items():
        # 自动发现图间衔接。仅共用乙醇等初始原料不一定是同一道题。
        sources=[{x for inputs,_ in a for x in inputs} for _,a in group]
        products=[{x for _,x in a} for _,a in group]
        todo=set(range(len(group))); components=[]
        while todo:
            q=[min(todo)]; todo.remove(q[0])
            for i in q:
                for j in sorted(todo):
                    if sources[j]&products[i] or sources[i]&products[j] or products[i]&products[j]:
                        q.append(j); todo.remove(j)
            components.append([group[i] for i in sorted(q)])
        if label and len(components)>1:
            raise ValueError(f"路线组“{label}”的结构无法接通。请核对相邻图的连接位置、取代位置和汇合反应物")
        for pieces in components:
            title=label or "、".join(n for n,_ in pieces)
            try: longest,total=count(pieces)
            except Ambiguous as e: raise Ambiguous(title+" "+str(e)) from e
            result.append((title,longest,total))
    return result


def for_task(task):
    from .figures import specs
    return analyse((n,load_json(task.path(n))) for n in specs(task))


def assess(task,limit=None,total=False):
    try: rows=for_task(task)
    except Ambiguous as e: return "待人工",str(e)
    except (ValueError,TypeError,IndexError,KeyError,AttributeError) as e: return "未通过","路线图无法计步。"+str(e)
    if not rows: return "未执行","还没有具体合成路线，步数无法核对"
    text="。".join(f"{name} 最长 {longest} 步，合计 {all_steps} 次转化" for name,longest,all_steps in rows)
    if limit is not None and any((k if total else n)>limit for _,n,k in rows):
        return "未通过",text+f"。{'总转化数' if total else '最长路径'}超过上限 {limit} 步"
    return "通过",text
