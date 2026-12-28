"""A 股短线研究信号。只传入决策时点已知的数据，仓位与成交由调用方记录。"""

from dataclasses import dataclass
from math import isfinite
from statistics import fmean


def _positive(*values):
    if not all(isfinite(v) and v > 0 for v in values):
        raise ValueError("价格、市值、指数和均量必须为有限正数")


@dataclass(frozen=True)
class Bar:
    open: float
    high: float
    low: float
    close: float
    volume: float  # 股

    def __post_init__(self):
        _positive(self.open, self.high, self.low, self.close)
        if not self.low <= min(self.open, self.close) <= max(self.open, self.close) <= self.high:
            raise ValueError("最高价、最低价与开收盘价不一致")
        if not isfinite(self.volume) or self.volume < 0:
            raise ValueError("成交量须为非负有限数")


@dataclass(frozen=True)
class Day(Bar):
    sealed: bool  # 按当日原始收盘价与当日有效涨停价判定
    index_return: float  # 沪深 300 日收益率，-0.01 表示跌 1%

    def __post_init__(self):
        super().__post_init__()
        if not isinstance(self.sealed, bool) or not isfinite(self.index_return) or self.volume == 0:
            raise ValueError("日线缺少涨停标记、指数收益率或有效成交量")


@dataclass(frozen=True)
class Minute(Bar):
    end: int  # 北京时间右端点，例如 931、1040、1441
    vwap: float  # 当日累计成交额（元）除以累计成交量（股）
    index: float  # 同时点沪深 300 点位

    def __post_init__(self):
        super().__post_init__()
        _positive(self.vwap, self.index)


def _check_minutes(bars):
    if not 1 <= len(bars) <= 237:
        raise ValueError("须提供从 09:31 至决策时点的连续竞价分钟线")
    for n, bar in enumerate(bars, 1):
        minutes = 570 + n if n <= 120 else 780 + n - 120
        if bar.end != minutes // 60 * 100 + minutes % 60:
            raise ValueError("分钟线缺失、乱序或结束时刻不正确")


@dataclass(frozen=True)
class Candidate:
    model: str
    floor: float  # 形态失效价
    preference: tuple = ()  # 同一模型内按降序排队


def screen(days: list[Day], market_cap: float) -> Candidate | None:
    """收盘后按日期升序传入截至昨日的日线与昨日总市值（元）。"""
    _positive(market_cap)
    if len(days) < 22:
        return None
    d, prev = days[-1], days[-2]
    box = days[-11:-1]
    top = max(b.high for b in box)
    bottom = min(b.low for b in box)
    tight = top <= bottom * 1.12
    prior = days[-21:-1]
    peak = max(prior, key=lambda b: (b.high, b.volume))
    v5 = fmean(b.volume for b in days[-6:-1])
    j = next((i for i in range(len(days) - 1, len(days) - 6, -1) if days[i].sealed), None)
    held = j is not None and min(b.low for b in days[j:]) >= days[j].low

    # 同股只占一份。先判断抗跌和突破，再判断首板和长上影。
    if held and j <= len(days) - 4 and min(b.close for b in days[j+1:-2]) < days[j].close:
        if prev.index_return < 0 and d.index_return < 0 and days[-3].close <= prev.close <= d.close:
            return Candidate("C2", days[j].low)
    if d.sealed and ((tight and d.close > top) or d.close > peak.high):
        return Candidate("C1", d.low)
    if held and not days[j-1].sealed and market_cap <= 10_000_000_000 and d.volume <= 1.5 * v5:
        return Candidate("B", days[j].low)

    base = any(b.sealed or b.volume >= 2 * a.volume for a, b in zip(days[-22:-2], prior))
    # 消除相减后的浮点尾差，保留复权价的小数精度。
    upper = round(d.high - max(d.open, d.close), 8)
    lower = round(min(d.open, d.close) - d.low, 8)
    body = round(abs(d.close - d.open), 8)
    if (base and tight and prev.close < d.close <= 1.05 * prev.close
            and d.volume >= 1.5 * v5 and upper >= round(max(0.02 * prev.close, 1.5 * body), 8)
            and (d.high < 0.99 * peak.high or d.volume > peak.volume)):
        pullback = held and d.close < days[j].close
        return Candidate("A", bottom, (pullback, lower <= 0.005 * prev.close, upper / prev.close))
    return None


def _count(n):
    if type(n) is not int or n < 0:
        raise ValueError("计数和成交分钟序号须为非负整数")


def opening_target(down: int, losing_days: int) -> float:
    """相对开盘持股数的一次性保留比例，不能逐分钟重复乘。"""
    _count(down)
    _count(losing_days)
    if down >= 4000 or losing_days >= 3:
        return 0.0
    if down >= 3000 or losing_days >= 2:
        return 0.5
    return 1.0


def sell_plan(*, opening_qty: int, held: int, available: int, target: float,
              reason: str | None, pending: int = 0) -> tuple[int, int]:
    """没有未结委托时，返回可申请卖出的股数和受限股数。未成交前不可扣减持仓。"""
    for qty in (opening_qty, held, available, pending):
        _count(qty)
    if max(available, pending) > held or target not in (0, 0.5, 1):
        raise ValueError("可卖量、待卖量或开盘保留比例无效")
    reduction = held - int(opening_qty * target) if target < 1 else 0
    required = held if reason else max(pending, reduction)
    unlocked = min(required, available)
    return unlocked, required - unlocked


@dataclass(frozen=True)
class Buy:
    slots: float  # 本次使用的份数
    support: float
    stop: float


def entry(candidate: Candidate, bars: list[Minute], *, up: int, target: float,
          day_open: float, prev_close: float, upper_limit: float,
          base_at: int = 0, sold_at: int = 0) -> Buy | None:
    """空仓判断建仓，卖清后传 sold_at 判断回购，C2 底仓成交后传 base_at 判断加仓。"""
    _check_minutes(bars)
    _count(up)
    _count(base_at)
    _count(sold_at)
    if max(base_at, sold_at) > len(bars) or (base_at and sold_at):
        raise ValueError("只传当前持仓状态对应的一次已成交分钟序号")
    _positive(candidate.floor, day_open, prev_close, upper_limit)
    b = bars[-1]
    if target != 1 or up < 3000 or len(bars) < 6 or not (b.end < 1040 or 1440 < b.end < 1457):
        return None
    if b.close >= upper_limit or min(m.low for m in bars) < candidate.floor:
        return None
    if not 0 < 10 * b.volume <= 7 * fmean(m.volume for m in bars[-6:-1]):
        return None
    prev = bars[-2]
    if b.close < (b.high + b.low) / 2 or b.low >= prev.close:
        return None
    if candidate.model == "C2" and b.close < prev_close:
        return None
    if sold_at and not any(
        bars[i-1].close <= bars[i-1].vwap and bars[i].close > bars[i].vwap
        and bars[i].volume >= 1.5 * fmean(m.volume for m in bars[i-5:i])
        for i in range(max(5, sold_at), len(bars) - 1)
    ):
        return None
    if base_at:
        if candidate.model != "C2" or not any(
            bars[i].close >= 1.01 * prev_close and bars[i].close > bars[i-1].high
            and bars[i].volume >= 1.5 * fmean(m.volume for m in bars[i-5:i])
            for i in range(max(5, base_at), len(bars) - 1)
        ):
            return None
    levels = [s for s, old in ((b.vwap, prev.vwap), (day_open, day_open))
              if prev.close > old and 995 * s <= 1000 * b.low and s <= b.close <= 1005 * s / 1000]
    if not levels:
        return None
    support = max(levels)
    stop = max(candidate.floor, 0.99 * support)
    if b.close <= stop:
        return None
    return Buy(0.5 if candidate.model == "C2" else 1.0, support, stop)


def exit_reason(bars: list[Minute], *, day_open: float, prev_close: float,
                avg_daily_volume: float, stop: float, bought_at: int = 0) -> str | None:
    """逐分钟检查。隔夜仓传 0，今日仓传首次成交分钟序号，今日触发只记待卖。"""
    _check_minutes(bars)
    _positive(day_open, prev_close, avg_daily_volume, stop)
    _count(bought_at)
    n = len(bars)
    if bought_at > n:
        raise ValueError("成交时点晚于观察时点")
    b = bars[-1]
    if b.close < stop:
        return "跌破买入依据"
    if not bought_at and b.end >= 1040:
        return "10:40 隔夜仓到期"

    def ratio(i):
        return 240 * sum(m.volume for m in bars[:i]) / (i * avg_daily_volume)

    if ratio(n) >= 15 and 1.01 * prev_close <= b.close <= 1.02 * prev_close:
        return "放量滞涨"

    if not bought_at and n >= 3:
        drops = [i for i in range(1, min(n, 5) + 1) if bars[i-1].close <= 0.995 * day_open]
        heavy = next((i for i in drops if ratio(i) >= 2), None)
        failures = 0
        # 两侧高点更低才确认局部峰值，最右一根只作确认。
        for i in range(drops[0] if drops else n, n - 1):
            peak = bars[i]
            if peak.high <= max(bars[i-1].high, bars[i+1].high):
                continue
            if heavy is not None and i >= heavy and 0.995 * day_open <= peak.high <= day_open:
                return "放量下跌后反抽开盘价失败"
            if 0.995 * peak.vwap <= peak.high <= peak.vwap:
                failures += 1
                if failures >= 2:
                    return "两次反抽均价线失败"

    if n % 5 == 0 and n >= 15 and n - 14 >= bought_at:
        h1, h2, h3 = [max(m.high for m in bars[i:i+5]) for i in range(n - 15, n, 5)]
        if h1 >= h2 >= h3:
            return "三根五分钟线高点未抬高"
    if n >= 16 and n - 10 >= bought_at:
        start, drop = bars[-16], bars[-11]
        if (drop.index <= 0.99 * start.index and drop.close <= 0.98 * start.close
                and max(m.close for m in bars[-10:]) < (start.close + drop.close) / 2):
            return "同步急跌后十分钟未收复一半"
    return None
