// 逐日行情与策略账户分开加载，避免把样本成交画在全市场图上。
let marketCode='920001',marketRequest=0
async function marketView(box){
  const token=++marketRequest
  box.innerHTML='<p>读取全市场数据…</p>'
  try{
    const x=await (await fetch('/market')).json()
    if(token!==marketRequest||page!=='全市场')return
    if(x.error||!x.meta.codes)throw Error(x.error||'尚未建立行情索引')
    const n=Object.keys(x.names).length
    const base=data.origin==='annual'&&!baseData?data:await (await fetch('/annual')).json()
    if(token!==marketRequest||page!=='全市场')return
    const blocks=['开板次数、行业涨幅','逐日题材及涨幅','交易状态、分时','逐日题材及涨幅','情绪、题材及涨幅','逐日题材及涨幅','产业事件、分时','合同与提价、题材涨幅','各路线与题材涨幅']
    if(x.trial.G&&!$('dataset').querySelector('[value=trial]'))$('dataset').add(new Option('沪深京 · 覆盖试算','trial'))
    const rows=Object.entries(names).map(([s,title],i)=>{
      const a=base.accounts?.[s],e=a?.events.find(e=>e.price)
      const result=x.trial[s],v=result?.stats,c=result?.coverage
      return [s+' '+title,a?pct(a.stats[2]):'—',a?num(a.stats[3])+'%':'—',a?.stats[1]??'—',e?'<button class="accent" data-old="'+s+'">查看节点 ↗</button>':'—',x.picks[s]??'—',v?'<button data-trial="'+s+'" class="accent">'+pct(v[2])+' ↗</button>':'待核验',v?num(v[3])+'%':'—',v?v[1]:'—',v&&a?num(v[2]-a.stats[2]):'—',c?(c.无成交柱||0)+' / '+(c.成交额不全||0)+' / '+(c.无题材涨幅||0):'—',c?(c.末周行业停用||0):'—',blocks[i]]
    })
    const cards=[['区间证券',num(n,0),'沪 '+x.meta.codes.sh+'　深 '+x.meta.codes.sz+'　京 '+x.meta.codes.bj],['日线记录',num(x.meta.rows,0),'含预热 · 证券宝已取 '+x.daily+'/267 天'],['涨停池',num(x.index.匹配记录,0),'覆盖 '+x.index.覆盖日+' 天 · 含预热'],['公告线索',num(x.notices,0),'预增达标另计 '+x.index.预增可用+' 条'],['财报批次',x.earnings+' / 10','含上年同期 · 按披露日过滤']]
    box.innerHTML='<section><h3>沪深京行情与回测进度 <small>2025.12.26 — 2026.12.25　·　242 个交易日</small><span class="space"></span><button id="mRefresh">刷新覆盖率</button></h3><div class="mCards">'+cards.map(([a,b,c])=>'<div><small>'+a+'</small><strong>'+b+'</strong><small>'+c+'</small></div>').join('')+'</div><p>沪深五分钟年度文件 '+(x.minute.join('、')||'下载中')+'　·　北交所分钟文件 '+x.bj+' 份　·　题材成分仅有 2026-11-20 快照，未回填历史。涨停原因仅从披露当日起使用。</p></section>'+
      '<section><h3>日线核查 <input id="mCode" aria-label="查找股票" list="mList" placeholder="代码或名称"><datalist id="mList"></datalist><button id="mSearch" class="accent">查看行情</button><span id="mName"></span><span class="space"></span><small>未复权 · 金色为涨停池记录 · 蓝色为公告</small></h3><div id="mQuote"></div><div id="mPlot"></div><div id="mNotes"></div></section>'+
      '<section><h3>同期对照 <small>左侧为 46 股行业样本。点击试算收益复盘。数据不完整，差值包含样本和数据口径变化。</small></h3>'+grid('策略 样本收益 样本回撤 样本成交 样本复盘 试算候选 试算收益 试算回撤 成交 差值(百分点) 无柱/缺额/缺行业 末周行业停用 限制',rows)+'</section>'
    $('mNotes').parentElement.insertAdjacentHTML('afterend','<section><h3>试算范围与缺口 <small>原策略信号与账户参数保留</small></h3><p>题材推导取最近 60 个交易日已披露的涨停原因标签。盘中强弱按前一日已知的月初主行业等权计算，使用 '+(x.coverage.行业快照?.length||0)+' 份快照，至少两只成员有报价。10 月沿用 9 月行业，12 月 21 日至 25 日停用行业涨幅。无主行业时不触发依赖板块的买入。末周停用人次包含已计入其他缺口的候选。未回封且缺开板次数时推断为零。北交所历史风险警示与退市状态不完整。</p><p>分时已核验 '+num(x.coverage.实柱||0,0)+' 根。缺分时 '+num(x.coverage.缺分时股日||0,0)+' 股日。缺额起停止当日后续撮合，空柱无成交，缺失期间持仓按收盘计值。S7 仅财报（双源核验后按披露日顺延），S8 仅预增，合同及产品价格线索尚未计入。以下缺口按候选人次统计，可重叠。</p></section>')
    box.querySelectorAll('[data-trial]').forEach(b=>b.onclick=()=>{strategy=b.dataset.trial;$('dataset').value='trial';run()})
    box.children[0].after(box.lastElementChild)
    $('mRefresh').onclick=()=>marketView(box)
    box.querySelectorAll('[data-old]').forEach(b=>b.onclick=async()=>{
      const s=b.dataset.old
      if(data!==base){$('dataset').value='annual';await run();if(data.origin!=='annual')return}
      view('交易复盘');select(s)
      const e=acc.events.find(e=>e.price)
      if(e)stock(e.code,e.id)
    })
    let req=0
    async function search(){
      const k=$('mCode').value.trim().split(' ')[0],key=x.names[k]!=null?k:Object.keys(x.names).find(c=>x.names[c]===k)
      const id=++req
      $('mPlot').textContent=$('mNotes').textContent=$('mName').textContent=''
      if(!key){$('mQuote').textContent='未找到该股票，请输入六位代码或完整名称';return}
      $('mQuote').textContent='正在载入…'
      try{
        const r=await (await fetch('/market/'+key)).json()
        if(id!==req||token!==marketRequest||page!=='全市场')return
        if(r.error)throw Error(r.error)
        marketCode=key
        $('mName').textContent=key+' '+x.names[key]+'　'+r.bars.length+' 日'
        marketChart(r)
      }catch(e){if($('mQuote')&&id===req)$('mQuote').textContent=e.message}
    }
    $('mSearch').onclick=search
    $('mCode').oninput=()=>{const v=$('mCode').value.trim();$('mList').innerHTML=Object.keys(x.names).filter(k=>k.includes(v)||x.names[k]?.includes(v)).slice(0,25).map(k=>'<option>'+esc(k+' '+x.names[k])+'</option>').join('')}
    $('mCode').onkeydown=e=>{if(e.key==='Enter')search()}
    $('mCode').value=marketCode
    await search()
  }catch(e){if(page==='全市场')box.textContent=e.message}
}
function dailyView(box){
  box.innerHTML='<section><h3>真实历史日线 <input aria-label="股票代码" id="dailyCode" value="000001" maxlength="6"><select id="dailySource" aria-label="日线来源"><option value="auto">自动选择</option><option value="qq">腾讯自选股</option><option value="tdx">通达信</option></select><button id="dailyLoad" class="accent">读取缓存</button><select id="dailyPeriod"><option value="250">近 250 日</option><option value="60">近 60 日</option><option value="0">全部</option></select><span id="dailyInfo"></span></h3><div id="mQuote"></div><div id="mPlot"></div><div id="mNotes" hidden></div><p>未复权 · 点击 K 线查看价格。此页独立读取本地行情库，不使用演示交易。默认代码 000001、600519、300750、688981。更新后点击读取缓存即可。</p></section>'
  async function load(){
    const token=++marketRequest
    const code=$('dailyCode').value.trim()
    $('mPlot').textContent=$('dailyInfo').textContent=''
    $('mQuote').textContent='读取中…'
    try{
      if(!/^[0-9]{6}$/.test(code))throw Error('请输入六位代码')
      const r=await (await fetch('/daily/'+$('dailySource').value+'/'+code)).json()
      if(token!==marketRequest||page!=='历史日线')return
      if(r.error)throw Error(r.error)
      const bars=r.bars.slice(-Number($('dailyPeriod').value))
      $('dailyInfo').textContent=r.source+' · '+code+' · '+bars[0][0]+' 至 '+bars.at(-1)[0]+' · 共缓存 '+r.bars.length+' 日'
      marketChart({bars,news:[]})
    }catch(e){if(token===marketRequest&&page==='历史日线')$('mQuote').textContent=e.message}
  }
  $('dailyLoad').onclick=$('dailyPeriod').onchange=$('dailySource').onchange=load
  $('dailyCode').onkeydown=e=>{if(e.key==='Enter')load()}
  load()
}
function marketChart({bars,news}){
  const low=Math.min(...bars.map(b=>b[3])),high=Math.max(...bars.map(b=>b[2]))
  const y=p=>207-178*(p-low)/(high-low||1),width=1110/bars.length
  const ann=new Set(news.map(r=>r[0]))
  const parts=bars.map(([day,o,h,l,c,a,v,z],i)=>{
    const x=60+(i+.5)*width,color=c>=o?'#ff6877':'#35ce9a',w=Math.min(9,width*.7)
    return '<g fill="'+color+'"><path stroke="'+color+'" d="M'+x+' '+y(h)+'V'+y(l)+'"/><rect x="'+(x-w/2)+'" y="'+y(Math.max(o,c))+'" width="'+w+'" height="'+Math.max(1,Math.abs(y(o)-y(c)))+'"/>'+(z?'<circle cx="'+x+'" cy="'+(y(h)-10)+'" r="4" fill="#ffb567"/>':'')+(ann.has(day)?'<circle cx="'+x+'" cy="220" r="4" fill="#6fa5f9"/>':'')+(i%Math.max(1,Math.ceil(bars.length/10))===0?'<text x="'+(x-20)+'" y="244">'+day.slice(5)+'</text>':'')+'</g>'
  })
  $('mPlot').innerHTML='<svg viewBox="0 0 1200 250" width="100%" fill="#91a6bf"><text x="4" y="33">'+num(high/100)+'</text><text x="4" y="207">'+num(low/100)+'</text>'+parts.join('')+'<path id="mLine" stroke="#bccbdb" stroke-dasharray="4 3"/></svg>'
  function quote(i){
    const [d,o,h,l,c,a,v,z]=bars[i],x=60+(i+.5)*width
    $('mLine').setAttribute('d','M'+x+' 10V225')
    $('mQuote').textContent=d+'　开 '+num(o/100)+'　高 '+num(h/100)+'　低 '+num(l/100)+'　收 '+num(c/100)+(a==null?'　成交量 '+num(v,0)+' 股':'　成交 '+num(a/1e8)+' 亿　')+(z?'首封 '+(z[0]||'缺报').replace(/^(\d\d)(\d\d)(\d\d)$/,'$1:$2:$3')+'　开板 '+(z[1]??'缺报')+'　'+(z[3]||'原因未披露'):'')
  }
  $('mPlot').onclick=e=>{const r=$('mPlot').firstChild.getBoundingClientRect();quote(Math.max(0,Math.min(bars.length-1,Math.floor(((e.clientX-r.left)*1200/r.width-60)/width))))}
  quote(bars.length-1)
  const rows=news.map(([d,t,title,url])=>[d,t||'区间外',esc(title),/^https:\/\/static\.cninfo\.com\.cn\/finalpage\/[\d-]+\/\d+\.pdf$/i.test(url)?'<a target="_blank" rel="noopener" class="accent" href="'+url+'">公告原件 ↗</a>':'东财预告'])
  $('mNotes').innerHTML=rows.length?grid('披露日 顺延观察日 公告线索（待核验） 来源',rows):'<p>当前公告索引无匹配记录</p>'
}

let centerTimer
function qualityPanel(q,btn){
  const head='<section><h3>策略有效性 · P0.7 <span class="space"></span>'+btn('quality','运行 16 组对照')+'</h3>'
  if(!q)return head+'<p>首次运行需准备沪深五分钟分区。按年度保存进度，完成后可查看买卖节点。</p></section>'
  const fmt=n=>n==null?'—':n.toFixed(2)
  const link=k=>'<button class="accent" data-audit="final2026/'+esc(k)+'">'+esc(k)+'</button>'
  const base=Object.fromEntries(q.rows.map(r=>[r[0],r[2]]))
  return head+'<p>2022 至 2026-12-25 · '+q.days+' 日连续资金和持仓 · 点击账户查看交易与 K 线。收益差相对本组原版，换手为双边金额除以日均净值。行业为代理，末期成分沿用，非实时题材。</p>'+
    grid('账户 条件 净收益% 差/百分点 回撤% 成交 换手倍数 费用/万 滑点/万 胜率% 盈亏比 当日触发亏损/平仓',
      q.rows.map(([k,t,r,d,n,u,f,l,w,p,a,b])=>[link(k),esc(t),fmt(r),fmt(r-base[k.split('-')[0]+'-base']),fmt(d),n,fmt(u),fmt(f),fmt(l),fmt(w),fmt(p),a+'/'+b]))+
    '<details><summary>首次买入当天触发卖出 · 信号特征与原因</summary><p>按首次卖出信号分组，盈亏取最终平仓结果。特征仅取首次买入信号柱，均价偏离为收盘相对当日均价。</p>'+
    grid('账户 分组 笔数 净损益/万 平均收益% 均价偏离% 领涨率% 承接率% 主要原因',q.groups.map(([k,g,n,a,b,c,d,e,h])=>[link(k),esc(g),n,...[a,b,c,d,e].map(fmt),esc(h)]))+'</details>'+
    '<details><summary>分年度净收益 / 年内回撤（%）</summary>'+
    grid('账户 2022 2023 2024 2025 2026',Object.entries(q.years).map(([k,y])=>[link(k),...Object.values(y).map(([r,d])=>fmt(r)+' / '+fmt(d))]))+'</details>'+
    '<details><summary>滚动样本外 · 前两年评分，下一年检验</summary><p>训练期每年成交至少 10 次，按年收益减年内回撤的均值选取。各账户连续运行，不模拟换仓。已观察历史上的回放仍有选择偏差。</p>'+
    grid('测试年 账户 训练分 入选 测试收益% 回撤% 成交 较原版/百分点',q.folds.map(([y,k,s,p,r,d,n,g])=>[y,link(k),fmt(s),p?'入选':'',fmt(r),fmt(d),n,fmt(g)]))+'</details></section>'
}
async function centerView(box){
  clearTimeout(centerTimer)
  const report=await (await fetch('/center')).json()
  if(page!=='数据中心')return
  if(report.error){box.textContent=report.error;return}
  const mb=n=>(n/1048576).toFixed(1)
  const disable=report.busy?' disabled':''
  const btn=(id,label)=>'<button class="accent" data-task="'+id+'"'+disable+'>'+label+'</button>'
  const s=report.stats
  box.innerHTML='<section><h3>数据管理中心 <span class="space"></span>'+btn('update','更新自选')+btn('increment','更新全市场收盘')+btn('reproduce','一键真实回测')+'</h3>'+
    '<p>自选缓存 '+report.watch+' 只　·　沪深京整包 '+(report.pack?'已下载':'未下载')+'　·　收盘分区 '+report.days+' 日　·　最新 '+report.latest+'</p>'+
    '<p>首次全市场更新约 532 MiB。季度复现会安装研究依赖并下载约 1.42 GiB，建议预留 5 GB 空间。固定快照独立于日常收盘更新。</p>'+
    '<p id="jobStatus">'+(report.busy?'运行中　':report.failed?'上次任务失败，重试可续传　':'最近进度　')+esc(report.progress||'暂无任务')+'</p></section>'+
    qualityPanel(report.quality,btn)+
    '<section><h3>撮合审计与跨年复盘 <span class="space"></span>'+btn('audit','运行完整审计')+'</h3>'+
    '<p>独立年度重置资金，连续账户从 2022 年累计至所选年末。同口径截至 12 月 18 日，续算至 12 月 25 日。缺回封字段时采用五分钟封稳代理，无法核实柱内开板。点击账户查看成交与 K 线。</p>'+
    (report.audit||[]).map(({key,rows,boards:b,end})=>'<details><summary>'+end+(!key.startsWith('reset')&&!key.startsWith('extend')?' · 连续累计':' · 独立年度')+' · '+rows.length+' 组'+(b.inferred==null?'':' · 当年封稳代理 '+b.inferred+' 条')+'</summary>'+
      grid('账户 实验条件 成交 收益 最大回撤 持股 旧版同期间 收益差/百分点',rows.map(([k,t,n,c,r,d,h,old])=>['<button class="accent" data-audit="'+key+'/'+esc(k)+'">'+esc(k)+' ↗</button>',esc(t),c,pct(r),num(d)+'%',h,old==null?'—':pct(old),old==null?'—':num(r-old)]))+'</details>').join('')+'</section>'+
    '<section><h3>旧版区间复现 <span class="space"></span><input aria-label="起日" id="startDay" type="date" min="2022-01-01" max="2026-12-18" value="2022-01-01"> 至 <input aria-label="末日" id="endDay" type="date" min="2022-01-01" max="2026-12-18" value="2026-12-18">'+btn('years','区间回测')+'</h3>'+
    '<p>首次运行按需下载各年五分钟分区，请预留 15 GB。跨年独立重置资金和持仓。题材为历史涨停原因，首发时点未核实，覆盖含预热。行业截至 2026-09-30。</p>'+
    rangeTables(report.years)+'</section>'+
    '<section><h3>真实数据分区 <small>文件大小仅表示下载进度，运行时另验 SHA-256</small></h3>'+
    grid('文件 已下载/MiB 总计/MiB 进度',report.files.map(([k,size,n])=>[esc(k),mb(n),mb(size),'<progress value="'+n+'" max="'+size+'"></progress>']))+'</section>'+
    (s?'<section><h3>沪深固定季度 · '+s.start+' 至 '+s.end+' <small>'+s.stocks+' 只 · '+s.days+' 日 · '+num(s.bars,0)+' 根五分钟柱 · 有日线无分钟 '+s.missing+' 股日 · 不足48柱 '+(s.incomplete??'待复核')+' 股日 · 缺额 '+(s.badAmount??'待复核')+' 柱</small></h3>'+
    '<p>申万一级行业代理题材，未回封推断零开板，事件覆盖预增。仅模拟撮合，点击版本查看 K 线和操作逻辑。运行中保留上一次完整结果。</p>'+
    grid('版本 实验条件 候选人次 成交 收益 最大回撤 期末持股',report.rows.map(([k,title,n,count,ret,dd,held])=>['<button class="accent" data-replica="'+esc(k)+'">'+esc(k)+' ↗</button>',esc(title),n,count,pct(ret),num(dd)+'%',held]))+'</section>':'')
  for(const b of box.querySelectorAll('[data-task]'))b.onclick=async()=>{
    const a=$('startDay').value,c=$('endDay').value
    if(b.dataset.task==='years'&&(!a||!c||a>c||a<'2022-01-01'||c>'2026-12-18')){
      $('jobStatus').textContent='请选择 2022-01-01 至 2026-12-18 内的有效区间'
      return
    }
    const r=await fetch('/tasks/'+b.dataset.task+(b.dataset.task==='years'?'/'+a+'/'+c:''),{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'})
    if(!r.ok){$('jobStatus').textContent='启动失败，请检查是否有其他任务正在执行';return}
    if(page==='数据中心')centerView(box)
  }
  for(const b of box.querySelectorAll('[data-audit]'))b.onclick=()=>{
    const value='audit/'+b.dataset.audit
    if(!Array.from($('dataset').options).some(o=>o.value===value))$('dataset').add(new Option('撮合审计 · '+b.dataset.audit,value))
    $('dataset').value=value
    run()
  }
  for(const b of box.querySelectorAll('[data-replica]'))b.onclick=()=>{
    const value='replica/'+b.dataset.replica
    if(!$('dataset').querySelector('[value="'+value+'"]'))$('dataset').add(new Option('真实复现 · '+b.dataset.replica,value))
    $('dataset').value=value
    run()
  }
  if(report.busy)centerTimer=setTimeout(()=>{if(page==='数据中心')centerView(box)},3000)
}

function rangeTables(data){
  if(!data)return '<p>暂无区间报告</p>'
  const folds=data.folds.length?grid('训练期 测试期 入选版本 训练分 成交 测试收益 最大回撤 原版收益 原版回撤',
    data.folds.map(([a,b,c,d,k,score,n,r,dd,r0,d0])=>[a+' 至 '+b,c+' 至 '+d,esc(k),num(score),n,pct(r),num(dd)+'%',pct(r0),num(d0)+'%'])):
    '<p>滚动验证需要两个完整训练年和后续测试期。</p>'
  return '<p>2025-11-27 前的涨停档案缺换手率和回封字段。此前 S1 无有效回测，G 缺首板投票。空仓零收益不能用于排名。</p><h4>最近完成 · 两年训练，下一年验证</h4>'+folds+data.parts.map(({stats:s,rows})=>
    '<details><summary>'+s.start+' 至 '+s.end+' · '+s.days+' 日 · '+s.stocks+' 只 · '+rows.length+' 组 · 题材 '+s.topics.days+' 日 / '+s.topics.labels+' 条 · 分钟不足 '+s.incomplete+' 股日</summary>'+
    grid('版本 条件 候选 成交 收益 最大回撤 期末持股',rows.map(([k,t,n,c,r,d,h])=>[esc(k),esc(t),n,c,k==='S1-base'&&s.end<'2025-11-28'?'缺字段':pct(r),num(d)+'%',h]))+'</details>').join('')
}

// 只读取成对复算的报告，不使用实时账户或合并不同策略资金。
async function capView(box){
  history.replaceState(null,'','#cap')
  box.innerHTML='<section><h3>三股限仓对照</h3><p>读取历史实验…</p></section>'
  try{
    const data=await getLive('/caps')
    if(page!=='三股对照')return
    box.innerHTML='<section id="duo">读取 S7 与 S8 离线实验…</section><section><h3>原规则与三股限仓　<select id="capPeriod"></select>　<select id="capFamily"></select>　<select id="capSort"></select></h3>'+
      '<p>'+data.start+' 至 '+data.end+' · '+data.days+' 个交易日 · 每账户初始 100 万元，资金与持仓跨年延续 · '+data.matched+' 个旧档案已核对</p>'+
      '<div class="mCards" id="capStats"></div><p>表中按原规则 → 三股上限显示，括号为限仓减原规则。收益、回撤和利用率差值单位为百分点。点击账户查看各年度费用与换手。</p>'+
      '<div id="capGrid" style="max-height:480px;overflow:auto"></div></section><section id="capDetail"></section>'+
      '<section><h3>统计口径</h3><p>资金利用率为每日收盘持仓市值占净值比例的算术平均。成本包含佣金、卖出印花税和相对执行柱开盘的模拟滑点，已经计入净收益。成本率为区间总成本除以日均净值。年内回撤从上年末净值开始计算，非年初重新建仓。</p>'+
      '<p>沪深历史五分钟快照至 2026-12-25。'+(data.end>'2026-12-25'?'12 月 28 日使用本机采样柱，沿用上个交易日收盘候选，未接入模拟资金。':'')+'行业与首板存在代理字段。G-pulse 在沪深历史样本上按有量柱计算上涨家数，原版也保留 3000 家门槛。S4 原本只在成交时限三股，新版满仓时也停止新开仓信号。对照不影响实时账户。</p></section>'
    duoView($('duo'))
    const period=$('capPeriod'),family=$('capFamily'),sort=$('capSort')
    const keys=Object.keys(data.titles)
    for(const k of ['全期','截至12月25日','2022','2023','2024','2025','2026'])period.add(new Option(k,k))
    for(const k of ['全部','原始九组',...new Set(keys.map(k=>k.split('-')[0]))])family.add(new Option(k,k))
    for(const [k,v] of Object.entries({ret:'收益改善',dd:'回撤改善',use:'利用率变化',cost:'成本节省',net:'限仓后收益'}))sort.add(new Option(v,k))
    const format=(n,d=2)=>n.toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d})
    const pair=(a,b,f,u='',d=2)=>{
      const diff=b[f]-a[f],sign=diff>0?'+':''
      return format(a[f],d)+' → '+format(b[f],d)+u+' ('+sign+format(diff,d)+')'
    }
    const measures=(a,b)=>[pair(a,b,'ret','%'),pair(a,b,'dd','%'),pair(a,b,'use','%'),pair(a,b,'cost'),pair(a,b,'count','',0),pair(a,b,'peak','',0)]
    const head='净收益 最大回撤 资金利用率 成本/元 成交笔数 日末最多持股'
    function detail(k){
      $('capDetail').innerHTML='<h3>'+esc(k)+'　'+esc(data.titles[k])+'</h3>'+grid('期间 '+head+' 费用/元 滑点/元 双边换手倍 成本率 空仓天数',Object.entries(data.periods).map(([label,rows])=>{
        const [a,b]=rows[k]
        return [label,...measures(a,b),pair(a,b,'fees'),pair(a,b,'slip'),pair(a,b,'turn'),pair(a,b,'drag','%'),pair(a,b,'empty','',0)]
      }))
    }
    function update(){
      const rows=data.periods[period.value]
      const list=keys.filter(k=>family.value==='全部'||(family.value==='原始九组'?k.endsWith('-base'):k.split('-')[0]===family.value))
      const diff=(k,f)=>rows[k][1][f]-rows[k][0][f]
      const rank=k=>sort.value==='net'?rows[k][1].ret:diff(k,sort.value)*(['dd','cost'].includes(sort.value)?-1:1)
      list.sort((a,b)=>rank(b)-rank(a)||a.localeCompare(b))
      const n=fn=>list.filter(fn).length
      const stats=[['对照账户',list.length],['收益提高',n(k=>diff(k,'ret')>0)],['回撤降低',n(k=>diff(k,'dd')<0)],['利用率下降',n(k=>diff(k,'use')<0)],['成本下降',n(k=>diff(k,'cost')<0)],['限仓后盈利',n(k=>rows[k][1].ret>0)]]
      $('capStats').innerHTML=stats.map(([s,v])=>'<div><small>'+s+'</small><strong>'+v+'</strong></div>').join('')
      $('capGrid').innerHTML=grid('账户 '+head,list.map(k=>['<button class="accent" data-limit="'+esc(k)+'">'+esc(k)+'</button>',...measures(...rows[k])]))
      $('capGrid').querySelectorAll('[data-limit]').forEach(b=>b.onclick=()=>{detail(b.dataset.limit);$('capDetail').scrollIntoView({block:'center'})})
      detail(list[0])
    }
    period.onchange=family.onchange=sort.onchange=update
    update()
  }catch(e){if(page==='三股对照')box.textContent='未能载入对照报告，请检查本地回测档案。'+e.message}
}

async function duoView(box){
  try{
    const {rows,tests,end,days,advance,follow,cross,core,runner,zd}=await getLive('/duo')
    const keys=Object.keys(rows)
    const num=x=>x.toFixed(2)
    const options=list=>list.map(x=>'<option>'+esc(x)+'</option>').join('')
    box.innerHTML='<h3>S7 趋势与 S8 事件 · 三席实验　<select id="duoPeriod">'+options(['全期','2024起','2022','2023','2024','2025','2026'])+'</select></h3>'+
      '<p>2022-01-04 至 '+esc(end)+' · '+days+' 日 · S7-regime、S8-Core、S78 共用资金组合各自独立回测，每户最多三股。原预算保留各路线仓位限制，数字为单股预算百分比。动态以 20% 起步，昨收净值回撤达到 5% 时新预算减半。S7 首笔仅用一半。相对强度用原预算，按信号柱个股涨幅减行业涨幅降序。</p>'+
      '<p>收益差以同组原预算为基准，动态单独与 20% 比较。回撤为所选区间最大回撤。</p><div id="duoTable" style="max-height:365px;overflow:auto"></div>'+
      '<details open><summary>两年训练，下一年验证 · 固定预算选择</summary><p>仅在 10%、20%、30% 中按两年平均收益减平均最大回撤选取。每年观察被选账户的次年表现，账户各自跨年延续。各折不能拼成实际换仓收益。既往已看过历史，仍有筛选偏差。</p><div id="duoWalk"></div></details>'+
      '<details><summary>全期平仓归因 · 查看大赢家依赖程度</summary><select id="duoKey">'+options(keys)+'</select><div id="duoGroups"></div><p>每组单独剔除最多五笔最大盈利。平仓盈亏含分红、费用和滑点，不含未平仓浮盈。按加仓和退出原因分别分组，不能跨维度相加。加仓发生在走势走强后，组间差异不代表加仓带来的增量收益。</p></details>'
    if(advance)renderAdvance(box,advance,follow)
    if(cross)renderCross(box,cross)
    if(core)renderCross(box,core,true)
    if(runner)renderCross(box,runner,'runner')
    if(zd)renderZD(box,zd)
    const find=id=>box.querySelector('#'+id)
    const period=find('duoPeriod'),key=find('duoKey')
    function metrics(m){return [num(m.ret),num(m.dd),num(m.use),num(m.cost/10000),m.count,m.empty]}
    const head='收益% 回撤% 利用率% 成本万 成交笔 空仓日'
    period.onchange=()=>{
      find('duoTable').innerHTML=grid('账户 '+head+' 收益差(点)',keys.map(k=>{
        const m=rows[k].metrics[period.value]
        const base=k.split('-')[0]+(k.endsWith('动态')?'-20':'-原预算')
        return [esc(k),...metrics(m),num(m.ret-rows[base].metrics[period.value].ret)]
      }))
    }
    key.onchange=()=>{
      find('duoGroups').innerHTML=grid('维度 笔数 胜率% 平均盈利元 平均亏损元 净额元 去前五元',
        rows[key.value].groups.map(([label,n,...v])=>[esc(label),n,...v.map(num)]))
    }
    find('duoWalk').innerHTML=grid('测试年 选中 训练分 '+head+' 原预算收益%',tests.map(([y,k,score])=>
      [y,esc(k),num(score),...metrics(rows[k].metrics[y]),num(rows[k.split('-')[0]+'-原预算'].metrics[y].ret)]))
    period.onchange()
    key.onchange()
  }catch(e){box.textContent='双策略报告读取失败 · '+e.message}
}

function renderAdvance(box,{rows,tests,end,matched},follow){
  const section=document.createElement('div')
  box.prepend(section)
  const fmt=x=>x.toFixed(2)
  const metric=(k,y)=>rows[k].metrics[y]
  section.innerHTML='<h3>S7 建仓与 S78 恢复 · 独立实验　<select id="advPeriod">'+
    ['全期','2024起','2022','2023','2024','2025','2026'].map(x=>'<option>'+x+'</option>').join('')+'</select></h3>'+
    '<p>截至 '+esc(end)+' · S7 对照原预算，S78 对照动态版。试探将首笔从一半降至四分之一。早退检查首三根有效柱，跌破成本、分时均价与20日线则排队退出。递增分两次加仓。恢复版按昨收回撤分 10%、15%、20% 三档。</p>'+
    '<div id="advTable"></div><details><summary>滚动验证 · 两年训练，下一年验证</summary>'+
    '<p>每项单独与基线比，按前两年平均收益减平均年内回撤选择，同分保留基线。分数差为实验减基线。各账户连续运行，切换后的年度结果不能直接连乘。</p>'+
    grid('实验 测试年 训练分差 选中 基线收益% 实验收益% 选中收益% 选中回撤%',tests.map(([k,y,chosen,diff])=>{
      const base=k.startsWith('S7-')?'S7-原预算':'S78-动态'
      return [esc(k),y,fmt(diff),esc(chosen),fmt(metric(base,y).ret),fmt(metric(k,y).ret),fmt(metric(chosen,y).ret),fmt(metric(chosen,y).dd)]
    }))+'</details><details><summary>全期成交与退出归因</summary>'+
    grid('账户 加仓笔 早退笔 次日首柱卖出/开仓 平仓笔 胜率% 净额元 去前五元',Object.entries(rows).map(([k,r])=>{
      const g=r.groups.find(x=>x[0]==='全部')
      return [esc(k),r.adds,r.early,r.opening.join("/"),g[1],fmt(g[2]),fmt(g[5]),fmt(g[6])]
    }))+'<p>首柱卖出按首次买入的下一交易日首柱成交统计，分母不含最后一天新仓。该时间统计不能直接证明买入当天已触发退出。</p></details><div id="advFollow"></div><hr>'
  if(matched?.n)section.querySelector('#advTable').insertAdjacentHTML('afterend',
    '<p>早退同笔比较 · '+matched.n+' 笔同日同柱同价首次买入且无加仓、无除权的交易，提前卖出价更高 '+matched.better+' 笔，更低 '+matched.worse+' 笔。按买入价归一，平均差 '+fmt(matched.mean)+' 个百分点，未扣手续费。账户收益另含换股、仓位与费用影响。</p>')
  const select=section.querySelector('select')
  select.onchange=()=>{
    section.querySelector('#advTable').innerHTML=grid('账户 收益% 最大回撤% 利用率% 成本万 成交笔 空仓日',Object.keys(rows).map(k=>{
      const m=metric(k,select.value)
      return [esc(k),fmt(m.ret),fmt(m.dd),fmt(m.use),fmt(m.cost/10000),m.count,m.empty]
    }))
  }
  select.onchange()
  if(follow)section.querySelector('#advFollow').innerHTML='<details><summary>'+esc(follow.day)+' · T+1 受阻跟踪 · '+follow.rows.length+' 笔 / '+new Set(follow.rows.map(r=>r[1])).size+' 只股票</summary>'+
    '<p>前32根柱冻结样本，按账户列示，同股不是独立样本。S7 路线的 27 次受阻来自多个版本，当天 S7-regime 没有候选。'+(follow.next?'次日 '+esc(follow.next):'等待下一交易日')+'。缺报价或未成交显示 —。时间为五分钟柱结束标签。</p>'+
    grid('账户 股票 路线 卖出原因 信号 买价 次日开盘 跳空% 卖出柱 卖价 净损益元 当日末价 当日浮动%',follow.rows.map(r=>r.map(v=>v==null?'—':esc(String(v)))))+'</details>'
}

function renderCross(box,{rows,end,tests},core=false){
  const section=document.createElement('div')
  box.prepend(section)
  const runner=core==='runner'
  const id=runner?'runner':core?'core':'cross'
  const value=n=>n.toFixed(2)
  const get=(k,y)=>rows[k].metrics[y]
  section.innerHTML='<h3>'+(runner?'高开等待 · 首仓、续持与风险预算':core?'核心组合 · 高低开与回踩':'早退交叉实验')+'　<select id="'+id+'Period'+'">'+
    ['全期','2024起','2022','2023','2024','2025','2026'].map(x=>'<option>'+x+'</option>').join('')+'</select></h3>'+
    (runner?'<p>截至 '+esc(end)+' · 均含平开等待。固定沿用原预算，动态单股上限20%，回撤达5%后新单上限减半。单次表示禁用趋势加仓。七五将 S7 首仓由预算的50%调至75%。分时版失守开盘价或均价提前退出，续持版尾盘复核趋势，移动版使用14柱、3倍 ATR，限险版单股止损预算上限0.8%。</p>':core?'<p>截至 '+esc(end)+' · 两组均启用早退。低开与高开（含平开）分组等待15分钟。缩量要求信号柱成交量低于前三柱平均，贴线要求收盘不超过20日线的101%。</p>':'<p>截至 '+esc(end)+' · 独立账户每户三席。确认加仓要求浮盈 ≥ 3%、站上均价并跑赢非负行业。承接要求入场前三柱含信号柱收盘不降、末柱收阳。等待版将首日趋势破坏或早退的次日卖出延后 15 分钟，开盘已亏 7% 时提前放行。</p>')+
    '<div id="'+id+'Table'+'" style="max-height:450px;overflow:auto"></div>'+
    '<details open><summary>'+(runner?'退出改变的交易 · 全期配对':'次日卖出时机 · 全期同笔比较')+'</summary>'+
    grid(runner?'实验 配对数 卖价更高 卖价更低 平均卖价差%':'实验 配对数 延后更高 延后更低 平均卖价差%',Object.entries(rows).filter(([,r])=>r.timing).map(([k,{timing:t}])=>
      [esc(k),t.n,t.up,t.down,t.avg==null?'—':value(t.avg)]))+
    (runner?'<p>同股同柱同价首买且未加仓，剔除期间除权除息。仅统计卖出日或价格变化的配对，未扣费用。账户收益还受后续开仓路径影响。</p></details>':'<p>同一股票同柱同价开仓、未加仓、退出原因相同，次日首柱与第四柱分别成交。比较模拟卖价，未扣费用，不含无法配对的交易。</p></details>')+
    '<details><summary>两年训练，下一年验证 · '+tests.length+' 组</summary>'+
    '<p>每项只与表中直接对照比较。训练分为两年平均收益减平均年内最大回撤，同分选对照。选中收益与回撤取对应独立账户测试年数据，不能跨账户连乘。</p>'+
    grid('实验 测试年 训练分差 选中 对照收益% 实验收益% 选中收益% 选中回撤%',tests.map(([k,y,chosen,diff])=>
      [esc(k),y,value(diff),esc(chosen),value(get(rows[k].base,y).ret),value(get(k,y).ret),value(get(chosen,y).ret),value(get(chosen,y).dd)]))+'</details><hr>'
  const select=section.querySelector('select')
  select.onchange=()=>{
    section.querySelector('#'+id+'Table').innerHTML=grid('实验 直接对照 收益% 收益差(点) 最大回撤% 回撤差(点) 利用率% 成本万 成交笔',
      Object.entries(rows).map(([k,r])=>{
        const m=get(k,select.value),b=get(r.base,select.value)
        return [esc(k),k===r.base?'—':esc(r.base),value(m.ret),value(m.ret-b.ret),value(m.dd),value(m.dd-b.dd),value(m.use),value(m.cost/10000),m.count]
      }))
  }
  select.onchange()
}

// 全部节点使用成交日的真实五分钟柱。信号和成交时间分开显示。
function renderZD(box,z){
  const panel=document.createElement('section')
  box.prepend(panel)
  const {rows,charts,times}=z
  const opts=xs=>xs.map(x=>'<option>'+esc(x)+'</option>').join('')
  const keys=Object.keys(rows).filter(k=>rows[k].nodes).reverse()
  const num=x=>x.toFixed(2)
  panel.innerHTML='<h3>ZD 2.0 · 周期强者先手　<select id="zdPeriod">'+opts(['全期','2024起','2022','2023','2024','2025','2026'])+'</select></h3>'+
    '<p>2022-01-04 至 '+esc(z.end)+' · '+z.days+' 日，候选非空 '+z.coverage+' 日。题材采用近20日涨停原因代理，非完整历史成分。缺报 '+z.missing.length+' 日，次日不新选。</p>'+
    '<p>Base 昨五日线、持有最多五日、卖后冷却五日。Entry 动态估算五或十日线，Hold 强势延至八日，ReEntry 最早次日再入。统一版合并三项。单股上限15%，最多三股。</p>'+
    '<div id="zdStats"></div><details><summary>两年训练 · 次年样本外验证</summary><p>前两年平均收益减回撤高者胜，同分留对照。Base 对比 S78 早退，四个迁移因子对比统一版，其余对比 Base。独立账户按年取值，不拼接。</p>'+
    grid('实验 年份 对照 训练分差 选中 实验收益% 对照收益% 选中收益% 选中回撤%',z.tests.map(([k,y,p,d])=>{
      const b=rows[k].base,m=rows[p].metrics[y]
      return [esc(k),y,esc(b),num(d),esc(p),num(rows[k].metrics[y].ret),num(rows[b].metrics[y].ret),num(m.ret),num(m.dd)]
    }))+'</details><h4>五分钟成交回放　<select id="zdKey">'+opts(keys)+'</select>　<input id="zdFilter" placeholder="按代码筛选" size="10"></h4>'+
    '<div id="zdPlot"></div><div id="zdTrades" style="max-height:250px;overflow:auto"></div><hr>'
  const q=id=>panel.querySelector('#zd'+id)
  const draw=n=>tradeChart(q('Plot'),n,charts,times)
  function update(){
    const p=q('Period').value
    q('Stats').innerHTML=grid('账户 收益% 最大回撤% 利用率% 成本万 成交数 全期准入',Object.entries(rows).map(([k,r])=>{
      const m=r.metrics[p]
      return [esc(k),num(m.ret),num(m.dd),num(m.use),num(m.cost/1e4),m.count,r.nodes?(r.passed?'通过':'未通过'):'参照']
    }))
    const selected=rows[q('Key').value]
    const held=new Map()
    let closed=0,early=0
    for(const [day,,code,side,,,stamp] of selected.nodes){
      if(side==='买')held.set(code,day)
      else{
        closed++
        if(held.get(code)===stamp.slice(0,10))early++
        held.delete(code)
      }
    }
    q('Stats').insertAdjacentHTML('beforeend','<p>全期诊断 · '+esc(q('Key').value)+' 已平仓 '+closed+' 笔，其中 '+early+' 笔买入当天即触发退出，受 T+1 限制延后成交。下表含费用及分红。</p>'+
      grid('路线 平仓 胜率% 净盈亏元',selected.groups.filter(r=>r[0]==='全部'||r[0].endsWith('未加仓')).map(r=>[esc(r[0]),r[1],num(r[2]),num(r[5])])))
    const list=rows[q('Key').value].nodes.filter(([d,t,k])=>k.includes(q('Filter').value.trim())&&
      (p==='全期'||(p==='2024起'?d>='2024':d.startsWith(p)))).reverse()
    q('Trades').innerHTML=grid('查看 日期 柱尾 股票 方向 股数 价格 路线',list.map(([d,t,k,s,v,a,,,,r],i)=>
      ['<button data-zd="'+i+'">查看</button>',esc(d),t,esc(k),esc(s),v,a,esc(r)]))
    q('Trades').onclick=e=>{if(e.target.dataset.zd!==undefined)draw(list[e.target.dataset.zd])}
    draw(list[0])
  }
  q('Key').onchange=q('Period').onchange=q('Filter').oninput=update
  update()
}
function tradeChart(target,n,charts,times){
    if(!n){target.textContent='当前范围没有成交';return}
    const [d,t,k,side,qty,price,stamp,why,stop,route]=n
    const bars=charts[d+k]
    if(!bars){target.textContent='该日分钟柱未归档';return}
    const valid=bars.filter(Boolean),level=stop??price
    const hi=Math.max(price,level,...valid.map(r=>r[1])),lo=Math.min(price,level,...valid.map(r=>r[2]))
    const y=v=>188-148*(v-lo)/Math.max(.01,hi-lo)
    const x=i=>64+i*15,j=times.indexOf(t),color=side==='买'?'#da4343':'#008e72'
    const svg=bars.map((r,i)=>{
      if(!r)return ''
      const [o,h,l,c]=r,col=c>=o?'#da4343':'#008e72'
      return '<g stroke="'+col+'" fill="'+col+'"><title>'+times[i]+' 开高低收 '+r.join(' / ')+'</title><path d="M'+x(i)+' '+y(h)+'V'+y(l)+'"/><rect x="'+(x(i)-4)+'" y="'+y(Math.max(o,c))+'" width="8" height="'+Math.max(1,Math.abs(y(o)-y(c)))+'"/></g>'
    }).join('')
    target.innerHTML='<b>'+esc(d+' · '+k+' · '+route+' · '+side+' '+qty+'股 × '+price+'元')+'</b><p>'+(stop?'信号柱 '+esc(stamp)+' → ':'')+'成交柱 '+esc(d+' '+t)+'（柱尾标时，柱开撮合）'+(stop?' · 失效线 '+stop:'')+'<br>'+esc(why)+'</p>'+
      '<svg viewBox="0 0 800 220" width="100%" style="max-height:300px" fill="currentColor">'+svg+
      (stop?'<path stroke="currentColor" stroke-dasharray="5 5" d="M55 '+y(stop)+'H790"/>':'')+'<text y="42">'+num(hi)+'</text><text y="190">'+num(lo)+'</text>'+
      '<g fill="'+color+'"><circle cx="'+x(j)+'" cy="'+y(price)+'" r="6" stroke="white"/><text x="'+(x(j)-8)+'" y="23">'+side+'</text><path stroke="'+color+'" d="M'+x(j)+' 26V'+y(price)+'"/></g>'+
      [0,11,23,35,47].map(i=>'<text x="'+(x(i)-18)+'" y="215">'+times[i]+'</text>').join('')+'</svg>'
  }
