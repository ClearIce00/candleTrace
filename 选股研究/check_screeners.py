"""运行 py -B check_screeners.py。演示行情仅用于逻辑自检。"""
from datetime import date, timedelta
from screeners import BASE, EXTRA, first_board, phase, replay


def sample():
    """生成 26 个模拟交易日，前三类板数用来检验切换和冲突。"""
    d = date(2026, 5, 11)
    for i in range(26):
        while d.weekday() >= 5:
            d += timedelta(days=1)
        for j in range(1, 11):
            code = f"{j:06d}"
            sealed = ((21 <= i <= 23 and j <= 5) or (i == 24 and j in (1, 2, 6)))
            c = 10 + i / 10 + (1 if j == 7 and i == 23 else 0)
            if j == 7 and i == 24:
                c = 11
            if j == 8 and i == 24:
                c = 13
            a = 1e9 if j == 1 else 3e8
            if i == 24 and j == 9:
                a = 6e8
            values = [d, code, 1, 1, c, c, a, int(sealed), 6,
                      93000 + 100*j if sealed else "", 1 if sealed else "", "甲|乙"]
            row = dict(zip(BASE, map(str, values)))
            if j == 8 and i == 23:
                row.update(dict(zip(EXTRA[-3:], ["订单", "10", "示例公告"])))
            if j == 1 and i == 24:
                row.update(dict(zip(EXTRA[:5], [str(d), "20", "100", "-5", "示例财报"])))
            if j == 8 and i == 24:
                row.update(dict(zip(EXTRA[5:8], [str(d), "5", "示例产业"])))
            yield row
        d += timedelta(days=1)


def rejected(rows):
    try:
        list(replay(rows))
    except ValueError:
        return True
    return False


if __name__ == "__main__":
    assert first_board(1, 4.6, 93525, 1) and first_board(1, 6.7, 95008, 1)
    assert first_board(1, 3, 113000, 2) and not first_board(2, 8, 93100, 0)
    assert not first_board(1, 10, None, 1) and not first_board(1, 10, 93000, 3)
    assert [phase(*x) for x in [(8, 5, 7), (8, 2, 4), (9, 2, 3), (4, 4, 5)]] == [
        "高位", "低位", "退潮", "样本不足"]
    rows = list(sample())
    a, b = list(replay(rows))
    assert a == list(replay(rows[:-10]))[0] and a[2] == "高位"
    pairs = [(s, k) for s, rank, k, msg in a[1]]
    assert len(pairs) == len(set(pairs))
    for s, j in enumerate((6, 1, 7, 1, 1, 1, 1, 8), 1):
        assert (f"S{s}", f"{j:06d}") in pairs, (s, pairs)
    assert ("G", "000001") in pairs and ("G", "000008") not in pairs
    assert ("S7", "000008") in pairs and ("S8", "000008") in pairs
    assert not any(s == "S7" for s, *_ in b[1])
    # 取消最早一日的连板，晋级率不变但高度不足，转向尚未涨停的股票。
    low = [dict(r) for r in rows]
    for r in low[210:215]:
        r["涨停"] = "0"
    _, picks, state = next(replay(low))
    assert state == "低位" and [k for s, _, k, _ in picks if s == "S5"] == ["000009"]
    missing = [dict(r) for r in rows]
    missing[245]["首封"] = ""
    _, picks, _ = next(replay(missing))
    assert any(s == "S1原池" for s, *_ in picks) and not any(s in ("S1", "S2") for s, *_ in picks)
    assert first_board(1, 0.76, 92500, 0) is False
    assert rejected(rows + [rows[-1]]) and rejected(rows[:30])
    assert rejected([dict(rows[0], 复权最高="nan")] + rows[1:])
    assert rejected([dict(rows[0], 财报可用日="2030-01-01", 营收同比="10", 扣非="8",
                          上年扣非="5", 财报来源="测试")] + rows[1:])
    # 同日事件不入池，下一日缺失或停牌不得沿用上一次的行情。
    current = [dict(r) for r in rows]
    r = current[237]
    for key in EXTRA[-3:]:
        current[247][key] = r.pop(key)
    assert not any(s == "S8" for s, *_ in next(replay(current))[1])
    paused = [dict(r) for r in rows]
    paused[237]["有效"] = "0"
    assert not any(s == "S8" for s, *_ in next(replay(paused))[1])
    stale = [dict(r) for r in rows]
    stale[247]["产业可用日"] = "2025-01-01"
    assert not any(s == "S7" and k == "000008" for s, _, k, _ in next(replay(stale))[1])
    # 只改变一只股票的标记，晋级率从 2/5 降至 1/5。
    rows[241]["涨停"] = "0"
    assert next(replay(rows))[2] == "退潮"
    print("八套候选池、综合去重、时点隔离、输入校验通过。")
