"""需求卡、分组与约束台账共用的整数和分值单位。"""
import re

DIGITS=dict(zip("一二三四五六七八九",range(1,10)),两=2)
TENS=r"(?:[一二两三四五六七八九]?十[一二两三四五六七八九]?|[一二两三四五六七八九])"
NUM=rf"(?:\d{{1,3}}|[一二两三四五六七八九]百(?:零[一二两三四五六七八九]|[一二两三四五六七八九]十[一二两三四五六七八九]?)?|{TENS})"
POINTS=r"分(?!钟|析|子|布|散|离|液|别|之|数|问|开|段|步|为|成|类|值|档|层|级)"


def num(s):
    if not s: return 0
    if s.isdecimal(): return int(s)
    if not re.fullmatch(NUM,s): return 0
    hundreds=0
    if "百" in s:
        h,s=s.split("百")
        hundreds=DIGITS[h]*100
        s=s.lstrip("零")
    if "十" in s:
        a,b=s.split("十")
        return hundreds+DIGITS.get(a,1)*10+DIGITS.get(b,0)
    return hundreds+DIGITS.get(s,0)
