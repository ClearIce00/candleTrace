"""运行 py -3 check_rules.py。只用合成行情验证逻辑，不测收益。"""

from dataclasses import replace
from datetime import datetime, timedelta

from a_share_rules import Candidate, Day, Minute, entry, exit_reason, opening_target, screen, sell_plan


def minutes(n):
    start = datetime(2026, 1, 5, 9, 30)
    result = []
    for i in range(1, n + 1):
        t = start + timedelta(minutes=i + (90 if i > 120 else 0))
        result.append(Minute(10.04, 10.08, 10.02, 10.06, 90, t.hour * 100 + t.minute, 10, 4000))
    result[-1] = replace(result[-1], high=10.07, low=10, close=10.05, volume=63)
    return result


def buy(bars, model="B", up=3000, target=1, **state):
    return entry(Candidate(model, 9.8), bars, up=up, target=target, day_open=10,
                 prev_close=10, upper_limit=11, **state)


def sell(bars, bought_at=0, stop=9.5):
    return exit_reason(bars, day_open=10, prev_close=10, avg_daily_volume=24000,
                       stop=stop, bought_at=bought_at)


def check():
    normal = Day(10, 10.1, 9.9, 10, 100, False, 0)
    board = Day(10, 11, 9.95, 11, 120, True, 0)
    cap = 10_000_000_000
    days = [normal] * 22
    assert screen(days, cap) is None
    days[-10] = replace(normal, volume=200)
    days[-7] = replace(normal, high=10.2)
    days[-1] = Day(10, 10.3, 10, 10.1, 150, False, 0)
    assert screen(days, cap).model == "A"
    days[-8] = replace(normal, high=10.3, volume=150)
    assert screen(days, cap) is None  # 摸到前高却没有超过当时的量
    days[-1] = board
    assert screen(days, cap).model == "C1"
    days[-4:] = [board, Day(10.5, 10.6, 10.1, 10.2, 90, False, 0)] + [
        Day(10.2, 10.5, 10.1, 10.3, 90, False, -0.01)
    ] * 2
    assert screen(days, cap).model == "C2"
    days[-1] = replace(days[-1], index_return=0)
    assert screen(days, cap) == Candidate("B", 9.95)
    assert screen(days, cap + 1) is None
    days[-1] = replace(days[-1], low=9.94)
    assert screen(days, cap) is None

    assert [opening_target(d, 0) for d in (2999, 3000, 3999, 4000)] == [1, 0.5, 0.5, 0]
    assert [opening_target(3000, n) for n in (2, 3)] == [0.5, 0]
    assert [opening_target(0, n) for n in (1, 2, 3)] == [1, 0.5, 0]
    assert sell_plan(opening_qty=800, held=800, available=800, target=0.5, reason=None) == (400, 0)
    assert sell_plan(opening_qty=800, held=400, available=400, target=0.5, reason=None) == (0, 0)
    assert sell_plan(opening_qty=800, held=800, available=800, target=0.5, reason="破位") == (800, 0)
    assert sell_plan(opening_qty=0, held=600, available=0, target=1, reason="破位") == (0, 600)
    assert sell_plan(opening_qty=600, held=600, available=600, target=1, reason=None, pending=600) == (600, 0)
    assert not buy(minutes(6), up=2999) and not buy(minutes(6), target=0.5)
    for n, allowed in [(5, False), (6, True), (69, True), (70, False),
                       (220, False), (221, True), (236, True), (237, False)]:
        assert bool(buy(minutes(n))) == allowed, n
    bars = minutes(10)
    assert buy(bars).stop == 9.9
    assert buy(bars, "C2").slots == 0.5
    assert not buy(bars, "C2", base_at=7) and not buy(bars, sold_at=7)
    bars[-3] = replace(bars[-3], low=9.98, close=9.99)
    bars[-2] = replace(bars[-2], high=10.15, close=10.12, volume=180)
    assert buy(bars, "C2", base_at=7).slots == 0.5 and buy(bars, sold_at=7)
    bars[-1] = replace(bars[-1], volume=200)
    assert not buy(bars)
    try:
        buy(bars[1:])
    except ValueError:
        pass
    else:
        raise AssertionError("缺失分钟时应拒绝计算")

    assert sell(minutes(6), stop=10.06) == "跌破买入依据"
    assert sell(minutes(70)) == "10:40 隔夜仓到期" and sell(minutes(70), bought_at=67) is None
    assert sell(minutes(15)) == "三根五分钟线高点未抬高"
    bars = minutes(1)
    bars[0] = replace(bars[0], high=10.2, close=10.1, volume=1500)
    assert sell(bars) == "放量滞涨"
    bars = [Minute(9.9, high, 9.88, 9.91, 100, 931+i, 10, 4000)
            for i, high in enumerate([9.93, 9.99, 9.94, 9.98, 9.92])]
    assert sell(bars[:4]) is None and sell(bars) == "两次反抽均价线失败"
    bars[0] = replace(bars[0], volume=200)
    assert sell(bars[:3]) == "放量下跌后反抽开盘价失败"
    bars = minutes(16)
    for i in range(5, 16):
        bars[i] = replace(bars[i], open=9.8, high=9.85, low=9.75, close=9.8, index=3960)
    bars[-2] = replace(bars[-2], high=9.86)
    assert all(sell(bars[:n]) is None for n in range(1, 16))
    assert sell(bars) == "同步急跌后十分钟未收复一半"
    bars[-1] = replace(bars[-1], high=9.96, close=9.95)
    assert sell(bars) is None
    print("自检通过，已覆盖选股、开仓、加仓、回购、卖点及风控边界。")


if __name__ == "__main__":
    check()
