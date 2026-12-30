// 实时账户与历史演练完全分开，不提供任何交易接口。
let showArchive=false
function liveScore(m,r){
  return m.ret-m.dd+(r?.score==null?0:r.score-50)
}
function retire(r){
  return r?.n>=20&&!r.alerts?.includes('限仓后样本不足')&&!r.alerts?.includes('行情缺口')&&
    (r.dd>=8||r.ret<=-5||r.score!=null&&r.score<40)
}
function shortlist(caps,watch,recent={}){

  const rows=caps.periods['全期']
  const score=k=>liveScore(rows[k][1],recent[k])
  return Object.keys(watch).filter(k=>{
    const r=recent[k]
    return rows[k]?.[1]?.count>0&&!retire(r)
  })
    .sort((a,b)=>score(b)-score(a)||a.localeCompare(b)).slice(0,20)
}

async function pointTable(account,x,keys){
  const signals=account.flat?[]:(account.signals||[]).filter(r=>keys.includes(r[1]))
  const books={}
  const ids=[...new Set(signals.map(r=>r[1]))]
  for(let i=0;i<ids.length;i+=3){
    await Promise.all(ids.slice(i,i+3).map(async k=>{
      const book=await getLive('/paper/live/'+k).catch(()=>null)
      if(book)books[k]=Object.values(book.accounts)[0].events
    }))
  }
  const current=x.state==='采集中'&&account.last===x.info.day&&x.age<=90
  const at=i=>{const m=(i<24?570:660)+5*(i+1);return Math.floor(m/60)+':'+String(m%60).padStart(2,'0')}
  const detail=signals.map(([i,key,k,side,reason,route,id])=>{
    const events=books[key]||[],e=events[id],q=x.quotes[k]
    const valid=e?.day===account.last&&e.code===k&&e.index===i&&e.kind==='信号'
    const result=valid&&events.findLast(v=>v.signal===id&&['成交','受阻'].includes(v.kind))
    const status=!valid?'待同步':result?.kind==='成交'?'模拟成交 '+num(result.price):result?.kind==='受阻'?'受阻 · '+esc(result.detail):'未确认成交'
    const stamp=q?.[2]||''
    const seconds=3600*Number(stamp.slice(0,2))+60*Number(stamp.slice(2,4))+Number(stamp.slice(4))
    const now=x.info.end.slice(11,19).split(':').reduce((n,v)=>n*60+Number(v),0)
    const fresh=valid&&current&&q?.[1]===account.last&&i===account.bars-1&&Math.abs(now-seconds)+x.age<=90
    return [at(i),'<button class="accent" data-paper="'+key+'" data-event="'+id+'" data-k="'+k+'">'+k+' '+esc(q?.[0]||'')+'</button>',
      esc(key),side==='买'?'买入':'卖出',valid&&e.at!=null?num(e.at):'—',q?.[1]===account.last?num(q[3])+' · '+clock(q[2].slice(0,4))+':'+q[2].slice(4):'—',
      fresh?'最近完成柱':'历史或延迟',status,esc(reason)]
  })
  const rows=mergePoints(signals,detail)
  return '<p>'+esc(account.last||'等待采样')+' · '+keys.length+' 个账户 · '+signals.length+' 条信号，合并为 '+rows.length+' 组。信号价为已完成柱收盘参考，报价附采样时间，下一可成交柱模拟执行。同一柱同股同方向合并，展开可逐户核对。</p>'+
    (rows.length?grid('柱末 股票 账户 方向 信号价 报价 时点 执行 逻辑',rows):'<p>暂无买卖信号，保持观察。</p>')
}

let usePreview=false,liveMode='live',liveKey='G-pulse',liveCode='600000',liveTimer,liveRequest=0
async function getLive(url){
  const r=await (await fetch(url)).json()
  if(r.error)throw Error(r.error)
  return r
}
function paperLink(key,k,eventId){
  const id='paper/'+liveMode+'/'+key
  if(!$('dataset').querySelector('[value="'+id+'"]'))$('dataset').add(new Option((liveMode==='live'?'盘中模拟 ':'历史演练 ')+key,id))
  $('dataset').value=id
  if(k)focusTarget=[k,eventId==null?null:Number(eventId)]
  run()
}
function candleSvg(list){
  if(!list.length)return '<p>尚无有效采样柱</p>'
  const min=Math.min(...list.map(r=>r[3])),max=Math.max(...list.map(r=>r[2])),dx=820/list.length
  const y=v=>12+145*(max-v)/(max-min||1)
  let body=''
  for(let i=0;i<4;i++){
    const v=min+(max-min)*i/3
    body+='<path d="M0 '+y(v)+'H820" stroke="#243448"/><text x="830" y="'+(y(v)+4)+'">'+num(v)+'</text>'
  }
  const volume=Math.max(...list.map(r=>r[5]),1)
  list.forEach(([day,o,h,l,c,v],i)=>{
    const x=dx*(i+.5),w=Math.min(13,dx*.68),color=c>=o?'#ff6877':'#35ce9a'
    body+='<g fill="'+color+'"><title>'+day+'　开 '+o+'　高 '+h+'　低 '+l+'　收 '+c+'　量 '+v+'</title><path stroke="'+color+'" d="M'+x+' '+y(h)+'V'+y(l)+'"/><rect x="'+(x-w/2)+'" y="'+Math.min(y(o),y(c))+'" width="'+w+'" height="'+Math.max(1,Math.abs(y(c)-y(o)))+'"/><rect opacity=".65" x="'+(x-w/2)+'" y="'+(200-34*v/volume)+'" width="'+w+'" height="'+34*v/volume+'"/></g>'
    if(i%Math.ceil(list.length/7)===0)body+='<text x="'+Math.max(0,x-18)+'" y="219">'+day.slice(-5)+'</text>'
  })
  return '<svg viewBox="0 0 890 230" width="100%" fill="#92a8bc" font-size="11">'+body+'</svg>'
}
let noticeKey='',lastSignals=new Set(),lastPicks=new Set()
function pulseBoard(account,watch,x){
  const key=liveKey
  const rows=(account.signals||[]).filter(r=>r[1]===key)
  const time=i=>{const m=(i<24?570:660)+5*(i+1);return Math.floor(m/60)+':'+String(m%60).padStart(2,'0')}
  const p=account.pulse
  const same=account.last===x.info.day
  const active=x.state==='采集中'&&same&&liveMode==='live'
  const picks=watch.preview?.watch?.[key]||[]
  const title=liveMode==='demo'?'历史演练不发提醒':(account.last||'等待开盘')+' · '+key+' · 买入信号 '+rows.filter(r=>r[3]==='买').length+' · 卖出信号 '+rows.filter(r=>r[3]==='卖').length
  $('signalTitle').textContent=title
  $('gate').textContent=liveMode==='demo'?'':(p&&same?'末根完成柱 '+time(account.bars-1)+'　上涨 '+p[0]+' / 下跌 '+p[1]+' / 有效 '+p[2]+'　G-pulse '+(p[3]?'允许买入':'暂停买入'):'等待当日已完成行情')+'。仅 G-pulse 要求有效覆盖至少 95% 且上涨 ≥ 3000 家，卖出独立判断。'
  $('signalList').innerHTML=liveMode==='demo'?'':grid('确认时间 操作 股票 路线 触发原因',rows.map(([i,v,k,side,cause,route,id])=>[time(i),side==='买'?'买入':'卖出','<button class="accent" data-paper="'+v+'" data-event="'+id+'" data-k="'+k+'">'+k+' '+esc(x.quotes[k]?.[0]||'')+'</button>',esc(route),esc(cause)]))
  const id=key+liveMode
  const ids=rows.map(r=>account.last+JSON.stringify(r))
  if(active&&noticeKey===id&&localStorage.getItem('pulseNotify')==='1'&&window.Notification?.permission==='granted'){
    const added=rows.filter((r,i)=>r[0]===account.bars-1&&!lastSignals.has(ids[i])).map(r=>r[3]+' '+r[2])
    const found=picks.filter(r=>!lastPicks.has(r[2])).map(r=>'预选 '+r[2])
    const messages=added.concat(found)
    if(messages.length)new Notification('烛迹 · 模拟 '+key+' · '+messages.length+' 条',{body:messages.slice(0,6).join('　'),tag:'candle-'+key})
  }
  noticeKey=id
  if(active||!same)lastSignals=new Set(ids)
  if(active&&watch.preview?.watch)lastPicks=new Set(picks.map(r=>r[2]))
  if(!same)lastPicks.clear()
}
// 报告只读日结快照，盘中净值和未完成柱不混入历史排名。
let reportTimer,reportRequest=0,reportKey='G-pulse',reportSort='daily'
function periodPanel(target,data,onSelect){
  target.innerHTML='<section><h3>周期分析　<select id="spanKind"><option value="week">周报 · '+data.weekName+'</option><option value="month">月报 · '+data.monthName+'</option><option value="rolling">近 20 个交易日</option></select>　<select id="spanPhase"></select>　<select id="spanSort"><option value="ret">收益排名</option><option value="score">评分排名</option><option value="alerts">预警优先</option></select></h3>'+
    '<p id="spanText"></p><div id="spanTable" style="max-height:410px;overflow:auto"></div><div id="phaseCompare"></div>'+
    '<details><summary>评分、预警和样本口径</summary><p>评分与预警始终使用截至所选日期的最近 20 个交易日，不随环境过滤改变。20 日齐全且买卖各有 10 笔有效 30 分钟观察后才评分。收益 35 分、回撤 30 分、买卖时机各 10 分、回测偏差 15 分，无历史基准时按其余项目折算。低于 40 分提示复核，不自动停用策略。</p>'+
    '<p>环境取当日收盘阶段，属于事后归因。收益按对应日期复合，回撤按日末权益计算。走势为成交后价格平均涨幅，括号为有效笔数。卖后正值表示卖出后继续上涨。回测偏差为几何日均收益差（百分点），历史基准未按市场阶段或三股上限重跑。</p>'+
    '<p>'+data.warnings.map(esc).join(' · ')+'</p></details></section>'
  const kind=$('spanKind'),phase=$('spanPhase'),sort=$('spanSort')
  const pctMove=x=>x==null?'—':'<span class="'+tone(x)+'">'+x.toFixed(3)+'%</span>'
  const move=([v,n])=>v==null?'—':pctMove(v)+'（'+n+'）'
  const stats=m=>[m.n,pctMove(m.ret),num(m.dd)+'%',m.count,num(m.fees),...m.timing['买'].map(move),...m.timing['卖'].map(move),m.gap==null?'无基准':m.gap.toFixed(4)]
  const head='天数 收益 回撤 成交 费用 买后15分 买后30分 买至收盘 卖后15分 卖后30分 卖至收盘 偏差'
  function draw(){
    const block=data[kind.value],rolling=data.rolling.rows
    const rows=phase.value?block.phases[phase.value]:block.rows
    const flags=k=>rolling[k].alerts.filter(x=>!x.endsWith('样本不足'))
    const value=k=>sort.value==='score'?(rolling[k].score??-1):sort.value==='alerts'?flags(k).length:rows[k].ret
    const keys=Object.keys(rows).sort((a,b)=>value(b)-value(a)||a.localeCompare(b))
    $('spanText').textContent=(data.reset&&block.start<=data.reset?data.reset+' 收盘后已清仓，之前的记录按旧持仓规则统计。':'')+block.start+' 至 '+block.end+' · '+keys.length+' 个账户 · 近20日需复核 '+keys.filter(k=>flags(k).length).length+' 个 · 评分和预警按全市场环境汇总。点击账户查看分环境对照。'
    $('spanTable').innerHTML=grid('账户 滚动评分 风险与失效预警 '+head,keys.map(k=>['<button class="accent" data-span="'+esc(k)+'">'+esc(k)+'</button>',rolling[k].score??'—',esc(rolling[k].alerts.join(' / ')||'未触发'),...stats(rows[k])]))
    function compare(k){
      $('phaseCompare').innerHTML='<h3>'+esc(k)+' · 分环境对照</h3>'+grid('收盘阶段 '+head,Object.entries(block.phases).map(([p,t])=>[esc(p),...stats(t[k])]))
    }
    compare(reportKey)
    $('spanTable').querySelectorAll('[data-span]').forEach(b=>b.onclick=()=>{onSelect(b.dataset.span);compare(b.dataset.span);$('phaseCompare').scrollIntoView({block:'center'})})
    target.compare=compare
  }
  kind.onchange=()=>{
    phase.replaceChildren(new Option('全部环境',''))
    for(const p of Object.keys(data[kind.value].phases))phase.add(new Option(p,p))
    draw()
  }
  phase.onchange=sort.onchange=draw
  kind.onchange()
}
async function reportView(box,day=''){
  const request=++reportRequest
  const active=()=>page==='模拟日报'&&request===reportRequest
  clearTimeout(reportTimer)
  history.replaceState(null,'','#report')
  try{
    const dates=await getLive('/reports')
    if(!active())return
    if(!dates.length){box.textContent='等待首个完整日结与收盘候选，页面会自动检查。';return}
    const report=await getLive('/reports/'+(day||dates[0]))
    if(!active())return
    const {rows,pulse,phase,warnings,empty}=report
    const count=f=>rows.reduce((n,r)=>n+f(r),0)
    const rate=n=>n==null?'—':'<span class="'+tone(n)+'">'+n.toFixed(3)+'%</span>'
    const clock=t=>t.slice(0,2)+':'+t.slice(2)
    const node=(k,i)=>'<button class="accent" data-node="'+i+'" data-code="'+k+'">'+k+' ↗</button>'
    box.innerHTML='<section><h3>模拟交易日报　<select id="reportDay"></select><span class="space"></span><button id="returnLive">实时模拟</button></h3>'+
      '<div class="mCards">'+[['市场阶段',esc(phase)],['末柱涨 / 跌',pulse?pulse[0]+' / '+pulse[1]:'—'],['盈利账户',count(r=>r.daily>0)+' / '+rows.length],['当日成交',count(r=>r.fills.length)],['有持仓账户',count(r=>r.risk.length>0)],['待处理委托',count(r=>r.pending)]].map(([k,v])=>'<div><small>'+k+'</small><strong>'+v+'</strong></div>').join('')+'</div>'+
      '<p>独立模拟账户，成交按账户计数。缺失整柱 '+empty+' 根。'+warnings.map(esc).join(' · ')+'</p></section>'+
      '<div id="periodPanel"></div><section><h3>收益排行榜　<select id="rankSort"><option value="daily">当日收益</option><option value="total">累计收益</option><option value="gap">日均偏差</option></select></h3>'+
      '<p>点击账户查看明细。日均偏差为模拟几何日均收益减同名回测几何日均收益，单位为百分点。历史与模拟区间不同，短期差值不能证明策略失效。</p>'+
      '<div id="rankList" style="max-height:390px;overflow:auto"></div></section><div id="reportDetail"></div>'
    const picker=$('reportDay')
    for(const d of dates)picker.add(new Option(d,d))
    picker.value=report.day
    picker.onchange=()=>reportView(box,picker.value===dates[0]?'':picker.value)
    $('returnLive').onclick=()=>view('实时模拟')
    const order=$('rankSort')
    order.value=reportSort
    order.onchange=()=>{reportSort=order.value;rank()}
    function rank(){
      const list=rows.slice().sort((a,b)=>(b[reportSort]??-Infinity)-(a[reportSort]??-Infinity)||a.key.localeCompare(b.key))
      $('rankList').innerHTML=grid('排名 账户 日收益 日盈亏/元 累计收益 权益/元 最大回撤 成交 费用/元 持仓 模拟日均 回测日均 偏差/百分点',list.map((r,i)=>[
        i+1,'<button class="accent" data-book="'+esc(r.key)+'">'+esc(r.key)+'</button>',rate(r.daily),num(r.profit),rate(r.total),num(r.nav),num(r.dd)+'%',r.fills.length,num(r.fees),r.risk.length,rate(r.mean),rate(r.ref?.[3]),r.gap==null?'无基准':r.gap.toFixed(4)]))
      $('rankList').querySelectorAll('[data-book]').forEach(b=>b.onclick=()=>{reportKey=b.dataset.book;detail();$('periodPanel').compare?.(reportKey);$('reportDetail').scrollIntoView({block:'start'})})
    }
    function detail(){
      const r=rows.find(t=>t.key===reportKey)||rows[0]
      const picks=items=>grid('排名 股票 选股依据',items.map(([,n,k,note])=>[n,k,esc(note)]))
      const panel=$('reportDetail')
      const meanMove=values=>{
        const valid=values.filter(v=>v!=null)
        return valid.length?rate(valid.reduce((a,b)=>a+b,0)/valid.length)+'（'+valid.length+'）':'—'
      }
      const moves=['买','卖'].map(side=>{
        const trades=r.fills.filter(f=>f[3]===side)
        return [side==='买'?'买后':'卖后',...[5,6,7].map(i=>meanMove(trades.map(f=>f[i]))),meanMove(r.follow.filter(f=>f[2]===side).map(f=>f[4]))]
      })
      panel.innerHTML='<section><h3>'+esc(r.key)+' · 账户明细</h3><p>模拟 '+r.days+' 日　可用现金 '+num(r.cash)+' 元　暂停开仓 '+r.pause+' 天　待处理 '+r.pending+' 笔</p>'+
        '<p>'+(r.ref?'2022 年至 2026-12-25 回测 '+r.ref[2]+' 日　累计 '+rate(r.ref[0])+'　最大回撤 '+num(r.ref[1])+'%':'缺少同名历史回测，不替用其他账户。')+'</p>'+
        '<details><summary>当日监控 '+r.watch.length+' 只 · 来自 '+report.prior+'</summary>'+picks(r.watch)+'</details>'+
        '<details><summary>今日收盘选股 '+r.picks.length+' 只 · 下一交易日使用</summary>'+picks(r.picks)+'</details></section>'+
        '<section><h3>持仓风险</h3>'+grid('代码 股数 成本 估值 浮盈亏 仓位 成本止损参考 状态',r.risk.map(([k,q,c,m,g,w,s,f])=>[k,q,num(c),num(m),rate(g),num(w)+'%',num(s),esc(f)||'—']))+'</section>'+
        '<section><h3>当日操作 · 点击代码回看 K 线</h3><p>时间为五分钟柱末。成交按执行柱开盘模拟，信号和受阻记录未计入成交。</p><div style="max-height:360px;overflow:auto">'+
        grid('柱末 股票 方向 类型 原因 成交价 股数 说明',r.records.map(([i,t,k,s,h,c,p,q,n])=>[clock(t),node(k,i),s,h,esc(c),p??'—',q??'—',esc(n)]))+'</div></section>'+
        '<section><h3>成交后走势</h3><p>按股票价格相对成交价计算，卖后上涨表示卖出后继续走高。按交易分钟计算，跨收盘或缺报留空，次日除权不作比较。</p>'+
        grid('均值（有效笔数） 15分钟 30分钟 当日收盘 昨日成交至今日收盘',moves)+
        grid('执行柱末 股票 方向 成交价 15分钟 30分钟 当日收盘',r.fills.map(([i,t,k,s,p,a,b,c])=>[clock(t),node(k,i),s,p,rate(a),rate(b),rate(c)]))+
        '<h3>上一交易日成交跟踪 · '+report.prior+'</h3>'+grid('执行柱末 股票 方向 成交价 至今日收盘',r.follow.map(([t,k,s,p,c])=>[clock(t),k,s,p,rate(c)]))+'</section>'
      panel.querySelectorAll('[data-node]').forEach(b=>b.onclick=()=>{liveMode='live';paperLink(r.key,b.dataset.code,b.dataset.node)})
    }
    rank()
    detail()
    try{
      const periods=await getLive('/periods/'+report.day)
      if(active())periodPanel($('periodPanel'),periods,k=>{reportKey=k;detail()})
    }catch(e){if(active())$('periodPanel').textContent='周期报告待生成 · '+e.message}
  }catch(e){if(active())box.textContent='日报加载失败，稍后自动重试。'+e.message}
  finally{
    if(active()&&!day)reportTimer=setTimeout(async function pollReport(){
      if(!active())return
      try{
        const latest=(await getLive('/reports'))[0]
        if(active()&&latest&&(latest!==$('reportDay')?.value||!$('spanKind')))return reportView(box)
      }catch{}
      if(active())reportTimer=setTimeout(pollReport,60000)
    },60000)
  }
}

async function liveView(box){
  history.replaceState(null,'','#live')
  const request=++liveRequest
  clearTimeout(liveTimer)
  const active=()=>page==='实时模拟'&&request===liveRequest
  box.innerHTML='<section><h3>沪深京 · 行情监控 <small id="feedState">连接中</small><span class="space"></span><button id="poll">刷新行情</button></h3><div class="mCards" id="pulse"></div><p id="feedNote"></p></section>'+
  '<section id="corePanel"></section><section id="timingPlot" hidden></section>'+
  '<section id="pointPanel"><h3>模拟买卖点　<button id="pointScope"></button></h3><div id="pointTable"></div><details><summary>重点名单与历史表现</summary><div id="shortlist"></div></details></section>'+
  '<section><h3>盘中信号　<small id="signalTitle"></small><span class="space"></span><button id="notifyLive"></button></h3><p id="gate"></p><p>跟随下方策略选择，点击股票复盘。信号不代表成交，桌面提醒需保持本页打开。预选不下单。</p><div id="signalList" style="max-height:260px;overflow:auto"></div></section>'+
  '<div class="liveSplit"><section><h3>行情 <input id="ticker" list="quoteList" placeholder="输入名称或六位代码"><datalist id="quoteList"></datalist><button id="findLive">查询</button><span id="priceNow"></span></h3><div id="liveChart"></div><p id="tickerNote"></p></section>'+
  '<section><h3><select id="pickMode"><option value="close">收盘名单</option><option value="preview">盘中预选</option></select><select id="watchKey"></select><span id="pickCount"></span></h3><div id="livePicks"></div><p id="poolNote"></p></section></div>'+
  '<section><h3>模拟账本　<small>每账户 100 万元起始 · 无实盘接口</small><span class="space"></span><div id="paperModes"></div></h3><p id="paperNote"></p><div id="paperPositions"></div><div id="paperSignals"></div><div id="paperTable"></div></section>'+
  '<section><h3>数据说明</h3><p>腾讯公开快照，按本地历史代码表扫描，新增及退市变更可能遗漏。时间按北京时间，成交量由手换算股。交易时段约每 15 秒采样，未满五分钟不生成信号。高低价来自采样，可能漏掉瞬时波动，断档、无成交或过期报价不补成交。行业沿用 2026-12-01 主行业快照，涨停原因代替部分历史题材，订单版只覆盖已核验单例，实时产业价格缺失。账户按已完成柱计值。</p></section>'
  const notify=$('notifyLive')
  const label=()=>notify.textContent=localStorage.getItem('pulseNotify')==='1'?'关闭桌面提醒':'开启桌面提醒'
  label()
  notify.onclick=async()=>{
    if(localStorage.getItem('pulseNotify')==='1')localStorage.removeItem('pulseNotify')
    else if(window.Notification&&await Notification.requestPermission()==='granted')localStorage.setItem('pulseNotify','1')
    else {notify.textContent='浏览器未授权，仍显示页面信号';return}
    label()
  }
  $('poll').onclick=()=>liveView(box)
  let watch=await getLive('/stream/watch').catch(()=>null)
  if(!active())return
  if(!watch){$('feedState').textContent='候选预热未完成';return}
  const caps=await getLive('/caps').catch(()=>null)
  if(!active())return
  const initial=await getLive('/core').catch(()=>null)
  if(!active())return
  const recent=initial?.rolling||{}
  const top=caps?shortlist(caps,watch.watch,recent):[]
  const retired=caps?Object.keys(watch.watch).filter(k=>{
    const r=recent[k]
    return retire(r)
  }):[]
  $('corePanel').hidden=liveMode!=='live'
  const limited=liveMode==='live'&&!showArchive
  const keys=limited?top:Object.keys(watch.watch)
  $('pointPanel').hidden=liveMode!=='live'
  $('pointScope').textContent=limited?'查看全部存档账户':'返回重点20'
  $('pointScope').onclick=()=>{showArchive=!showArchive;liveView(box)}
  $('shortlist').innerHTML=caps?'<p>截至 '+esc(caps.end)+' · 历史净收益减最大回撤，加有效滚动评分减50。满20日后回撤≥8%、收益≤−5%或评分低于40暂退，恢复后重排。历史盈利 '+top.filter(k=>caps.periods['全期'][k][1].ret>0).length+' 个，亏损账户仅作对照。独立核心账户单列。滚动截至 '+esc(initial?.day||'暂无')+'，暂退 '+esc(retired.join('、')||'无')+'。</p>'+
    grid('排名 账户 累计收益 最大回撤 滚动评分 综合分',top.map((k,i)=>{
      const m=caps.periods['全期'][k][1]
      return [i+1,esc(k),pct(m.ret),pct(m.dd),recent[k]?.score??'样本不足',num(liveScore(m,recent[k]))]
    })):'历史评分不可用'
  if(!keys.includes(liveKey))liveKey=keys[0]||''
  for(const key of keys)$('watchKey').add(new Option(key+' · '+watch.versions[key.split('-')[1]].split(' · ')[0],key))
  $('pickMode').value=usePreview?'preview':'close'
  $('pickMode').onchange=()=>{usePreview=$('pickMode').value==='preview';liveView(box)}
  $('watchKey').value=liveKey
  $('watchKey').onchange=()=>{liveKey=$('watchKey').value;liveView(box)}
  buttons('paperModes',[['live','盘中模拟'],['demo','历史演练']],liveMode,v=>{liveMode=v;liveView(box)})
  let quotes,plot,shown
  function renderPlot(){
    const q=quotes?.[liveCode]
    if(!q||!plot||shown!==liveCode)return
    const [name,d,t,c,p,o,h,l,v]=q
    $('priceNow').innerHTML=esc(name)+' '+liveCode+' <b class="'+tone(c-p)+'">'+num(c)+' '+pct(100*(c/p-1))+'</b>'
    const daily=plot.daily.slice()
    if(daily.at(-1)?.[0]<d&&v>0)daily.push([d,o,h,l,c,v])
    const seq=plot.intraday[d]||[]
    const mins=seq.map((b,i)=>{const t=(i<24?570:660)+5*(i+1);return [Math.floor(t/60)+':'+String(t%60).padStart(2,'0'),...b]}).filter(r=>r[5]>0)
    if(plot.pending.length)mins.push(...plot.pending.map(([t,...r])=>[clock(t),...r]))
    $('liveChart').innerHTML=candleSvg(daily.slice(-60))+(mins.length?'<small>今日五分钟采样柱 '+(plot.pending.length?'· 末柱未完成，仅展示':'')+'</small>'+candleSvg(mins):'')
    $('tickerNote').textContent='未复权日线 · 报价 '+d+' '+clock(t)+':'+t.slice(-2)+'　开 '+o+'　高 '+h+'　低 '+l+'　成交量 '+num(v,0)+' 股'
  }
  async function chartNow(){
    const k=liveCode
    const src=await getLive('/stream/'+k)
    if(active()&&k===liveCode){plot=src;shown=k;renderPlot()}
  }
  $('findLive').onclick=()=>{
    const value=$('ticker').value.trim()
    const k=Object.keys(quotes||{}).find(k=>value&&(value.startsWith(k)||quotes[k][0]===value))
    if(!k){$('tickerNote').textContent='未找到有效报价';return}
    liveCode=k;chartNow()
  }
  $('ticker').onkeydown=e=>{if(e.key==='Enter')$('findLive').click()}
  async function refresh(){
    if(!active())return
    try{
      const [x,account]=await Promise.all([getLive('/stream'),getLive('/paper/'+liveMode)])
      if(!active())return
      watch=await getLive('/stream/watch')
      if(!active())return
      quotes=x.quotes
      const a=x.info
      $('feedState').textContent=x.state+' · 行情日 '+a.day+' · 采集 '+a.end.slice(11,19)
      $('pulse').innerHTML=[['同日报价',a.same+' / '+a.expected],['上涨 / 下跌',x.up+' / '+x.down],['涨停价上',x.limit+' 家'],...Object.entries(a.counts).map(([k,v])=>[{sh:'上海',sz:'深圳',bj:'北京'}[k],v[1]+' / '+v[0]])].map(([k,v])=>'<div><small>'+k+'</small><strong>'+v+'</strong></div>').join('')
      $('feedNote').textContent=(x.heartbeat.message||'采集启动中')+'　距最近采集 '+x.age+' 秒　'+Object.keys(x.status.errors).join(' · ')
      if(!$('quoteList').children.length)$('quoteList').innerHTML=Object.keys(quotes).map(k=>'<option value="'+k+'">'+esc(quotes[k][0])+'</option>').join('')
      const cur=usePreview?watch.preview:watch
      const selected=cur?.watch?.[liveKey]||[]
      $('pickCount').textContent=selected.length+' 只'
      $('livePicks').innerHTML=grid('排名 股票 最新价 选股依据',selected.map(([s,r,k,n])=>[r,'<button class="accent" data-tick="'+k+'">'+k+' '+esc(quotes[k]?.[0]||'')+'</button>',quotes[k]?.[3]??'—',esc(n)]))
      $('livePicks').querySelectorAll('[data-tick]').forEach(b=>b.onclick=()=>{liveCode=b.dataset.tick;chartNow()})
      $('poolNote').textContent=cur&&!cur.error?cur.day+(usePreview?' '+cur.stamp+' · 未收盘，仅预览，不触发交易。':' 收盘 · 下一交易日监控，空池不补股。')+cur.phase+' '+(cur.warnings||[]).join(' '):cur?.error||'休市或预选尚未完成。盘中约每 90 秒重算，收盘后以正式名单为准。'
      pulseBoard(account,watch,x)
      const ready=new Map(account.rows.map(r=>[r[0],r]))
      $('paperNote').textContent=(liveMode==='demo'?'历史演练 · 与盘中资金隔离，右侧收盘候选仍为最新交易日。':'仅本地模拟，信号在柱末确认，下一可执行柱开盘模拟成交。')+(account.rows.length?account.first+' — '+account.last+' · 末日完成 '+account.bars+' 柱':'等待当日首根已完成行情，无模拟成交。')
      if(liveMode==='live')$('paperNote').textContent+=account.flat?'　已按收盘净值清空持仓和委托，下一交易日空仓开始，每账户最多 3 只。':'　每账户最多持有 3 只股票。'
      const signals=account.flat?[]:ready.get(liveKey)?.[6]||[]
      $('paperSignals').innerHTML=signals.length?'<p>'+liveKey+' · 最近操作</p>'+grid('日期 柱末 代码 方向 类型 原因 成交价',signals.map(([d,i,k,side,t,p,kind])=>{
        const n=(i<24?570:660)+5*(i+1)
        return [d,Math.floor(n/60)+':'+String(n%60).padStart(2,'0'),'<button class="accent" data-paper="'+liveKey+'" data-k="'+k+'">'+k+' ↗</button>',side,kind,t,p??'—']
      })):''
      const change=k=>account.changes?.[k]??(account.first===account.last?ready.get(k)?.[3][2]:null)
      const ranking=Object.entries(watch.watch).filter(([k])=>keys.includes(k)).filter(([k])=>liveMode==='live'||ready.has(k))
      ranking.sort(([a],[b])=>(change(b)??-Infinity)-(change(a)??-Infinity)||a.localeCompare(b))
      $('paperTable').innerHTML=grid('日排名 模拟账户 版本 监控数 权益 当日收益 累计收益 回撤 现金 持股 成交 待处理 节点',ranking.map(([k,p],i)=>{
        const row=ready.get(k),v=row?.[3],c=row?.[4]
        return [change(k)==null?'—':i+1,'<button class="accent" data-key="'+k+'">'+k+'</button>',esc(row?.[1]||watch.versions[k.split('-')[1]]),row?.[2]??p.length,num(c?.[2]??1e6),change(k)==null?'—':pct(change(k)),pct(v?.[2]??0),num(v?.[3]??0)+'%',num(c?.[3]??1e6),v?.[4]??0,v?.[1]??0,row?.[5]??0,row&&(v[1]||row[6].length)?'<button class="accent" data-paper="'+k+'">复盘 ↗</button>':'等待信号']
      }))
      if(liveMode==='live'){
        const state=await getLive('/core').catch(()=>null)
        if(!active())return
        if(state&&state.day!==initial?.day)return liveView(box)
        $('corePanel').innerHTML=corePanel(state?.wide66,account,'广度66')+corePanel(state?.size33,account,'仓位33')+corePanel(state?.both,account,'双重恢复')+corePanel(state?.recovery,account,'恢复观察')+corePanel(state?.double,account,'双柱观察')+corePanel(state?.core,account)+corePanel(state?.timing,account,'加仓观察')
        $('corePanel').onclick=async e=>{
          const {timingKey,timingIndex}=e.target.dataset
          if(!timingKey)return
          const node=(state.both?.rows[timingKey]||state.recovery?.rows[timingKey]||state.double?.rows[timingKey]||state.timing.rows[timingKey]).nodes[+timingIndex]
          const target=$('timingPlot')
          target.hidden=false
          target.textContent='读取当日已完成采样柱…'
          try{
            const src=await getLive('/stream/'+node[2])
            if(!active()||!target.isConnected)return
            const bars=src.intraday[node[0]]
            if(!bars)throw Error('没有对应交易日的采样柱')
            const times=bars.map((_,i)=>{
              const m=(i<24?570:660)+5*(i+1)
              return String(Math.floor(m/60)).padStart(2,'0')+String(m%60).padStart(2,'0')
            })
            tradeChart(target,node,{[node[0]+node[2]]:bars.map(b=>b[4]?b.slice(0,4):null)},times)
            target.insertAdjacentHTML('afterbegin','<small>'+esc(timingKey)+' · 独立模拟</small>')
            target.scrollIntoView({block:'center'})
          }catch(err){target.textContent=err.message}
        }
        const html=await pointTable(account,x,keys)
        if(!active())return
        $('pointTable').innerHTML=html
      }
      box.querySelectorAll('[data-key]').forEach(b=>b.onclick=()=>{liveKey=b.dataset.key;liveView(box)})
      box.querySelectorAll('[data-paper]').forEach(b=>b.onclick=()=>paperLink(b.dataset.paper,b.dataset.k,b.dataset.event))
      $('paperPositions').innerHTML=''
      if(ready.has(liveKey)){
        const book=await getLive('/paper/'+liveMode+'/'+liveKey)
        if(!active())return
        const {held,pending,pause}=book.ledger
        $('paperPositions').innerHTML='<p>'+liveKey+' · 持仓 '+Object.keys(held).length+' 只 · 暂停新开仓剩余 '+pause+' 天</p>'+grid('股票 路线 持股 成本 最新估值 浮动收益 持仓天数 待处理',Array.from(new Set([...Object.keys(held),...Object.keys(pending)])).map(k=>{
          const h=held[k],o=pending[k]
          return ['<button class="accent" data-pos="'+k+'">'+k+' ↗</button>',h?.s||o?.[1],h?.qty||0,h?num(h.price):'—',h?num(h.mark):'—',h?pct((h.mark/h.price-1)*100):'—',h?.age||0,o?o[0]+' · '+o[2]:'—']
        }))
        $('paperPositions').querySelectorAll('[data-pos]').forEach(b=>b.onclick=()=>paperLink(liveKey,b.dataset.pos))
      }
      await chartNow()
    }catch(e){if(active())$('feedState').textContent='连接异常 · '+e.message}
    if(active())liveTimer=setTimeout(refresh,20000)
  }
  refresh()
}
async function refreshPaper(current){
  setTimeout(async()=>{
    if(current!==data||page!=='交易复盘')return
    try{
      const summary=await getLive('/paper/live')
      if(current!==data||page!=='交易复盘')return
      if(!playing&&!$('run').disabled&&(summary.last!==acc.curve.at(-1)[1]||summary.bars!==current.completed)){
        focusTarget=[code,chosen]
        return run()
      }
    }catch(e){$('status').textContent='等待模拟账户重连'}
    refreshPaper(current)
  },20000)
}

function mergePoints(signals,detail){
  const groups=new Map()
  signals.forEach(([i,key,k,side],j)=>{
    const id=[i,k,side].join('-')
    if(!groups.has(id))groups.set(id,[])
    groups.get(id).push(detail[j])
  })
  return Array.from(groups.values(),items=>{
    const row=items[0].slice()
    if(items.length>1){
      row[2]='<details><summary>'+items.length+' 个账户</summary>'+
        grid('账户 节点 信号价 执行 逻辑',items.map(r=>[r[2],r[1],r[4],r[7],r[8]]))+'</details>'
      row[7]='逐户查看'
      row[8]=[...new Set(items.map(r=>r[8]))].join(' / ')
    }
    return row
  })
}

function corePanel(core,account,title='独立核心模拟'){
  if(!core)return '<h3>'+title+'</h3><p>等待首个完整收盘检查点或服务同步。</p>'
  const behind=core.day!==account.last||core.count>0&&core.count<account.bars
  const events=[]
  const rows=Object.entries(core.rows).map(([key,r])=>{
    let index=0
    for(const e of r.events){
      const fill=e[3]==='成交'&&r.nodes?.[index]
      const label=fill?'<button data-timing-key="'+esc(key)+'" data-timing-index="'+index+'">'+esc(key)+' ↗</button>':esc(key)
      if(fill)index++
      events.push([label,...e.map(x=>esc(String(x)))])
    }
    return [esc(key),num(r.nav),pct(r.ret),num(r.dd)+'%',num(r.cash),r.picks.length,
      esc(Object.keys(r.ledger.held||{}).join('、')||'空仓'),Object.keys(r.ledger.pending||{}).length]
  })
  return '<h3>'+title+' · '+esc(core.day)+'</h3><p>'+esc(core.start)+' 收盘后独立起算，每户 100 万元。'+
    (behind?'同步中，以下为上次结果':core.count?'已完成 '+core.count+' 柱':'首日等待下一交易日')+'　'+esc(core.warnings.join(' · '))+'</p>'+
    grid('账户 净值 累计收益 当前回撤 现金 候选 持仓 待处理',rows)+
    (events.length?grid('账户 柱末 代码 方向 事件 原因 参考或成交价 说明',events):'<p>暂无当日操作。</p>')
}
