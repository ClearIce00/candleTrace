const $=id=>document.getElementById(id)
const names={S1:"首板接力",S2:"题材龙头",S3:"深度回撤",S4:"板块共振",S5:"高低切换",S6:"主线核心",S7:"趋势加仓",S8:"事件驱动",G:"综合策略"}
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const num=(n,d=2)=>n.toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d})
const pct=n=>(n>0?'+':'')+num(n)+'%'
const tone=n=>n>0?'up':n<0?'down':''
const colors={R:'#7adfdb',H:'#ffd471',S2:'#35ce9a',D:'#6fa5f9',B:'#ff6877',A:'#ffab55',S:'#35ce9a','◇':'#b39aff',X:'#f7c964'}
const symbol=e=>e.reduced?'R':e.kind==='续持'?'H':e.extended?'S2':e.kind==='权益'?'D':e.kind==='受阻'?'X':e.kind==='信号'?'◇':e.side==='卖'?'S':e.cause==='趋势加仓'?'A':'B'
const label=e=>e.reduced?'分批减仓成交':e.kind==='续持'?'强势续持':e.extended?'续持后卖出成交':e.kind==='权益'?'除权除息':e.kind==='受阻'?(e.side==='买'?'买入':'卖出')+'受阻':e.kind==='信号'?(e.side==='买'?'买入':'卖出')+'信号':({B:'买入成交',A:'加仓成交',S:'卖出成交'})[symbol(e)]
const clock=t=>t.slice(0,2)+':'+t.slice(2)
const start=i=>i===0?'09:30':i===24?'13:00':clock(data.times[i-1])
const time=e=>['信号','续持'].includes(e.kind)?clock(data.times[e.index]):start(e.index)
const stamp=e=>e.day+' '+time(e)
const pair=(a,b)=>'<div class="pair"><small>'+a+'</small><span>'+b+'</span></div>'
let data,strategy='G',acc,code,events=[],chosen,period=5,tab='操作日志',bars=[],offset=0,size=0
function buttons(id,options,current,fn){
  $(id).innerHTML=options.map(([key,title])=>'<button class="'+(key===current?'active':'')+'">'+title+'</button>').join('')
  Array.from($(id).children).forEach((b,i)=>b.onclick=()=>fn(options[i][0]))
}
async function run(){
  if(playing)exitReplay()
  $('run').disabled=$('dataset').disabled=true
  $('status').textContent='正在回测…'
  try{
    const archive=$('dataset').value.startsWith('archive/')
    const lab=$('dataset').value.startsWith('focus/')
    const trial=$('dataset').value==='trial'
    const result=await (await fetch(trial?'/trial/'+strategy:'/'+$('dataset').value)).json()
    if(result.error){
      if(!data&&$('dataset').value==='annual'&&location.hash!=='#market'){$('dataset').value='demo';return run()}
      throw Error(result.error)
    }
    result.origin=$('dataset').value
    if(lab||trial){
      const key=Object.keys(result.accounts)[0]
      const records=await (await fetch('/exits/'+(lab?result.origin.split('/')[1]:key+'-base'))).json()
      if(Array.isArray(records))result.accounts[key].post=new Map(records.map(r=>[r[2],r]))
    }
    if(result.replica||archive||lab||result.paper)strategy=Object.keys(result.accounts)[0]
    $('scope').textContent=result.audit?(result.audit.startsWith('extend')?'年初重置至 12-25 · ':/^(latest|final)/.test(result.audit)?'连续至 12-25 · ':result.audit.startsWith('carry')?'跨年连续至 ':'年初重置 ')+result.audit.slice(-4)+' · '+result.replica:result.replica?'沪深真实复现 · 2026 Q3 · 申万行业代理 · '+result.replica:archive?result.sw?result.variant+' · 申万一级历史区间，2026-09-30 后沿用末期成分':result.recent?result.variant+' · 近期沪深京覆盖试算 2025.12.26 — 2026.12.25':result.variant+' · 沪深冻结行业代理，名称按当前代码表':result.paper?(result.paper==='模拟回放'?'历史模拟回放 · 2026.10.16 — 10.30':'盘中模拟 · 五分钟快照合成')+'　/　'+result.variant+'　·　模拟资金，不下单':lab?'独立实验　/　'+strategy+'　'+result.variant+'　·　沪深京覆盖试算　·　2025.12.26 — 2026.12.25':trial?'公开数据覆盖试算　/　2025.12.26 — 2026.12.25　·　涨停原因标签仅覆盖部分股票，缺失柱不成交　·　详见全市场页':result.annual?'研究样本　/　2025.12.26 — 2026.12.25　·　期初沪深300 内 C39 行业 46 股　·　行业等权代理题材，非全市场原版　·　模拟撮合':'仅供验证　/　'+(result.custom?'本地导入':'合成演示行情')
    $('run').textContent=result.annual?'↻　载入结果':'↻　重新回测'
    if(!data||data.origin!==result.origin)period=result.paper?5:result.annual?240:5
    baseData=null
    data=result
    if(data.custom)$('dataset').innerHTML='<option value="test">本地导入行情</option>'
    $('status').textContent=result.replica?'● 已复现':archive?'● 历史代理':result.paper?'●  '+result.paper:lab?'●  实验复盘':trial?'●  覆盖试算 '+strategy:'●  九组回测完成'
    if(result.replica||archive||lab||data.paper)page='交易复盘'
    else if(trial)page='交易复盘'
    else if(studioPages.includes(decodeURIComponent(location.hash.slice(1))))page=decodeURIComponent(location.hash.slice(1))
    else if(location.hash==='#cap')page='三股对照'
    else if(location.hash==='#report')page='模拟日报'
    else if(location.hash==='#live')page='实时模拟'
    else if(location.hash==='#exits')page='卖出研究'
    else if(location.hash==='#focus')page='独立实验'
    else if(location.hash==='#market'&&result.annual)page='全市场'
    select(strategy)
    if(data.paper==='盘中模拟')refreshPaper(data)
  }catch(err){
    focusTarget=null
    if(data)$('dataset').value=data.origin; $('status').textContent='回测失败'
    $('error').querySelector('p').textContent=err.message
    $('error').showModal()
  }finally{$('run').disabled=$('dataset').disabled=false}
}
function select(s){
  if(data.trial&&!data.accounts[s]){
    if(data.variant){
      const v=data.origin.split('-').at(-1)
      if(!['G','S7','S8'].includes(s)||v==='order')return
      return openFocus(s,v)
    }
    strategy=s;return run()
  }
  strategy=s
  acc=data.accounts[s]
  const waiting=new Set()
  acc.events.forEach((e,i)=>{
    e.id=i
    if(e.kind==='续持')waiting.add(e.code)
    if(e.price&&e.side==='卖'&&e.position.qty)e.reduced=true
    else if(e.price&&e.side==='卖'&&waiting.delete(e.code))e.extended=true
  })
  buttons('strategies',Object.entries(names).filter(([k])=>(data.paper||data.gonly)?k===s:!data.variant||(data.origin.endsWith('-order')?k==='S8':['G','S7','S8'].includes(k))).map(([k,v])=>[k,'<b>'+k+'</b>'+v]),s,select)
  const [,day,nav,cash,count]=acc.curve.at(-1), [,n,profit,dd]=acc.stats
  $('metrics').innerHTML=[['期末权益 / 元',num(nav)],['累计收益',pct(profit),tone(profit)],['最大回撤',num(dd)+'%','down'],['可用资金 / 元',num(cash)],['期末仓位',num(100*(1-cash/nav))+'%'],['持股数',count+' 只'],['成交笔数',n+' 笔']].map(([k,v,c])=>'<div><small>'+k+'</small><b class="'+(c||'')+'">'+v+'</b></div>').join('')
  const values=[1000000,...acc.curve.map(r=>r[2])],min=Math.min(...values),max=Math.max(...values)
  const path=values.map((v,i)=>i*160/(values.length-1)+','+(50-46*(v-min)/(max-min||1))).join(' ')
  $('navbox').innerHTML='<div class="pair">账户净值 <b class="accent">'+(nav/1e6).toFixed(4)+'</b></div><svg viewBox="0 0 160 56"><polygon points="0,56 '+path+' 160,56" fill="#54dfcb15"/><polyline points="'+path+'" fill="none" stroke="#54dfcb" stroke-width="2"/></svg><div class="pair sub">期初<span>'+day+'</span></div>'
  acc.fillsByCode=new Map()
  for(const e of acc.events)if(e.price)acc.fillsByCode.set(e.code,1+(acc.fillsByCode.get(e.code)||0))
  acc.codes=[...new Set([...acc.events.filter(e=>e.price).map(e=>e.code),...acc.pool])]
  const first=acc.events.some(e=>e.price&&e.code===code)?code:(acc.events.find(e=>e.cause==='趋势加仓'&&e.price)?.code||acc.codes[0])
  const entry=/\/(recent)?(sw|cy)[a-z]+$/.test(data.origin)?acc.events.find(e=>e.route==='S6'&&e.price&&e.side==='买'):null
  const target=focusTarget||(entry?[entry.code,entry.signal]:null)
  focusTarget=null
  stock(target?.[0]||first,target?.[1])
  view(page)
}
let serial=0
async function stock(k,id,day){
  const request=++serial
  if(playing)exitReplay()
  if(k&&(data.prices[k]?.last||data.prices[k]?.lazy)){
    bars=[];events=[];chosen=undefined
    $('detail').textContent='载入操作节点…'
    $('records').textContent=''
    $('quote').textContent=k
    chart.textContent='载入 '+k+' 的五分钟行情…'
    try{
      const quote=await (await fetch((data.audit?'/audit/'+data.audit+'/':data.replica?'/replica/':data.origin.startsWith('archive/')&&!data.recent?'/'+data.origin.slice(0,data.origin.lastIndexOf('/')+1):data.paper?data.origin.slice(0,data.origin.lastIndexOf('/')+1):data.trial?'/trial/':'/')+k)).json()
      if(request!==serial)return
      if(quote.error)throw Error(quote.error)
      data.prices[k]=quote
    }catch(err){chart.textContent='载入失败 '+err.message;return}
  }
  code=k
  events=acc.events.filter(e=>e.code===k)
  chosen=day&&id==null?undefined:id??(data.annual?events.find(e=>e.price&&e.cause==='趋势加仓')?.id:undefined)??events.find(e=>e.price)?.id??events[0]?.id
  $('count').textContent=acc.codes.length+' 只'
  buttons('stocks',acc.codes.map(s=>{
    const trades=acc.fillsByCode.get(s)||0
    if(data.prices[s].lazy)return [s,'<b>'+s+'</b><small>'+trades+' 笔成交 · 点击加载</small>']
    const last=data.prices[s].last||Object.values(data.prices[s]).at(-1).at(-1)
    const change=100*(last[3]/last[6]-1)
    return [s,'<div class="pair"><b>'+s+'</b><span class="'+tone(change)+'">'+pct(change)+'</span></div><small>'+esc(data.names?.[s]||'末日涨跌')+'　·　'+(trades?trades+' 笔成交':'未成交')+'</small>']
  }),k,stock)
  $('quote').innerHTML='<button class="accent" id="replay">▷ 回放</button><select id="codes" aria-label="股票代码">'+acc.codes.map(s=>'<option value="'+s+'" '+(s===k?'selected':'')+'>'+s+' '+esc(data.names?.[s]||'')+'</option>').join('')+'</select>'
  $('codes').onchange=()=>stock($('codes').value)
  if(k){
    const days=Object.keys(data.prices[k]),last=data.prices[k][days.at(-1)].at(-1),r=100*(last[3]/last[6]-1)
    $('quote').insertAdjacentHTML('beforeend','<b class="'+tone(r)+'">'+num(last[3])+'　'+pct(r)+'</b><span class="tag">末日收盘</span><span class="space"></span><small>'+days[0]+' — '+days.at(-1)+'</small>')
  }
  aggregate(period)
  if(day&&id==null){
    offset=Math.max(0,Math.min(bars.length-size,bars.findIndex(b=>b.day===day)-15))
    draw()
    $('detail').textContent=day+' '+(acc.picks.find(p=>p.code===k&&p.trade===day)?.status||'无成交')
  }
}
function aggregate(p){
  period=p
  buttons('periods',[[0,'分时'],[5,'5分'],[15,'15分'],[30,'30分'],[60,'60分'],[240,'日K'],[1200,'周K'],[4800,'月K']],p,aggregate)
  bars=[]
  let pos={}
  const stride=Math.min(p||5,240)/5
  const byDay=new Map()
  for(const e of events){
    if(!byDay.has(e.day))byDay.set(e.day,[])
    byDay.get(e.day).push(e)
  }
  for(const [day,seq] of Object.entries(data.prices[code]||{})){
    let vol=0,amt=0
    for(let i=0;i<seq.length;i+=stride){
      const part=seq.slice(i,i+stride),v=part.reduce((n,t)=>n+t[4],0)
      vol+=v
      amt+=part.reduce((n,t)=>n+t[5],0)
      const nodes=(byDay.get(day)||[]).filter(e=>e.index>=i&&e.index<i+stride)
      for(const e of nodes)if(e.price||e.kind==="权益")pos=e.position
      bars.push({day,i,o:part[0][0],h:Math.max(...part.map(t=>t[1])),l:Math.min(...part.map(t=>t[2])),c:part.at(-1)[3],v,avg:p<240&&vol?amt/vol:null,cost:pos.price,stop:pos.price&&pos.price*(1-(baseData&&strategy!==data.experiment?baseData:data).rules[pos.s][3]/100),nodes,t:clock(data.times[i+part.length-1])})
    }
  }
  if(p>240)bars=combine(bars,p)
  averages(bars)
  size=Math.min(bars.length,135)
  offset=0
  focusNode(chosen)
}
function focusNode(id){
  chosen=id
  const index=bars.findIndex(b=>b.nodes.some(e=>e.id===id))
  if(index>=0&&(index<offset||index>=offset+size))offset=Math.max(0,Math.min(bars.length-size,index-Math.floor(size/2)))
  const j=events.findIndex(e=>e.id===id)
  $('step').textContent=(j+1)+' / '+events.length
  $('before').disabled=j<=0
  $('after').disabled=j<0||j>=events.length-1
  $('before').onclick=()=>focusNode(events[j-1].id)
  $('after').onclick=()=>focusNode(events[j+1].id)
  draw()
  detail(events[j])
  if(!playing)records(tab)
}
function detail(e){
  const box=$('detail')
  box.scrollTop=0
  if(!e){box.textContent='当前策略没有该股操作记录';return}
  const q=acc.events[e.signal],color=colors[symbol(e)]
  const chain=events.filter(t=>t.signal===e.signal)
  const deal=playing?null:acc.deals.find(d=>d.code===e.code&&d.buy<=e.id&&d.sell>=e.id)
  box.innerHTML='<div class="pair"><b style="color:'+color+'">'+symbol(e)+'　'+label(e)+'</b><span class="tag">'+strategy+' · '+e.route+' 路线</span></div>'+
    pair(stamp(e),e.cause)+
    (e.price?pair('成交价 × 股数','<b>'+num(e.price)+'</b> × '+num(e.qty,0))+pair('成交额 / 费用',num(e.price*e.qty)+' / '+num(e.fee))+pair('成交后持股',num(e.position.qty||0,0)+' 股'):'')+
    (e.kind==='权益'?'<div class="note">'+esc(e.detail)+'</div>':e.detail?'<div class="note">'+e.detail+(e.side==='买'?' · 撤单':' · 等待退出')+'</div>':'')+
    '<h4>触发依据　<small style="display:inline">量化推导 · '+stamp(q)+'</small></h4>'+
    q.checks.map(([a,b])=>pair('<i>✓</i>'+esc(a),esc(b).replace(/-?\d+\.\d{7,}/g,n=>Number(n).toFixed(6)))).join('')+
    (q.note?'<div class="note">'+q.selected+' 入池<br>'+esc(q.note)+'</div>':'')+
    (deal?'<h4>完整持仓 · '+deal.days+' 个交易日</h4>'+pair('净盈亏（元）','<b class="'+tone(deal.pnl)+'">'+num(deal.pnl)+'　'+pct(deal.ret)+'</b>')+
    (deal.mfe==null?'':pair('区间最高浮盈 / 最大浮亏',pct(deal.mfe)+' / '+pct(deal.mae))+pair('卖出至第3日收盘（含当日）',deal.post==null?'—':pct(deal.post)))+
    '<div class="pair"><button data-id="'+deal.buy+'">首笔 '+deal.day+'</button><button data-id="'+deal.sell+'">退出 '+acc.events[deal.sell].day+'</button></div>':'')+
    (!playing&&deal&&acc.post?.has(e.reduced?e.id:deal.sell)?exitDetail(acc.post.get(e.reduced?e.id:deal.sell)):'')+
    '<h4>执行过程</h4>'+chain.map(t=>'<div><button data-id="'+t.id+'">'+stamp(t).slice(5)+'　'+(t.detail||label(t))+'</button></div>').join('')+
    (e.price?'<div class="note">执行柱 '+start(e.index)+'–'+clock(data.times[e.index])+'　开盘 '+num(e.at)+'<br>滑点 '+num((baseData&&strategy!==data.experiment?baseData:data).slip*100,3)+'% 后按分取整，受涨跌停价限制。'+(e.volume?'本柱范围 '+num(e.low)+'–'+num(e.high)+'，参与率 '+num(e.qty/e.volume*100)+'%。':'')+(e.budget?' 预算 '+num(e.budget)+' 元。':'')+'</div>':'')
}
function records(key){
  tab=key
  buttons('tabs',['操作日志','成交明细','风控与受阻','每日净值'].map(k=>[k,k]),key,records)
  const nav=key==='每日净值'
  $('single').parentElement.hidden=nav
  const head=nav?'日期 账户权益 可用现金 持股数 历史回撤 暂停余日 未决退出':'日期 时间 股票 操作 路线 信号价 成交价 数量（股） 费用 触发原因'
  const list=($('single').checked?events:acc.events).filter(e=>key==='操作日志'||(key==='成交明细'?e.price:e.kind==='受阻'||e.side==='卖'))
  const rows=nav?acc.curve.map(([,d,n,c,h,r,p,x])=>[null,[d,num(n),num(c),h,r+'%',p,x||'—']]):list.map(e=>[e.id,[e.day,time(e)+(!playing&&e.end?'–'+start(e.end):''),e.code,'<span style="color:'+colors[symbol(e)]+'">'+symbol(e)+' '+label(e)+'</span>',e.route,num(acc.events[e.signal].at),e.price?num(e.price):'—',e.qty?num(e.qty,0):'—',e.fee??'—',e.detail||e.cause]])
  $('records').innerHTML='<table><thead><tr><th>'+head.split(' ').join('</th><th>')+'</th></tr></thead><tbody>'+rows.map(([i,row])=>'<tr '+(nav?'':'data-id="'+i+'" class="'+(chosen===i?'chosen':'')+'"')+'><td>'+row.join('</td><td>')+'</td></tr>').join('')+'</tbody></table>'+(rows.length?'':'<p style="text-align:center">暂无记录</p>')
  const el=$('records').querySelector('.chosen')
  if(el)$('records').scrollTop=Math.max(0,el.offsetTop-70)
}

const chart=$('chart')
let hit,drag
function draw(){
  if(!chart.clientWidth)return
  if(!bars.length){hit=null;chart.textContent='暂无行情';return}
  const w=chart.clientWidth,h=chart.clientHeight,L=15,R=w-59,B=h-24,H=B-65
  const list=bars.slice(offset,offset+size),dx=(R-L)/size,x=i=>L+(i+.5)*dx
  let low=Infinity,high=-Infinity,maxv=1
  for(const b of list){
    const levels=[b.h,b.l,...b.nodes.map(e=>e.price??e.at)]
    for(const [id,k] of [['mean','avg'],['cost','cost'],['risk','stop']])if($(id).checked&&b[k])levels.push(b[k])
    high=Math.max(high,...levels);low=Math.min(low,...levels);maxv=Math.max(maxv,b.v)
  }
  const gap=Math.max(.02,high-low)
  const y=v=>36+(high-v)*(H-76)/gap
  const line=(a,b,c,d,color,dash='')=>'<line x1="'+a+'" x2="'+c+'" y1="'+b+'" y2="'+d+'" stroke="'+color+'" stroke-dasharray="'+dash+'"/>'
  const txt=(a,b,t,color='#8ea1b8')=>'<text x="'+a+'" y="'+b+'" fill="'+color+'">'+t+'</text>'
  let svg='<svg width="100%" height="100%" font-family="Segoe UI,Microsoft YaHei" font-size="11">'
  for(let j=0;j<=5;j++){
    const v=high-gap*j/5
    svg+=line(L,y(v),R,y(v),'#202d3b')+txt(R+7,y(v)+4,num(v))
  }
  svg+=line(L,H,R,H,'#293745')+txt(R+7,H+17,'量 / 万')+txt(R+7,H+33,num(maxv/1e4,1))
  let lastTick=-100
  list.forEach((b,i)=>{
    const a=x(i),color=b.c>=b.o?colors.B:colors.S,bw=Math.max(1,Math.min(28,dx*.69))
    if(i===0||b.i===0||a-lastTick>116){
      if(a-lastTick>58){
        svg+=txt(Math.max(4,a-15),B+17,!i||!b.i?b.day.slice(5):b.t)
        lastTick=a
      }
      if(i&&b.i===0)svg+=line(a-dx/2,8,a-dx/2,B,'#35455a','3 4')
    }
    if(b.cost)svg+='<rect x="'+(a-dx/2)+'" y="2" width="'+dx+'" height="'+(H-2)+'" fill="#5f95fa0c"/>'
    if(period)svg+=line(a,y(b.h),a,y(b.l),color)+'<rect x="'+(a-bw/2)+'" y="'+y(Math.max(b.o,b.c))+'" width="'+bw+'" height="'+Math.max(1,Math.abs(y(b.o)-y(b.c)))+'" fill="'+color+'"/>'
    const vh=50*b.v/maxv
    svg+='<rect x="'+(a-bw/2)+'" y="'+(B-vh)+'" width="'+bw+'" height="'+vh+'" fill="'+color+'" opacity=".66"/>'
  })
  for(const [id,k,color,dash] of [['','c','#76afff',''],['mean','avg','#f6bf63',''],['cost','cost','#65b5ff','5 3'],['risk','stop','#ee8698','3 4']]){
    if(id?!$(id).checked:period)continue
    const path=list.map((b,i)=>!b[k]?'':((!i||!list[i-1][k]||k==='avg'&&!b.i)?'M':'L')+x(i)+','+y(b[k])).join(' ')
    svg+='<path d="'+path+'" fill="none" stroke="'+color+'" stroke-width="1.45" stroke-dasharray="'+dash+'"/>'
  }
  if($('ma').checked)for(const [n,c] of [[5,'#ffe084'],[10,'#70c6ff'],[20,'#b996f7'],[60,'#f886ac'],[120,'#92c799']]){
    const path=list.map((b,i)=>b[n]&&b[n]>=low&&b[n]<=high?[x(i),y(b[n])]:null)
    svg+='<path stroke="'+c+'" fill="none" d="'+path.map((t,i)=>t?((path[i-1]?'L':'M')+t.join(',')):'').join(' ')+'"/>'
  }
  if(!playing){
    for(const deal of acc.deals){
      if(deal.code!==code)continue
      const a=list.findIndex(b=>b.nodes.some(e=>e.id===deal.buy)),z=list.findIndex(b=>b.nodes.some(e=>e.id===deal.sell))
      if(a>=0&&z>=0)svg+=line(x(a),y(acc.events[deal.buy].price),x(z),y(acc.events[deal.sell].price),deal.pnl>0?colors.B:colors.S,'2 4')
    }
  }
  const occupied=[]
  // 只在事后复盘叠加同买点的原卖价及卖后峰值，逐柱播放禁用。
  const matched=!playing&&acc.post&&acc.deals.find(t=>t.code===code&&t.buy<=chosen&&chosen<=t.sell)
  if(matched&&period<=240&&acc.post.has(matched.sell)){
    const [,,,,,,seq,old]=acc.post.get(matched.sell)
    const stride=Math.min(period||5,240)/5
    const pin=(i,v,label,col)=>{
      if(i<0||v<low||v>high)return
      svg+=line(x(i),y(v),x(i),18,col,'2 3')+txt(Math.max(6,x(i)-15),14,label,col)
    }
    if(old&&acc.events[matched.sell].extended)pin(list.findIndex(b=>b.day===old[0]&&b.i<=old[1]&&old[1]<b.i+stride),old[2],'S 原版',colors.A)
    if(seq.length){
      const day=seq.reduce((p,q)=>p[2]>=q[2]?p:q)[0]
      const top=Math.max(...bars.filter(b=>b.day===day).map(b=>b.h))
      pin(list.findIndex(b=>b.day===day&&b.h===top),top,'P 事后',colors.H)
    }
  }
  let markers=''
  const dense=list.reduce((n,b)=>n+b.nodes.length,0)>Math.max(15,w/38)
  list.forEach((b,i)=>b.nodes.forEach(e=>{
    if(dense&&e.id!==chosen&&!e.price&&e.kind!=='续持')return
    const key=symbol(e),col=colors[key],fill=e.price?col:'#141e30',active=chosen===e.id
    const a=x(i),cy=y(e.price??e.at),dir=(key==='S'||key==='◇'&&e.side==='买')?-1:1
    const text=key+(e.price&&!dense?' '+num(e.price):''),half=e.price&&!dense?31:12
    let cx=Math.max(half+5,Math.min(R-half,a)),ty=cy+dir*28
    for(let j=0;j<80;j++){
      if(!occupied.some(([u,v,r])=>Math.abs(cx-u)<half+r+4&&Math.abs(ty-v)<26))break
      ty+=dir*27
      if(ty<13||ty>H-12){ty=cy-dir*28;cx=cx+66<R-half?cx+66:Math.max(half,cx-66)}
    }
    occupied.push([cx,ty,half])
    svg+=line(a,cy,cx,ty,col)+'<circle cx="'+a+'" cy="'+cy+'" r="3.5" fill="'+col+'" stroke="#101924"/>'
    markers+='<g class="node" data-id="'+e.id+'" tabindex="0" role="button" aria-label="'+stamp(e)+' '+label(e)+'"><title>'+stamp(e)+' '+label(e)+' · '+(e.detail||e.cause)+'</title><rect x="'+(cx-half)+'" y="'+(ty-11)+'" width="'+2*half+'" height="22" rx="5" fill="'+fill+'" stroke="'+(active?'white':col)+'" stroke-width="'+(active?2:1)+'"/><text x="'+cx+'" y="'+(ty+4)+'" text-anchor="middle" font-size="'+(e.price?12:15)+'" font-weight="700" fill="'+(e.price?'#081422':col)+'">'+text+'</text></g>'
  }))
  chart.innerHTML=svg+'<g id="cross"></g>'+markers+'</svg><div hidden id="tip"></div>'
  hit={list,dx,x,y,H,B,R,L,line}
  $('legend').innerHTML=Object.entries({B:'买入',A:'加仓',S:'卖出',...(acc.events.some(e=>e.kind==='续持')?{H:'续持',R:'减仓',S2:'续持退出'}:{}),'◇':'信号',X:'受阻'}).map(([k,v])=>'<span><b style="color:'+colors[k]+'">'+k+'</b> '+v+'</span>').join('')+'<span>滚轮缩放 · 拖动平移</span>'
  if(dense)$('legend').insertAdjacentHTML('beforeend','<small>密集区仅示成交，放大看信号</small>')
  $('legend').querySelectorAll('span').forEach((s,i)=>{if(i===1&&!events.some(e=>symbol(e)==='A'))s.hidden=true})
}
function zoom(factor,r=.5){
  const n=Math.min(bars.length,Math.max(8,Math.round(size*factor)))
  offset=Math.max(0,Math.min(bars.length-n,Math.round(offset+r*(size-n))))
  size=n
  draw()
}
chart.onwheel=e=>{if(!hit)return;e.preventDefault();zoom(e.deltaY>0?1.25:.8,(e.clientX-chart.getBoundingClientRect().left)/chart.clientWidth)}
chart.onpointerdown=e=>{
  if(!hit||e.target.closest('.node'))return
  chart.setPointerCapture(e.pointerId)
  drag=[e.clientX,offset]
}
chart.onpointerup=chart.onpointercancel=()=>drag=null
function hideTip(){if($('tip')){$('tip').hidden=true;$('cross').innerHTML=''}}
chart.onpointerleave=hideTip
chart.onpointermove=e=>{
  if(!hit||!$('tip'))return
  if(drag){
    offset=Math.max(0,Math.min(bars.length-size,drag[1]+Math.round((drag[0]-e.clientX)/hit.dx)))
    return draw()
  }
  if(e.target.closest('.node'))return hideTip()
  const {dx,list,x,line,L,R,B}=hit
  const rect=chart.getBoundingClientRect(),a=e.clientX-rect.left,b=e.clientY-rect.top
  const i=Math.floor((a-L)/dx),v=list[i]
  if(!v)return hideTip()
  $('cross').innerHTML=line(x(i),0,x(i),B,'#71869d','4 4')+line(L,b,R,b,'#71869d','4 4')
  const tip=$('tip')
  tip.innerHTML=v.day+' '+v.t+'<br>开 '+num(v.o)+'　高 '+num(v.h)+'<br>低 '+num(v.l)+'　收 '+num(v.c)+'<br>成交 '+num(v.v/1e4)+' 万股'+(v.avg?'<br>均价 '+num(v.avg,4):'')+(v.cost?'<br>成本 '+num(v.cost,4)+'<br>止损 '+num(v.stop,4):'')
  if($('ma').checked)tip.innerHTML+=[5,10,20,60,120].filter(n=>v[n]).map(n=>'<br>MA'+n+'　'+num(v[n])).join('')
  tip.hidden=false
  tip.style.top='12px'
  tip.style.left=(a>R/2?8:R-tip.offsetWidth)+'px'
}
document.addEventListener('click',e=>{
  const target=e.target.closest('[data-id]')
  if(!target)return
  const id=Number(target.dataset.id),k=acc.events[id].code
  if(playing&&!events.some(e=>e.id===id))return
  if(code!==k)stock(k,id)
  else focusNode(id)
})
document.onkeydown=e=>{if(e.key==='Enter'&&e.target.closest('.node'))e.target.dispatchEvent(new MouseEvent('click',{bubbles:true}))}
$('run').onclick=$('dataset').onchange=run
$('single').onchange=()=>records(tab)
$('in').onclick=()=>zoom(.7)
$('out').onclick=()=>zoom(1.4)
$('reset').onclick=()=>zoom(Infinity)
for(const id of ['mean','cost','risk','ma'])$(id).onchange=draw
$('full').onclick=()=>document.fullscreenElement?document.exitFullscreen():$('layout').requestFullscreen()
new ResizeObserver(draw).observe(chart)
run()

