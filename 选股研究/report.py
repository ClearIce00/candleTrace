"""从已落盘的实测结果生成中文摘要。"""
from check_annual import load,OUT
from history import ASOF,END
from collections import Counter
import csv

def render():
    r=load('annual')
    labels='首板接力 题材龙头 深度回撤 板块共振 高低切换 主线核心 趋势加仓 事件驱动 综合策略'.split()
    fields='策略 入选次数 成交笔数 已平仓 胜率 收益率 最大回撤 交易费用 期末持股 期末权益'.split()
    rows=[]
    notes=[]
    for (s,a),label in zip(r['accounts'].items(),labels):
        _,count,ret,dd,n=a['stats']
        p=a['perf']
        win='—' if p['win'] is None else f"{100*p['win']:.2f}%"
        rows.append([s+' '+label,len(a['picks']),count,p['count'],win,f'{ret:.2f}%',f'{dd:.2f}%',f"{p['fees']:.2f}",n,f"{a['curve'][-1][2]:.2f}"])
        exits=Counter(t['exit'] for t in a['deals'])
        notes.append(f"### {s} {label}\n\n"+'、'.join(k+' '+str(v) for k,v in a['reasons'].items())+'。\n\n平仓原因包括'+'、'.join(k+' '+str(v) for k,v in exits.items())+'。')
    with (OUT/'九策略汇总.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(fields)
        w.writerows(rows)
    summary='\n'.join('|'+'|'.join(map(str,row))+'|' for row in [fields,['---']*len(fields),*rows])
    meta='、'.join(f"{k} {v}" for k,v in r['audit'].items())
    bench=(r['benchmark'][END]-1)*100
    report=f"""# A股量化研究台 · 年度样本实测

本轮于 2026-12-27 在本地完成。回测从 2025-12-26 到 {END}，共 {len(r['benchmark'])} 个交易日，初始股票池依据 {ASOF} 当时可查的 2025-12-22 沪深300成分和证监会行业快照确定。使用 C39 计算机、通信和其他电子设备制造业全部 46 只成分，额外取 25 个交易日预热。同期沪深300价格指数变动 {bench:+.2f}%。

**研究限制**　这是一组真实价格、模拟成交的单行业实验。未完成沪深北全市场原始题材版。日线题材按固定 C39 样本，盘中题材为当柱有效样本等权涨幅。行业内集中上涨会改变共振和排名，不能外推全市场。策略参数有研究推导成分，既有交易账户的历史收益无法由此还原。

## 账户结果

{summary}

每账户初始 100 万元，收盘按市值计价，胜率分母只含已平仓周期。加仓并入原持仓。最大回撤按日终权益高点计算，盘中风险可能更高。交易费含佣金和模型印花税，滑点已经体现在成交价里。小样本胜率不具备稳定性，本报告不作收益承诺。

## 数据核查

{meta}。出现均价偏差时保留原始成交量额计算 VWAP。若分钟末价有差异，仅在 15:00 使用当日日线收盘补全尾柱极值和收盘。停牌日按昨收零量标记，禁止成交。首封缺报的三条为 2026-04-20 002475、08-05 601138、09-22 603893，缺失条件不作为通过。时间按本地交易日，成交按下一可执行柱开盘模拟，受限买单撤销，受限卖单等待。

- 证券宝提供日线、五分钟、沪深300成分及行业。跨日指标按当日可见昨收链式复权，图表和成交为未复权价。普通主板按 10%、创业板和科创板按 20% 以分取整，属于样本计算假设。
- 同花顺历史涨停池提供首封、开板、沪深市场晋级分子分母及最高板。未覆盖北交所。东方财富提供财报、预告和实施分红。财报按公告及更新可用时间保守顺延，预增按归母净利润下限与上年同期计算，公告次交易日入表，仍可能有历史修订偏差。
- S7 仅验证财报路径，缺历史产品价格序列。S8 仅验证预增，缺订单及提价公告结构化历史。G 继承以上覆盖限制。分红以除息日税前入账近似，未模拟实际派发日与红利补税。五分钟撮合不还原盘口排队或冲击成本。腾讯行情上证指数日期用于日历，沪深300用作基准。
- 回测规则沿用项目内已有参数。独立账户代码位于 backtest.py，研究入口 annual.py，复核脚本 check_annual.py。对照操作.csv、每日净值.csv、选股.csv 与平仓.csv 可逐笔复查。原始缓存仅供个人本地研究，未经许可不得再分发。

## 各账户明细

"""+'\n\n'.join(notes)
    (OUT/'年度样本回测报告.md').write_text(report,encoding='utf8')
    print(summary)

if __name__=='__main__':render()

