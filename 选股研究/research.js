let page='交易复盘',playing=null,timer=null
const palette=['#56dfcb','#ffb567','#8aabff','#f57a92','#c594ff','#92d887','#ffdb70','#e787cb','#5cd2ff','#a0acbe']
const fmt=(x,p=false)=>x==null?'—':p?pct(x*100):num(x)
const titles={'S1':'首板 · 首封不晚于11:30，换手3%至20%，开板不超过2次','S2':'题材至少3板 · 首封不晚于中位数且非最晚','S3':'新高或近10日两板 · 前高回撤5%至30%，当日下跌','S4':'近3日两日活跃 · 前15日涨停至少2次','S5':'高位跟随最高板梯队，低位要求近5日无板并放量，退潮不选','S6':'题材活跃 · 成交额前20%，近5日两板或10日强度前20%且为正','S7':'财报或产业确认 · 20日线抬升，偏离不低于−5%，日均成交额不低于2亿元','S8':'事件后1至5个交易日 · 当日涨幅至少2%，成交额不减','G':'接力、强势、产业事件至少两组命中，入场后锁定主路线'}
function combine(src,p){
  const out=[]
  for(const b of src){
    const date=new Date(b.day)
    date.setUTCDate(date.getUTCDate()-(date.getUTCDay()+6)%7)
    const key=p===1200?date.toISOString().slice(0,10):b.day.slice(0,7)
    let last=out.at(-1)
    if(last?.key!==key)out.push({...b,key})
    else Object.assign(last,{day:b.day,h:Math.max(b.h,last.h),l:Math.min(b.l,last.l),c:b.c,v:b.v+last.v,nodes:last.nodes.concat(b.nodes),cost:b.cost,stop:b.stop})
  }
  return out
}
function averages(seq){
  for(const n of [5,10,20,60,120]){
    let sum=0
    seq.forEach((b,i)=>{sum+=b.c-(seq[i-n]?.c||0);if(i>=n-1)b[n]=sum/n})
  }
}
function grid(head,rows){
  return '<div class="scroll"><table><thead><tr><th>'+head.split(' ').join('</th><th>')+'</th></tr></thead><tbody>'+rows.map(row=>'<tr><td>'+row.join('</td><td>')+'</td></tr>').join('')+'</tbody></table>'+(rows.length?'':'<p>当前范围没有记录</p>')+'</div>'
}
const jump=(s,k,id,txt,day='')=>'<button class="accent" data-go="'+[s,k,id??'',day].join('|')+'">'+esc(txt)+'</button>'
const titleOf=k=>k+' '+(data.names?.[k]||'')
function view(key){
  if(playing)exitReplay()
  page=key
  if(!['独立实验','卖出研究','实时模拟','模拟日报','三股对照','全市场'].includes(key)&&['#market','#focus','#exits','#live','#report','#cap'].includes(location.hash))history.replaceState(null,'',location.pathname)
  document.body.classList.toggle('wideMarket',key==='数据中心'||key==='历史日线'||key==='全市场'||key==='独立实验'||key==='卖出研究'||key==='实时模拟'||key==='模拟日报'||key==='三股对照')
  buttons('views',((data.trial||data.replica)?['交易复盘','数据中心','历史日线','独立实验','卖出研究','实时模拟','模拟日报','三股对照','全市场']:['交易复盘','数据中心','历史日线','独立实验','卖出研究','实时模拟','模拟日报','三股对照','全市场','选股研究','策略对比','综合 G','参数实验','数据核验']).map(k=>[k,k]),page,view)
  $('trading').hidden=page!=='交易复盘'
  $('research').hidden=!$('trading').hidden
  if(page==='交易复盘'){requestAnimationFrame(draw);return}
  const box=$('research')
  box.innerHTML=''
  if(page==='实时模拟')liveView(box)
  if(page==='模拟日报')reportView(box)
  if(page==='三股对照')capView(box)
  if(page==='卖出研究')exitView(box)
  if(page==='独立实验')focusView(box)
  if(page==='数据中心')centerView(box)
  if(page==='历史日线')dailyView(box)
  if(page==='全市场')marketView(box)
  if(page==='选股研究')pool(box)
  if(page==='策略对比')compare(box)
  if(page==='综合 G')resonance(box)
  if(page==='数据核验')audit(box)
  if(page==='参数实验')lab(box)
}
function pool(box){
  const dates=[...new Set(acc.picks.map(p=>p.day))]
  box.innerHTML='<section><h3>'+strategy+'　'+names[strategy]+' <small>量化推导 · '+titles[strategy]+'</small></h3><div class="row filters"><input id="kw" placeholder="代码或名称"><select id="when"><option value="">全部入池日</option>'+dates.reverse().map(d=>'<option>'+d+'</option>').join('')+'</select><select id="why"><option value="">全部状态</option>'+Object.keys(acc.reasons).map(r=>'<option>'+esc(r)+'</option>').join('')+'</select><button id="review">条件核查</button><button id="export">导出筛选结果</button><span class="space"></span><small id="nrows"></small></div><div id="reasons"></div><div id="picks"></div></section>'
  $('review').onclick=inspectPool
  function show(){
    const list=acc.picks.filter(p=>titleOf(p.code).includes($('kw').value.trim())&&(!$('when').value||p.day===$('when').value)&&(!$('why').value||p.status===$('why').value))
    $('nrows').textContent=list.length+' 条 · 后续涨跌按入池日收盘起算，缺失为 —'
    $('reasons').innerHTML=Object.entries(acc.reasons).map(([k,v])=>'<span class="tag">'+esc(k)+' '+v+'</span>').join('')
    const missed=list.filter(p=>p.event==null&&p.status!=='已有持仓')
    $('reasons').insertAdjacentHTML('beforeend','<small>筛选后未开仓均值　'+[1,3,5,10].map((n,i)=>{
      const v=missed.map(p=>p.after[i]).filter(x=>x!=null)
      return n+'日 '+(v.length?pct(v.reduce((a,b)=>a+b,0)/v.length)+'（'+v.length+'）':'—')
    }).join('　')+'</small>')
    const head='入池日 交易日 股票 排名 状态 路线 1日 3日 5日 10日 入池依据'
    $('picks').innerHTML=grid(head,list.map(p=>[p.day,p.trade,jump(strategy,p.code,p.event,titleOf(p.code),p.trade),p.rank,esc(p.status),p.route||'—',...p.after.map(x=>x==null?'—':'<span class="'+tone(x)+'">'+pct(x)+'</span>'),esc(p.note)]))
    $('export').onclick=()=>{
      const rows=[head.split(' '),...list.map(p=>[p.day,p.trade,titleOf(p.code),p.rank,p.status,p.route,...p.after,p.note])]
      const csv=rows.map(row=>row.map(x=>'"'+String(x??'').replace(/^[=+@-]/,"'$&").replaceAll('"','""')+'"').join(',')).join('\n')
      const a=document.createElement('a')
      a.href=URL.createObjectURL(new Blob(['\uFEFF',csv],{type:'text/csv'}))
      a.download=strategy+'选股记录.csv';a.click();URL.revokeObjectURL(a.href)
    }
  }
  for(const k of ['kw','when','why'])$(k).oninput=show
  show()
}
function curves(lines){
  const values=lines.flatMap(l=>l.values)
  const lo=Math.min(1,...values),hi=Math.max(1,...values),n=acc.curve.length
  const scale=x=>194-172*(x-lo)/(hi-lo||1)
  let svg='<svg viewBox="0 0 1100 225" width="100%" style="max-height:330px" font-size="12" fill="#97abc2">'
  for(let j=0;j<=4;j++){
    const v=lo+(hi-lo)*j/4,y=scale(v)
    svg+='<path d="M65 '+y+'H1080" stroke="#263648"/><text x="8" y="'+(y+4)+'">'+v.toFixed(3)+'</text>'
    if(hi===lo)break
  }
  for(const l of lines)svg+='<polyline points="'+l.values.map((v,i)=>(65+1015*i/n)+','+scale(v)).join(' ')+'" stroke="'+l.color+'" stroke-width="1.8" fill="none"/>'
  return svg+'<text x="65" y="218">期初</text><text x="1050" text-anchor="end" y="218">'+acc.curve.at(-1)[1]+'</text></svg>'
}
function compare(box){
  const entries=Object.entries(data.accounts)
  const lines=entries.map(([s,a],i)=>({name:s,color:palette[i],values:[1,...a.curve.map(r=>r[2]/1e6)]}))
  if(data.benchmark)lines.push({name:'沪深300',color:palette[9],values:[1,...acc.curve.map(r=>data.benchmark[r[1]])]})
  const rows=entries.map(([s,a])=>{
    const p=a.perf
    return ['<button data-compare="'+s+'" class="'+(s===strategy?'active':'')+'">'+s+' '+names[s]+'</button>','<b class="'+tone(a.stats[2])+'">'+pct(a.stats[2])+'</b>',num(a.stats[3])+'%',a.stats[1],p.count,fmt(p.win,true),fmt(p.payoff),fmt(p.sharpe),fmt(p.factor),fmt(p.exposure,true),num(p.fees),fmt(p.expectancy)]
  })
  const perf=acc.perf
  box.innerHTML='<section><h3>累计净值 <small>各账户期初 100 万元，含交易费用</small></h3><div class="row filters" id="keys">'+lines.map(l=>'<label style="color:'+l.color+'"><input type="checkbox" checked>'+l.name+'</label>').join('')+'</div><div id="curves"></div></section><section>'+grid('策略 收益率 最大回撤 成交 闭环 胜率 盈亏比 夏普 盈利因子 平均仓位 费用(元) 单笔期望(元)',rows)+'</section>'+
    '<section><h3>'+strategy+'　风险与持仓 <small>胜率按完整平仓周期 · 252 日年化 · 无风险利率按零 · 不足60日不报年化收益</small></h3>'+
    grid('年化收益 波动率 索提诺 卡玛 最长水下期 平均持仓 峰值仓位 空仓日 买单成交率',[[fmt(perf.ann,true),fmt(perf.vol,true),fmt(perf.sortino),fmt(perf.calmar),perf.longest+'日',fmt(perf.holding),fmt(perf.maxExposure,true),perf.empty,fmt(perf.fill,true)]])+
    '<div class="tiles">'+Object.entries(perf.monthly).map(([d,v])=>'<div style="background:'+(v>0?'#ff68771f':'#35ce9a16')+'">'+d+'<br><b class="'+tone(v)+'">'+pct(100*v)+'</b></div>').join('')+'</div></section>'+
    '<section><h3>已平仓交易 <small>含加仓、分红与费用 · 点击价格定位到K线</small></h3>'+grid('股票 开仓日 入场 成本(元) 退出日 卖出 收益率 净盈亏(元) 持仓日 原因',acc.deals.map(t=>{
      const e=acc.events[t.sell]
      return [esc(titleOf(t.code)),t.day,jump(strategy,t.code,t.buy,num(acc.events[t.buy].price)),num(t.cost),e.day,jump(strategy,t.code,t.sell,num(e.price)),pct(t.ret),num(t.pnl),t.days,t.exit]
    }))+'</section>'
  extraMetrics(box)
  const checks=Array.from($('keys').querySelectorAll('input'))
  const update=()=>$('curves').innerHTML=curves(lines.filter((l,i)=>checks[i].checked))
  checks.forEach(el=>el.onchange=update);update()
}
function resonance(box){
  const g=data.accounts.G
  const combined={}
  const contributions={}
  for(const t of g.deals){
    const a=contributions[t.route]??={n:0,wins:0,pnl:0}
    a.n++;a.wins+=Number(t.pnl>0);a.pnl+=t.pnl
  }
  for(const p of g.picks){
    const key=p.note.split(' ')[0]
    const group=combined[key]??={all:0,filled:0,count:0,wins:0,pnl:0}
    group.all++
    if(p.event!=null)group.filled++
  }
  for(const t of g.deals){
    const group=combined[t.note.split(' ')[0]]
    group.count++;group.wins+=Number(t.pnl>0);group.pnl+=t.pnl
  }
  box.innerHTML='<section><h3>综合策略 G　<small>每组至多一票，同柱锁定首个触发路线</small></h3><p>接力　S1、S2、S5 高位　　 强势　S3、S4、S5 低位、S6　　 产业事件　S7、S8</p>'+
  grid('投票组 入选 开仓 平仓 胜率 净盈亏(元)',Object.entries(combined).map(([k,g])=>[k,g.all,g.filled,g.count,g.count?pct(100*g.wins/g.count):'—',num(g.pnl)]))+'</section>'+
  '<section><h3>锁定路线的已平仓贡献 <small>不含未平仓浮动盈亏 · 每笔净额按分汇总</small></h3>'+grid('路线 交易周期 胜率 平均净额(元) 合计净额(元)',Object.entries(contributions).sort((a,b)=>b[1].pnl-a[1].pnl).map(([k,x])=>[k,x.n,num(100*x.wins/x.n)+'%',num(x.pnl/x.n),'<b class="'+tone(x.pnl)+'">'+num(x.pnl)+'</b>']))+'</section>'+
  '<section><h3>逐日共振与路线</h3>'+grid('入选日 股票 方向 策略票 状态 锁定路线 退出原因',g.picks.map(p=>{
    const [groups,votes]=p.note.split(' '),deal=g.deals.find(t=>t.buy===p.event)
    return [p.day,jump('G',p.code,p.event,titleOf(p.code),p.trade),esc(groups),esc(votes),p.status,p.route||'—',deal?.exit||'—']
  }))+'</section>'
}
function audit(box){
  box.innerHTML='<section><h3>数据与执行口径</h3><p>'+esc($('scope').textContent)+'</p><p>五分钟收盘确认，下一柱开盘撮合。卖单受阻继续排队，买单受阻撤单。加仓后整笔仓位冻结至下一交易日。</p>'+
  (data.annual?'<p>日线、分钟及期初行业来自证券宝。涨停来自同花顺，财报预告与权益分派来自东方财富，交易日和基准取自腾讯行情。行业分组和涨幅均使用固定样本。S7 只含财报分支，S8 只含预增分支。历史财务修订和数据缺失均可能影响表现。</p>'+grid('核验项 结果',Object.entries(data.audit)):'<p>本数据集独立于年度样本，不参与年度绩效评估。</p>')+'</section>'
}

function exitReplay(){
  if(!playing)return
  clearInterval(timer);timer=null
  const full=playing
  playing=null
  document.body.classList.remove('replay')
  $('playbar').hidden=true
  $('playbar').innerHTML=''
  $('codes').disabled=false
  events=full.events
  aggregate(full.period)
}
function startReplay(){
  if(!code||playing||!bars.length)return
  const old=period
  aggregate(5)
  const from=bars.findIndex(b=>b.nodes.some(e=>e.id===chosen))
  playing={bars,events,period:old,cursor:0}
  $('codes').disabled=true
  document.body.classList.add('replay')
  $('playbar').hidden=false
  $('playbar').innerHTML='<div class="row filters"><button id="play">▶ 播放</button><button id="next">下一柱</button><button id="jump">下一信号</button><button id="deal">下一成交</button><select id="speed"><option>1</option><option>5</option><option>20</option></select> 倍 <input type="date" id="jumpday"><button class="accent" id="quit">退出回放</button></div><div class="row" id="now"></div>'
  $('quit').onclick=exitReplay
  $('next').onclick=()=>seek(playing.cursor+1)
  function skip(type){
    const to=playing.bars.findIndex((b,i)=>i>playing.cursor&&b.nodes.some(e=>e.kind===type))
    seek(to<0?playing.bars.length-1:to)
  }
  $('jump').onclick=()=>skip('信号')
  $('deal').onclick=()=>skip('成交')
  $('jumpday').onchange=()=>{
    const i=playing.bars.findIndex(b=>b.day>=$('jumpday').value)
    seek(i<0?playing.bars.length-1:i)
  }
  function pause(){clearInterval(timer);timer=null;$('play').textContent='▶ 播放'}
  $('play').onclick=()=>{
    if(timer)return pause()
    $('play').textContent='Ⅱ 暂停'
    timer=setInterval(()=>{if(playing.cursor>=playing.bars.length-1)pause();else seek(playing.cursor+1)},1000/Number($('speed').value))
  }
  $('speed').onchange=()=>{if(timer){pause();$('play').click()}}
  seek(Math.max(0,from-from%48))
}
function seek(n){
  const t=playing
  t.cursor=Math.min(t.bars.length-1,n)
  const b=t.bars[t.cursor]
  bars=t.bars.slice(0,t.cursor+1)
  events=t.events.filter(e=>e.day<b.day||e.day===b.day&&e.index<=b.i)
  const last=events.filter(e=>e.price||e.kind==='权益').at(-1)
  $('now').innerHTML='<b class="accent">'+b.day+' '+b.t+'</b>　收 '+num(b.c)+'　均 '+(b.avg?num(b.avg):'—')+'　持股 '+(last?.position.qty||0)+'　市值 '+num((last?.position.qty||0)*b.c)
  const bank=acc.events.filter(e=>e.cash!=null&&(e.day<b.day||e.day===b.day&&e.index<=b.i)).at(-1)
  $('now').insertAdjacentHTML('beforeend','<small>账户现金 '+num(bank?.cash??1e6)+'</small>')
  $('jumpday').value=b.day
  size=Math.min(100,bars.length)
  offset=bars.length-size
  focusNode(events.at(-1)?.id)
  offset=bars.length-size;draw()
}
document.addEventListener('click',e=>{
  const b=e.target.closest('button')
  if(!b)return
  if(b.dataset.go){
    const [s,k,id,d]=b.dataset.go.split('|')
    view('交易复盘')
    if(strategy!==s)select(s)
    stock(k,id===''?null:Number(id),d)
  }
  if(b.dataset.compare)select(b.dataset.compare)
  if(b.id==='replay')startReplay()
})

function inspectPool(){
  const days=Object.keys(data.diagnostics).slice(0,-1).reverse()
  const dialog=$('inspect')
  dialog.innerHTML='<div class="row"><b>选股截面　'+strategy+'</b><span class="space"></span><button id="close">关闭 ×</button></div><div class="row filters"><select id="dDay">'+days.map(d=>'<option>'+d+'</option>').join('')+'</select><select id="dCode"></select></div><div id="facts"></div>'
  $('close').onclick=()=>dialog.close()
  $('dDay').value=$('when').value||days[0]
  function values(){
    const d=$('dDay').value,k=$('dCode').value,snap=data.diagnostics[d],x=snap.stocks[k]
    if(!x)return
    const hit=acc.picks.find(t=>t.day===d&&t.code===k)
    const routes=Object.entries(data.accounts).filter(([s,a])=>s!=='G'&&a.picks.some(p=>p.day===d&&p.code===k)).map(([s])=>s)
    const show=(...v)=>v.map(t=>t==null?'缺失':typeof t==='number'&&!Number.isInteger(t)?num(t):esc(t)).join(' / ')
    const rows=[
      ['连续有效天数 / 连板',show(x.n,x.level)],['换手率 % / 首封 / 开板',show(x.v,x.t,x.o)],
      ['题材 · 涨停数 · 近3日活跃日',(x.groups||[]).map(r=>esc(r.join(' · '))).join('<br>')||'缺失'],
      ['当日 / 5日 / 10日涨幅 %',show(x.ret,x.r5,x.r10)],
      ['近5日 / 此前10日 / 此前15日涨停',show(x.z5,x.hits,x.past15)],
      ['前高回撤 % / 阶段新高',show(x.dd,x.new_high==null?null:x.new_high?'是':'否')],
      ['情绪 · 晋级 · 最高板',snap.state+' · '+snap.promoted+'/'+snap.previous+' · '+snap.height],
      ['当日额 / 前五日均额',show(x.boost)],['五日均额 / 二十日均额（元）',show(x.a5,x.liquidity)],
      ['复权二十日线 / 五日前 / 偏离 %',show(x.ma,x.old,x.gap)],
      ['财报或产业证据',esc(x.evidence.join('、')||'未满足或缺失')],['事件与当日额比',show(x.event_info,x.ratio)],
      ['独立策略命中',routes.join(' + ')||'无']]
    $('facts').innerHTML='<p class="accent">'+(hit?'已入池 · 排名 '+hit.rank+'　'+esc(hit.note):'未入池 · 对照下列条件核查可用数据')+'</p><p>量化推导　'+titles[strategy]+'</p>'+grid('当日条件 实际值',rows)
  }
  function codes(){
    const keys=Object.keys(data.diagnostics[$('dDay').value].stocks).sort()
    const k=$('dCode').value||keys.find(k=>titleOf(k).includes($('kw').value||code))
    $('dCode').innerHTML=keys.map(v=>'<option value="'+v+'">'+esc(titleOf(v))+'</option>').join('')
    if(keys.includes(k))$('dCode').value=k
    values()
  }
  $('dDay').onchange=codes;$('dCode').onchange=values
  codes()
  dialog.showModal()
}
function extraMetrics(box){
  const rows=acc.curve,dd=rows.map(r=>r[5]),hi=Math.max(.01,...dd)
  const exposure=rows.map(r=>100*(1-r[3]/r[2]))
  const path=(values,max,y,sign)=>values.map((v,i)=>(60+i*1000/(values.length-1||1))+','+(y+sign*62*v/max)).join(' ')
  const distribution=[0,0,0,0,0,0]
  const groups=new Map()
  let wins=0,losses=0,w=0,l=0
  for(const t of acc.deals){
    const i=[-10,-5,0,5,10,Infinity].findIndex(u=>t.ret<u)
    distribution[i]++
    wins=Math.max(wins,w=t.ret>0?w+1:0)
    losses=Math.max(losses,l=t.ret<0?l+1:0)
    const e=acc.events[t.buy]
    for(const k of ['退出 · '+t.exit,'入口 · '+t.route,'开仓 · '+time(e).slice(0,2)+'时']){
      if(!groups.has(k))groups.set(k,[])
      groups.get(k).push(t)
    }
  }
  const meanOf=(arr,key)=>{
    const a=arr.filter(t=>t[key]!=null)
    return a.length?pct(a.reduce((sum,t)=>sum+t[key],0)/a.length):'—'
  }
  const sec=document.createElement('section')
  sec.innerHTML='<h3>'+strategy+'　回撤与收盘仓位　<small>最大连盈 '+wins+' 次　最大连亏 '+losses+' 次</small></h3>'+
  '<svg viewBox="0 0 1100 180" width="100%" style="max-height:250px" fill="#97abc2" font-size="11"><path d="M60 12H1060M60 157H1060" stroke="#364458"/><text x="8" y="18">回撤</text><text x="8" y="74">'+num(hi)+'%</text><text x="8" y="104">100%</text><text x="8" y="157">仓位</text><polygon points="60,12 '+path(dd,hi,12,1)+' 1060,12" fill="#ff77874a" stroke="#ff7787"/><polygon points="60,157 '+path(exposure,100,157,-1)+' 1060,157" fill="#54dfcb40" stroke="#54dfcb"/><text x="60" y="175">'+rows[0][1]+'</text><text x="1000" y="175">'+rows.at(-1)[1]+'</text></svg>'+
  '<div class="tiles">'+['低于−10%','−10% 至 −5%','−5% 至 0','0 至 5%','5% 至 10%','至少 10%'].map((t,i)=>'<div style="background:#1b2735">'+t+'<br><b>'+distribution[i]+' 笔</b></div>').join('')+'</div>'+
  grid('分组 平仓 胜率 平均收益 平均最高浮盈 平均最大浮亏 退出后至第3日 净盈亏(元)',Array.from(groups,([k,ts])=>[k,ts.length,pct(ts.filter(t=>t.pnl>0).length*100/ts.length),...['ret','mfe','mae','post'].map(key=>meanOf(ts,key)),num(ts.reduce((x,t)=>x+t.pnl,0))]))
  box.insertBefore(sec,box.lastElementChild)
  const returns=Object.values(data.accounts).map(a=>a.curve.map((r,i)=>r[2]/(i?a.curve[i-1][2]:1e6)-1))
  const ids=Object.keys(data.accounts)
  const centered=returns.map(row=>{
    const mean=row.reduce((a,b)=>a+b,0)/row.length
    const norm=Math.sqrt(row.reduce((a,b)=>a+(b-mean)**2,0))
    return norm?row.map(v=>(v-mean)/norm):null
  })
  const corr=centered.map((u,i)=>[ids[i],...centered.map(v=>{
    if(!u||!v)return '—'
    const r=u.reduce((a,b,j)=>a+b*v[j],0)
    return '<span style="display:block;background:rgba('+(r>=0?'81,218,203':'240,145,98')+','+(Math.abs(r)*.36)+');padding:4px">'+num(r)+'</span>'
  })])
  box.insertAdjacentHTML('beforeend','<section><h3>日收益相关性 <small>按同一交易日对齐，零波动留空</small></h3>'+grid('策略 '+ids.join(' '),corr)+'</section>')
}
