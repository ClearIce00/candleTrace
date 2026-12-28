// 实时账户与历史演练完全分开，不提供任何交易接口。
let usePreview=false,liveMode='live',liveKey='G-base',liveCode='600000',liveTimer,liveRequest=0
async function getLive(url){
  const r=await (await fetch(url)).json()
  if(r.error)throw Error(r.error)
  return r
}
function paperLink(key,k){
  const id='paper/'+liveMode+'/'+key
  if(!$('dataset').querySelector('[value="'+id+'"]'))$('dataset').add(new Option((liveMode==='live'?'盘中模拟 ':'历史演练 ')+key,id))
  $('dataset').value=id
  if(k)focusTarget=[k,null]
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
async function liveView(box){
  history.replaceState(null,'','#live')
  const request=++liveRequest
  clearTimeout(liveTimer)
  const active=()=>page==='实时模拟'&&request===liveRequest
  box.innerHTML='<section><h3>沪深京 · 行情监控 <small id="feedState">连接中</small><span class="space"></span><button id="poll">刷新行情</button></h3><div class="mCards" id="pulse"></div><p id="feedNote"></p></section>'+
  '<div class="liveSplit"><section><h3>行情 <input id="ticker" list="quoteList" placeholder="输入名称或六位代码"><datalist id="quoteList"></datalist><button id="findLive">查询</button><span id="priceNow"></span></h3><div id="liveChart"></div><p id="tickerNote"></p></section>'+
  '<section><h3><select id="pickMode"><option value="close">收盘名单</option><option value="preview">盘中预选</option></select><select id="watchKey"></select><span id="pickCount"></span></h3><div id="livePicks"></div><p id="poolNote"></p></section></div>'+
  '<section><h3>模拟账本　<small>每账户 100 万元起始 · 无实盘接口</small><span class="space"></span><div id="paperModes"></div></h3><p id="paperNote"></p><div id="paperPositions"></div><div id="paperSignals"></div><div id="paperTable"></div></section>'+
  '<section><h3>数据说明</h3><p>腾讯公开快照，按本地历史代码表扫描，新增及退市变更可能遗漏。时间按北京时间，成交量由手换算股。交易时段约每 15 秒采样，未满五分钟不生成信号。高低价来自采样，可能漏掉瞬时波动，断档、无成交或过期报价不补成交。行业沿用 2026-12-01 主行业快照，涨停原因代替部分历史题材，订单版只覆盖已核验单例，实时产业价格缺失。账户按已完成柱计值。</p></section>'
  $('poll').onclick=()=>liveView(box)
  let watch=await getLive('/stream/watch').catch(()=>null)
  if(!active())return
  if(!watch){$('feedState').textContent='候选预热未完成';return}
  for(const key of Object.keys(watch.watch))$('watchKey').add(new Option(key+' · '+watch.versions[key.split('-')[1]].split(' · ')[0],key))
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
      if(watch.day!==x.info.day&&x.info.day)watch=await getLive('/stream/watch')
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
      const ready=new Map(account.rows.map(r=>[r[0],r]))
      $('paperNote').textContent=(liveMode==='demo'?'历史演练 · 与盘中资金隔离，右侧收盘候选仍为最新交易日。':'仅本地模拟，信号在柱末确认，下一可执行柱开盘模拟成交。')+(account.rows.length?account.first+' — '+account.last+' · 末日完成 '+account.bars+' 柱':'等待当日首根已完成行情，无模拟成交。')
      const signals=ready.get(liveKey)?.[6]||[]
      $('paperSignals').innerHTML=signals.length?'<p>'+liveKey+' · 最近操作</p>'+grid('日期 柱末 代码 方向 类型 原因 成交价',signals.map(([d,i,k,side,t,p,kind])=>{
        const n=(i<24?570:660)+5*(i+1)
        return [d,Math.floor(n/60)+':'+String(n%60).padStart(2,'0'),'<button class="accent" data-paper="'+liveKey+'" data-k="'+k+'">'+k+' ↗</button>',side,kind,t,p??'—']
      })):''
      $('paperTable').innerHTML=grid('模拟账户 版本 监控数 权益 收益 回撤 现金 持股 成交 待处理 节点',Object.entries(watch.watch).map(([k,p])=>{
        const row=ready.get(k),v=row?.[3],c=row?.[4]
        return ['<button class="accent" data-key="'+k+'">'+k+'</button>',esc(row?.[1]||watch.versions[k.split('-')[1]]),row?.[2]??p.length,num(c?.[2]??1e6),pct(v?.[2]??0),num(v?.[3]??0)+'%',num(c?.[3]??1e6),v?.[4]??0,v?.[1]??0,row?.[5]??0,row&&(v[1]||row[6].length)?'<button class="accent" data-paper="'+k+'">复盘 ↗</button>':'等待信号']
      }))
      box.querySelectorAll('[data-key]').forEach(b=>b.onclick=()=>{liveKey=b.dataset.key;liveView(box)})
      box.querySelectorAll('[data-paper]').forEach(b=>b.onclick=()=>paperLink(b.dataset.paper,b.dataset.k))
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
