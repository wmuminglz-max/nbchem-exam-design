"""核实记录的最低格式。真实性、因果关系和学科判断仍要由审题人确认。"""
import re
from .store import Stop

WHO = ("同一会话", "独立会话", "教师")
EMPTY = r"(?:这里|本题|本人|本项|本页|此处|此题|以上|以下|该题|该项|各项|内容|结果|图中|页面|所有|已经|都已|已|经|逐一|逐条|逐页|逐项|仔细|认真|详细|再次|反复|全面|认真地|检查|核对|核实|复核|审查|验证|确认|审核|查看|看过|已看|审阅|过|完成|完毕|全部|均|都|一切|没有|没|无|未发现|任何|发现|存在|问题|错误|异常|符合要求|正确|无误|通过|合理|准确|很好|正常|很好看|没事|没毛病|一致|清楚|清晰|合格|很好|良好|是的|十分|非常|明显|可以|OK|ok|无须修改|不需要修改|不需修改|不涉及|不适用)"
QUOTED = r'[“"「]([^”"」\n]{4,})[”"」]'


def valid(value, length=8, outside=False):
    if not isinstance(value, str): return False
    words = re.sub(QUOTED, "", value) if outside else value
    raw = re.sub(r"[\W_]", "", words)
    if len(raw) < length or len(set(raw)) < 4: return False
    rest = re.sub(EMPTY, "", raw)
    return len(rest) >= min(5, length) and len(set(rest)) >= 3 and not re.search(r"待填|TODO|待补|示例占位|^同上", value, re.I)


def who(data, field):
    w = data.get(field, "同一会话")
    if w not in WHO: raise Stop(field + "只填“同一会话”“独立会话”或“教师”。接触过答案请如实选同一会话。")
    return w
