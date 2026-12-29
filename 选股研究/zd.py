"""ZD 统一规则。一个账户只维护一份现金和至多三笔持仓。"""
from statistics import median
from math import floor
from backtest import CASH,TIMES,FEE,SLIP,audited_fill

PLANS={'Base':(), 'Entry':('动态线',), 'Hold':('续持',), 'ReEntry':('再入',),
       '统一':('动态线','续持','再入')}


TRIALS=('双柱','ATR','次日','承接')
for label in TRIALS:PLANS[label]=PLANS['统一']+(label,)


def support(seq,i):
    # i 为撮合柱，仅使用此前已完成的三柱
    return (i>=3 and all(r[4]>0 for r in seq[i-3:i]) and
            seq[i-3][3]<=seq[i-2][3]<seq[i-1][3] and seq[i-1][3]>seq[i-1][0])


def context(bars,peers,i):
    values=[100*(bars[k][1][i][3]/bars[k][0][0]-1) for k in peers
            if k in bars and bars[k][1][i][4]>0]
    if len(values)<max(5,len(peers)/2):return None
    return median(values),sum(v>0 for v in values)/len(values)


def entries(pool,bars,dynamic):
    signals={}
    for k,(g,peers,a,b,prices,high,amount) in pool.items():
        if k not in bars:continue
        (ref,_,_),seq=bars[k]
        scale=ref/prices[-1]
        prior=[x*scale for x in prices]
        high=round(high*scale,2)
        choices=[n for n in (5,10) if (sum(prior[1-n:])+ref)/n<ref]
        n=max(choices,key=lambda n:(sum(prior[1-n:])+ref)/n,default=0) if dynamic else 5
        av=sum(prior[-5:])/5
        vol=amt=0
        for i,(_,_,lo,c,v,m) in enumerate(seq[:-1]):
            if not v:continue
            vol+=v
            amt+=m
            cross=a and c>high
            if cross:a=False
            line=(sum(prior[1-n:])+c)/n if dynamic and n else av
            touch=b and n and i and lo<=line<=c and c>seq[i-1][3] and seq[i-1][4]>0
            if touch:b=False
            if not (cross or touch):continue
            ctx=context(bars,peers,i)
            if ctx is None:continue
            mid,up=ctx
            rel=100*(c/ref-1)-mid
            if cross and c>amt/vol and up>.5:
                route,stop,period='突破',high,0
                why=f'{g} · 收{c:.2f}过昨高{high:.2f}，均价{amt/vol:.2f}，组内上涨{up:.0%}'
            elif touch and rel>0:
                route,stop,period='回踩',line,n
                why=f'{g} · 低{lo:.2f}收{c:.2f}，{"预估" if dynamic else "昨日"}MA{n}={line:.2f}，超组中位{rel:.2f}点'
            else:continue
            signals.setdefault(i+1,[]).append((-rel,-amount,k,route,stop,period,prior,peers,why))
    return {i:sorted(v) for i,v in signals.items()}


def eligible(price,stop):
    return 0<price-stop<=price*.02+1e-9


class Account:
    def __init__(self,label):
        self.name='ZD-'+label
        self.options=PLANS[label]
        self.cash=self.nav=self.peak=CASH
        self.book={}
        self.sold={}
        self.curve=[]
        self.fills=[]
        self.nodes=[]
        self.pause=0
        self.guard=CASH

    def day(self,d,pool,top,bars,divs,orders):
        book=self.book
        session=len(self.curve)
        for k,p in book.items():
            div,ratio=divs.get(k,(0,1))
            self.cash+=p['qty']*div
            p['qty']=round(p['qty']*ratio)
            p['stop']=(p['stop']-div)/ratio
            p['prior']=[(v-div)/ratio for v in p['prior']]
            if 'ranges' in p:p['ranges']=[x/ratio for x in p['ranges']]
            p['age']+=1
        def fill(k,i,p,buy,qty,price,why,stamp):
            o=bars[k][1][i][0]
            value=qty*price
            fee=round(max(5,value*FEE),2)+(0 if buy else round(value*(.001 if d<'2023-08-28' else .0005),2))
            self.cash+=(-value if buy else value)-fee
            side='买' if buy else '卖'
            self.fills.append([self.name,d,TIMES[i],k,side,p['route'],qty,price,round(fee,2),why,
                               round(abs(price-o)*qty,6)])
            self.nodes.append([d,TIMES[i],k,side,qty,price,stamp,why,round(p['stop'],3),p['route']])
        for i,t in enumerate(TIMES):
            for k,p in list(book.items()):
                if not p.get('exit') or p['age']==1:continue
                (_,u,b),seq=bars[k]
                o,h,l,_,v,_=seq[i]
                if v and b<o<=u and l<=o<=h:
                    fill(k,i,p,False,p['qty'],audited_fill(o,h,l,u,b,False,SLIP),*p['exit'])
                    del book[k]
                    self.sold[k]=session
            for _,_,k,route,stop,n,prior,peers,why in orders.get(i,[]):
                if self.pause or len(book)>=3:break
                if k in book or session-self.sold.get(k,-100)<= (0 if '再入' in self.options else 5):continue
                (_,u,b),seq=bars[k]
                o,h,l,_,v,_=seq[i]
                if not v or not b<=o<u or not l<=o<=h:continue
                if '承接' in self.options:
                    if not support(seq,i):continue
                    why+=' · 前三柱收价不降、末柱抬升收阳'
                price=audited_fill(o,h,l,u,b,True,SLIP)
                if not eligible(o,stop) or not eligible(price,stop):continue
                qty=floor(min(self.nav*.15/price,self.nav*.004/(price-stop),
                              (self.cash-5)/price/(1+FEE))/100)*100
                if qty<100:continue
                p=book[k]=dict(qty=qty,route=route,age=1,stop=stop,n=n,prior=prior,peers=peers)
                fill(k,i,p,True,qty,price,why,d+' '+TIMES[i-1])
            for k,p in book.items():
                (ref,_,_),seq=bars[k]
                _,_,_,c,v,_=seq[i]
                if not v or p.get('exit'):continue
                why=None
                line=p['stop']
                if 'ATR' in self.options:
                    prev=seq[i-1][3] if i else ref
                    p['ranges']=p.get('ranges',[])[-13:]+[max(seq[i][1],prev)-min(seq[i][2],prev)]
                    line-=sum(p['ranges'])/len(p['ranges'])
                if c<line:
                    why=f"收{c:.2f}跌破失效线{line:.2f}"
                    if '双柱' in self.options:
                        if not i or not seq[i-1][4] or seq[i-1][3]>=line:why=None
                        else:why='连续两柱 · '+why
                    if '次日' in self.options and p['age']==1:why=None
                    if 'ATR' in self.options:why='一倍ATR缓冲 · '+why
                elif (i==0 and p['age']==2 and not p['n']) or (i==44 and p['age']>=5):
                    avg=sum(r[5] for r in seq[:i+1])/sum(r[4] for r in seq[:i+1])
                    if i==0:
                        ctx=context(bars,p['peers'],0)
                        if ctx and c<avg and 100*(c/ref-1)<ctx[0]:why=f'次日首柱弱于组中位{ctx[0]:.2f}%且低于均价{avg:.2f}'
                    elif '续持' not in self.options or p['age']>=8:why=f"持有{p['age']}日到期"
                    elif k not in top or c<=avg:why='续持失败 · 昨日非前三或收盘柱未站上均价'
                if why:p['exit']=(why,d+' '+t)
        for k,p in book.items():
            close=bars[k][1][-1][3]
            p['prior']=p['prior'][-9:]+[close]
            n=p['n']
            if n:p['stop']=max(p['stop'],sum(p['prior'][-n:])/n)
        nav=self.cash+sum(p['qty']*bars[k][1][-1][3] for k,p in book.items())
        self.pause=max(0,self.pause-1)
        if nav<=self.nav*.97:self.pause=max(2,self.pause)
        if nav<=self.guard*.88:
            for p in book.values():p.setdefault('exit',('账户回撤',d+' 1500'))
            self.guard=nav
            self.pause=5
        self.nav=nav
        self.peak=max(nav,self.peak)
        self.guard=max(nav,self.guard)
        self.curve.append([self.name,d,round(nav,2),round(self.cash,2),len(book),100*(1-nav/self.peak),self.pause,''])
