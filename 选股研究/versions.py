"""历史和模拟账户共享的单项实验。"""
variants={
'base':'原版 · 固定基线',
'regime':'市场 · 选股日及前一日上涨占比均过半，排除退潮',
'strength':'强度 · 选股日五日涨幅高于有效股票中位数',
'sector':'行业 · 首次入场信号时主行业涨幅至少 1%',
'cool':'冷却 · 卖出后五个交易日禁止同股重入',
'touch':'回踩 · 前柱收在当前均价上方，本柱触及均价且收回',
'trail':'止盈 · 各路线盈利回撤触发与回吐阈值缩至原值的 75%',
'order':'数据敏感性 · 追加已核对的罗博特科订单单例'}
configs={'sector':{'theme':1,'require_sector':True},'cool':{'cooldown':5},'touch':{'pullback':True}}
holds={'expiry':'仅期限续持','trend':'趋势续持','volume':'放量续持','relative':'强于行业续持','adaptive':'动态回撤续持','half':'分批止盈','daily':'尾盘确认续持'}
configs.update({v:{'hold':v} for v in holds})

# 每次只在两日市场过滤上叠加一项，保持原来的仓位和退出规则。
layers={'leader':'strength','reverse':'reverse','retest':'touch','industry':'sector'}
variants.update(leader='市场＋强度 · 五日涨幅高于中位数',reverse='市场＋反转 · 五日涨幅不高于中位数',
                retest='市场＋回踩 · 触及分时均价并收回',industry='市场＋行业 · 入场行业涨幅至少 1%')
configs.update({v:configs[f] for v,f in layers.items() if f in configs})

# G 以市场＋回踩为对照，三个开关的所有非空组合。
gtests={'sizing':'动态仓位','climate':'市场确认','ride':'强势续持',
        'sizeclimate':'动态仓位＋市场确认','sizeride':'动态仓位＋强势续持',
        'climateride':'市场确认＋强势续持','joint':'三项组合','fixed':'常规档固定＋市场确认'}
for key in gtests:
    configs[key]=dict(pullback=True,dynamic=key.startswith('siz') or key=='joint',
                      climate='climate' in key or key=='joint',
                      hold='daily' if 'ride' in key or key=='joint' else None)

# 单独控制常规档风险预算，核对回撤降档本身的贡献。
configs['fixed']=dict(pullback=True,climate=True,gcap=(16,48,.60))

first_g=dict(gtests)
defenses={'rangeguard':'震荡过滤','bearguard':'下跌减弱仓','scaleout':'强势分批止盈','atrstop':'ATR 移动止盈','front':'行业领涨续持'}
gtests.update(defenses)
for v,mode in zip(defenses,[None,None,'half','atr','front']):
    configs[v]=dict(configs['sizeclimate'],hold=mode,bear=v=='bearguard')
def market_ok(v,breadth,phase,median=None):
    if v=='rangeguard' and not (median is not None and median>=1):return False
    if v in gtests:
        if configs[v]['climate'] and not (median is not None and median>0):return False
        v='retest'
    return (v!='regime' and v not in layers) or (len(breadth)==2 and min(breadth)>.5 and phase!='退潮')

def screen(pool,v,breadth,phase,r,median,idx):
    if not market_ok(v,breadth,phase,median):return []
    factor=layers.get(v,v)
    if factor=='strength':return [x for x in pool if r[idx[x[2]]]>median]
    if factor=='reverse':return [x for x in pool if r[idx[x[2]]]<=median]
    return pool

