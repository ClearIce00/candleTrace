// 版本选择仅切换已核对的账户，原始行情继续按证券独立加载。
const protection={rangeguard:'震荡过滤',bearguard:'下跌减弱仓',scaleout:'强势分批止盈',atrstop:'ATR 移动止盈',front:'行业领涨续持'}
function defenseView(box,[rows,cases,counts,windows],paint){
  const link=(v,title,k,id)=>'<button class="accent" data-focus="G '+v+'" '+(k?'data-winner="'+k+' '+id+'"':'')+'>'+title+' ↗</button>'
  const amount=x=>num(x)+'%'
  box.insertAdjacentHTML('beforeend','<section class="focusTable"><h3>G · 震荡、下跌与强势退出　<small>直接对照 G-sizeclimate</small></h3>'+
    '<p>按前一日有效股票五日涨幅中位数划分。下跌 ≤ −1%，上涨 ≥ 1%，其余为震荡。三种状态各 '+counts.join('、')+' 日。分组收益按当日账户变化复利，含跨状态持仓。收益差与回撤差单位为百分点。</p>'+
    grid('版本 成交 净收益 最大回撤 收益差 回撤差 下跌 震荡 上涨 加压收益 加压回撤',rows.map(([v,t,n,r,d,x,y,b,c,h,f,g])=>[link(v,t),n,paint(r),amount(d),num(x),num(y),paint(b),paint(c),paint(h),paint(f),amount(g)]))+
    '<details open><summary>规则与买卖节点</summary><p>震荡过滤仅在上涨状态开仓。下跌版在下跌状态退出同时弱于昨收与当日均价的持仓。强势分批版在目标止盈时先卖约一半。ATR 版以持仓后 14 根有效五分钟柱的平均真实波幅计算止盈线，浮盈峰值达到路线跟踪门槛后，按最高收盘减 3 倍 ATR 单向上移。领涨版以涨幅领先非负行业至少 3 个百分点作为龙头代理。强势续持须高于成本、均价和昨五日线，五日线高于二十日线。</p>'+
    '<select id="guardChoice">'+rows.map(([v,t])=>'<option value="'+v+'">'+t+'</option>').join('')+'</select><div id="guardCases"></div></details></section>')
  const show=()=>{
    const v=$('guardChoice').value,r=rows.find(x=>x[0]===v)
    $('guardCases').innerHTML=grid('节点 日期 事件 触发',cases.filter(x=>x[0]===v).map(([_,id,k,d,e,t])=>[link(v,k,k,id),d,e,t]))+
      (v==='sizeclimate'?'':'<p>10 个重叠窗口中收益提高 '+r[15]+' 次，同时降低回撤 '+r[16]+' 次。配对重抽样收益差区间 '+num(r[13])+' 至 '+num(r[14])+' 个百分点。</p>')+
      '<details><summary>60 日空仓滚动检验</summary>'+grid('开始 结束 净收益 回撤 收益差 回撤差',windows.filter(x=>x[0]===v).map(([_,a,b,r,d,x,y])=>[a,b,paint(r),amount(d),num(x),num(y)]))+'</details>'
  }
  $('guardChoice').value='front'
  $('guardChoice').onchange=show
  show()
}
const gNames={...protection,sizing:'动态仓位',climate:'市场确认',ride:'强势续持',sizeclimate:'仓位＋市场',sizeride:'仓位＋续持',climateride:'市场＋续持',joint:'三项组合',fixed:'常规档固定＋市场确认'}
function gView(box,[rows,cases,pairs=[],examples=[],rolling=[]],paint){
  const jump=(v,t,k,id)=>'<button class="accent" data-focus="G '+v+'" '+(k?'data-winner="'+k+' '+id+'"':'')+'>'+t+' ↗</button>'
  const link=r=>jump(r[0],r[1])
  const amount=x=>num(x)+'%'
  const dynamic=rows.find(r=>r[0]==='sizeclimate'),fixed=rows.find(r=>r[0]==='fixed')
  const comparison=dynamic&&fixed?'<p>同样要求市场确认。与固定常规档相比，回撤降档使收益变化 '+num(dynamic[3]-fixed[3])+' 个百分点，最大回撤变化 '+num(dynamic[4]-fixed[4])+' 个百分点。</p>':''
  const table=rows.map(r=>[link(r),r[2],paint(r[3]),amount(r[4]),num(r[5]),num(r[6]),paint(r[7]),amount(r[8]),amount(r[9]),r[12]])
  const check=rows.map(r=>[link(r),r[14],r[15],amount(r[16]),paint(r[17]),...r.slice(18).map(paint),r[10]==null||!r[11]?'—':num(r[10])+' 至 '+num(r[11])])
  const positions=rows.filter(r=>examples.some(x=>x[0]===r[0]&&x[1]!==12)).map(r=>[link(r),r[13],...[16,8].map(limit=>{
    const x=examples.find(a=>a[0]===r[0]&&a[1]===limit)
    return x?jump(r[0],x[4]+'　'+x[2],x[2],x[3]):'无成交'
  })])
  box.insertAdjacentHTML('beforeend','<section class="focusTable"><h3>G 综合策略 · 仓位、市场与续持 <small>7 组实验　/　3 组对照</small></h3>'+
    '<p>以市场＋回踩为对照，收益差和回撤差均为百分点，回撤差为负表示改善。点击版本进入复盘，B 买入，A 加仓，H 续持，S 卖出，S2 续持后卖出。</p>'+
    grid('版本 成交 净收益 最大回撤 收益差 回撤差 加压收益 加压回撤 日均仓位 续持',table)+comparison+
    '<p>动态仓位按昨收权益距历史收盘高点的回撤分档。低于 4% 时单股上限 16%、总仓上限 48%、单笔风险 0.60%。达到 4% 时三项减半，仅约束新增预算。固定档对照始终沿用 16%、48%、0.60%，用于分离降档效果。市场确认另要求选股日五日涨幅中位数为正。续持只拦截符合强势条件的止盈和期限退出，尾盘复核趋势，最长额外五个交易日。</p>'+
    '<details><summary>各段空仓起算、盈利集中度与收益差区间</summary>'+grid('版本 有候选日 平仓 胜率 剔除前三 第一段 第二段 第三段 第四段 95%差值区间',check)+'<p>各段单独起算。剔除前三仅扣除三笔最大平仓盈利。加压按双倍滑点与佣金率重跑。区间来自同日配对十日区块重抽样，未校正多次试验。日均仓位按收盘计算。</p></details>'+
    '<details><summary>60 个交易日滚动检验</summary><select id="gRolling">'+rows.slice(2).map(r=>'<option value="'+r[0]+'">'+r[1]+'</option>').join('')+'</select><div id="gRollTable"></div></details>'+
    '<details><summary>动态仓位 · 两档真实行情模拟成交</summary>'+grid('版本 低档买入信号 常规档首笔 防守档首笔',positions)+'</details>'+
    '<details><summary>对照同一买点的两种退出方式</summary><select id="gPairChoice">'+[...new Set(cases.map(x=>x[0]))].map(v=>'<option value="'+v+'">'+gNames[v]+'</option>').join('')+'</select><div id="gPairs"></div></details></section>')
  const show=()=>{
    const group=pairs.filter(x=>x[0]===$('gPairChoice').value)
    $('gPairs').innerHTML='<p>同股同买入柱配对 '+group.length+' 笔，续持卖价提高 '+group.filter(x=>x[13]>0).length+' 笔。不同版本可能重复同一交易，价差不含仓位和费用影响。</p>'+
      grid('股票 触发 续持日 买入 续持 对照卖出日 对照卖价 续持卖出日 续持卖价 卖价变化',group.map(([v,b,k,d,h,c,buy,sell,old,day,p,date,q,r])=>
        [k,c,d,jump(v,'B',k,buy),jump(v,'H',k,h),day,jump(b,num(p),k,old),date,jump(v,num(q),k,sell),paint(r)]))
  }
  const roll=()=>{
    const group=rolling.filter(x=>x[2]===$('gRolling').value)
    $('gRollTable').innerHTML=group.length?'<p>每 20 个交易日空仓重启，窗口相互重叠。较回踩版收益更高 '+group.filter(x=>x[6]>0).length+' 段，收益更高且回撤更小 '+group.filter(x=>x[6]>0&&x[7]<0).length+' 段，共 '+group.length+' 段。</p>'+
      grid('开始 结束 成交 净收益 回撤 收益差 回撤差',group.map(([a,b,v,n,r,d,x,y])=>[a,b,n,paint(r),amount(d),num(x),num(y)])):'尚无滚动检验'
  }
  $('gRolling').value='sizeclimate'
  $('gRolling').onchange=roll
  roll()
  $('gPairChoice').onchange=show
  show()
}
const profitLabels={base:'原版',regime:'市场',leader:'市场＋强度',reverse:'市场＋反转',retest:'市场＋回踩',industry:'市场＋行业'}
function profitView(box,[rows,windows,old,concentration],paint){
  const amount=x=>num(+x)+'%'
  const action=(s,v)=>'<button class="accent" data-focus="'+s+' '+v+'">'+profitLabels[v]+' ↗</button>'
  const range=(a,b)=>a && (+a||+b)?num(+a)+' 至 '+num(+b):'—'
  const gridRows=s=>rows.filter(r=>r[0]===s).map(([_,v,n,r,d,g,t,u,e,a,b])=>
    [action(s,v),n,paint(+r),amount(d),num(+g),amount(e),paint(+t),amount(u),range(a,b)])
  const winners=s=>concentration.filter(r=>r[0]===s).map(([_,v,n,w,f,r,g,net,...top])=>
    [action(s,v),n,w?amount(w):'—',num(+f),paint(+r),paint(+net),...top.map(item=>{
      if(!item)return '—'
      const [k,id,pnl]=item.split(' ')
      return '<button class="accent" data-focus="'+s+' '+v+'" data-winner="'+k+' '+id+'">'+k+' · '+num(+pnl/10000)+'万 ↗</button>'
    })])
  const periods=s=>windows.filter(r=>r[0]===s).map(([_,v,date,h,r,...parts])=>
    [action(s,v),...parts.map(x=>paint(+x)),date,paint(+h),paint(+r)])
  box.insertAdjacentHTML('beforeend','<section class="focusTable"><h3>净收益检验　<select id="profitChoice"><option>G</option><option>S7</option><option>S8</option></select> <small>点击版本进入 K 线复盘</small></h3>'+
    '<p>两日上涨占比均过半且选股日非退潮，次日才允许新开仓。叠加强度或反转时按五日涨幅中位数分组，高于为强度，其余有效值归反转。回踩要求前柱收盘高于本柱分时均价，本柱触及并收回。行业要求主行业涨幅至少 1%。</p>'+
    '<div id="profitTable"></div><p>相对市场指较两日市场过滤版多赚的百分点。加压将滑点和佣金率同时翻倍后重新撮合，成交和风控路径可变。区间为同日配对的 10 日区块重抽样 3,000 次所得的 95% 收益差范围，跨零说明方向不确定。</p>'+
    '<details open><summary>盈利集中度 · 点击股票定位首笔买入</summary><div id="profitWinners"></div><p>剔除前三仅从净利润扣去金额最高的三笔已平仓盈利，保留其他交易与期末估值，不重新分配资金。胜率只计已平仓交易。</p></details>'+
    '<details><summary>分段空仓重跑与最佳日贡献</summary><div id="profitWindows"></div><p>每段重新投入 100 万元，清空持仓和风控状态。去最佳日仅剔除全年最高单日收益后复利。</p></details>'+
    '<details><summary>S7　2025 年沪深复核与成交明细</summary><p>1 月 9 日至 12 月 25 日。单源财报，缺行业，无北交所，S8 和 G 数据不足。</p>'+
    grid('版本 成交 收益 回撤 加压收益 加压回撤 日均仓位 较市场差值区间',old.map(([v,t,x,y,n,r,d,k,f,g,e,a,b])=>['<button class="accent" data-prior="profits/'+v+'">'+profitLabels[v]+' ↗</button>',n,paint(+r),amount(d),paint(+f),amount(g),amount(e),range(a,b)]))+'<div id="profitNodes"></div></details></section>')
  const show=()=>{
    const s=$('profitChoice').value
    $('profitTable').innerHTML=grid('版本 成交 收益 回撤 相对市场 日均仓位 加压收益 加压回撤 差值区间',gridRows(s))
    $('profitWinners').innerHTML=grid('版本 平仓 胜率 税费(元) 收益 剔除前三 第一 第二 第三',winners(s))
    $('profitWindows').innerHTML=grid('版本 第一段 第二段 第三段 第四段 最佳日 当日收益 去最佳日',periods(s))
  }
  $('profitChoice').onchange=show
  show()
}
let focusTarget=null
function openFocus(s,v){
  const select=$('dataset'),key='focus/'+s+'-'+v
  if(!Array.from(select.options).some(x=>x.value===key)){
    const labels={...gNames,...profitLabels,strength:'强度',sector:'行业',cool:'冷却',touch:'回踩',trail:'止盈',order:'订单',expiry:'期限续持',trend:'趋势续持',volume:'放量续持',relative:'强于行业续持',half:'分批止盈',adaptive:'动态回撤',daily:'尾盘确认'}
    select.add(new Option('实验 · '+s+' '+labels[v],key))
  }
  select.value=key
  run()
}
async function focusView(box){
  history.replaceState(null,'','#focus')
  box.textContent='读取独立实验…'
  try{
    const rows=await (await fetch('/focus')).json()
    if(page!=='独立实验')return
    if(rows.error)throw Error(rows.error)
    const paint=x=>'<b class="'+tone(x)+'">'+pct(x)+'</b>'
    box.innerHTML='<section><h3>独立实验　<small>沪深京 · 2025.12.26 — 2026.12.25　/　'+rows.length+' 组基础实验</small><span class="space"></span><button id="refreshFocus">刷新</button></h3><p>每组初始 100 万元，G 交叉实验独立起算。变化单位为百分点，回撤变化为负表示回撤缩小。点击复盘，选择 K 线上的 B 买入、A 加仓或 S 卖出查看信号依据。</p><p>四段为连续账户按 3、6、9 月末切分，首尾含不完整季度。已观察过全年数据，属于探索性研究。参数为研究推导，主行业代理题材，末周行业缺报。订单单例存在选择偏差。</p></section>'
    $('refreshFocus').onclick=()=>focusView(box)
    const archives=await (await fetch('/archive')).json()
    if(page!=='独立实验')return
    if(Array.isArray(archives)){
      box.insertAdjacentHTML('beforeend','<section class="focusTable"><h3>沪深历史代理检验　<select id="oldYear">'+archives.slice().reverse().map(([r])=>'<option>'+r[0]+'</option>').join('')+'</select></h3><p>采用 2021 年三季度已公开的冻结行业分组，替代缺失的逐日题材。旧期使用现有代码表，缺历史预告、开板次数及完整退市样本。每年独立起算，不能与下方近期结果直接拼接。点击版本查看当年行情和交易节点。</p><div id="oldTable"></div></section>')
      const showYear=()=>{
        const rows=archives.find(([r])=>r[0]===+$('oldYear').value)
        $('oldTable').innerHTML=grid('复盘 起始 截止 候选股日 成交 净收益 回撤 期末持股',rows.map(([y,v,t,a,b,n,c,r,d,h])=>['<button class="accent" data-archive="archive/'+y+'/'+v+'">'+t+' ↗</button>',a,b,n,c,paint(r),num(d)+'%',h]))
      }
      $('oldYear').onchange=showYear
      const recent=await (await fetch('/archive/2026/research')).json()
      if(page!=='独立实验')return
      if(Array.isArray(recent))box.insertAdjacentHTML('beforeend','<section class="focusTable"><h3>近期退出策略独立验证</h3><p>2025-12-26 至 2026-12-25 · 与上表样本重叠。十五分钟 ATR 使用 14 根完整柱和 3 倍波幅。锁盈按初始风险 1 / 2 / 3 倍分档。领涨需连续两柱领先非负行业至少 3 个百分点。</p><div id="recentTable">'+grid('复盘 成交 收益 最大回撤 相对基准百分点',recent.map(([v,t,c,r,d])=>['<button class="accent" data-archive="archive/2026/recent'+v+'">'+t+' ↗</button>',c,paint(r),num(d)+'%',num(r-recent[0][3])]))+'</div></section>')
      const context=await (await fetch('/archive/2026/context')).json()
      if(page!=='独立实验')return
      if(Array.isArray(context))box.insertAdjacentHTML('beforeend','<section class="focusTable"><h3>数据覆盖与震荡入场归因</h3><p>覆盖天数统计至 2026-12-25。行业沿用当时已知的最近快照，题材仅含有涨停原因标签的子集。损益来自上方冻结组基准，以买入前五日涨幅中位数绝对值小于 1% 分组。只含已平仓交易，单位为元，后三列列出主要退出原因。</p>'+grid('年度 行情日 行业日 题材日 笔数 盈利笔数 净损益 弱于行业 成本止损 目标止盈',context.map(([y,d,g,t,n,w,...p])=>[y,d,g,t,n,w,...p.map(x=>num(x,0))]))+'</section>')
      const sw=await (await fetch('/archive/2026/swreport')).json()
      if(page!=='独立实验')return
      if(sw.rows){
        const link=(y,v,t)=>'<button class="accent" data-archive="archive/'+y+'/'+v+'">'+t+' ↗</button>'
        const block=document.createElement('section')
        block.className='focusTable'
        block.id='swStudy'
        box.prepend(block)
        block.innerHTML='<h3>G · S6 入场质量　<select id="swYear">'+[2026,2025,2024,2023,2022,'近期'].map(y=>'<option>'+y+'</option>').join('')+'</select></h3><p>年度组使用申万一级历史区间，2026 年 9 月底后沿用末期成分。近期组使用原沪深京口径，时间重叠。点击策略回看买卖，只有 S6 增加单项条件。</p><div id="swResults"></div><h3>滚动样本外验证</h3><p>只用前两年选择两年均胜出且最差回撤不扩大的规则，按最低年度超额排序。无合格版本则沿用基准。历史已观察，不能视作前瞻实盘。</p>'+grid('训练区间 测试年 入选版本 基准收益 测试收益 超额百分点 测试回撤 基准回撤',sw.roll.map(([a,b,y,v,t,r,z,d,h,f])=>[a+'–'+b,y,link(y,v,t),paint(r),paint(z),num(d),num(h)+'%',num(f)+'%']))+'<details><summary>展开 S6 盈亏特征与历史数据覆盖</summary><p>按基准已平仓交易分组，百分位越小排名越靠前。同向年数表示年度差值与五年合计方向一致的年份数。</p>'+grid('组别 笔数 净损益 平均收益 中位收益',sw.groups.slice(0,2).map(([,t,n,p,r,m])=>[t,n,num(p),paint(r),paint(m)]))+grid('信号时特征 盈利组% 亏损组% 差值 同向年数',sw.features.map(([t,a,b,d,n])=>[t,num(a,3),num(b,3),num(d,3),n]))+grid('年度 行情日 最少代码 最多代码 冲突股日 末期沿用天数',sw.cover)+'<div id="topicAudit"></div></details>'
        const refresh=()=>{
          const year=$('swYear').value,latest=year==='近期'
          const list=latest?sw.recent:sw.rows.filter(x=>x[0]===+year)
          $('swResults').innerHTML=grid('复盘 起始 截止 S6平仓 总成交 收益 最大回撤 超额百分点',list.map(([y,v,t,a,b,n,c,r,d])=>[link(y,(latest?'recent':'')+v,t),a,b,n,c,paint(r),num(d)+'%',num(r-list[0][7])]))
        }
        $('swYear').onchange=refresh
        refresh()
        if(sw.topics)$('topicAudit').innerHTML='<p>开盘红历史涨停原因，按当日涨停名单核对。仅纳入题材敏感性实验，缺少首次发布时间。</p>'+grid('年份 行情日 接口日 核对有标签日 匹配股日 有标签股日',sw.topics)
      }
      const cy=await (await fetch('/archive/2026/cycles')).json()
      if(page!=='独立实验')return
      if(cy.rows){
        const block=document.createElement('section')
        block.className='focusTable'
        block.id='cycleStudy'
        box.prepend(block)
        block.innerHTML='<h3>题材周期与 S6 独立实验　<select id="cycleYear">'+[2026,2025,2024,2023,2022,'近期'].map(y=>'<option>'+y+'</option>').join('')+'</select></h3><p>申万组按年独立起算，近期组为沪深京对照。题材 T+1 / T+5 仅做敏感性检验，未核实标签首次发布时间，不参与择优或模拟。点击版本查看 K 线。</p><div id="cycleGrid"></div><div id="cycleMarks"></div><h3>市场情绪与涨停题材　<select id="cycleDay"></select></h3><div id="cycleInfo"></div><details><summary>滚动样本外验证与买入后 15 分钟特征</summary><p>前两年均跑赢且最差回撤不扩大才入选。三折均无合格新版本，保留基准。</p>'+grid('训练期 测试年 选择 收益 基准收益 回撤',cy.roll.map(([a,b,y,v,t,r,z,d,h])=>[a+'–'+b,y,t,paint(z),paint(r),num(h)+'%']))+grid('年份 结果 笔数 三柱收益 超行业百分点 破均价 跑输行业 双弱',cy.early.map(([y,t,n,r,g,...rest])=>[y,t,n,paint(r),num(g),...rest.map(x=>num(x)+'%')]))+'</details>'
        if(cy.risk)block.insertAdjacentHTML('beforeend','<details id="lossAudit"><summary>买入后第三根完整柱与最终亏损率 · 2024 续持案例</summary><p>仅观察可完整跟踪的 551 笔 S6 平仓交易，不能用于事前筛选。区间来自按信号月份整块重抽 2,000 次。</p>'+grid('特征 命中数 命中亏损率 未命中数 未命中亏损率 差值百分点 95%区间',cy.risk.map(([t,n,,a,m,,b,c,l,h])=>[esc(t),n,num(+a)+'%',m,num(+b)+'%',num(+c),num(+l)+' 至 '+num(+h)]))+'<p>2024-09-27 收盘，基准回撤 3.96%，续持组回撤 4.20%，触发 4% 降仓线。9 月 30 日总仓上限从 48% 降至 24%。以下为两组同买点的持股和已实现损益。</p>'+grid('证券 买日 基准股数 续持股数 基准损益 续持损益 差额',cy.paths.map((r)=>[esc(r[2]),r[3],r[5],r[9],num(+r[6]),num(+r[10]),num(+r[13])]))+'</details>')
        const showDay=()=>{
          const d=$('cycleDay').value
          const [,n,m,rate,phase]=cy.days.find(r=>r[0]===d)
          const groups=cy.topics[d]||[]
          $('cycleInfo').innerHTML='<p>'+esc(phase)+'　涨停 '+n+' 家　前五日中位 '+(m||'—')+' 家　晋级率 '+num(+rate)+'%。仅显示当日或前日达到三家涨停的原因分组。</p>'+grid('题材 昨日 今天 阶段',groups.slice().sort((a,b)=>b[2]-a[2]).map(([t,a,b,s])=>[esc(t),a,b,s]))
        }
        const showCycle=()=>{
          const y=$('cycleYear').value,recent=y==='近期'
          const list=recent?cy.recent:cy.rows.filter(r=>r[0]===+y)
          const key=v=>'archive/'+(recent?'2026/recent':y+'/')+v
          $('cycleGrid').innerHTML=grid('复盘 起始 截止 S6平仓 成交 收益 回撤 超额百分点',list.map(([,v,t,a,b,n,c,r,h])=>['<button class="accent" data-archive="'+key(v)+'">'+esc(t)+' ↗</button>',a,b,n,c,paint(r),num(h)+'%',num(r-list[0][7])]))
          const marks=cy.marks.filter(r=>String(r[0])===(recent?'recent2026':y))
          $('cycleMarks').innerHTML='<details><summary>早期退出与续持节点 · '+marks.length+' 个</summary>'+marks.map(([,v,k,d,t,s,i])=>'<button data-archive="'+key(v)+'" data-jump="'+k+' '+i+'">'+d+' '+k+' '+(t==='续持'?t:s)+'</button>').join(' ')+'</details>'
          $('cycleDay').innerHTML=cy.days.filter(([d])=>recent?d>=list[0][3]:d.startsWith(y)).reverse().map(([d])=>'<option>'+d+'</option>').join('')
          showDay()
        }
        $('cycleYear').onchange=showCycle
        $('cycleDay').onchange=showDay
        showCycle()
      }
      const review=e=>{
        const b=e.target.closest('[data-archive]')
        if(!b)return
        const key=b.dataset.archive,s=$('dataset')
        if(b.dataset.jump){const [k,i]=b.dataset.jump.split(' ');focusTarget=[k,+i]}
        if(!Array.from(s.options).some(o=>o.value===key))s.add(new Option((key.includes('/recent')?'近期':key.split('/')[1])+' · '+b.textContent,key))
        s.value=key
        run()
      }
      if($('cycleStudy'))$('cycleStudy').onclick=review
      if($('swStudy'))$('swStudy').onclick=review
      $('oldTable').onclick=review
      if($('recentTable'))$('recentTable').onclick=review
      showYear()
      const [comparison,pairs]=await (await fetch('/comparison')).json()
      if(page!=='独立实验')return
      if(pairs.length)box.insertAdjacentHTML('beforeend','<section class="focusTable"><h3>ATR 卖价与基准对照</h3><p>冻结行业代理，匹配同股、同日、同柱、同买价的已平仓交易，排除跨权益日。变化为 ATR 卖价相对基准卖价的百分比，不含再投资影响。</p>'+grid('年份 ATR退出 配对数 卖价更高 持平 平均变化 中位变化',pairs.map(([y,n,k,w,z,a,b])=>[y,n,k,w,z,k?paint(a):'—',k?paint(b):'—']))+'</section>')
      if(comparison.length)box.insertAdjacentHTML('beforeend','<section class="focusTable"><h3>2026 同期口径对照</h3><p>1 月 12 日至 12 月 18 日，各组独立起算。交集按同日同股统计。中间组沿用冻结组候选和市场状态，切换为近期行情、行业强度、权益和风控数据。各列为净收益 / 最大回撤，差异包含资金占用和交易路径影响。</p>'+grid('版本 冻结候选 近期候选 交集 冻结组 中间组 近期组',comparison.map(([t,n,b,x,c,r,d,h,u,f,j,w,l])=>[t,n,b,x,...[[r,d],[u,f],[w,l]].map(([a,z])=>paint(a)+' / '+num(z)+'%')]))+'</section>')
    }
    const guard=await (await fetch('/defense')).json()
    if(page!=='独立实验')return
    if(Array.isArray(guard))defenseView(box,guard,paint)
    const study=await (await fetch('/gstudy')).json()
    if(page!=='独立实验')return
    if(Array.isArray(study))gView(box,study,paint)
    const profits=await (await fetch('/profits')).json()
    if(page!=='独立实验')return
    if(Array.isArray(profits))profitView(box,profits,paint)
    else box.insertAdjacentHTML('beforeend','<p>收益复核尚未生成</p>')
    for(const s of ['S7','S8','G']){
      const group=rows.filter(r=>r[0]===s)
      if(!group.length)continue
      const cells=group.map(([_,v,title,n,r,dd,d,delta,...rest])=>[
        '<button class="accent" data-focus="'+s+' '+v+'">复盘 ↗</button>',esc(title),n,paint(r),num(dd)+'%',num(d),num(delta),...rest.slice(0,4).map(paint)])
      box.insertAdjacentHTML('beforeend','<section class="focusTable"><h3>'+s+'　'+names[s]+' <small>原版 '+pct(group[0][4])+'　最大回撤 '+num(group[0][5])+'%</small></h3>'+grid('节点 过滤或调整条件 成交 收益 回撤 收益变化 回撤变化 第一段 第二段 第三段 第四段',cells)+'</section>')
    }
    box.onclick=e=>{
      const b=e.target.closest('[data-focus]')
      if(b?.dataset.winner){
        const [k,id]=b.dataset.winner.split(' ')
        focusTarget=[k,+id]
      }
      if(b)openFocus(...b.dataset.focus.split(' '))
    }
    const prior=await (await fetch('/prior')).json()
    if(page!=='独立实验'||prior.error||!prior.length)return
    box.insertAdjacentHTML('beforeend','<section><h3>S7　沪深旧期复核 <small>'+prior[0][2]+' — '+prior[0][3]+'　单源财报，不含北交所，行业缺报，独立起算</small></h3>'+grid('版本 成交 收益 最大回撤 收益变化(百分点) 交易明细',prior.map(([v,t,a,b,n,r,d])=>[esc(t),n,paint(+r),num(+d)+'%',num(r-prior[0][5]),'<button class="accent" data-prior="prior/'+v+'">成交节点</button>']))+'<div id="oldNodes"></div></section>')
    box.querySelectorAll('[data-prior]').forEach(b=>b.onclick=async()=>{
      const fills=await (await fetch('/'+b.dataset.prior)).json()
      const target=$(b.dataset.prior.startsWith('profits/')?'profitNodes':'oldNodes')
      if(target)target.innerHTML='<h3>'+esc(b.closest('tr').cells[0].textContent)+'</h3>'+grid('日期 柱末时间 证券 方向 股数 价格 费用 原因',fills.map(([s,d,t,k,side,route,q,p,f,reason])=>[d,clock(t),k,side,q,p,f,reason]))
    })
  }catch(e){if(page==='独立实验')box.textContent='实验读取失败 '+e.message}
}
function exitDetail([k,d,id,date,price,reason,seq,old]){
  const peak=seq.reduce((a,b)=>!a||a[2]<b[2]?b:a,null)
  return '<h4>卖后走势 · 仅事后观察</h4>'+(old?pair('同买点原版 S',old[0]+' '+start(old[1])+' · '+num(old[2])):'')+
    pair('本次退出',date+' · '+num(price))+(peak?pair('P · 窗口最高',peak[0]+' '+pct(peak[2]))+seq.map(([day,c,h,l],i)=>pair('+'+(i+1)+'日 '+day.slice(5),pct(c)+'　高 '+pct(h)+'　低 '+pct(l))).join(''):'无完整次日行情')
}
async function exitView(box){
  history.replaceState(null,'','#exits')
  box.textContent='读取卖后观察…'
  try{
    const [rows,stats,prior,pairs]=await (await fetch('/exits')).json()
    if(page!=='卖出研究')return
    const link=(s,v,t)=>'<button class="accent" data-exit="'+s+' '+v+'">'+t+' ↗</button>'
    box.innerHTML='<section><h3>卖出研究　<small>2025.12.26 — 2026.12.25　·　模拟成交，四段按季末切分</small></h3><p>续持条件为盈利、收盘高于分时均价和昨五日线、昨五日线高于二十日线。期限版仅拦截到期。趋势、放量、行业版同时拦截目标止盈。放量版另需上涨且量不低于前三柱均值，行业版另需强于非负行业。尾盘版首次确认后，只在 14:50 起复核五日趋势，保留其他风险退出。动态版额外处理盈利回撤，根据前五柱振幅放宽原回吐幅度，最多放宽一半。分批版仅在可分仓且已解冻的目标止盈时先卖约一半，若成交价不高于成本则全部卖出。满五个交易日后发出退出指令，受阻时成交可能更晚，保留硬止损和账户风控。</p><p>本轮没有一种续持规则让三套账户同时改善。点击版本进入复盘，H 表示原条件触发后续持，S2 为续持后成交。点击退出节点查看同一股票同一根买入柱对应的原卖价、卖后走势和最高点 P。未重现统计原买入柱在实验中未成交的数量，包含账户风控和持仓变化的影响。</p>'+
    grid('账户 版本 成交 收益 回撤 续持次数 日均仓位 未重现 第一段 第二段 第三段 第四段',rows.map(([s,v,t,n,r,dd,h,ex,l,...q])=>[s,link(s,v,t),n,pct(r),num(dd)+'%',h,num(ex)+'%',l,...q.map(pct)]))+'</section>'+
    '<section><h3>卖后统计 <select id="exitKey"></select><select id="exitH"><option>10</option><option>5</option><option>3</option><option>1</option></select> 交易日</h3><p>从次日开始连续观察，每笔以卖价为基准，跨日接续昨收。先跌后涨要求先跌至 −3% 再于后续日触及 +5%。缺失和样本末尾不足窗口时剔除。涨停按收盘价统计。</p><div id="exitStats"></div><div id="exitCases"></div></section>'+
    '<section><h3>S7 旧期验证 · 沪深单源财报 <small>2025.01.09 — 12.25　行业缺报</small></h3>'+grid('版本 成交 收益 回撤 期末持股',prior.map(([v,t,a,b,n,r,d,h])=>[t,n,pct(+r),num(+d)+'%',h]))+'</section>'
    const example=r=>'<button class="accent" data-pair="'+[r[0],r[1],r[2],r[6]].join(' ')+'">'+r[2]+' '+pct(r[15])+' ↗</button>'
    box.children[0].insertAdjacentHTML('afterend','<section><h3>相同买点的续持交易 <small>点击两端案例，定位 H · 续持判断</small></h3><p>仅匹配同代码同一根首次买入柱，排除跨权益日及原版更晚卖出的情况。分批版比较最后一笔卖价。卖价变化不含费率及仓位差异，回吐从原卖点后最高价到新成交价计算。同一交易可在不同实验中出现。</p>'+grid('策略 实验 配对数 卖价提高 平均变化 中位变化 平均回吐 平均多持(日) 最低案例 最高案例',pairs.map(([s,v,n,h,r,b,mid,extra,lo,hi])=>[s,rows.find(x=>x[1]===v)[2],n,h,pct(r),pct(mid),pct(b),num(extra),example(lo),example(hi)]))+'</section>')
    box.querySelectorAll('[data-pair]').forEach(b=>b.onclick=()=>{
      const [s,v,k,i]=b.dataset.pair.split(' ')
      focusTarget=[k,+i]
      openFocus(s,v)
    })
    box.querySelectorAll('[data-exit]').forEach(b=>b.onclick=()=>openFocus(...b.dataset.exit.split(' ')))
    const labels={...gNames,...profitLabels,strength:'强度',sector:'行业',cool:'冷却',touch:'回踩',trail:'止盈',order:'订单'}
    for(const [s,v] of stats){
      const key=s+'-'+v
      if(!$('exitKey').querySelector('[value="'+key+'"]'))$('exitKey').add(new Option(s+' · '+(labels[v]||rows.find(x=>x[1]===v)[2]),key))
    }
    $('exitKey').value='G-relative'
    async function show(){
      const key=$('exitKey').value,h=+$('exitH').value
      $('exitStats').innerHTML=grid('原因 样本 收盘均值 平均最高 平均最低 先跌后涨 触及+5% 再次涨停',stats.filter(r=>r[0]+'-'+r[1]===key&&r[3]===h).map(([s,v,t,_,n,c,a,b,...rest])=>[t,n,pct(c),pct(a),pct(b),...rest]))
      const cases=await (await fetch('/exits/'+key)).json()
      if(!$('exitKey')||$('exitKey').value!==key||+$('exitH').value!==h)return
      const list=cases.filter(x=>x[6].length>=h).sort((a,b)=>b[6][h-1][1]-a[6][h-1][1])
      $('exitCases').innerHTML='<p>按窗口末日涨幅展示两端案例，各最多五笔，仅供复盘。</p>'+grid('证券 买入日 卖出日 原因 卖后涨跌 复盘',[...new Set([...list.slice(0,5),...list.slice(-5)])].map(([k,d,id,z,p,t,q])=>[k,d,z,t,pct(q[h-1][1]),'<button class="accent" data-case="'+k+' '+id+'">看卖点 ↗</button>']))
      box.querySelectorAll('[data-case]').forEach(b=>b.onclick=()=>{
        const [s,v]=key.split('-'),[k,id]=b.dataset.case.split(' ')
        focusTarget=[k,+id]
        if(v==='base'&&!['G','S7','S8'].includes(s)){
          if(!$('dataset').querySelector('[value=trial]'))$('dataset').add(new Option('沪深京 · 覆盖试算','trial'))
          strategy=s;$('dataset').value='trial';run()
        }else openFocus(s,v)
      })
    }
    $('exitKey').onchange=$('exitH').onchange=show
    await show()
  }catch(e){box.textContent='读取失败 '+e.message}
}
