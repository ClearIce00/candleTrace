"""A 股收盘候选池。按交易日顺序输入一日全市场快照，只输出名单。"""
import csv
import sys
from collections import Counter, defaultdict, deque
from datetime import date
from itertools import groupby
from math import ceil, isfinite
from statistics import fmean

BASE = "日期 代码 有效 主板 复权收盘 复权最高 成交额 涨停 换手率 首封 开板 题材".split()
EXTRA = "财报可用日 营收同比 扣非 上年扣非 财报来源 产业可用日 产品涨幅 产业来源 事件类型 事件幅度 事件来源".split()
FIELDS = "日期 策略 排名 代码 依据".split()


def day(s):
    d = date.fromisoformat(s)
    if d.isoformat() != s:
        raise ValueError("日期格式应为年-月-日")
    return d


def number(s):
    v = float(s)
    if not isfinite(v):
        raise ValueError("输入含非有限数")
    return v


def first_board(level, turn, first, opens):
    """首板时间为北京时间六位整数，换手率为百分数。"""
    return (level == 1 and turn is not None and 3 <= turn <= 20
            and first is not None and first <= 113000 and opens is not None and opens <= 2)


def phase(previous, promoted, height):
    if previous < 5:
        return "样本不足"
    if 100 * promoted < 25 * previous:
        return "退潮"
    if 100 * promoted >= 40 * previous and height >= 4:
        return "高位"
    return "低位"


def read_row(row, d):
    """无效日只保留日期和代码，自动中断个股连续窗口。"""
    if None in row or None in row.values() or not set(BASE).issubset(row):
        raise ValueError("基础列缺失或行宽不正确")
    code = row["代码"]
    if not (code.isascii() and code.isdigit() and len(code) == 6 and row["有效"] in ("0", "1")):
        raise ValueError("需要六位股票代码和有效标记")
    if row["有效"] == "0":
        return None
    if any(row[k] not in ("0", "1") for k in ("主板", "涨停")):
        raise ValueError("主板与涨停须为 0 或 1")
    c, h, a = (number(row[k]) for k in ("复权收盘", "复权最高", "成交额"))
    if not (0 < c <= h and a > 0):
        raise ValueError("价格或成交额不合理")
    t = int(row["首封"]) if row["首封"] else None
    o = int(row["开板"]) if row["开板"] else None
    v = number(row["换手率"]) if row["换手率"] else None
    if t is not None and (not row["首封"].isdigit() or len(row["首封"]) not in (5, 6)
                          or t % 100 >= 60 or t // 100 % 100 >= 60 or
                          not (t == 92500 or 93000 <= t <= 113000 or 130000 <= t <= 150000)):
        raise ValueError("首封时间须为集合竞价或交易时段的时分秒")
    if (v is not None and v < 0) or (o is not None and o < 0):
        raise ValueError("换手率或开板数不能为负")
    topics = sorted({s.strip() for s in row["题材"].split("|") if s.strip()})
    x = dict(c=c, h=h, a=a, t=t, o=o, v=v, g=topics, main=row["主板"] == "1",
             z=int(row["涨停"]), event=None, evidence=[])
    for group in (EXTRA[:5], EXTRA[5:8], EXTRA[8:]):
        parts = [row.get(k) for k in group]
        if not any(parts):
            continue
        if not all(parts):
            raise ValueError("同组扩展字段必须填写完整：" + "、".join(group))
        if group[0] == "事件类型":
            kind, change, source = parts
            threshold = {"订单": 10, "预增": 30, "提价": 5}
            if kind not in threshold:
                raise ValueError("未知事件类型")
            if number(change) >= threshold[kind]:
                x["event"] = f"{d} {kind}{change}% {source}"
            continue
        avail = day(parts[0])
        age = (d - avail).days
        if age < 0:
            raise ValueError("数据可用日晚于选股日")
        if group[0] == "财报可用日":
            growth, profit, old = map(number, parts[1:4])
            if age <= 150 and growth >= 20 and profit > max(0, old):
                x["evidence"].append(f"业绩 {avail} {parts[-1]}")
        elif age <= 60 and number(parts[1]) >= 5:
            x["evidence"].append(f"产业 {avail} {parts[-1]}")
    return x


def select(history, breadth=None, audit=None, ranks=None):
    """只读取截至 D 的至多 25 个完整交易日，按策略分别排序。"""
    data = [rows for _, rows in history]
    today = {k: x.copy() for k, x in data[-1].items()}
    prior = data[-2]
    pools = {f"S{i}": [] for i in range(1, 9)}
    first_all = []
    labels = defaultdict(list)
    families = defaultdict(set)
    groups = defaultdict(list)
    hot = Counter()
    for snap in data[-3:]:
        counts = Counter(g for x in snap.values() if x["z"] for g in x["g"])
        hot.update(g for g, n in counts.items() if n >= 2)
    for code, x in today.items():
        days = []
        for snap in reversed(data):
            if code not in snap:
                break
            days.append(snap[code])
        days.reverse()
        n = len(days)
        seq = [r["z"] for r in days]
        level = 0
        for flag in reversed(seq):
            if not flag:
                break
            level += 1
        x.update(level=level, n=n)
        for g in x["g"]:
            groups[g].append(code)
        if n < 2:
            continue
        c, a, t = x["c"], x["a"], x["t"]
        ret = round(100 * (c / days[-2]["c"] - 1), 8)
        x["ret"] = ret
        if level == 1:
            first_all.append(code)
        if first_board(level, x["v"], t, x["o"]):
            pools["S1"].append(((t, x["o"]), code, f"首板 {t:06d} 换手{x['v']}% {'五分钟封稳代理，开板次数未知' if x.get('inferred') else '开板'+str(x['o'])+'次'}"))
        if n >= 6:
            x.update(r5=round(100*(c/days[-6]["c"]-1), 8), z5=sum(seq[-5:]),
                     a5=fmean(r["a"] for r in days[-5:]),
                     boost=a/fmean(r["a"] for r in days[-6:-1]))
        if n >= 11:
            x["r10"] = 100*(c/days[-11]["c"]-1)
            peak = max(r["h"] for r in days[-6:-1])
            dd = round(100*(1-c/peak), 8)
            new_high = n >= 21 and peak >= max(r["h"] for r in days[-21:-1])
            hits = sum(seq[-11:-1])
            if audit is not None:x.update(new_high=new_high,hits=hits,dd=dd)
            if (new_high or hits >= 2) and 5 <= dd <= 30 and ret < 0:
                pools["S3"].append(((-hits, dd), code, f"前10日{hits}板 前高回落{dd:.2f}% 新高{int(new_high)}"))
        if n >= 16:
            x["past15"] = sum(seq[-16:-1])
        if n >= 25:
            ma = fmean(r["c"] for r in days[-20:])
            old = fmean(r["c"] for r in days[-25:-5])
            liquidity = fmean(r["a"] for r in days[-20:])
            gap = round(100 * (c / ma - 1), 8)
            if audit is not None:x.update(ma=ma,old=old,liquidity=liquidity,gap=gap)
            if x["evidence"] and ma > old and gap >= -5 and liquidity >= 2e8:
                if ranks is not None:
                    ranks[code]=(-len(x["evidence"]),abs(gap),-liquidity,gap,100*(ma/old-1),
                                 100*(fmean(r["c"] for r in days[-5:])/ma-1),x["a"]/liquidity,
                                 abs(c/fmean(r["c"] for r in days[-10:])-1))
                pools["S7"].append(((-len(x["evidence"]), abs(gap), -liquidity), code,
                                    f"距20日线{gap:.2f}% " + " ".join(x["evidence"])))
        for lag in range(1, min(6, n)):
            event = days[-lag-1]["event"]
            if event:
                ratio = a / days[-2]["a"]
                if audit is not None:x.update(event_info=event,lag=lag,ratio=ratio)
                if ret >= 2 and ratio >= 1:
                    pools["S8"].append(((lag, -ret, -ratio), code, f"{event} 间隔{lag}日 涨{ret:.2f}% 额比{ratio:.2f}"))
                break

    # 上一日二板及以上为固定分母，今日掉出有效池也不算晋级。
    prev = {k for k, x in prior.items() if x["z"] and data[-3].get(k, {}).get("z")}
    promoted = sum(today.get(k, {}).get("z", 0) for k in prev)
    height = max((x["level"] for x in today.values()), default=0)
    previous_count=len(prev)
    if breadth is not None:
        previous_count,promoted,height=breadth
    state = phase(previous_count, promoted, height)
    if state == "高位":
        for k, x in today.items():
            if x["main"] and x["level"] >= height - 1:
                pools["S5"].append(((-x["level"], -x["a"]), k, f"高位 {x['level']}板 晋级{promoted}/{previous_count}"))

    best = {}
    def keep(strategy, code, order, msg):
        key = strategy, code
        if key not in best or order < best[key][0]:
            best[key] = (order, code, msg)

    for g in sorted(groups):
        members = groups[g]
        boards = [k for k in members if today[k]["z"]]
        b = len(boards)
        if audit is not None:
            for k in members:
                today[k].setdefault("groups",[]).append([g,b,hot[g]])
        if b >= 3 and all(today[k]["t"] is not None for k in boards):
            times = sorted(today[k]["t"] for k in boards)
            for k in boards:
                x = today[k]
                if x["n"] >= 2 and x["t"] < times[-1] and x["t"] <= times[(b-1)//2]:
                    keep("S2", k, (-x["level"], -b, x["t"]), f"{g} {x['level']}板 题材{b}板 首封{x['t']:06d}")
        if b >= 2 and state == "低位":
            for k in members:
                x = today[k]
                if (x["main"] and x["n"] >= 6 and x["z5"] == 0 and 0 < x["r5"] <= 10
                        and x["ret"] > 0 and x["boost"] >= 1.2):
                    keep("S5", k, (-b, -x["boost"]), f"低位 {g} 近5日{x['r5']:.2f}% 额比{x['boost']:.2f}")
        if b >= 2 and hot[g] >= 2:
            for k in members:
                x = today[k]
                if x.get("past15", 0) >= 2:
                    keep("S4", k, (-hot[g], -x["past15"], -b, -x["a"]), f"{g} 活跃{hot[g]}日 前15日{x['past15']}板")
        ready = [k for k in members if "r10" in today[k]]
        if hot[g] and len(ready) >= 5:
            top = ceil(len(ready) / 5)
            liquid, strong = [sorted(ready, key=lambda k: (-today[k][metric], k))[:top]
                              for metric in ("a5", "r10")]
            for k in liquid:
                x = today[k]
                if x["z5"] >= 2 or (k in strong and x["r10"] > 0):
                    keep("S6", k, (-hot[g], -x["a5"], -x["r10"]), f"{g} 成交额前{top}/{len(ready)} 近5日{x['z5']}板 10日{x['r10']:.2f}%")
    for (s, _), item in best.items():
        pools[s].append(item)

    # 同时输出首板全集作为对照，不参与综合计票。
    result = [("S1原池", i, k, "仅按首板筛选") for i, k in enumerate(sorted(first_all), 1)]
    for s, items in pools.items():
        for rank, (order, code, msg) in enumerate(sorted(items), 1):
            result.append((s, rank, code, msg))
            labels[code].append(s)
            family = "产业事件" if s in ("S7", "S8") else (
                "接力" if s in ("S1", "S2") or (s == "S5" and state == "高位") else "强势")
            families[code].add(family)
    combined = sorted((-len(fs), k) for k, fs in families.items() if len(fs) >= 2)
    for rank, (_, code) in enumerate(combined, 1):
        result.append(("G", rank, code, "/".join(sorted(families[code])) + " " + "+".join(labels[code])))
    if audit is not None:
        audit[str(history[-1][0])]=dict(state=state,previous=previous_count,promoted=promoted,height=height,stocks=today)
    return result, state


def replay(rows, breadth=None, audit=None):
    """逐日处理，输入日期须覆盖完整市场日历，前 24 日仅用于预热。"""
    history = deque(maxlen=25)
    for d, batch in groupby(rows, lambda r: day(r["日期"])):
        if history and history[-1][0] >= d:
            raise ValueError("输入必须按交易日升序分组")
        stocks, seen = {}, set()
        for r in batch:
            code = r.get("代码")
            if code in seen:
                raise ValueError(f"{d} {code} 重复代码，多个题材请用 | 分隔")
            seen.add(code)
            try:
                x = read_row(r, d)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{d} {code} 数据错误，{exc}") from exc
            if x:
                stocks[code] = x
        if not stocks:
            raise ValueError(f"{d} 无有效市场截面")
        history.append((d, stocks))
        if len(history) == 25:
            result, state = select(history, breadth.get(str(d)) if breadth else None, audit)
            yield d, result, state
    if len(history) < 25:
        raise ValueError("数据不足 25 个交易日")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("用法：py screeners.py 日线.csv 新名单.csv")
    with open(sys.argv[1], encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f)
        cols = rows.fieldnames or []
        if not set(BASE) <= set(cols) or len(set(cols)) != len(cols):
            raise SystemExit("基础列缺失或表头重复")
        if set(cols) - set(BASE + EXTRA):
            raise SystemExit("存在未知列，请对照说明中的表头")
        if not set(EXTRA) <= set(cols):
            print("缺少部分扩展列，S7 或 S8 可能无法覆盖，请检查数据。", file=sys.stderr)
        with open(sys.argv[2], "x", encoding="utf-8-sig", newline="") as out:
            writer = csv.writer(out)
            writer.writerow(FIELDS)
            for d, result, state in replay(rows):
                writer.writerows((d, *row) for row in result)
                counts = Counter(row[0] for row in result)
                print(d, state, dict(counts))
