"""本机复盘服务。默认合成演示，可传入含日线和五分钟表的目录。"""
import csv
import os
import re
import json
import random
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from backtest import ALL, FIELDS, RULE, TIMES, bars, simulate
from screeners import replay

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "演示数据"


def read(folder, name):
    with (folder / (name+".csv")).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def demo(rows):
    """保留原测试首段，扩展波动、加仓和退出场景。"""
    rng = random.Random(36)
    days = sorted(set(r["日期"] for r in rows))
    last, prev = {}, {}
    for r in rows:
        k = r["代码"]
        j, i = days.index(r["日期"]), TIMES.index(r["时刻"])
        if not j and i < (3 if k=="000001" else 2 if k=="000007" else 1):
            last[k] = float(r["收"])
            continue
        o = last[k]
        if not i:
            o = round(o * (1.008 if j==1 else .984), 2)
        p = float(r["昨收"]) if not j else (last[k] if not i else prev[k])
        if not j:
            drift = (.0012 if i<18 else -.001 if i<31 else .0014) if k in ("000001","000007") else (-.002 if i<18 else .00085)
        elif j==1:
            drift = .0028 if i<16 else -.0016 if i<26 else .0023
        else:
            drift = .001 if i<9 else -.0046 if i<36 else .002
        lo, hi = round(p*.9,2), round(p*1.1,2)
        c = round(min(hi-.01,max(lo+.01,o*(1+drift+rng.gauss(0,.0038)))),2)
        if j==1 and i<2:
            c = round(p*(.998 if i==0 else 1.012),2)
        h = min(hi,round(max(o,c)+rng.uniform(0,.045),2))
        l = max(lo,round(min(o,c)-rng.uniform(0,.045),2))
        v = rng.randint(1200,8400)*100*(2 if i<5 else 1)
        prev[k] = p
        r.update(dict(zip(FIELDS[3:], [o,h,l,c,v,v*(o+c)/2,p,hi,lo,p,p,2 if j<2 else -1])))
        last[k] = c


def conditions(e, seq, name, rules=RULE, config=None):
    config=config or {}
    i,s,why,x=e["index"],e["route"],e["cause"],e["position"]
    o,h,l,c,v,a,p,u,b,m,f,g = seq[i]
    y=seq[i-1][3] if i else o
    r=100*(c/p-1)
    avg=e.get("avg",0)
    cap,total,risk,stop,target,trail,ttl=rules[s]
    if name=="G":
        cap,total,risk=e.get("limits",config.get("gcap",(12,48,.45)))
    rows=[]
    def add(label,value):
        rows.append([label,value])
    if why=="首次确认":
        if config.get("top"):add("候选名次上限",str(config["top"]))
        if config.get("theme",-100)>-100:add("额外题材过滤",f"{g}% ≥ {config['theme']}%")
        window={"S1":"1–12","S2":"1–6","S3":"2–24","S4":"1–24","高位":"1–9","低位":"3–24","S6":"3–46","S7":"1–46","S8":"1–24"}
        add("交易窗口",f"第 {i+1} 根 ∈ {window[s]}")
        if s in ("S1","S2"):
            pct=98 if s=="S1" else 97
            add("收盘接近涨停",f"{u*pct/100:.4f} ≤ {c} < {u}")
        if s=="S3":
            add("日内低点",f"{min(t[2] for t in seq[:i+1])} ≤ {p*.97:.4f}")
            add("上穿均价仍低于昨收",f"{y} ≤ {avg:.4f} < {c} < {p}")
        if s in ("S4","高位","低位"):
            add("个股涨幅",f"{r:.2f}% ≥ {2 if s=='低位' else 5}%")
        if s=="低位":
            add("突破前两柱",f"{c} > {max(t[1] for t in seq[:2])}")
        if s=="S6":
            add("低点回踩均价",f"{l} ≤ {avg*1.005:.4f}")
        if s=="S7":
            add("回踩昨二十日线",f"{l} ≤ {f*1.01:.4f}")
            add("收回昨二十日线",f"{c} ≥ {f}")
        if s=="S8":
            add("高于昨收",f"{c} > {p}")
        if s in ("S2","S6","S7"):
            add("价格抬升",f"{c} > {y}")
        if s not in ("S2","低位","S3"):
            add("分时均价",f"{c} {'≥' if s=='S7' else '>'} {avg:.4f}")
        if s in ("S6","S8"):
            add("强于题材",f"{r:.2f}% > {g}% {'>' if s=='S6' else '≥'} 0%")
        elif s in ("S1","S2","S4","高位","低位"):
            limit={"S2":"≥ 1","S4":"≥ 2","低位":"≥ 1"}.get(s,"> 0")
            add("题材涨幅",f"{g}% {limit}%")
    elif why=="趋势加仓":
        add("首次加仓 · 持仓日",f"第 {x['age']} 日 > 1")
        add("上穿昨五日线",f"{y} ≤ {m} < {c}")
        add("高于持仓成本",f"{c} > {x['price']:.4f}")
    elif why=="账户回撤":
        add("账户回撤",f"{e['drawdown']:.3f}% ≥ {config.get('dd',8 if name=='G' else 12)}%")
    else:
        base=x["price"]
        checks={
            "成本止损":("成本下跌 "+str(stop)+"%",f"{c} ≤ {base*(1-stop/100):.4f}"),
            "盈利回撤":("峰值回落 "+str(trail)+"%",f"{c} ≤ {x['peak']*(1-trail/100):.4f}"),
            "分批止盈":("目标止盈后保留底仓",f"持有 {x['qty']} 股，卖出约一半，若成交价不高于成本则全退"),
            "止盈":("达到目标且未封板",f"{base*(1+target/100):.4f} ≤ {c} < {u}"),
            "隔日走弱":("跌破昨收及均价",f"{c} < {min(p,avg):.4f}"),
            "题材转弱":("题材下跌",f"{g}% < 0%"),
            "反弹破底":("跌破信号低点",f"{c} < {x['anchor']}"),
            "共振消失":("题材不再上涨",f"{g}% ≤ 0%"),
            "情绪或分时失效":("情绪退潮或跌破均价与昨收",f"{e['phase']} · {c} / {avg:.3f} / {p}"),
            "弱于下跌题材":("个股弱于题材",f"{r:.2f}% < {g}% < 0%"),
            "早期失效":("第二日早盘连续两柱低于均价并跑输行业",f"收盘 {c} / 均价 {avg:.3f} · 涨幅 {r:.2f}% / 行业 {g:.2f}%"),
            "趋势破坏":("跌破昨二十日线的98%",f"{c} < {f*.98:.4f}"),
            "事件失效":("跌破入场昨收",f"{c} < {x['ref']}"),
            "续持结束":("强势条件失效或达到五日上限",f"续持 {x['age']-x.get('since',x['age'])} 日 · 收盘 {c} / 均价 {avg:.3f} / 五日线 {m:.3f}"),
            "期限":("尾盘持有到期",f"{x['age']} 天 ≥ {ttl} 天")}
        if why=='下跌市走弱':add('前日五日中位数 / 收盘低于均价和昨收',f"{x['weak_median']:.3f}% ≤ −1% · {c} < {min(avg,p):.3f}")
        elif why=='阶段锁盈':add('阶段 / 收盘 / 锁盈线',f"{x['step']} 档 · {c} ≤ {x['floor']:.4f}")
        elif why=='ATR移动止盈':add('收盘 / 单向止盈线 / ATR14',f"{c} ≤ {x['floor']:.4f} · {x['atr']:.4f}")
        else:add(*checks[why])
        if why in ("题材转弱","共振消失","事件失效"):
            add("跌破分时均价",f"{c} < {avg:.4f}")
        if why=="盈利回撤":
            add("峰值已激活跟踪",f"{x['peak']} ≥ {base*(1+trail/100):.4f}")
        add("持仓成本",f"{base:.4f} 元")
    if e["side"]=="买":
        if name=="G":
            add("综合策略过滤",f"{c} ≥ {avg:.4f} · {g}% ≥ 0%")
        if "prior_dd" in e:add("昨收回撤 / 切换线",f"{e['prior_dd']:.3f}% / 4%")
        add("单股 / 总仓上限",f"{cap}% / {total}%")
        add("计划风险 / 止损",f"{risk}% / {stop}%")
    return rows


class Rows(list):
    def writerow(self, row):
        self.append(row)


def build(folder, rich=False):
    audit={}
    daily=list(replay(read(folder,"日线"),audit=audit))
    minutes=read(folder,"五分钟")
    if rich:
        demo(minutes)
    from itertools import groupby
    market={d:bars(group) for d,group in groupby(minutes,lambda r:r["日期"])}
    return dict(evaluate(daily,market),diagnostics=audit)


def evaluate(daily,market,actions=None,rules=RULE,slip=.001,using=ALL,config=None,compact=False):
    accounts={}
    for name in using:
        prior=(config or {}).get("history",{})
        events=list(prior.get("events",[]))
        signals={e["code"]:i for i,e in enumerate(events) if e["kind"]=="信号"}
        def trace(**e):
            k,d,i=e["code"],e["day"],e["index"]
            seq=market[d][k]
            if config and config.get('diagnose') and e['kind']=='信号' and e['side']=='买' and e['cause']=='首次确认':
                from quality import support, strength
                from math import isfinite
                args=(d,k,i,seq,e['avg'])
                e['entry']=dict(support=bool(support(*args)),leading=bool(strength(*args)),
                                industry=float(seq[i][11]) if isfinite(seq[i][11]) else None,
                                premium=round(100*(seq[i][3]/e['avg']-1),3))
            e["at"]=seq[i][3 if e["kind"] in ("信号","续持") else 0]
            if e["kind"] in ("信号","权益"):
                if e["kind"]=="信号":signals[k]=len(events)
                e["checks"]=conditions(e,seq,name,rules,config) if e["kind"]=="信号" else [["权益入账",str(round(e["credit"],2))+" 元"]]
            e["signal"]=len(events) if e["kind"] in ("权益","续持") else signals[k]
            if e["kind"]=="受阻":
                for prev in reversed(events):
                    if prev["code"]==k:
                        if prev["kind"]=="受阻" and prev["day"]==d and prev["detail"]==e["detail"]:
                            prev["end"]=i
                            return
                        break
            events.append(e)
        curve=Rows(prior.get("curve",[]))
        stats=simulate(name,daily,[],Rows(),curve,trace,markets=market,actions=actions,rules=rules,slip=slip,config=config)
        pool=sorted({k for _,picks,_ in daily[:-1] for label,_,k,_ in picks if label==name})
        accounts[name]=dict(events=events,curve=curve,stats=stats,pool=pool)
    if compact:
        from analysis import performance
        for acc in accounts.values():
            acc["deals"],acc["perf"]=performance(acc["curve"],acc["events"])
            acc["pool"]=sorted({e["code"] for e in acc["events"] if e.get("price")})
        return dict(accounts=accounts,times=TIMES,rules=rules,slip=slip)
    used={k for acc in accounts.values() for k in acc["pool"]}
    prices={k:{d:m[k] for d,m in market.items() if k in m} for k in sorted(used)}
    from analysis import enrich
    enrich(accounts,daily,prices,config)
    return dict(accounts=accounts,prices=prices,times=TIMES,rules=rules,slip=slip)


from versions import gtests
G_PATHS={"/focus/G-"+v for v in gtests}

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path.startswith('/tasks/') and self.headers.get("Origin")==f"http://127.0.0.1:{self.server.server_port}" and self.headers.get("Content-Type")=="application/json" and self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}':
            from center import start
            try:
                task,*dates=self.path[7:].split('/')
                if dates and (task!='years' or len(dates)!=2):
                    raise ValueError('日期参数错误')
                start(task,dates)
                self.send_response(202)
            except (ValueError,OSError):
                self.send_response(409)
            self.end_headers()
            return
        if self.path!="/experiment" or self.headers.get("Origin")!=f"http://127.0.0.1:{self.server.server_port}" or self.headers.get_content_type()!="application/json":
            return self.send_error(403)
        from experiments import LOCK,execute
        try:
            length=int(self.headers.get("Content-Length",0))
            if not 0<length<12000:raise ValueError("配置长度不正确")
            payload=json.loads(self.rfile.read(length))
            if not LOCK.acquire(False):raise ValueError("已有实验在运行，请稍候重试")
            try:
                data=json.dumps(execute(payload),ensure_ascii=False,default=str,allow_nan=False).encode()
            finally:
                LOCK.release()
        except (ValueError,TypeError,KeyError,OSError,OverflowError) as exc:
            data=json.dumps(dict(error=str(exc)),ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path=self.path.split("?")[0]
        try:
            if re.fullmatch(r"/stream(?:/watch|/[0-9]{6})?|/paper/(?:live|demo)(?:/[A-Za-z0-9-]+)?",path):
                from live_api import response
                data=response(path)
                mime="application/json"
            elif re.fullmatch(r"/periods/\d{4}-\d{2}-\d{2}",path):
                from market_sync import path as archive_path
                data=archive_path('周期报告',path.rsplit('/',1)[1]).read_bytes()
                mime='application/json'
            elif re.fullmatch(r"/reports(?:/\d{4}-\d{2}-\d{2})?",path):
                from paper_daily import dates
                from market_sync import path as archive_path
                data=(json.dumps(dates()).encode() if path=='/reports' else
                      archive_path('日报',path.rsplit('/',1)[1]).read_bytes())
                mime='application/json'
            elif re.fullmatch(r"/night/[0-9]{6}/[0-9]{4}-[0-9]{2}-[0-9]{2}",path):
                from night import chart
                data=json.dumps(chart(*path.split('/')[2:]),ensure_ascii=False,allow_nan=False).encode()
                mime='application/json'
            elif path=="/night/exits":
                report=ROOT.parent/'docs/night_exit.json'
                data=report.read_bytes() if report.exists() else b'null'
                mime='application/json'
            elif path=="/night/results":
                report=ROOT.parent/'docs/night.json'
                data=report.read_bytes() if report.exists() else b'null'
                mime='application/json'
            elif path=="/night":
                from night import reports
                data=json.dumps(reports(),ensure_ascii=False,allow_nan=False).encode()
                mime='application/json'
            elif path=="/core":
                from market_sync import load,path as archive_path
                from paper_daily import dates
                day=next((d for d in dates() if archive_path('周期报告',d).exists()),None)
                data=json.dumps(dict(
                    wide66=load('广度66','当前') if archive_path('广度66','当前').exists() else None,
                    size33=load('仓位33','当前') if archive_path('仓位33','当前').exists() else None,
                    both=load('双重恢复','当前') if archive_path('双重恢复','当前').exists() else None,
                    recovery=load('恢复观察','当前') if archive_path('恢复观察','当前').exists() else None,
                    double=load('双柱观察','当前') if archive_path('双柱观察','当前').exists() else None,
                    timing=load('加仓观察','当前') if archive_path('加仓观察','当前').exists() else None,
                    core=load('核心观察','当前') if archive_path('核心观察','当前').exists() else None,
                    rolling=load('周期报告',day)['rolling']['rows'] if day else {},
                    day=day),ensure_ascii=False,allow_nan=False).encode()
                mime='application/json'
            elif re.fullmatch(r"/library/(catalog|life|202[2-6])",path):
                from catalog import DEST
                name=path.split('/')[-1]+'.gz'
                local=DEST/name
                data=(local if local.exists() else ROOT.parent/'docs'/'library'/name).read_bytes()
                mime='application/json'
            elif path=="/studio.js":
                data=(ROOT/'studio.js').read_bytes()
                mime='text/javascript'
            elif path=="/duo":
                from duo import OUT
                local=OUT/'研究.json'
                bundled=ROOT.parent/'docs'/'duo.json'
                data=(local if local.exists() else bundled).read_bytes()
                if local.exists() and (b'"transfer":' not in data or b'"audit":' not in data):
                    # 旧本地报告不覆盖已发布的新版研究，也不替换本机受阻交易。
                    current=json.loads(data)
                    published=json.loads(bundled.read_bytes())
                    if not current.get('zd',{}).get('audit'):current['zd']=published['zd']
                    current.setdefault('transfer',published['transfer'])
                    data=json.dumps(current,ensure_ascii=False).encode()
                mime='application/json'
            elif path=="/caps":
                from cap_run import DEST
                local=DEST/'报告.json'
                source=local if local.exists() else ROOT.parent/'docs'/'cap.json'
                data=source.read_bytes()
                mime='application/json'
            elif path=="/center":
                from center import status
                data=json.dumps(status(),ensure_ascii=False).encode()
                mime="application/json"
            elif re.fullmatch(r"/audit/((carry|reset)202[2-6]|(latest|extend|final)2026)/([0-9]{6}|(S[1-8]|G)-[a-z]+)",path):
                from audit_view import chart,payload
                _,_,key,ident=path.split('/')
                data=chart(key,ident) if ident.isdigit() else payload(key,ident)
                mime="application/json"
            elif re.fullmatch(r"/replica/([0-9]{6}|(S[1-8]|G)-[a-z]+)",path):
                from center import ROOT as store,result
                data=(store/result()['folder']/(path.split('/')[-1]+'.json.gz')).read_bytes()
                mime="application/json"
            elif re.fullmatch(r"/daily/(auto|tdx|qq)/[0-9]{6}",path):
                from daily_cache import read_daily
                data=json.dumps(read_daily(path[-6:],path.split("/")[2]),ensure_ascii=False,allow_nan=False).encode()
                mime="application/json"
            elif path=="/market" or re.fullmatch(r"/market/[0-9]{6}",path):
                if not (ROOT/"全市场"/"统计"/"代码.json.gz").exists():
                    raise ValueError("全市场策略档案尚未生成。查看下载的真实行情，请切换到「历史日线」。")
                from market_catalog import status,stock
                data=(json.dumps(status(),ensure_ascii=False) if path=="/market" else stock(path[-6:])).encode()
                mime="application/json"
            elif re.fullmatch(r"/trial/(S[1-8]|G|[0-9]{6})",path):
                from market_sync import path as cache_path
                key=path.split("/")[-1]
                if not cache_path("统计","发布").exists():raise ValueError("试算核验中")
                if key.isdigit():
                    from market_run import chart
                    data=json.dumps(chart(key),allow_nan=False,separators=(',',':')).encode()
                else:data=cache_path("试算",key).read_bytes()
                mime="application/json"
            elif re.fullmatch(r"/exits(?:/(?:S[1-8]|G)-[a-z]+)?",path):
                from market_sync import path as cache_path,load
                if path=="/exits":
                    with (ROOT/"归因研究"/"旧期续持复核.csv").open(encoding="utf-8-sig") as f:
                        data=json.dumps([load("独立实验","续持"),load("卖后","清单"),list(csv.reader(f))[1:],load("卖后","配对")],ensure_ascii=False).encode()
                else:data=cache_path("卖后",path.split("/")[-1]).read_bytes()
                mime="application/json"
            elif path=="/archive" or re.fullmatch(r"/archive/202[2-6]/(?:[a-z]+|[0-9]{6})",path):
                from market_sync import load,path as cache_path
                if path=="/archive":
                    data=json.dumps([load('扩年','汇总'+str(y)) for y in range(2022,2027) if cache_path("扩年","汇总"+str(y)).exists()],ensure_ascii=False).encode()
                else:
                    _,_,year,key=path.split('/')
                    if key.isdigit():
                        from archive_api import chart
                        data=json.dumps(chart(year,key),allow_nan=False).encode()
                    else:data=cache_path('扩年',year+'-'+key).read_bytes()
                mime="application/json"
            elif path=="/comparison":
                from market_sync import path as cache_path
                from market_sync import load
                data=json.dumps([load('扩年',key) if cache_path('扩年',key).exists() else [] for key in ('同期','配对')]).encode()
                mime="application/json"
            elif path=="/defense":
                from market_sync import path as cache_path
                data=cache_path("独立实验","G防守").read_bytes()
                mime="application/json"
            elif path=="/gstudy" or path in G_PATHS:
                from market_sync import path as cache_path,load
                if path=="/gstudy":
                    study=load("独立实验","G汇总")
                    if cache_path("独立实验","G滚动").exists():study.append(load("独立实验","G滚动"))
                    data=json.dumps(study,ensure_ascii=False,allow_nan=False).encode()
                else:data=cache_path("独立实验",path.split("/")[-1]).read_bytes()
                mime="application/json"
            elif path=="/focus" or re.fullmatch(r"/focus/(?:S7|S8|G)-(?:base|regime|strength|sector|cool|touch|trail|order|trend|volume|relative|expiry|half|adaptive|daily|leader|reverse|retest|industry)",path):
                from market_sync import path as cache_path
                key="清单" if path=="/focus" else path.split("/")[-1]
                data=cache_path("独立实验",key).read_bytes()
                mime="application/json"
            elif path=="/profits":
                tables=[]
                for name in ("收益优化","独立起算","收益旧期复核","盈利集中度"):
                    with (ROOT/"归因研究"/(name+".csv")).open(encoding="utf-8-sig",newline="") as f:
                        tables.append(list(csv.reader(f))[1:])
                data=json.dumps(tables,ensure_ascii=False).encode()
                mime="application/json"
            elif re.fullmatch(r"/prior(?:/(?:base|regime|strength|cool|touch|trail))?",path):
                name="旧期复核" if path=="/prior" else "旧期成交"+path.split("/")[-1]
                table=ROOT/"归因研究"/(name+".csv")
                with table.open(encoding="utf-8-sig",newline="") as f:
                    data=json.dumps(list(csv.reader(f))[1:],ensure_ascii=False).encode()
                mime="application/json"
            elif re.fullmatch(r"/profits/(leader|reverse|retest|regime|base)",path):
                table=ROOT/"归因研究"/("收益旧期成交"+path.split("/")[-1]+".csv")
                with table.open(encoding="utf-8-sig",newline="") as f:
                    data=json.dumps(list(csv.reader(f))[1:],ensure_ascii=False).encode()
                mime="application/json"
            elif path=="/studies":
                table=ROOT/"年度结果"/"实验记录"/"时间切分与压力测试.csv"
                rows=[]
                if table.exists():
                    with table.open(encoding="utf-8-sig",newline="") as f:
                        rows=list(csv.reader(f))[1:]
                data=json.dumps(rows,ensure_ascii=False).encode()
                mime="application/json"
            elif path=="/schema":
                from experiments import schema,LABELS,FIELDS
                data=json.dumps(dict(defaults=schema(),labels=LABELS,ranges=FIELDS),ensure_ascii=False).encode()
                mime="application/json"
            elif re.fullmatch(r"/(annual|[0-9]{6})",path):
                result=ROOT/"年度结果"/(path[1:]+".json.gz")
                if not DEFAULT or not result.exists():
                    raise ValueError("年度回测尚未生成，请检查年度结果目录")
                data=result.read_bytes()
                mime="application/json"
            elif path in ("/demo","/test"):
                data=json.dumps(dict(build(SOURCE,path=="/demo" and DEFAULT),custom=not DEFAULT),default=str,allow_nan=False,ensure_ascii=False).encode()
                mime="application/json"
            elif path in ("/","/style.css","/app.js","/research.js","/lab.js","/market.js","/focus.js","/live.js"):
                data=(ROOT/("index.html" if path=="/" else path[1:])).read_bytes()
                mime={"/":"text/html","/style.css":"text/css","/app.js":"text/javascript","/research.js":"text/javascript","/live.js":"text/javascript","/focus.js":"text/javascript","/market.js":"text/javascript","/lab.js":"text/javascript"}[path]
            else:
                return self.send_error(404)
        except (ValueError,KeyError,IndexError,OSError,csv.Error,ImportError) as exc:
            data=json.dumps({"error":str(exc)},ensure_ascii=False).encode()
            mime="application/json"
        self.send_response(200)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        if data.startswith(bytes([31,139])):self.send_header("Content-Encoding","gzip")
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(data)


if __name__=="__main__":
    args=[s for s in sys.argv[1:] if s!="--quiet"]
    DEFAULT=not args
    if args:
        SOURCE=Path(args[0])
    port=int(os.environ.get("CANDLETRACE_PORT", "8766"))
    with ThreadingHTTPServer(("127.0.0.1",port),Handler) as server:
        url=f"http://127.0.0.1:{port}/"
        print(url,flush=True)
        if "--quiet" not in sys.argv:
            webbrowser.open(url)
        if DEFAULT and not os.environ.get("CANDLETRACE_NO_MONITOR") and (ROOT/"全市场"/"统计"/"代码.json.gz").exists():
            from threading import Thread
            def monitor():
                from live_feed import loop
                loop()
            Thread(target=monitor,daemon=True).start()
        if DEFAULT and not os.environ.get('CANDLETRACE_NO_MONITOR'):
            from threading import Thread
            from center import automatic
            Thread(target=automatic,daemon=True).start()
        server.serve_forever()
