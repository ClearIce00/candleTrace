"""只在收盘后用当日及过去的涨停原因构造题材代理。"""
from collections import defaultdict
from math import ceil
import json
from snapshot import ROOT


class Topics:
    def __init__(self,listing):
        self.listing=listing
        self.tags={}
        self.days={}
        self.n=0
        self.history=[]
        self.missing=[]

    def __call__(self,hist):
        self.history=self.history[-28:]+[hist[-1]]
        hist=self.history
        self.n+=1
        date,today=hist[-1]
        d=str(date)
        path=ROOT/'题材'/(d+'.json')
        labels=json.loads(path.read_text('utf8')) if path.exists() else {}
        if not labels:self.missing.append(d)
        for k,r in labels.items():
            tag=(r[0] or '').strip()
            if tag not in ('','无','其他','未知','-') and today.get(k,{}).get('z'):
                self.tags[k]=self.n,tag
        if len(hist)<20:return
        groups=defaultdict(list)
        scores={}
        for k,(j,g) in self.tags.items():
            if self.n-j>=20 or k not in today or k not in hist[-6][1]:continue
            scores[k]=today[k]['c']/hist[-6][1][k]['c']-1
            groups[g].append(k)
        groups={g:v for g,v in groups.items() if len(v)>=10}
        strong=sorted(groups,key=lambda g:-sum(scores[k] for k in groups[g])/len(groups[g]))[:ceil(len(groups)/5)]
        picks={}
        top=set()
        history=list(hist)
        for g,v in groups.items():
            leaders=sorted(v,key=lambda k:(-scores[k],k))[:3]
            top.update(leaders)
            hits=sum(today[k]['z'] for k in v)
            if g not in strong and (hits<3 or hits<=sum(hist[-2][1].get(k,{}).get('z',0) for k in v)):continue
            for k in leaders:
                if not today[k]['main'] or d<self.listing.get(k,'9999'):continue
                series=[x.get(k) for _,x in history]
                if not all(series):continue
                prices=[r['c'] for r in series]
                if prices[-1]<=sum(prices[-20:])/20:continue
                z=[r['z'] for r in series[-5:]]
                a=any(z) and not all(z[-3:])
                b=any(prices[i]>max(prices[i-19:i]) for i in range(19,len(prices)) if i>=len(prices)-10)
                if labels and (a or b):
                    picks[k]=[g,v,a,b,prices[-9:],today[k]['h'],today[k]['a']]
        self.days[d]=(picks,sorted(top))


def prepare(a,b):
    import duckdb,snapshot
    from reproduce import inputs
    folder=snapshot.extension() if a>'2026-12-18' else ROOT
    listing=dict(duckdb.sql(f"""select stock_code,min(d)::varchar from
        (select stock_code,date::date d,row_number() over(partition by stock_code order by date) n
         from '{folder}/daily.parquet' where stock_code like '00%' or stock_code like '60%')
         where n=60 group by stock_code""").fetchall())
    observer=Topics(listing)
    data=inputs((a,b),True,observer)
    return data,observer
