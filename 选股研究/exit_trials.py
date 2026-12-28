"""三个预先固定的独立退出实验，复用原有风控和撮合。"""
from versions import configs,gtests
trials={'quarter':'十五分钟ATR','stairs':'分阶段锁盈','chief':'领涨双确认'}
gtests.update(trials)
for v in trials:configs[v]=dict(configs['sizeclimate'],hold=v)

def adjust(mode,x,bars,i,why,rules):
    c=bars[i][3]
    trail=rules[x['s']][5]
    if mode=='quarter':
        # 只在自然十五分钟结束时更新，买入前及缺成交的柱不参与。
        x['valid_count']=x.get('valid_count',0)+1
        if i%3==2 and x['valid_count']>=3 and all(b[4]>0 for b in bars[i-2:i+1]):
            window=bars[i-2:i+1]
            prev=bars[i-3][3] if i>=3 and bars[i-3][4]>0 else window[0][6] if i==2 else x.get('prev_close',window[0][6])
            span=max(prev,max(b[1] for b in window))-min(prev,min(b[2] for b in window))
            x.update(prev_close=c,ranges=x.get('ranges',[])[-13:]+[span])
            if len(x['ranges'])==14 and x['peak']>=x['price']*(1+trail/100):
                x['atr']=sum(x['ranges'])/14
                x['floor']=max(x.get('floor',0),x['peak']-3*x['atr'])
        if 'floor' in x and c<=x['floor'] and why in ('','止盈','期限'):return 'ATR移动止盈'
    if mode=='stairs':
        # 峰值达到一、二、三倍初始风险后，最低锁定零、一、二倍风险。
        risk=x['price']*rules[x['s']][3]/100
        level=min(3,int((x['peak']-x['price'])/risk))
        if level>0:
            x['step']=level
            x['floor']=max(x.get('floor',0),x['price']+(level-1)*risk)
            if c<=x['floor'] and not why:return '阶段锁盈'
    return why

def leading(bars,i):
    return i>=1 and all(b[4]>0 and 100*(b[3]/b[6]-1)>=b[11]+3 and b[11]>=0 for b in bars[i-1:i+1])

