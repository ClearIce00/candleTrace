"""全市场和独立快照共用的逐柱行情视图。"""
class Session(dict):
    def __init__(self,owner,j):
        self.owner,self.j=owner,j
    def keys(self):return self.owner.universe
    def __missing__(self,k):
        j=self.j
        n=self.index[k]
        p,u,b,m,f,c,valid,v=self.owner.refs[j,n].tolist()
        if p<=0:raise ValueError(f'{self.dates[j]} {k} 缺少昨收')
        seq=[]
        prev=p
        intact=True
        for i,(bar,g) in enumerate(zip(self.owner.raw[j,n].tolist(),self.owner.themes[j,n].tolist())):
            o,h,l,close,vol,amt=bar
            if not vol:
                o=h=l=close=prev
                amt=0
            if vol and (amt<=0 or not (0<l<=min(o,close)<=max(o,close)<=h)):
                intact=False
            if not intact:vol=amt=0
            if i==47 and c>0:
                close=c
                l,h=min(l,c),max(h,c)
            seq.append((o,h,l,close,vol,amt,p,u,b,m,f,round(g,6)))
            prev=close
        self[k]=seq
        return seq
