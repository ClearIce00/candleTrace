"""八套独立策略和 G。输入为选股日表、配套五分钟行情，按日顺序回放。"""
import csv
import sys
from collections import defaultdict
from itertools import groupby
from pathlib import Path
from math import isfinite, floor, ceil
from screeners import replay, day

# 单股%、总仓%、单笔计划风险%、止损%、止盈%、回撤跟踪%、持有日上限
RULE = {
    "S1": (16, 64, .65, 4, 8, 4, 2),
    "S2": (20, 60, .8, 5, 15, 5, 4),
    "S3": (12, 36, .5, 5, 8, 4, 3),
    "S4": (15, 45, .6, 4, 10, 4, 3),
    "高位": (16, 48, .6, 4, 12, 4, 3),
    "低位": (12, 48, .5, 4, 7, 3, 2),
    "S6": (20, 60, .8, 5, 14, 5, 6),
    "S7": (24, 72, 1.2, 7, 25, 9, 25),
    "S8": (15, 45, .6, 4, 10, 4, 5),
}
ALL = ("S1","S2","S3","S4","S5","S6","S7","S8","G")
TIMES = [f"{m//60:02}{m%60:02}" for start in (570,780) for m in range(start+5,start+121,5)]
FIELDS = "日期 代码 时刻 开 高 低 收 成交量 成交额 昨收 涨停价 跌停价 昨五日线 昨二十日线 题材涨幅".split()
CASH = 1_000_000
SLIP = .001
FEE = .0003
TAX = .0005


def bars(rows):
    market = defaultdict(list)
    for r in rows:
        k = r["代码"]
        if len(k) != 6 or not k.isdigit() or r["时刻"] not in TIMES or None in r:
            raise ValueError(f"{k} 代码或时间有误")
        values = tuple(float(r[s]) for s in FIELDS[3:])
        o,h,l,c,v,a,p,u,b,m,f,g = values
        if (not all(map(isfinite, values)) or not (0 < b <= l <= min(o,c) <= max(o,c) <= h <= u)
                or min(p,m,f)<=0 or not b<p<u or v<0 or (v==0 and a!=0)
                or (v>0 and not l-.011<=a/v<=h+.011)):
            raise ValueError(f"{k} 行情、均线或成交量额有误")
        seq = market[k]
        if len(seq)>=48 or TIMES[len(seq)]!=r["时刻"] or (seq and seq[0][6:11]!=values[6:11]):
            raise ValueError(f"{k} 顺序或日常量错误")
        seq.append(values)
    if any(len(x)!=48 for x in market.values()):
        raise ValueError("每股须有48根五分钟线，停牌日填全天零量")
    return market


def signal(s, i, seq, avg):
    o,h,l,c,v,a,p,u,b,m,f,g = seq[i]
    if v<=0 or i>=46:
        return False
    y = seq[i-1][3] if i else seq[0][0]
    r = 100*(c/p-1)
    if s=="S1":
        return i<12 and .98*u<=c<u and c>avg and g>0
    if s=="S2":
        return i<6 and .97*u<=c<u and c>y and g>=1
    if s=="S3":
        return 1<=i<24 and min(x[2] for x in seq[:i+1])<=.97*p and y<=avg<c and c<p
    if s=="S4":
        return i<24 and r>=5 and g>=2 and c>avg
    if s=="高位":
        return i<9 and r>=5 and c>avg and g>0
    if s=="低位":
        return 2<=i<24 and r>=2 and c>max(x[1] for x in seq[:2]) and g>=1
    if s=="S6":
        return i>=2 and c>avg and r>g>0 and l<=1.005*avg and c>y
    if s=="S7":
        return l<=1.01*f and c>=f and c>y and c>=avg
    return i<24 and c>p and c>avg and r>g and g>=0


def reason(pos, bar, avg, i, state, rules=RULE):
    s = pos["s"]
    o,h,l,c,v,a,p,u,b,m,f,g = bar
    _,_,_,stop,target,trail,ttl = rules[s]
    base = pos["price"]
    pos["peak"] = max(pos["peak"],c)
    if c<=base*(1-stop/100):
        return "成本止损"
    if pos["peak"]>=base*(1+trail/100) and c<=pos["peak"]*(1-trail/100):
        return "盈利回撤"
    if c>=base*(1+target/100) and c<u:
        return "止盈"
    if s=="S1" and pos["age"]>=2 and i>=1 and c<p and c<avg:
        return "隔日走弱"
    if s=="S2" and g<0 and c<avg:
        return "题材转弱"
    if s=="S3" and c<pos["anchor"]:
        return "反弹破底"
    if s=="S4" and g<=0 and c<avg:
        return "共振消失"
    if s in ("高位","低位") and (state=="退潮" or (c<avg and c<p)):
        return "情绪或分时失效"
    if s=="S6" and g<0 and 100*(c/p-1)<g:
        return "弱于下跌题材"
    if s=="S7" and c<.98*f:
        return "趋势破坏"
    if s=="S8" and c<pos["ref"] and c<avg:
        return "事件失效"
    if i>=45 and pos["age"]>=ttl:
        return "期限"
    return ""


def audited_fill(o,h,l,u,b,buy,slip):
    # 滑点向不利方向取整，不能成交在真实柱和价格限制之外。
    ticks=round(o*(1+slip if buy else 1-slip)*100,8)
    return min(h,u,ceil(ticks)/100) if buy else max(l,b,floor(ticks)/100)


def shuffle_competing(order, held, seed, day, index):
    # 只交换竞争首买的槽位，保留卖出和加仓的相对位置。
    from random import Random
    fresh=[k for k,v in order.items() if v[0]=="买" and k not in held]
    if len(fresh)<=max(1,3-len(held)):return
    keys=list(order)
    Random(f"{seed}/{day}/{index}").shuffle(fresh)
    seq=iter(fresh)
    pairs=[(next(seq) if order[k][0]=="买" and k not in held else k) for k in keys]
    updated={k:order[k] for k in pairs}
    order.clear()
    order.update(updated)


def simulate(name, daily, minutes, fills, curve, trace=None, *, markets=None, actions=None, rules=RULE, slip=SLIP, config=None):
    cash = last = peak = highwater = CASH
    config=config or {}
    audit=config.get("audit",False)
    commission=config.get("fee",FEE)
    held, order = {}, {}
    updays=(config.get("resume") or {}).get("updays",0)
    pause = 0
    worst = 0
    count = 0
    stream = iter(groupby(minutes, lambda r: day(r["日期"])))
    previous = None
    last_exit = {}
    resume=config.get("resume")
    repair=dict((resume or {}).get("repair",{}))
    add_bars=config.get("add_bars",3)
    if resume:
        cash,last,peak,highwater,worst,count,pause=[resume[k] for k in ("cash","last","peak","highwater","worst","count","pause")]
        held={k:dict(x) for k,x in resume["held"].items()}
        order=resume["pending"].copy()
        last_exit=resume["last_exit"].copy()
    for session,(d, picks, state) in enumerate(daily,resume["session"] if resume else 0):
        if previous is None:
            previous = d,picks,state
            continue
        date_, batch = next(stream, (None,None)) if markets is None else (d,None)
        if date_!=d:
            raise ValueError(f"五分钟日历不匹配，应为 {d}，收到 {date_}")
        market = bars(batch) if markets is None else markets[str(d)]
        yesterday, watch, phase = previous
        # 仅按昨收权益与历史收盘高点决定新增预算，不强行卖出老仓。
        limits=config.get("gcap",(12,48,.45))
        if name=="G" and config.get("dynamic"):
            limits=(8,24,.30) if last<=highwater*.96 else (16,48,.60)
        previous = d,picks,state
        pool = {}
        for label, rank, k, note in watch:
            if name=="S78":
                pool.setdefault(k,[]).append(label)
            elif label==name and (not config.get("top") or rank<=config["top"]):
                routes = note.split()[-1].split("+") if name=="G" else [name]
                pool[k] = [phase if s=="S5" else s for s in routes]
        repair_codes=set()
        if config.get("repair"):
            repair={k:t for k,t in repair.items() if session-t<=config["repair"]}
            if watch:
                for k in sorted(repair):
                    if k in market.keys():
                        repair_codes.add(k)
                        pool.setdefault(k,[])
        active = set(pool)|set(held)
        if active-market.keys():
            raise ValueError(f"{d} 缺行情 {sorted(active-market.keys())[:5]}")
        for k,pos in held.items():
            if actions and (str(d),k) in actions:
                dividend,ratio=actions[str(d),k]
                credit=pos["qty"]*dividend
                cash+=credit
                pos["qty"]=round(pos["qty"]*ratio)
                for field in ("price","peak","ref","anchor","mark"):
                    pos[field]=(pos[field]-dividend)/ratio
                if 'high93' in pos:pos['high93']=(pos['high93']-dividend)/ratio
                if 'stop92' in pos:pos['stop92']=(pos['stop92']-dividend)/ratio
                if 'tr92' in pos:pos['tr92']=[v/ratio for v in pos['tr92']]
                if 'ranges' in pos:
                    pos['ranges']=[x/ratio for x in pos['ranges']]
                    if 'prev_close' in pos and config.get('hold')=='quarter':pos['prev_close']=(pos['prev_close']-dividend)/ratio
                if 'floor' in pos:pos['floor']=(pos['floor']-dividend)/ratio
                if trace:
                    trace(kind="权益",day=str(d),index=0,code=k,side="权益",route=pos["s"],
                          cause="除权除息",detail=f"每股派 {dividend:g} 元，股数乘 {ratio:g}",
                          position=pos.copy(),credit=credit,cash=round(cash,2))
            if abs(market[k][0][6]-pos["mark"])>.011:
                raise ValueError(f"{d} {k} 昨收不连续，请核对除权及停牌")
            pos["age"]+=1
        sold = set()
        vol, amt = defaultdict(float), defaultdict(float)
        seen_full=set()
        def missed(code,idx,reason_):
            if "misses" in config and code not in seen_full:
                seen_full.add(code)
                config["misses"].append([str(d),code,idx,reason_,sorted(held),sorted(c for c in held if c in order and order[c][0]=="卖")])
        blocked = pause>0
        pause = max(0,pause-1)
        def record(kind, k, detail="", **extra):
            if trace is not None:
                side, route, cause, _ = order[k]
                if name=="G" and config.get("dynamic") and side=="买" and kind=="信号":
                    extra.update(limits=limits,prior_dd=100*(1-last/highwater))
                trace(kind=kind, day=str(d), index=i, code=k, side=side, route=route,
                      cause=cause, detail=detail, position=held.get(k, {}).copy(), **extra)

        limit=config.get("bars",{}).get(str(d),48)
        if not 1<=limit<=48:raise ValueError("已完成柱数非法")
        for i,time in enumerate(TIMES[:limit]):
            # 仅用当前开盘和上一根已完成的信息。无成交的柱不撮合。
            allow_buy=not blocked and ('pulse' not in config or config['pulse'][str(d),i][3])
            def exposure():
                return sum(market[k][i][0]*x["qty"] for k,x in held.items())
            for k in sorted(order, key=lambda k: order[k][0]=="买"):
                side,s,why,anchor = order[k]
                o,h,l,c,v,a,p,u,b,m,f,g = market[k][i]
                buy = side=="买"
                gap_mode=config.get("gap_wait")
                wait=config.get("delay_exit")
                low=config.get("low_rule")
                if low and not buy and i<3:
                    opening=market[k][0]
                    wait=0<opening[0]<opening[6] and (not i or low!="five")
                    if wait and i and low in ("hold","lead"):
                        prev=market[k][i-1]
                        wait=prev[4]>0 and (prev[3]>=max(opening[0],amt[k]/vol[k]) if low=="hold"
                                            else 100*(prev[3]/prev[6]-1)>prev[11])
                if gap_mode and not buy and i<3:
                    opening=market[k][0]
                    wait=opening[4]>0 and ((opening[0]<opening[6])==(gap_mode=="低开"))
                    if wait and i and config.get("gap_strength"):
                        # 只使用已经结束的柱，失守开盘价或分时均价即放行。
                        prev=market[k][i-1]
                        wait=prev[4]>0 and prev[3]>=max(opening[0],amt[k]/vol[k])
                if (not buy and s=="S7" and wait and
                    why in ("趋势破坏","首三柱承接失败") and held[k]["age"]==2
                    and held[k].get("failed_day") and i<3 and o>held[k]["price"]*.93):
                    continue
                if not v or (o>=u if buy else o<=b):
                    record("受阻", k, "无成交量" if not v else ("涨停无法买入" if buy else "跌停无法卖出"))
                    if buy:
                        del order[k]
                    continue
                price = min(u,ceil(o*(1+slip)*100)/100) if buy else max(b,floor(o*(1-slip)*100)/100)
                if audit:
                    if not b<=o<=u or not l<=o<=h:
                        record("受阻",k,"开盘超出有效价格区间")
                        if buy:del order[k]
                        continue
                    price=audited_fill(o,h,l,u,b,buy,slip)
                if buy:
                    if k not in held and (name=="S4" or config.get("three_only")) and len(held)>=3:
                        missed(k,i-1,"同柱名额用尽")
                        record("受阻", k, "已达三股上限")
                        del order[k]
                        continue
                    cap,total,risk,stop,*_ = rules[s]
                    if name=="G":
                        cap,total,risk = limits
                    if config.get("allocation"):
                        cap=config["allocation"]
                        mode=config.get("restore")
                        if mode in ("Both","Either") and last<=highwater*(1-config.get("restore_dd",.05)):
                            score=int(updays>=2)+int(min(config["breadth_cap"].get(yesterday) or [0])>=config.get("wide_line",.60))
                            if config.get("smooth92"):
                                width=min(config["breadth_cap"].get(yesterday) or [0])
                                cap*=.5+.25*(updays>=2)+.25*max(0,min(1,(width-.5)/.2))
                            else:
                                cap*=.5 if not score else .8 if mode=="Both" and score==1 else 1
                        elif mode=="Steps":
                            cap*=.4 if last<=highwater*.92 else .6 if last<=highwater*.95 else .8 if last<=highwater*.97 else 1
                        elif mode=="Rebound" and last<=highwater*.95:
                            cap*=.8 if updays>=2 else .5
                        elif mode=="Wide":
                            if last<=highwater*.95 and min(config["breadth_cap"].get(yesterday) or [0])<.60:cap/=2
                        elif config.get("breadth_cap") is not None and mode is None and min(config["breadth_cap"].get(yesterday) or [0])<.60:
                            cap=15
                        if config.get("reduce") and last<=highwater*.95:
                            cap/=2
                        elif config.get("recover") and last<=highwater*.975:
                            cap=15
                        risk,total=stop*cap/100,100
                    if "risk_limit" in config:
                        risk=min(risk,config["risk_limit"])
                    used = exposure()
                    budget = min(last*cap/100,last*risk/stop,last*total/100-used,cash-5)
                    if why in ("趋势加仓","二次确认加仓"):
                        if k not in held or price<=held[k]["price"]:
                            record("受阻", k, "加仓开盘价未超过成本")
                            del order[k]
                            continue
                        if config.get("ladder") and not held[k].get("steps"):
                            budget=min(budget,last*min(cap/100,risk/stop)*.25)
                        budget = min(budget,last*min(cap/100,risk/stop)-held[k]["qty"]*o)
                        if config.get("scale_profit") and held[k].get("small_add"):budget*=.5
                        if config.get("half_add"):budget*=.5
                    elif s=="S7":
                        budget *= config.get("first_fraction",.25 if config.get("probe") else .5)
                    qty = floor(budget/(price*(1+commission)*100))*100
                    if qty < (200 if k.startswith(("688","689")) else 100):
                        record("受阻", k, "可用预算不足最小买入量")
                        del order[k]
                        continue
                    if k in held:
                        pos=held[k]
                        pos["price"]=(pos["price"]*pos["qty"]+qty*price)/(pos["qty"]+qty)
                        pos["qty"]+=qty
                        pos["added"]=True
                        if config.get("ladder"):
                            pos["steps"]=pos.get("steps",0)+1
                    else:
                        held[k]=dict(price=price,peak=price,anchor=anchor,ref=p,qty=qty,s=s,age=1,added=False)
                    # 当日新购部分冻结；保守地将整笔合并仓位延至下一日处理。
                    held[k]["locked"]=d
                    if config.get("repair") and why!="趋势加仓":
                        repair.pop(k,None)
                        held[k]["retry"]=why=="趋势修复重买"
                    if why not in ("趋势加仓","二次确认加仓") and (config.get("confirm15") or config.get("add15")):
                        held[k]["entry_bar"]=i
                else:
                    if held[k]["locked"]==d:
                        record("受阻", k, "T+1 当日仓位冻结")
                        continue
                    remaining=held[k]["qty"]
                    half=remaining//200*100
                    if why=="分批止盈" and half>0 and price>held[k]["price"]:
                        qty=half
                        held[k]["qty"]-=qty
                    else:
                        if (config.get("repair") and s=="S7" and not held[k].get("retry")
                                and why in ("成本止损","趋势破坏","首三柱承接失败") and price<held[k]["price"]):
                            repair[k]=session
                        qty=held.pop(k)["qty"]
                        sold.add(k)
                        last_exit[k]=session
                value = qty*price
                fee = max(5,value*commission)+(0 if buy else value*TAX)
                if audit:
                    tax=.001 if str(d)<'2023-08-28' else .0005
                    fee=round(max(5,value*commission),2)+(0 if buy else round(value*tax,2))
                cash += (-value if buy else value)-fee
                record("成交", k, price=price, qty=qty, fee=round(fee,2), cash=round(cash,2),
                       budget=round(budget,2) if buy else None, **(dict(opening=o,low=l,high=h,volume=v) if audit else {}))
                del order[k]
                count+=1
                fills.writerow([name,d,time,k,side,s,qty,price,round(fee,2),why])
            for k in sorted(active):
                bar=market[k][i]
                vol[k]+=bar[4]
                amt[k]+=bar[5]
                if k not in held or not bar[4] or k in order:
                    continue
                x=held[k]
                avg=amt[k]/vol[k]
                why=reason(x,bar,avg,i,phase,rules)
                if config.get("run93") and x["s"]=="S7" and (why=="止盈" or x.get("run93")):
                    if config["run93"]=="run":
                        strong=i>=2 and all(r[4]>0 and 100*(r[3]/r[6]-1)>r[11]>0 for r in market[k][i-2:i+1])
                    else:
                        strong=bar[3]>=.99*max(r[1] for r in market[k][:i+1]) and 100*(bar[3]/bar[6]-1)>=bar[11]+3>3
                    if why in ("","止盈"):
                        if strong and bar[3]>=avg:
                            x["run93"]=True
                            why=""
                        elif x.get("run93"):why="龙头续持转弱"
                mode92=config.get("exit92")
                if mode92 and x["s"]=="S7":
                    if mode92=="vol":
                        prev=market[k][i-1][3] if i else bar[6]
                        spans=x.get("tr92",[])[-13:]+[max(bar[1],prev)-min(bar[2],prev)]
                        x["tr92"]=spans
                    gain=x["peak"]/x["price"]-1
                    if gain>=.10:
                        if mode92=="stage" and not why and bar[3]<=x["price"]*(1.2 if gain>=.30 else 1.1 if gain>=.20 else 1):
                            why="阶梯利润保护"
                        if mode92=="vol" and len(spans)==14 and not why:
                            width=max(.04*x["peak"],min(.09*x["peak"],4*sum(spans)/14))
                            x["stop92"]=max(x.get("stop92",0),x["peak"]-width)
                            if bar[3]<=x["stop92"]:why="波动利润保护"
                        if (mode92=="lead" and why in ("止盈","期限") and bar[11]>0
                                and 100*(bar[3]/bar[6]-1)>=bar[11]+3 and bar[3]>max(avg,bar[10])):
                            why=""
                if config.get("weak15") and x["s"]=="S7" and x["age"]==1 and not why:
                    x["observed"]=x.get("observed",0)+1
                    if x["observed"]==3 and bar[3]<min(avg,x["price"]):why="买后承接走弱"
                if config.get("fragile") and not why and x["s"]=="S7" and x["age"]==1:
                    x["samples"]=x.get("samples",0)+1
                    if x["samples"]==3 and bar[3]<min(avg,x["price"],bar[10]):
                        why="首三柱承接失败"
                if config.get('transfer') and x['s']=='S7':
                    factor=config['transfer']
                    if factor=='ATR':
                        prev=market[k][i-1][3] if i else bar[6]
                        spans=x.get('ranges',[])[-13:]+[max(bar[1],prev)-min(bar[2],prev)]
                        x['ranges']=spans
                        if why in ('趋势破坏','首三柱承接失败') and bar[3]>=bar[10]*(.98 if why=='趋势破坏' else 1)-sum(spans)/len(spans):why=''
                    if why in ('趋势破坏','首三柱承接失败'):
                        if factor=='双柱' and (not i or not market[k][i-1][4] or market[k][i-1][3]>=bar[10]*(.98 if why=='趋势破坏' else 1)):why=''
                        if factor=='次日' and x['age']==1:
                            x['review']=True
                            why=''
                    if x['age']==2 and x.pop('review',False) and not why and bar[3]<min(avg,x['price'],bar[10]):why='次日承接失效'
                if x["s"]=="S7" and x["peak"]>=1.10*x["price"]:
                    if config.get("protect_win") and not why and bar[3]<=x["price"]+.5*(x["peak"]-x["price"]):
                        why="高浮盈保留一半"
                    if config.get("run_win") and why in ("止盈","期限") and bar[3]>max(avg,bar[10]):
                        why=""
                if not why and config.get("guard_profit"):
                    gain=x["peak"]/x["price"]-1
                    if gain>=.05 and bar[3]<=x["price"]*(1+(gain/2 if gain>=.10 else 0)):
                        why="阶段保护"
                if (not why and config.get("slice_profit") and not x.get("sliced")
                        and x["locked"]!=d and x["qty"]>=(400 if k.startswith(("688","689")) else 200)
                        and bar[3]>=x["price"]*(1+rules[x["s"]][4]/200)):
                    why="分批止盈"
                    x["sliced"]=True
                if not why and (config.get("fade") or config.get("close_fade")) and x["peak"]>=1.05*x["price"] and bar[3]<avg:
                    if (config.get("fade") and i>=2 and all(r[4]>0 for r in market[k][i-2:i])
                            and market[k][i-2][3]>market[k][i-1][3]>bar[3] and 100*(bar[3]/bar[6]-1)<bar[11]):
                        why="盈利趋势衰减"
                    if config.get("close_fade") and i>=45 and bar[3]<bar[9]:
                        why="尾盘盈利衰减"
                if not why and config.get("open_loss") and x["age"]==2 and i==0 and bar[0]<x["price"]:
                    why="次日低于成本"
                if (not why and x["s"]=="S7" and x["age"]==1 and i==x.get("entry_bar",-10)+add_bars-1
                        and all(r[4]>0 for r in market[k][i-add_bars+1:i+1])):
                    x["positive15"]=bar[3]>x["price"]
                    if (config.get("add15") and allow_buy and i<46 and x["positive15"] and bar[3]>avg
                            and (not config.get("sustain") or all(r[3]>x["price"] for r in market[k][i-2:i]))
                            and (not config.get("add_volume") or 2*bar[4]>market[k][i-1][4]+market[k][i-2][4])
                            and (not config.get("add_relative") or 100*(bar[3]/bar[6]-1)>bar[11]>=0)):
                        if config.get("scale_profit"):x["small_add"]=bar[3]<1.01*x["price"]
                        order[k]=("买","S7","趋势加仓",0)
                        record("信号",k,avg=avg)
                        continue
                retry=config.get("retry93")
                if retry and x["s"]=="S7" and not x["added"]:
                    if x["age"]==1 and retry=="next":
                        x["high93"]=max(r[1] for r in market[k][:i+1])
                    elapsed=i-x["entry_bar"]+1
                    ready=(x["age"]==1 and ((retry=="30" and elapsed==6) or
                           (retry=="pm" and i==24 and elapsed>3))) or (
                           retry=="next" and x["age"]==2 and bar[3]>x.get("high93",float("inf")))
                    if ready and not why and allow_buy and i<46 and bar[3]>max(avg,x["price"]) and not x.get("attempt93"):
                        x["attempt93"]=True
                        order[k]=("买","S7","二次确认加仓",0)
                        record("信号",k,avg=avg)
                        continue
                mode=config.get("hold")
                if mode=='sleader' and x['s']!='S6':mode=None
                if config.get('early') and not why and x['s']=='S6' and x['age']==2:
                    from cycle_rules import weak
                    if weak(market[k],i):why='早期失效'
                median=config.get('medians',{}).get(str(yesterday))
                if config.get('bear') and median is not None and median<=-1 and bar[3]<min(avg,bar[6]) and why in ('','期限'):
                    why='下跌市走弱'
                    x['weak_median']=median
                if mode in ('quarter','stairs'):
                    from exit_trials import adjust
                    why=adjust(mode,x,market[k],i,why,rules)
                    if mode=='stairs':mode=None
                if mode=='atr':
                    # 用持仓期间最近十四根有效五分钟柱，包含隔夜跳空。
                    prev=x.get('prev_close',bar[6]) if i else bar[6]
                    spans=x.get('ranges',[])[-13:]+[max(bar[1],prev)-min(bar[2],prev)]
                    x.update(ranges=spans,prev_close=bar[3])
                    if len(spans)==14 and x['peak']>=x['price']*(1+rules[x['s']][5]/100):
                        x['atr']=sum(spans)/14
                        x['floor']=max(x.get('floor',0),x['peak']-3*x['atr'])
                        if bar[3]<=x['floor'] and why in ('','止盈','期限'):why='ATR移动止盈'
                can_extend=why in ("止盈","期限") or (mode=="adaptive" and why=="盈利回撤")
                if mode and (can_extend or (not why and x.get("extension"))):
                    c,p,m5,m20,g=bar[3],bar[6],bar[9],bar[10],bar[11]
                    trigger=x.get("extension",why)
                    strong=c>max(x["price"],avg,m5) and m5>m20
                    # 首次确认仍使用实时均价。续持后只在尾盘复核五日趋势，风险退出优先。
                    if mode=="daily" and "extension" in x:
                        strong=i<45 or (c>m5 and m5>m20)
                    if mode=='sleader':
                        from cycle_rules import leading
                        strong=strong and leading(market[k],i)
                    if mode=='chief':
                        from exit_trials import leading
                        strong=strong and leading(market[k],i)
                    if mode=='front':
                        strong=strong and 100*(c/p-1)>=g+3 and g>=0
                    if mode in ('atr','quarter'):
                        strong=strong and trigger=='止盈' and 'floor' in x and c>x['floor']
                    if mode=="adaptive":
                        recent=market[k][max(0,i-5):i]
                        trail=rules[x["s"]][5]
                        margin=min(trail/2,100*(max((r[1] for r in recent),default=c)-min((r[2] for r in recent),default=c))/c)
                        strong=strong and i>=5 and c>x["peak"]*(1-(trail+margin)/100)
                    if mode=="half":
                        min_qty=200 if k.startswith(("688","689")) else 100
                        strong=strong and trigger=="止盈" and ("extension" in x or (x["qty"]>=2*min_qty and x["locked"]!=d))
                    if mode=="expiry":strong=strong and trigger=="期限"
                    if mode=="relative":strong=strong and 100*(c/p-1)>g>=0
                    if mode=="volume":
                        recent=market[k][max(0,i-3):i]
                        strong=strong and i>=3 and c>p and bar[4]*3>=sum(t[4] for t in recent)
                    if strong and x["age"]-x.get("since",x["age"])<5:
                        if "extension" not in x:
                            x.update(extension=trigger,since=x["age"])
                            if trace:
                                trace(kind="续持",day=str(d),index=i,code=k,side="持",route=x["s"],cause=trigger,
                                      position=x.copy(),avg=avg,detail="",checks=[["原退出条件",trigger],
                                      ["收盘 / 成本 / 均价",f"{c:.3f} / {x['price']:.3f} / {avg:.3f}"],
                                      ["昨五日线 > 二十日线",f"{m5:.3f} > {m20:.3f}"],
                                      ["涨幅 / 主行业",f"{100*(c/p-1):.2f}% / {g:.2f}%" if isfinite(g) else "行业缺报"],
                                      ["本柱量 / 前三柱均量",f"{bar[4]:.0f} / {sum(t[4] for t in market[k][max(i-3,0):i])/3:.0f}" if i>=3 else "不足三柱"]])
                            if mode=="half":
                                order[k]=("卖",x["s"],"分批止盈",0)
                                record("信号",k,avg=avg,phase=phase)
                        continue
                    if "extension" in x:why="续持结束"
                if why:
                    if (config.get("delay_exit") or config.get("gap_wait") or config.get("low_rule")) and x["age"]==1:
                        x["failed_day"]=True
                    order[k]=("卖",x["s"],why,0)
                    record("信号", k, avg=avg, phase=phase)
                elif (x["s"]=="S7" and not config.get("no_add") and not config.get("add15")
                      and (not config.get("confirm15") or x.get("positive15"))
                      and not x.get("extension") and allow_buy and (not x["added"] or
                      (config.get("ladder") and x.get("steps")==1 and x["locked"]!=d and bar[3]>=1.03*x["price"])) and i<46 and i>0
                      and (not config.get("quality_add") or
                           (bar[3]>avg and 100*(bar[3]/bar[6]-1)>bar[11]>=0 and bar[3]>=x["price"]*1.03))
                      and (name!="G" or (bar[3]>=avg and bar[11]>=0))
                      and x["age"]>1 and market[k][i-1][3]<=bar[9]<bar[3] and bar[3]>x["price"]):
                    order[k]=("买","S7","趋势加仓",0)
                    record("信号", k, avg=avg)
            full=config.get("three_only") and len(held)>=3
            if allow_buy and (not full or "misses" in config or config.get("swap") or config.get("queue_exit")):
                replacing=False
                candidates=pool.items()
                if config.get("relative_rank"):
                    # 同柱信号按已完成柱的个股超行业涨幅排序，缺行业排末。
                    def priority(item):
                        bar=market[item[0]][i]
                        return bar[11]-100*(bar[3]/bar[6]-1) if isfinite(bar[11]) else float("inf")
                    candidates=sorted(candidates,key=priority)
                for k,routes in candidates:
                    if k in held or k in sold or k in order or not vol[k]:
                        continue
                    if session-last_exit.get(k,-10000)<=config.get("cooldown",0):
                        continue
                    seq=market[k]
                    avg=amt[k]/vol[k]
                    if config.get("pullback") and not (i>0 and seq[i-1][3]>avg and seq[i][2]<=avg<=seq[i][3]):
                        continue
                    if (config.get("require_sector") and not isfinite(seq[i][11])) or seq[i][11] < config.get("theme",-100):
                        continue
                    if i<6 and config.get("open_filter"):
                        gate=config["open_filter"]
                        if (gate=="five" and i==0) or (gate=="quarter" and i<3):continue
                        if gate=="fade" and seq[i][3]<(1-config.get("fade_limit",.01))*max(r[1] for r in seq[:i+1]):continue
                        if gate=="slope" and (vol[k]<=seq[i][4] or avg<(amt[k]-seq[i][5])/(vol[k]-seq[i][4])):continue
                        if gate=="retest" and not (i and seq[i][4]<seq[i-1][4] and seq[i][2]<=avg<=seq[i][3]):continue
                    quality=config.get("quality")
                    if quality=="firm" and seq[i][3]<(seq[i][1]+seq[i][2])/2:continue
                    if quality=="near" and abs(seq[i][3]-avg)>.01*avg:continue
                    if quality=="quiet" and (i<2 or not min(seq[i-1][4],seq[i-2][4]) or seq[i][4]>seq[i-1][4]+seq[i-2][4]):continue
                    if config.get("edge_entry") and not 100*(seq[i][3]/seq[i][6]-1)>seq[i][11]:
                        continue
                    if name=="G" and (seq[i][3]<avg or not seq[i][11]>=0):
                        continue
                    # G 在同一根柱只选一个已触发的主策略，成交后不换退出规则。
                    for s in routes:
                        if name=="S78" and s=="S8" and session-last_exit.get(k,-10000)<=5:
                            continue
                        if s in config.get("exclude",()):
                            continue
                        if s=="S7" and config.get("dry") and (i<3 or
                                not all(r[4]>0 for r in seq[i-3:i+1]) or
                                seq[i][4]*3>=sum(r[4] for r in seq[i-3:i])):
                            continue
                        if s=="S7" and config.get("near20") and seq[i][3]>seq[i][10]*1.01:
                            continue
                        if s=="S7" and config.get("support7") and (i<2 or not (
                                seq[i][3]>=seq[i-1][3]>=seq[i-2][3] and seq[i][3]>seq[i][0]
                                and all(r[4]>0 for r in seq[i-2:i+1]))):
                            continue
                        if config.get('transfer')=='承接':
                            from zd import support
                            if not support(seq,i+1):continue
                        if signal(s,i,seq,avg):
                            if s=='S6' and config.get('entry_check') and not config['entry_check'](str(d),k,i,seq,avg):
                                continue
                            if full:
                                missed(k,i,"信号时满仓")
                                if config.get("swap"):
                                    if replacing or any(c in order and order[c][0]=="卖" for c in held) or i>=47 or 100*(seq[i][3]/seq[i][6]-1)-seq[i][11]<2:break
                                    weak=[]
                                    for code,pos in held.items():
                                        r=market[code][i]
                                        if code in order or pos["locked"]==d or not r[4] or r[3]>=pos["price"]:continue
                                        excess=100*(r[3]/r[6]-1)-r[11]
                                        if excess<0:weak.append((excess,code))
                                    if not weak:break
                                    victim=min(weak)[1]
                                    order[victim]=("卖",held[victim]["s"],"弱股换出",0)
                                    record("信号",victim)
                                    replacing=True
                                elif not (config.get("queue_exit") and any(code in order and order[code][0]=="卖" and pos["locked"]!=d for code,pos in held.items())):break
                            if config.get("reserve") and len(held)+sum(c not in held for c in order)>=2 and 100*(seq[i][3]/seq[i][6]-1)-seq[i][11]<2:break
                            order[k]=("买",s,"首次确认",min(x[2] for x in seq[:i+1]))
                            if trace is not None:
                                note=next(text for label,_,code,text in watch if label==(s if name=="S78" else name) and code==k)
                                record("信号", k, note=note, selected=str(yesterday), avg=avg)
                            break
                    if k in repair_codes and k not in order and 3<=i<46:
                        bar=seq[i]
                        recent=seq[i-3:i]
                        if (all(r[4]>0 for r in recent) and 3*bar[4]>sum(r[4] for r in recent)
                                and bar[3]>max(avg,bar[10],max(r[1] for r in recent))
                                and 100*(bar[3]/bar[6]-1)>bar[11]>=0):
                            order[k]=("买","S7","趋势修复重买",bar[2])
                            record("信号",k,avg=avg)
                if "shuffle_seed" in config and len(order)>1:
                    shuffle_competing(order,held,config["shuffle_seed"],d,i)
                if config.get("tie"):
                    fresh=[c for c in order if order[c][0]=="买" and c not in held]
                    if len(fresh)>max(1,3-len(held)):
                        def tie_score(c):
                            seq=market[c]
                            _,h,l,close,_,_,p,u,_,_,_,sector=seq[i]
                            mode=config["tie"]
                            if mode=="Flow":return amt[c]
                            if mode=="Room":return u/close
                            if mode=="Sector":return sector
                            if mode=="Close":return (close-l)/(h-l) if h>l else 0
                            if mode in ("Lead","Calm"):
                                return (100*(close/p-1)-sector)*(1 if mode=="Lead" else -1)
                            high=max(r[1] for r in seq[:i+1])
                            if mode=="Pull":return close/high
                            return (min(r[2] for r in seq[:i+1])-high)/p
                        for c in sorted(fresh,key=tie_score,reverse=True):
                            order[c]=order.pop(c)
        for k,x in held.items():
            x["mark"]=market[k][limit-1][3]
        nav=cash+sum(x["qty"]*x["mark"] for x in held.values())
        dd=1-nav/peak
        if limit==48 and nav<=last*(1-config.get("daily",2 if name=="G" else 3)/100):
            pause=2
        if limit==48 and dd>=config.get("dd",8 if name=="G" else 12)/100:
            pause=max(pause,5)
            for k,x in held.items():
                order[k]=("卖",x["s"],"账户回撤",0)
                record("信号", k, drawdown=dd*100)
            peak=nav
        peak=max(peak,nav)
        updays=updays+1 if nav>last else 0
        last=nav
        highwater=max(highwater,nav)
        worst=max(worst,1-nav/highwater)
        curve.writerow([name,d,round(nav,2),round(cash,2),len(held),round((1-nav/highwater)*100,4),pause,
                        "|".join(sorted(order))])
    if "ledger" in config:
        if config.get("restore") in ("Rebound","Both","Either"):config["ledger"]["updays"]=updays
        if config.get("repair"):config["ledger"]["repair"]=repair
        config["ledger"].update(held=held,pending=order,cash=cash,pause=pause,last_exit=last_exit,last=last,peak=peak,
                                highwater=highwater,worst=worst,count=count,session=session)
    if previous is None or next(stream,None) is not None:
        raise ValueError("日表和五分钟日历不匹配")
    return name,count,round(100*(last/CASH-1),4),round(worst*100,4),len(held)


if __name__=="__main__":
    if len(sys.argv)!=5:
        raise SystemExit("用法：py backtest.py 日线.csv 五分钟.csv 新结果目录 全部或策略编号")
    using=ALL if sys.argv[4]=="全部" else (sys.argv[4],)
    if not set(using)<=set(ALL):
        raise SystemExit("策略编号错误")
    with open(sys.argv[1],encoding="utf-8-sig",newline="") as f:
        days=list(replay(csv.DictReader(f)))
    if len(days)<2:
        raise ValueError("至少需要26个交易日")
    path=Path(sys.argv[3])
    path.mkdir()
    with (path/"成交.csv").open("w",encoding="utf-8-sig",newline="") as a, (path/"净值.csv").open("w",encoding="utf-8-sig",newline="") as b:
        fills,curve=csv.writer(a),csv.writer(b)
        fills.writerow("策略 日期 柱末时刻 代码 方向 路线 数量 价格 费用 原因".split())
        curve.writerow("策略 日期 权益 现金 持股数 历史回撤百分比 暂停余日 未决退出".split())
        results=[]
        for name in using:
            with open(sys.argv[2],encoding="utf-8-sig",newline="") as f:
                rows=csv.DictReader(f)
                if rows.fieldnames!=FIELDS:
                    raise ValueError("五分钟表头应为 "+",".join(FIELDS))
                results.append(simulate(name,days,rows,fills,curve))
    with (path/"汇总.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerow("策略 成交次数 收益百分比 最大回撤百分比 期末持股数".split())
        writer.writerows(results)
