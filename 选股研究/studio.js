// 统一入口只读取历史档案，模拟账本沿用原独立服务。
const studioPages=['晚间选股','总览','策略中心','回测中心','逐笔复盘','策略诊断']
const sections=[
  ['晚间选股'],['总览'],['策略中心','选股研究','综合 G'],['回测中心','三股对照','策略对比','参数实验'],
  ['逐笔复盘','交易复盘','历史日线'],['策略诊断','独立实验','卖出研究'],
  ['实时模拟'],['模拟日报'],['数据中心','全市场','数据核验']]
const navLabel=k=>({'逐笔复盘':'交易复盘','交易复盘':'原始工作台','模拟日报':'研究报告','三股对照':'历史对照档案'}[k]||k)
function studioNav(key){
  const group=sections.find(xs=>xs.includes(key))||sections[0]
  buttons('views',sections.map(([k])=>[k,navLabel(k)]),group[0],view)
  const sub=group.filter(k=>!(data.trial||data.replica)||!['选股研究','综合 G','策略对比','参数实验','数据核验'].includes(k))
  buttons('subnav',sub.map(k=>[k,navLabel(k)]),key,view)
  $('subnav').hidden=sub.length<2
  if(studioPages.includes(key)){
    document.body.classList.add('wideMarket')
    history.replaceState(null,'','#'+key)
  }
}
let chosenStudy='ZD/ZD-统一',libraryPromise,studyYear='全期',studyTicker='',chartYear='',yearPromise
async function library(){
  if(!libraryPromise)libraryPromise=Promise.all([getLive('/library/catalog'),getLive('/duo')]).then(([rows,reports])=>{
    const z=reports.zd
    for(const [k,r] of Object.entries(z.rows))if(r.nodes)rows['ZD/'+k]={...r,title:k,end:z.end}
    return {rows,reports,z}
  }).catch(e=>{libraryPromise=null;throw e})
  return libraryPromise
}
const buyRules={
 S1:'首小时接近涨停价的98%且未封板，站上均价，行业为正。',S2:'前半小时达到涨停价的97%，收价抬升且行业涨幅至少1%。',
 S3:'上午曾跌至昨收97%以下，从均价下方收复均价但仍低于昨收。',S4:'上午涨幅至少5%，行业涨幅至少2%，站上均价。',
 S5:'高位前45分钟上涨至少5%并站上均价。低位上午突破前两柱高点，涨幅至少2%，行业涨幅至少1%。',
 S6:'第三柱起，回踩均价上方0.5%以内再收复，收价抬升且跑赢上涨行业。',
 S7:'低点不高于二十日线的101%，收价抬升、站回二十日线与分时均价。首笔通常半份，隔日盈利且重新上穿五日线才考虑加仓。',
 S8:'上午高于昨收和分时均价，跑赢非负行业。',
 G:'收价不低于均价，行业不为负，按优先次序选首条满足信号的路线。成交后按该路线退出。'}
const sellRules={S1:'隔日低于昨收及均价',S2:'题材涨幅不为正且跌破均价',S3:'跌破入场锚点',S4:'行业转弱且跌破均价',S5:'退潮或低于均价及昨收',S6:'行业下跌且个股更弱',S7:'收价低于二十日线的98%',S8:'跌破入场参考价与均价'}
const limits={S1:[4,8,4,3],S2:[5,10,4,3],S3:[4,9,5,4],S4:[5,12,5,5],S5:[4,10,4,2],S6:[6,18,7,10],S7:[7,25,9,25],S8:[4,10,4,5]}
const mods={
 '双柱':'同日连续两根有效柱收破相应参考线才认定失效。','次日':'首日技术失效不锁单，次日用已完成柱重新确认。','ATR':'持有期最近至多14根有效五分钟柱真实波幅均值作为一倍下方缓冲。','承接':'开仓前三根有量柱收价不降，末柱抬升收阳。',
 '早退':'S7 买入日第三根有效柱同时低于成本、均价和二十日线时排卖。','不加仓':'关闭趋势加仓。','单次':'只建仓一次。','高开等待':'平高开时延迟首日趋势或承接失效的卖单至第四柱，亏损达7%放行。','低开等待':'低开时延后至第四柱，亏损达7%放行。',
 '缩量':'S7 信号量低于前三柱均量。','贴线':'S7 信号价不超过二十日线的101%。','首仓七五':'S7 初次使用目标预算的75%。','分时':'等待时跌破开盘或均价提前退出。','限险':'单票计划止损预算封顶0.8%。','移动':'14柱三倍ATR移动止盈。','续持':'强势达标后尾盘复核五日与二十日趋势。','动态':'单股20%，回撤达5%新预算减半。','恢复':'回撤修复途中单股上限15%。','确认':'加仓需盈利至少3%、高于均价且跑赢非负行业。','递增':'盈利确认后允许分步加仓。','试探':'S7 首次仅用预算的四分之一。','相对强度':'同柱先买超行业涨幅更高者。'}
function explainStudy(id,r){
  const [group,key]=id.split('/'),[family,v]=key.split('-')
  const zd=family==='ZD',combo=family==='S78',routes=combo?['S7','S8']:family==='G'?Object.keys(sellRules):[family]
  const lab=['统一','双柱','次日','ATR','承接'].includes(v)
  const describe=(k,x)=>'<div><small>'+k+'</small><p>'+esc(x)+'</p></div>'
  let variant=group==='三股'?r.title:Object.keys(mods).filter(t=>v.includes(t)).map(t=>mods[t]).join(' ')
  if(group==='三股'){
    const notes={
      trend:'达到止盈或期限后，若收盘高于成本、均价及五日线，且五日线高于二十日线，则最多延长五日。',
      expiry:'只在期限到达时判断续持，必须高于成本、均价和五日线，且五日线高于二十日线。',
      volume:'续持还需上涨且当柱成交量不低于前三柱均量。',relative:'续持还需个股涨幅超过非负行业。',
      adaptive:'以最近六柱振幅放宽盈利回撤，放宽幅度最多为原阈值的一半。',
      daily:'首次按成本、均价和五日线确认，续持后尾盘复核趋势。',half:'强势止盈先卖半仓，剩余趋势失效时退出。',
      pulse:'实时上涨家数达3000才允许买入。',rebuild:'行业领先与三柱承接双确认，卖出后冷却五日。',
      atrstop:'用持仓期十四根真实波幅均值的三倍跟随收盘峰值。',front:'续持需超过非负行业至少三个百分点。',
      rangeguard:'五日全市场收益中位数至少1%。',bearguard:'市场中位数不高于−1%且弱于昨收与均价时退出。',
      scaleout:'强势止盈按整手分批卖出。',chief:'在续持时另查领涨条件。'
    }
    variant+=' '+(notes[v]||'')
    if(['sizing','climate','ride','sizeclimate','sizeride','climateride','joint','fixed','rangeguard','bearguard','scaleout','atrstop','front','chief'].includes(v))
      variant+=' 两日上涨占比过半且非退潮，均价回踩确认。'+(!['sizing','ride','sizeride'].includes(v)?'五日收益中位数为正。':'')
  }
  if(group==='生命周期'||group==='入场交叉'||group==='加仓研究')variant=mods['早退']+r.title
  if(group==='迁移')variant=mods['早退']+(mods[v.slice(2)]||'原始对照。')+' 退出调整仅针对 S7 趋势破坏和首三柱失效，保留成本止损。'
  if(group==='续持')variant=mods['早退']+mods['高开等待']+variant
  if(group==='核心'&&!v.includes('早退'))variant=mods['早退']+variant
  if(group==='交叉'&&v.includes('承接'))variant=variant.replace(mods['承接'],'最近三柱有量、收盘不降且末柱收阳。')
  if(group==='进阶'&&v==='恢复')variant=mods['动态']+variant
  if((combo||family==='S8')&&group!=='三股')variant+=' S8 卖后冷却五日。'
  if(group==='交叉'&&v.includes('等待'))variant+='首日失效延后至次日第四柱，开盘亏损达7%提前放行。'
  if(['10','20','30'].includes(v))variant+='单股预算上限 '+v+'%。'
  if(zd)variant=(lab||v==='Entry'?'回踩采用盘中预估五或十日线。':'回踩采用昨日五日线。')+
    (lab||v==='Hold'?'第五日仍在前三且站上均价可延至第八日。':'第五日14:45排卖。')+
    (lab||v==='ReEntry'?'卖后次日可重新参与。':'卖后冷却五日。')+(mods[v]||'')
  const strategyText=zd?'近20日历史涨停原因代理，每组至少十只。组内五日涨幅前三，站在二十日线上。题材需涨停增加到三只或五日涨幅居前20%。':
    (combo||group!=='三股'?'连续两日上涨比例过半且非退潮。':'')+routes.map(k=>titles[k]).join('；')
  return '<div class="studyRules">'+describe('01　选股范围',strategyText)+
    describe('02　买入确认',zd?'突破昨高并站上均价且题材过半上涨，或新高后回踩均线收回并跑赢组内中位数。次柱开盘及成交均需距失效线不超2%。':(family==='G'?buyRules.G:'')+routes.map(k=>k+' '+buyRules[k]).join(' '))+
    describe('03　退出与纪律',zd?'收破突破位或回踩线排卖，参考线只上移。突破次日首柱弱于组内中位且低于均价也退出。单股上限15%，计划风险0.4%。':routes.map(k=>{const [s,p,t,n]=limits[k];return k+' '+sellRules[k]+'，基准止损'+s+'%、止盈'+p+'%、回撤'+t+'%、期限'+n+'日。'}).join(' '))+
    describe('04　版本差异', (variant||'原预算，沿用基础规则。')+' 每户最多三股，五分钟收柱确认，下一可成交柱撮合，当日新买不可卖。')+'</div>'
}

async function studio(box,key){
  if(key==='晚间选股')return evening(box)
  box.innerHTML='<section>正在读取历史研究档案…</section>'
  try{
    const {rows,reports,z}=await library()
    if(page!==key)return
    const ids=Object.keys(rows)
    const opts=xs=>xs.map(x=>'<option>'+esc(x)+'</option>').join('')
    const actions=key==='策略中心'?'<button data-pane="逐笔复盘" class="active">查看成交图 →</button>':key==='逐笔复盘'?'<button data-pane="策略中心">返回策略说明</button>':''
    const pick=(id,txt)=>'<button class="accent" data-study="'+ids.indexOf(id)+'">'+esc(txt)+'</button>'
    const stats=(id,r)=>[pick(id,id),r.end,pct(r.metrics[studyYear].ret),num(r.metrics[studyYear].dd)+'%',num(r.metrics[studyYear].use)+'%',num(r.metrics[studyYear].cost/10000),r.metrics[studyYear].count]
    box.innerHTML='<section id="study"><div class="studyHead"><div><small>烛迹　/　历史研究　·　模拟资金</small><h2>'+navLabel(key)+'</h2></div><div>'+actions+'</div></div><div id="studyTools"></div><div id="studyMain"></div></section>'
    const root=$('study'),main=$('studyMain')
    root.onclick=e=>{
      const el=e.target.closest('button')
      if(!el)return
      if(el.dataset.pane)view(el.dataset.pane)
      if(el.dataset.study!==undefined){chosenStudy=ids[+el.dataset.study];studyTicker='';view('策略中心')}
    }
    if(key==='总览'){
      main.innerHTML='<div class="studyRules">'+[['历史账户',ids.length],['原始与实验三股账户','79'],['ZD 同日触发','761 / 1,000'],['研究截止',z.end]].map(([a,b])=>'<div><small>'+a+'</small><h2>'+b+'</h2></div>').join('')+'</div><h3>从策略开始</h3><p>选一个研究账户，查看规则、跨年结果与逐笔成交。实时模拟单独记账，不会执行真实委托。</p>'+grid('账户 截止日 收益% 回撤 利用率 成本万 成交笔',['三股/S7-regime','三股/S8-core','核心/S78-早退高开等待','ZD/ZD-统一'].filter(k=>rows[k]).map(k=>stats(k,rows[k])))+'<p>统计区间　'+studyYear+'</p>'
      return
    }
    if(key==='策略诊断'){
      main.innerHTML='<h3>ZD 统一 · 当日触发归因</h3><p>分组有重叠。价格变化按交易等权、未复权；净盈亏含费用与权益变动。尾盘收复以买入时失效线为准，只用于事后归因。</p>'+
        grid('分组 平仓 净亏笔 买入至收盘% 收盘至卖出% 净盈亏元',z.audit.table.map(([g,...a])=>[g,...a]))+
        '<h3>逐笔核查　<select id="auditGroup">'+opts(z.audit.table.map(r=>r[0]))+'</select></h3><div id="auditList" style="max-height:300px;overflow:auto"></div>'
      main.insertAdjacentHTML('afterbegin','<section id="lifePanel">加载交易生命周期…</section>')
      showLife($('lifePanel'),rows,pick)
      const filter=$('auditGroup')
      filter.value='当日触发'
      filter.onchange=()=>{
        const list=z.audit.rows.filter(r=>r[12].includes(filter.value))
        $('auditList').innerHTML=grid('复盘 买入日 柱尾 股票 路线 买价 失效线 退出信号 当日收盘 卖出日 柱尾 卖价 净盈亏',list.map((r,i)=>['<button data-case="'+i+'">查看</button>',...r.slice(0,12)]))
        $('auditList').onclick=e=>{
          const r=list[e.target.dataset.case]
          if(!r)return
          chosenStudy='ZD/ZD-统一';studyYear='全期';studyTicker=r[2];studyDay=r[0];view('逐笔复盘')
        }
      }
      filter.onchange()
      for(const [name,part] of [['ZD',z],['S78',reports.transfer]]){
        if(!part)continue
        main.insertAdjacentHTML('beforeend','<h3>'+name+' · 前两年训练，下一年验证</h3><p>训练分为平均收益减平均回撤，同分保留直接对照。</p>'+grid('实验 对照 年度 训练分差 选中 对照收益 实验收益 实验回撤',part.tests.map(([k,y,win,delta])=>{
          const r=part.rows[k],m=r.metrics[y]
          return [k,r.base,y,num(delta),win,pct(part.rows[r.base].metrics[y].ret),pct(m.ret),num(m.dd)+'%']
        })))
      }
      return
    }
    $('studyTools').innerHTML='<select id="family">'+opts(['全部',...new Set(ids.map(k=>k.split('/')[0]))])+'</select><input id="studySearch" placeholder="搜索代码、策略或规则"><select id="studyKey"></select><select id="studyYear">'+opts(['全期','2022','2023','2024','2025','2026'])+'</select>'
    const picker=$('studyKey'),family=$('family'),search=$('studySearch'),period=$('studyYear')
    period.value=studyYear
    let token=0
    function update(){
      const list=ids.filter(k=>(family.value==='全部'||k.startsWith(family.value+'/'))&&(k+rows[k].title+explainStudy(k,rows[k])).toLowerCase().includes(search.value.trim().toLowerCase()))
      picker.innerHTML=opts(list)
      if(!list.length){main.textContent='未找到匹配的策略';return}
      if(!list.includes(chosenStudy)){chosenStudy=list[0];studyTicker='';studyDay=''}
      picker.value=chosenStudy
      const r=rows[chosenStudy],m=r.metrics[studyYear]
      const [group,label]=chosenStudy.split('/')
      main.innerHTML='<h3>'+esc(label)+(r.title===label?'':'　'+esc(r.title))+'　<small>'+esc(group)+' · '+(r.passed===false?'未达模拟门槛':'历史账户')+'</small>'+'</h3><p>截至 '+r.end+'　·　'+studyYear+' 收益 '+pct(m.ret)+'　/　回撤 '+num(m.dd)+'%　/　利用率 '+num(m.use)+'%　/　'+m.count+' 笔成交</p>'
      if(key==='策略中心'){
        main.insertAdjacentHTML('beforeend','<button id="lifeGo">查看交易生命周期 →</button>')
        $('lifeGo').onclick=()=>{lifeKey=chosenStudy;lifeYear=studyYear;view('策略诊断')}
        main.insertAdjacentHTML('beforeend',explainStudy(chosenStudy,r)+'<h3>逐年表现</h3>'+grid('年份 收益 回撤 利用率 成本元 成交笔',Object.entries(r.metrics).filter(([y])=>/^20\d\d$/.test(y)).map(([y,v])=>[y,pct(v.ret),num(v.dd)+'%',num(v.use)+'%',num(v.cost),v.count]))+'<button class="active" data-pane="逐笔复盘">查看该账户 K 线与买卖逻辑 →</button>')
      }else if(key==='回测中心'){
        main.insertAdjacentHTML('beforeend','<p>同一时期按累计净收益排序，点击账户查看说明。截止日不同的账户请结合实际区间比较。重新计算或自选时间范围请进入数据中心。</p><button data-pane="数据中心">初始化与回测</button>'+grid('账户 截止日 收益 回撤 利用率 成本万 成交笔',list.sort((a,b)=>rows[b].metrics[studyYear].ret-rows[a].metrics[studyYear].ret).map(k=>stats(k,rows[k]))))
      }else{
        main.insertAdjacentHTML('beforeend','<details><summary>查看选股、买卖与风控规则</summary>'+explainStudy(chosenStudy,r)+'</details><div id="studioChart"></div><input id="ticker" placeholder="筛选股票代码"><button id="clearTrade">全部交易</button><div id="studioTrades" style="max-height:340px;overflow:auto"></div>')
        const chart=$('studioChart'),trades=$('studioTrades'),input=$('ticker')
        input.value=studyTicker
        const show=()=>{
          studyTicker=input.value.trim()
          const ns=r.nodes.filter(n=>n[2].includes(studyTicker)&&(studyYear==='全期'||n[0].startsWith(studyYear))).reverse()
          trades.innerHTML=grid('操作 日期 柱尾 股票 方向 股数 价格 路线 原因',ns.map(([d,t,k,s,v,a,,why,,route],i)=>['<button data-index="'+i+'">定位</button>',d,t,k,s,v,a,route,esc(why)]))
          async function locate(i){
            const n=ns[i],ticket=++token
            if(!n){chart.textContent='该条件下无实际成交';return}
            chart.textContent='加载五分钟行情…'
            try{
              let charts=z.charts
              if(!chosenStudy.startsWith('ZD/')){
                const y=n[0].slice(0,4)
                if(y!==chartYear){chartYear=y;yearPromise=getLive('/library/'+y)}
                charts=await yearPromise
              }
              if(ticket!==token)return
              tradeChart(chart,n,charts,z.times)
              const pin=chart.querySelector('circle')
              const current=trades.querySelector('[data-index="'+i+'"]')
              trades.querySelectorAll('button.active').forEach(b=>b.classList.remove('active'))
              current?.classList.add('active')
              if(pin){
                pin.style.cursor='pointer'
                pin.setAttribute('tabindex','0')
                const logic=document.createElement('details')
                logic.innerHTML='<summary>成交依据 · '+esc(n[9])+'</summary>'+explainStudy(chosenStudy,r)
                chart.append(logic)
                pin.onclick=()=>{logic.open=!logic.open}
                pin.onkeydown=e=>{if(e.key==='Enter')pin.onclick()}
              }
            }catch(err){chartYear='';chart.textContent=err.message}
          }
          trades.onclick=e=>{if(e.target.dataset.index!==undefined)locate(e.target.dataset.index)}
          locate(Math.max(0,ns.findIndex(n=>n[0]===studyDay&&(studyTime?n[1]===studyTime:n[3]==='买'))))
          studyDay=studyTime=''
        }
        input.oninput=show
        $('clearTrade').onclick=()=>{input.value='';show()}
        show()
      }
    }
    period.onchange=()=>{studyYear=period.value;update()}
    picker.onchange=()=>{chosenStudy=picker.value;studyTicker='';update()}
    family.onchange=search.oninput=update
    update()
  }catch(err){if(page===key)box.textContent='研究档案读取失败 · '+err.message}
}
let studyDay=''

// 诊断压缩表列序见 life_report.py 的 diagnose，逐笔路径按索引共享。
let lifeKey='生命周期/S78-Base',lifeYear='全期',lifePromise,studyTime=''
async function showLife(panel,rows,pick){
  try{
    lifePromise??=getLive('/library/life')
    const {end,accounts,records,trials,tests,edge,timing}=await lifePromise
    if(!panel.isConnected)return
    const opts=xs=>xs.map(s=>'<option>'+esc(s)+'</option>').join('')
    const ids=Object.keys(accounts).filter(k=>rows[k])
    const group='生命周期/'
    if(!ids.includes(lifeKey))lifeKey=ids[0]
    panel.innerHTML='<small>P0.8　/　截至 '+end+'　·　仅历史研究</small><section id="timingStudy"></section><section id="edgeStudy"></section><h3>交易生命周期</h3>'+
      '<div class="lifeTools"><select id="lifeKey">'+opts(ids)+'</select><select id="lifeYear">'+opts(['全期','2022','2023','2024','2025','2026'])+'</select><button id="lifeRules">账户规则</button></div>'+
      '<div id="lifeBody"></div><h3>七项独立实验 · 全期对照</h3>'+
      grid('版本 收益 最大回撤 利用率 成本元 成交笔 2024起收益',Object.entries(trials).map(([k,x])=>{
        const m=x.metrics['全期']
        return [rows[group+k]?pick(group+k,k):esc(k),pct(m.ret),num(m.dd)+'%',num(m.use)+'%',num(m.cost),m.count,pct(x.metrics['2024起'].ret)]
      }))+'<details><summary>滚动样本外验证 · 逐年查看 21 次选择</summary><p>以前两年平均收益减回撤评分，下一年验证，同分沿用基线。各年均沿用各自历史持仓，不能拼接为可交易净值。历史已经反复研究。</p>'+
      grid('版本 年份 训练分差 选中 基准收益 实验收益 实验回撤 选中收益',tests.map(([k,y,w,s])=>[k,y,num(s),w,pct(trials['S78-Base'].metrics[y].ret),pct(trials[k].metrics[y].ret),num(trials[k].metrics[y].dd)+'%',pct(trials[w].metrics[y].ret)]))+'</details><hr>'
    const key=$('lifeKey'),year=$('lifeYear'),body=$('lifeBody')
    key.value=lifeKey;year.value=lifeYear
    $('lifeRules').onclick=()=>{chosenStudy=lifeKey;studyTicker='';view('策略中心')}
    const avg=(a,n)=>a.length?num(a.reduce((s,r)=>s+r[n],0)/a.length):'—'
    const features=['净收益','最大浮盈 MFE','最大浮亏 MAE','利润回吐（百分点）','盈利捕获率','买前1日','买前5日','买前15分钟','买前30分钟','成交前柱偏离均价','买后5分钟','买后15分钟','买后30分钟','买入至收盘','次日开盘','次日收盘','卖后30分钟','卖出至收盘','卖后1日','卖后3日','卖后5日','卖后10日','卖后10日最高','卖后10日最低']
    function render(){
      lifeKey=key.value;lifeYear=year.value
      const all=accounts[lifeKey].map(i=>records[i]).filter(r=>lifeYear==='全期'||r[3].startsWith(lifeYear)).reverse()
      const win=all.filter(r=>r[8]>0),loss=all.filter(r=>r[8]<0)
      const complete=all.filter(r=>r[31]!=null&&r[32]!=null)
      const groups={'全部平仓':all,'趋势破坏':all.filter(r=>r[6]==='趋势破坏'),'买后15分钟走弱且亏损':loss.filter(r=>r[20]<0),'次日低开且亏损':loss.filter(r=>r[23]<r[22]&&r[23]!=null&&r[22]!=null),'卖后5日涨≥5%':all.filter(r=>r[29]>=5),'净亏损':loss,'浮盈转亏':loss.filter(r=>r[10]>0),'浮盈至少5%转亏':loss.filter(r=>r[10]>=5),'10日内涨≥5%':complete.filter(r=>r[31]>=5),'10日内涨≥10%':complete.filter(r=>r[31]>=10),'10日内跌≥5%':complete.filter(r=>r[32]<=-5),'10日内跌≥10%':complete.filter(r=>r[32]<=-10)}
      const tile=(s,v)=>'<div><small>'+s+'</small><h2>'+v+'</h2></div>'
      body.innerHTML='<div class="studyRules">'+tile('完整平仓 · 按卖出年',all.length)+tile('盈利 / 亏损',win.length+' / '+loss.length)+tile('净盈亏 · 元',num(all.reduce((s,r)=>s+r[8],0)))+tile('浮盈转亏',groups['浮盈转亏'].length)+'</div>'+
        '<h3>卖后走势 · 完整十日样本 '+complete.length+'</h3>'+
        grid('观察窗口 有效笔 平均变化% 上涨≥5% 上涨≥10% 下跌≥5% 下跌≥10%',[25,26,27,28,29,30].map(i=>{
          const a=all.filter(r=>r[i]!=null)
          return [features[i-9],a.length,avg(a,i),...[5,10,-5,-10].map(n=>a.filter(r=>n>0?r[i]>=n:r[i]<=n).length)]
        }))+
        '<p>卖出后10日最高涨幅达到10%有 '+groups['10日内涨≥10%'].length+' 笔，最低跌幅达到10%有 '+groups['10日内跌≥10%'].length+' 笔。两组可能重叠，极值不代表可成交收益。</p>'+
        '<details open><summary>盈利与亏损特征对照 · 等权均值</summary>'+
        grid('指标% 盈利样本 盈利均值 亏损样本 亏损均值',[...features,'前日量对前五日均量','成交前柱量对前三柱均量'].map((s,j)=>{
          const i=j<24?j+9:j+12,a=win.filter(r=>r[i]!=null),b=loss.filter(r=>r[i]!=null)
          return [s,a.length,avg(a,i),b.length,avg(b,i)]
        }))+'</details><p>费用、分红和送转计入净盈亏。浮盈浮亏按各时点累计买入金额归一，捕获率仅统计最大浮盈为正的交易。分时窗口限当天，无有效柱显示 —。买后及卖后数据只作归因。</p>'+
        '<h3>买后承接 · 按最终净盈亏分组</h3><p>比较同一时点的亏损率和最终收益。只用于复盘，不能在买入时预知。晚买缺少当日观察柱的交易不进入对应分组。</p>'+
        grid('观察点 相对买价 笔数 最终亏损率 最终平均收益% 平均最大浮亏%',[19,20,21,22,23].flatMap(n=>[false,true].map(up=>{
          const a=all.filter(r=>r[n]!=null&&(r[n]>=0)===up)
          return [features[n-9],up?'持平或上涨':'下跌',a.length,a.length?num(100*a.filter(r=>r[8]<0).length/a.length)+'%':'—',avg(a,9),avg(a,11)]
        })))+
        '<h3>失败交易与退出原因</h3>'+grid('最终退出 平仓 亏损 平均收益% 净盈亏元',[...new Set(all.map(r=>r[6]))].map(s=>{
          const a=all.filter(r=>r[6]===s)
          return [esc(s),a.length,a.filter(r=>r[8]<0).length,avg(a,9),num(a.reduce((v,r)=>v+r[8],0))]
        }))+'<h3>逐笔核查　<select id="lifeFilter">'+opts(Object.keys(groups))+'</select></h3><div id="lifeList"></div>'
      const filter=$('lifeFilter'),list=$('lifeList')
      filter.onchange=()=>{
        const a=groups[filter.value]
        list.innerHTML=grid('路径 买点 卖点 代码 路线 退出 成交数 持有日 净盈亏元 收益% MFE% MAE% 回吐 卖后5日% 10日最高% 10日最低%',a.map((r,i)=>['<button data-path="'+i+'">展开</button>',
          ...[1,3].map(j=>'<button data-life="'+i+'" data-leg="'+j+'">'+r[j]+' '+r[j+1]+'</button>'),r[0],esc(r[5]),esc(r[6]),r[7],r[33],...[8,9,10,11,12,29,31,32].map(n=>r[n]==null?'—':num(r[n]))]))
        list.onclick=e=>{
          const item=a[e.target.dataset.path]
          if(item){
            const row=e.target.closest('tr')
            if(row.nextElementSibling?.classList.contains('pathRow')){
              row.nextElementSibling.remove()
              e.target.textContent='展开'
              return
            }
            const series=(name,indices)=>'<div><small>'+name+'</small>'+indices.map(n=>'<p>'+features[n-9]+'　'+(item[n]==null?'—':pct(item[n]))+'</p>').join('')+'</div>'
            row.insertAdjacentHTML('afterend','<tr class="pathRow"><td colspan="16"><div class="studyRules">'+
              series('买入前 · 首笔 '+item[34]+' 元',[14,15,16,17,18])+series('买入后 · 相对首笔',[19,20,21,22,23,24])+
              series('卖出后 · 末笔 '+item[35]+' 元',[25,26,27,28,29,30])+'</div></td></tr>')
            e.target.textContent='收起'
            return
          }
          const r=a[e.target.dataset.life],j=Number(e.target.dataset.leg)
          if(!r)return
          chosenStudy=lifeKey;studyYear='全期';studyTicker=r[0];studyDay=r[j];studyTime=r[j+1];view('逐笔复盘')
        }
      }
      filter.onchange()
    }
    if(timing)showTiming(timing,pick,accounts,records,([day,code,time],strategy='S78-EntryDouble')=>{
      chosenStudy='加仓研究/'+strategy;studyYear='全期';studyTicker=code;studyDay=day;studyTime=time;view('逐笔复盘')
    })
    if(edge)showEdge(edge,records,pick,(g)=>{
      key.value='入场交叉/S78-Base';year.value='全期';render()
      const f=$('lifeFilter')
      f.value=g;f.onchange();f.scrollIntoView({block:'center'})
    })
    key.onchange=year.onchange=render
    render()
  }catch(e){lifePromise=null;panel.textContent='生命周期加载失败 · '+e.message}
}

function showEdge(edge,records,pick,openCases){
  const {summary,detail,rows,tests}=edge
  const panel=$('edgeStudy'),base='S78-Base',entry='S78-EntryBase'
  const groups=Object.keys(summary).slice(0,3)
  const names=Object.keys(rows)
  const link=k=>pick('入场交叉/'+k,k)
  const items=Object.entries(detail).map(([i,x])=>[records[i],...x])
  const subset=g=>items.filter(([,tags])=>tags.includes(g))
  const cases=groups.map(g=>subset(g))
  const count=(a,test)=>a.filter(test).length
  const fmt=x=>x==null?'—':num(x)
  panel.innerHTML='<h3>P0.8.5　入场与仓位交叉验证</h3><p>全期早退基线 · 三组有重叠，去重后 '+items.length+' 笔。点击分组查看买卖点。所有审计标签只用于事后核查。</p>'+
    grid('查看分组 交易 亏损 净盈亏元 平均收益% MFE% MAE% 买后15分% 收盘% 次日开盘% 卖后5日% 卖后10日% 持有日',
      Object.entries(summary).map(([g,r],i)=>[i<3?'<button data-cohort="'+i+'">'+g+'</button>':g,r.n,r.loss,num(r.net),...r.avg.map(fmt)]))+
    '<div class="studyRules">'+[
      ['趋势破坏',count(cases[0],([r])=>r[33]===2)+' 笔次日离场，'+count(cases[0],([r])=>r[23]!=null&&r[23]<0)+' 笔次日开盘低于首笔成交价。'],
      ['浮盈转亏',count(cases[1],([r])=>r[6]==='趋势破坏')+' 笔由趋势破坏退出，'+count(cases[1],x=>x[4]>=5)+' 笔曾在持仓日收盘保有至少 5% 浮盈。'],
      ['卖后冲高',count(cases[2],x=>x[2]!=null&&x[2]<=3)+' 笔在前三日触及 10%，'+count(cases[2],x=>x[3]<=-5)+' 笔触及前已在先前交易日跌过 5%，'+count(cases[2],([r])=>r[30]>=10)+' 笔第十日仍上涨至少 10%。']
    ].map(([k,v])=>'<div><small>'+k+'</small><p>'+v+'</p></div>').join('')+'</div>'+
    '<details><summary>逐笔审计 · 查看重叠、持仓收盘峰值与首次冲高</summary><div id="edgeCases">'+
    grid('买入日 个股 卖出日 标签 收盘峰值% 首触10%日序 此前最大下跌% 净盈亏元',items.map(([r,tags,hit,low,peak],i)=>[
      '<button data-casebuy="'+i+'">'+r[1]+'</button>',r[0],'<button data-casesell="'+i+'">'+r[3]+'</button>',tags.join(' / '),fmt(peak),hit??'—',fmt(low),num(r[8])]))+'</div></details>'+
    '<h3>同一因子的两组实验　<select id="edgeYear">'+['全期','2024起','2022','2023','2024','2025','2026'].map(y=>'<option>'+y+'</option>').join('')+'</select></h3>'+
    '<p>两组分别以 Base 和 EntryBase 为对照。变化按百分点显示。加仓及开盘退出统计全期成交次数。动态仓位另与固定 20% 比较。</p><div id="edgeTable"></div>'+
    '<details><summary>收益集中度 · 将最佳交易日收益置零</summary><p>逐账户按收盘净值的日收益排序，其余交易日保持原收益率。只作敏感性分析，不模拟账户重新下单。</p>'+
    grid('版本 完整收益 去最佳1日 去最佳3日 去最佳5日',names.map(k=>[k,pct(rows[k].metrics['全期'].ret),...rows[k].stress.map(pct)]))+'</details>'+
    '<details><summary>动态仓位 · 分档天数与实际资金利用率</summary><p>按前一日归档回撤复核，临界值受舍入影响。上限只作用于新增预算，原持仓继续按原退出规则处理。</p>'+
    grid('账户 单股目标% 交易日 买入笔数 平均利用率%',edge.tiers.map(([k,c,n,b,u])=>[k,c,n,b,fmt(u)]))+'</details>'+
    '<details><summary>同股、同首笔日期和成交柱配对 · 查看各组变化</summary><p>仅比较两边都已平仓的相同入场，收益差按交易等权。未匹配包含跳过、延后、持仓冲突或未平仓，不能视为规避的亏损。</p>'+
    grid('账户 分组 匹配 未匹配 收益提高笔 收益差百分点 卖点变化笔',names.flatMap(k=>groups.map(g=>{
      const [n,win,d,moved]=rows[k].pairs[g]
      return [k,g,n,summary[g].n-n,win,fmt(d),moved]
    })))+'</details><details><summary>滚动样本外 · '+tests.length+' 个年度比较</summary><p>按前两年平均收益减回撤选择，同分保留对照。验证年沿用各自原持仓，不能拼接成可交易收益。</p>'+
    grid('实验 对照 验证年 训练分差 选中 对照收益 实验收益 实验回撤 选中收益',tests.map(([k,y,w,s,c])=>[k,c,y,num(s),w,pct(rows[c].metrics[y].ret),pct(rows[k].metrics[y].ret),fmt(rows[k].metrics[y].dd)+'%',pct(rows[w].metrics[y].ret)]))+'</details><hr>'
  const year=$('edgeYear')
  year.onchange=()=>{
    const m=k=>rows[k].metrics[year.value]
    const line=(k,c)=>{
      const a=m(k),b=m(c)
      return [link(k),c,pct(a.ret),fmt(a.dd),fmt(a.use),fmt(a.cost),fmt(a.ret-b.ret),fmt(a.dd-b.dd),fmt(a.use-b.use),rows[k].adds,rows[k].exits]
    }
    $('edgeTable').innerHTML=grid('策略 对照 收益 回撤% 利用率% 成本元 收益变化 回撤变化 利用率变化 加仓 开盘退出',[
      ...names.map(k=>line(k,k===entry?base:rows[k].base)),
      ...['S78-','S78-Entry'].map(p=>line(p+'Dynamic',p+'Budget'))])
  }
  year.onchange()
  panel.onclick=e=>{
    const d=e.target.dataset
    if(d.cohort!==undefined)openCases(groups[d.cohort])
    const item=items[d.casebuy??d.casesell]
    if(item){
      const r=item[0],j=d.casebuy!==undefined?1:3
      chosenStudy='入场交叉/'+base;studyTicker=r[0];studyYear='全期';studyDay=r[j];studyTime=r[j+1]
      view('逐笔复盘')
    }
  }
}

function showProfit(priority,records,openSeat){
  const root=$('profitStudy')
  const {stats,tests}=priority
  root.innerHTML='<h3>利润来源 · 全期已平仓</h3><select id="profitKey">'+Object.keys(stats).map(k=>'<option>'+esc(k)+'</option>').join('')+'</select><div id="profitDetail"></div>'+
    '<details><summary>同柱排序 · 哪些盈利交易被替换</summary><p>按代码、首买日和成交柱匹配 EntryDouble 与实验版的已平仓交易。差异包含后续资金与持仓路径变化，大盈利按净收益率至少 10% 统计。</p>'+
    grid('版本 共同笔数 原版独有 原版独有净额 实验独有 实验独有净额 共同净额差 少掉大盈利 新增大盈利',priority.comparison.map(([k,n,g,a,h,b,c,l,w])=>[k,n,g,num(a),h,num(b),num(c),l,w]))+'</details>'+
    '<details><summary>半年滚动验证与路径压力 · 2024 至 2026</summary><p>每次按前四个半年累计收益减最大回撤与对照比较，平分保留对照。胜出按下一半年收益比较。重排连续 20 日收益块 300 次，报告最大回撤第 95 百分位，不重新撮合。</p>'+
    grid('版本 入选次数 胜出次数 回撤压力%',Object.keys(stats).map(k=>{
      const a=tests.filter(t=>t[0]===k)
      return [k,a.length?a.filter(t=>t[2]).length+'/6':'对照',a.length?a.filter(t=>t[3]>t[4]).length+'/6':'—',num(stats[k].risk)]
    }))+grid('版本 半年 选用 实验收益 对照收益 实验回撤 对照回撤',tests.map(([k,y,p,a,b,c,d])=>[k,y,p?'实验':'对照',pct(a),pct(b),pct(c),pct(d)]))+'</details>'
  const select=$('profitKey'),detail=$('profitDetail')
  select.value=priority.audit?.winners?'S78-EntryPSize33':'S78-EntrySeatBoth30'
  select.onchange=()=>{
    const k=select.value,{profit:p,risk}=stats[k]
    const [w,l]=p.features
    const monthly=Object.entries(stats[k].months)
    const complete=monthly.filter(([m])=>m<'2026-12')
    const wins=complete.filter(([,r])=>r>0).length
    const ordered=complete.slice().sort((a,b)=>a[1]-b[1])
    const med=([v,n])=>n?num(v)+' ('+n+')':'—'
    detail.innerHTML='<p>净盈亏 '+num(p.net)+' 元，盈利交易合计 '+num(p.gross)+' 元。去掉贡献最高的五只股票后净盈亏 '+num(p.net-p.stocks.reduce((s,x)=>s+x[1],0))+' 元。重排压力回撤 '+pct(risk)+'。</p>'+
      grid('盈利前列 净盈亏元 占全部盈利 剔除后净盈亏元',[10,20,50].map(n=>{
        const v=p.top.slice(0,n).reduce((s,i)=>s+Math.max(records[i][8],0),0)
        return [n,num(v),p.gross?pct(100*v/p.gross):'—',num(p.net-v)]
      }))+
      '<details open><summary>大盈利与亏损交易 · 中位数（有效笔数）</summary><p>大盈利按单笔净收益率至少 10% 分组。仅前三项在入场前可用，后续走势仅作诊断。缺数据不计。</p>'+
      grid('指标 大盈利组 亏损组',[['笔数',w[0],l[0]],['净盈亏元',num(w[1]),num(l[1])],...['买前5日%','信号偏离均价%','昨日相对量变化%','买后15分钟%','买入日收盘%','持有交易日','最大浮盈%','净收益%'].map((s,i)=>[s,med(w[2][i]),med(l[2][i])])])+'</details>'+
      '<details><summary>月度稳定性 · 完整月份盈利 '+wins+'/'+complete.length+'</summary><p>最差月份 '+ordered[0][0]+' '+pct(ordered[0][1])+'，最好月份 '+ordered.at(-1)[0]+' '+pct(ordered.at(-1)[1])+'。末月截至回放日，单列展示，不计入月度胜率。</p>'+
      grid('年度 1月 2月 3月 4月 5月 6月 7月 8月 9月 10月 11月 12月',[2022,2023,2024,2025,2026].map(y=>[y,...monthly.filter(([m])=>m.startsWith(String(y))).map(([,v])=>pct(v))]))+'</details>'+
      '<details><summary>平仓年、路线、持有时长与股票贡献</summary><p>各维度独立统计，不跨维度相加。剔除贡献只做账面扣减，不重算资金路径。</p>'+
      grid('分组 平仓 盈利 净盈亏元',p.sources.map(([g,n,a,v])=>[g,n,a,num(v)]))+grid('股票 净盈亏元',p.stocks.map(([c,v])=>[c,num(v)]))+'</details>'+
      '<details><summary>盈利交易前 50 · 点击股票复盘</summary>'+grid('股票 路线 买日 卖日 持有日 净盈亏元 净收益 退出原因',p.top.map(i=>{
        const r=records[i]
        return ['<button data-profit="'+i+'">'+esc(r[0])+'</button>',r[5],r[1],r[3],r[33],num(r[8]),pct(r[9]),esc(r[6])]
      }))+'</details>'
  }
  detail.onclick=e=>{
    const r=records[e.target.dataset.profit]
    if(r)openSeat([r[1],r[0],r[2]],select.value)
  }
  select.onchange()
}

function showTiming({rows,tests,seats,priority},pick,accounts,records,openSeat){
  const host=$('timingStudy')
  const cohorts=['S78-','S78-Entry']
  const link=k=>pick('加仓研究/'+k,k)
  const options=xs=>xs.map(x=>'<option>'+x+'</option>').join('')
  const audit=priority?.audit
  const focus=new Set(['S78-EntryDouble','S78-EntrySeatBoth30','S78-EntryPBreadth66','S78-EntryPSize33',...(audit?.experiments||[])])
  host.innerHTML='<small>P0.9.3　/　均线入场、二次确认与续持</small><h3>加仓时间、预算与退出</h3>'+
    '<div class="lifeTools"><select id="timingFamily">'+options(['早退路线','Entry 路线','两组全部','双柱仓位','恢复与失败退出','持仓机会成本','同柱排序与交叉验证',...(audit?['承接与利润保护','随机顺序100组',...(audit.factors?['因子拆解与盈利审计',...(audit.ma?['均线与失败交易']:[])]:[])]:[])])+'</select>'+
    '<select id="timingYear">'+options(['全期','2024起','2022','2023','2024','2025','2026'])+'</select></div>'+
    '<p>仓位恢复与同档 Reduce 对比，入场过滤和低开等待与 EntryDouble 对比。切换期间查看收益、回撤和资金利用率。点击账户进入规则与 K 线。差值为相对对照列的百分点，负回撤差表示回撤减小。</p>'+
    '<div id="maAudit"></div><div id="winnerAudit"></div><div id="orderAudit"></div><div id="seatAudit"></div><div id="timingTable"></div><div id="profitStudy"></div><details><summary>买后承接与次日低开 · 按平仓年份</summary><p>买后第三柱按收盘价与首买价比较，跨午休按交易柱计。低开以次日开盘低于买入日收盘为准。仅看完整平仓交易，价格缺失不参与分组。事后分组不能直接用作信号。</p><div id="entryStudy"></div></details><details><summary>次日首柱退出 · 隔夜损失与卖后走势</summary>'+
    '<p>按平仓年统计。前两列涨跌相对首次买价，后两列涨跌相对实际卖价，均按交易等权平均。仅取价格齐全的次日首柱平仓，不能据此认定前日曾受阻。卖后涨幅未扣二次撮合成本，不能视作延迟退出收益。</p><div id="gapStudy"></div></details><h3>加仓时间敏感性 · 全期</h3>'+
    grid('确认时间 早退收益 回撤% 利用率% Entry收益 回撤% 利用率%',[10,15,20,30].map(n=>[n+' 分钟',...cohorts.flatMap(p=>{
      const m=rows[p+'Add'+n].metrics['全期']
      return [pct(m.ret),num(m.dd),num(m.use)]
    })]))+
    '<details><summary>操作次数与成本压力 · 全期</summary><p>加倍成本近似用原始成本再扣一次。去最佳五日将这五个交易日收益置零。两项均不重新撮合。</p>'+
    grid('版本 加仓 重买 衰减退出 原收益 加倍成本 去最佳五日',Object.entries(rows).map(([k,r])=>[k,r.adds,r.repair,r.fade,pct(r.metrics['全期'].ret),pct(r.drag),pct(r.stress)]))+'</details>'+
    '<details><summary>滚动样本外 · '+tests.length+' 次年度比较</summary><p>用前两年平均收益减回撤择优，同分保留对应基准。次年展示各自连续账户结果。多次研究的历史数据不能替代未来验证。</p>'+
    grid('版本 对照 验证年 训练分差 选中 基线收益 实验收益 实验回撤 选中收益',tests.map(([k,y,w,d])=>{
      const r=rows[k],m=r.metrics[y]
      return [k,r.base,y,num(d),w,pct(rows[r.base].metrics[y].ret),pct(m.ret),num(m.dd),pct(rows[w].metrics[y].ret)]
    }))+'</details><hr>'
  if(priority)showProfit(priority,records,openSeat)
  const group=$('timingFamily'),year=$('timingYear')
  function draw(){
    const panel=$('seatAudit')
    panel.hidden=group.selectedIndex!==5
    if(seats&&!panel.hidden){
      const base=accounts['加仓研究/S78-EntryDouble'].map(i=>records[i])
      const hold=accounts['加仓研究/S78-EntryNextHold'].map(i=>records[i])
      panel.innerHTML='<h3>NextHold 缺少的原版交易 · 全期</h3><p>点击股票查看原版成交。时间为五分钟柱末标签，成交使用该柱开价。</p>'+
        grid('日期 股票 原版买柱 原版净盈亏元 拦截原因 当时持股 待卖 当天卖出柱 同日另买及净盈亏元',seats.cases.map(([d,k,t,e,sales],i)=>{
          const r=base.find(r=>r[0]===k&&r[1]===d&&r[2]===t)
          return [d,'<button data-case="'+i+'">'+esc(k)+'</button>',t,r?num(r[8]):'—',esc(e?.[3]||'待核验'),e?.[4].join('、')||'—',e?.[5].join('、')||'—',sales.map(s=>s[0]+' '+s[1]).join('、'),hold.filter(x=>x[1]===d).map(x=>x[0]+' '+num(x[8])).join('、')||'—']
        }))+'<h3>拥堵信号后续价格 · 按信号年</h3><p>每股每天仅记首次拦截，剔除当天仍买入的股票。以下按下一柱开价到后续交易日收盘等权计算，计分红送转，未模拟费用、涨停排队或换出损益。缺报价逐期排除。仅用于事后诊断。</p>'+
        grid('账户 类型 当天未买 1日有效 1日均值 3日有效 3日均值 5日有效 5日均值',Object.entries(seats.groups).flatMap(([k,g])=>['合计','信号时满仓','同柱名额用尽'].map(reason=>{
          const a=g.rows.filter(r=>(reason==='合计'||r[3]===reason)&&!r[6]&&(year.value==='全期'||(year.value==='2024起'?r[0]>='2024':r[0].startsWith(year.value))))
          return [k,reason,a.length,...[8,9,10].flatMap(i=>{
            const v=a.map(r=>r[i]).filter(Number.isFinite)
            return [v.length,v.length?pct(v.reduce((s,x)=>s+x,0)/v.length):'—']
          })]
        })))
      const swaps=accounts['加仓研究/S78-EntrySeatSwap'].map(i=>records[i])
      const sold=swaps.filter(r=>r[6]==='弱股换出')
      const stamps=new Set(sold.map(r=>r[3]+r[4]))
      const added=swaps.filter(r=>stamps.has(r[1]+r[2]))
      panel.innerHTML+='<h3>主动换股 · 全期已平仓</h3><p>同柱换入按首笔买入时间匹配。旧仓亏损在换出前已经形成，两组可能重叠，金额不可相加。</p>'+
        grid('分组 笔数 盈利笔数 净盈亏元 平均收益', [sold,added].map((a,i)=>[
          i?'同柱换入':'弱股换出',a.length,a.filter(r=>r[8]>0).length,num(a.reduce((s,r)=>s+r[8],0)),a.length?pct(a.reduce((s,r)=>s+r[9],0)/a.length):'—']))
      panel.onclick=e=>{if(e.target.dataset.case!=null)openSeat(seats.cases[e.target.dataset.case])}
    }
    $('profitStudy').hidden=group.selectedIndex<6
    $('orderAudit').hidden=group.selectedIndex<7
    $('winnerAudit').hidden=group.selectedIndex!==9
    $('maAudit').hidden=group.selectedIndex!==10
    const random=k=>k.startsWith('S78-EntryPRand')
    const items=Object.entries(rows).filter(([k,r])=>group.selectedIndex===10?(k==='S78-EntryPSize33'||audit.ma.includes(k)):group.selectedIndex===9?(['S78-EntryDouble','S78-EntryPSize33','S78-EntryPSizeWide'].includes(k)||audit.factors.includes(k)):group.selectedIndex===8?random(k):group.selectedIndex===7?focus.has(k):group.selectedIndex===6?!!priority?.stats[k]&&!random(k)&&!audit?.experiments.includes(k)&&!audit?.factors?.includes(k)&&!audit?.ma?.includes(k):group.selectedIndex===5?(k.startsWith('S78-EntrySeat')||['S78-EntryDouble','S78-EntryNextHold','S78-EntryNextRebound25','S78-EntryNextRebound30'].includes(k)):group.selectedIndex===4?(k.startsWith('S78-EntryNext')||['S78-EntryDouble','S78-EntryDoubleReduce25','S78-EntryDoubleReduce30'].includes(k)):group.selectedIndex===3?k.startsWith('S78-EntryDouble'):group.selectedIndex===2||r.base===cohorts[group.selectedIndex]+'Add15')
    const period=k=>accounts['加仓研究/'+k].map(i=>records[i]).filter(r=>
      year.value==='全期'||(year.value==='2024起'?r[3]>='2024':r[3].startsWith(year.value)))
    const loss=a=>a.length?pct(100*a.filter(r=>r[8]<0).length/a.length):'—'
    $('entryStudy').innerHTML=grid('版本 平仓 第三柱浮亏 最终亏损率 第三柱持平或盈利 最终亏损率 次日低开 次日首15分钟内卖出',items.map(([k])=>{
      const trades=period(k)
      const weak=trades.filter(r=>Number.isFinite(r[20])&&r[20]<0)
      const strong=trades.filter(r=>Number.isFinite(r[20])&&r[20]>=0)
      const low=trades.filter(r=>Number.isFinite(r[22])&&Number.isFinite(r[23])&&r[23]<r[22])
      return [k,trades.length,weak.length,loss(weak),strong.length,loss(strong),low.length,low.filter(r=>r[33]===2&&r[4]<='0950').length]
    }))
    const gaps=items.map(([k])=>{
      const trades=period(k).filter(r=>r[33]===2&&r[4]==='0935'&&[22,23,25,26].every(i=>Number.isFinite(r[i])))
      const avg=i=>trades.length?pct(trades.reduce((s,r)=>s+r[i],0)/trades.length):'—'
      return [k,trades.length,trades.filter(r=>r[8]<0).length,avg(22),avg(23),avg(25),avg(26),trades.filter(r=>r[25]>0).length]
    })
    $('gapStudy').innerHTML=grid('版本 笔数 亏损笔数 买入日收盘 次日开盘 卖后30分钟 卖出日收盘 半小时回升笔数',gaps)
    $('timingTable').innerHTML=grid('策略 对照 收益 回撤% 利用率% 成本元 收益差 回撤差 利用率差 成交笔',items.map(([k,r])=>{
      const m=r.metrics[year.value],b=rows[r.base].metrics[year.value]
      return [link(k),r.base,pct(m.ret),num(m.dd),num(m.use),num(m.cost),num(m.ret-b.ret),num(m.dd-b.dd),num(m.use-b.use),m.count]
    }))
  }
  if(audit){
    group.selectedIndex=audit.ma?10:audit.factors?9:7
    if(audit.ma){
      const root=$('maAudit'),fmt=v=>v==null?'—':num(v)
      const sample=audit.cohort.filter(([i])=>records[i][8]<0||records[i][9]>=10)
      root.innerHTML='<h3>入场与失败交易 · PSize33 全期</h3><p>按净盈亏和10%净收益分组。前四项为选股日 S7 指标，缺失不计。斜率是20日线五日变化，短线为5日线相对20日线偏离，额比为成交额与20日均额之比。其余列是事后表现。最后两行仅拆分大盈利交易。表内为中位数。</p>'+
        grid('分组 笔数 乖离% 斜率% 短线% 额比 5分钟% 15分钟% 30分钟% 当日% 最大浮亏% 持有日 卖后10日%',audit.groups93.map(([g,n,...v])=>[g,n,...v.map(fmt)]))+
        '<details><summary>前收相对20日线 · 按首买年看 S7 盈亏来源</summary><p>左闭右开，未纳入缺失均线的记录。净额包含加仓、费用和分红。</p>'+
        grid('首买年 乖离区间 笔数 亏损 大盈利 净额元',audit.bands93.map(([y,b,n,l,w,v])=>[y,b,n,l,w,num(v)]))+'</details>'+
        '<details><summary>逐笔失败与大盈利交易 · 点击股票查看节点</summary>'+grid('股票 首买 路线 乖离% 斜率% 短线% 额比 15分钟% 当日% 退出原因 净额元 收益% 卖后10日%',sample.map(([i,...v])=>{
          const r=records[i]
          return ['<button data-ma="'+i+'">'+esc(r[0])+'</button>',r[1],r[5],...v.map(fmt),fmt(r[20]),fmt(r[22]),esc(r[6]),num(r[8]),fmt(r[9]),fmt(r[30])]
        }))+'</details><details><summary>二次加仓与卖后上涨交易对照</summary><p>按股票、首买日与时间匹配。卖后上涨组仅指原版大盈利且卖后十日收盘高于卖价。净额变化含资金路径差异。</p>'+
        grid('版本 加仓笔数 已平仓 亏损 完整交易净额元 匹配笔数 匹配净额变化元',audit.retry93.map(([k,n,d,l,v,m,a])=>[link(k),n,d,l,num(v),m,num(a)]))+
        '<p>上表匹配所有发生二次加仓的平仓交易。下表单独检查原版卖后上涨组。</p>'+
        grid('版本 二次加仓 共同交易 保留原大盈利首买 其中卖后上涨 净额变化元 退出时间改变',audit.paired93.map(([k,n,c,w,r,v,d])=>[link(k),n,c,w,r,num(v),d]))+'</details>'+
        '<details><summary>2018 年起 · 独立日线验证</summary><p>每五个交易日取样，按不同均线距离选前三只，比较次日开盘至第五日收盘的等权平均涨跌。仅统计三组数据齐全的窗口，不计费用、成交限制与盘中信号，不能当作账户收益。</p>'+
        (audit.daily93.length?grid('年度 有效期 候选池% 10日线% 20日线% 30日线% 20日线胜池期数',audit.daily93):'复权因子缺失')+
        '<p>早期分钟源抽检 · 集合竞价并入首柱，四价要求误差小于半分，成交量误差不超过千分之一。存在高低价偏差，未用于撮合。</p>'+
        (audit.minute93.length?grid('代码 年份 日线数 48柱完整 四价吻合 成交量吻合',audit.minute93):'分钟样本缺失')+'</details>'
      root.onclick=e=>{
        const r=records[e.target.dataset.ma]
        if(r)openSeat([r[1],r[0],r[2]],'S78-EntryPSize33')
      }
    }
    if(audit.winners){
      const root=$('winnerAudit'),w=audit.winners
      const value=v=>v==null?'—':pct(v)
      root.innerHTML='<h3>PSize33 · '+w.length+' 笔大盈利交易</h3><p>按平仓净收益至少10%事后筛选。点击股票查看买卖节点。加仓净额按首日买入股数分摊卖出净款及分红，再减加仓成本。达标日从首买日计为1，按相对首买价的持仓高点计算。收盘回落按每日收盘与最终成交计算，缺值用横线。</p>'+
        '<details><summary>逐笔承接、利润贡献及退出后走势</summary>'+grid('股票 买入 路线 净额元 加仓净额元 持有日 5分钟 15分钟 30分钟 达5% 达10% 达20% 最大浮盈 最大浮亏 收盘回落 卖出原因 卖后1日 3日 5日 10日 缺日',w.map(([idx,added,a,b,c,pull,miss])=>{
          const r=records[idx]
          return ['<button class="accent" data-win="'+idx+'">'+esc(r[0])+'</button>',r[1],r[5],num(r[8]),num(added),r[33],...[19,20,21].map(i=>value(r[i])),a??'—',b??'—',c??'—',value(r[10]),value(r[11]),value(pull),esc(r[6]),...[27,28,29,30].map(i=>value(r[i])),miss]
        }))+'</details><p>排序实验以 EntryDouble 为对照，仅改变 S7 候选顺序。历史证据只编码单条业绩，单独保留证据相当于按代码排序。其余实验对照 PSize33。下表展示全期成交差异。</p>'+
        grid('版本 共同笔数 原版独有净额 实验独有净额 共同交易净额变化 少掉大盈利 新增大盈利',priority.comparison.filter(r=>audit.factors.includes(r[0])).map(([k,n,g,a,h,b,c,l,z])=>[k,n,num(a),num(b),num(c),l,z]))
      root.onclick=e=>{
        const r=records[e.target.dataset.win]
        if(r)openSeat([r[1],r[0],r[2]],'S78-EntryPSize33')
      }
    }
    const {extra,day,distribution}=audit
    $('orderAudit').innerHTML='<h3>首买顺序审计 · 100 个固定种子</h3><p>仅重排同柱竞争剩余席位的首买。原始顺序沿用前日候选池。S7 依次优先证据多、贴近20日线、20日均成交额大，S8 优先事件近、涨幅和额比大，同分按代码。收益更高或回撤更低计胜，以下分布按固定期间展示，不随上方筛选变化。</p>'+
      grid('期间 指标 原版 最小 P05 中位 P95 最大 胜原版',distribution.map(([period,field,...v])=>[period,field==='ret'?'收益':'回撤',...v.slice(0,6).map(pct),v[6]+'/100']))+
      (Object.keys(extra).length?'<details><summary>增量至 '+day+' · 逐户结转及当日成交</summary><p>下方主表与图表截至前一交易日。本表在相同账本上追加一日完整采样，单独展示。</p>'+
        grid('账户 累计收益 回撤 利用率 成本元 当日成交',Object.entries(extra).map(([k,{metrics:m,fills}])=>[link(k),pct(m.ret),pct(m.dd),pct(m.use),num(m.cost),fills.map(f=>esc([f[2],f[3],f[4],f[6]+'股',f[7]+'元',f[9]].join(' '))).join('<br>')||'无']))+'</details>':'')
  }
  else if(priority)group.selectedIndex=6
  else if(seats)group.selectedIndex=5
  else if(rows['S78-EntryNextFirm'])group.selectedIndex=4
  else if(rows['S78-EntryDoubleCap20'])group.selectedIndex=3
  group.onchange=year.onchange=draw
  draw()
}


let nightRefresh
async function evening(box){
  clearInterval(nightRefresh)
  box.innerHTML='<section>读取收盘快照…</section>'
  try{
    const res=await fetch('/night',{cache:'no-store'})
    if(!res.ok)throw Error('晚选服务暂不可用')
    const days=await res.json()
    const result=await (await fetch('/night/results')).json()
    if(page!=='晚间选股')return
    if(!days.length){
      box.innerHTML='<section>暂无收盘名单。请启动模拟监控并等待完整的 48 根五分钟柱及收盘选股归档。<button id="retryNight">重新读取</button></section>'
      $('retryNight').onclick=()=>evening(box)
      if(result){
        box.insertAdjacentHTML('beforeend','<section class="night" id="nightResult"></section>')
        nightResults(result)
      }
      return
    }
    function render(i){
      const paper=days[i].paper
      const d=days[i],ratio=d.up/d.n,weak=ratio<.4||d.phase==='退潮'
      const verified=days.slice(i,i+31).filter(x=>x.result).slice(0,30).flatMap(x=>x.result.rows)
      const card=r=>{
        const t=d.result?.rows.find(x=>x.k===r.k)
        const plan=r.kind==='突破'?'5 分钟收过 '+r.h.toFixed(2)+' 且高于分时均价，题材过半上涨，等回测不破。跌回前高下方放弃。':
          r.kind==='回踩'?'回测 5 日线附近后收回，收盘逐柱抬高且强于组内中位数。失守均线放弃。':
          '观察 '+r.c.toFixed(2)+' 附近缩量回踩，5 分钟收回分时均价再确认。连续两柱收在参考价下方放弃。'
        return `<article data-night="${r.k}"><button class="accent" data-chart="${r.k}"><b>${esc(r.name)}</b>　K线 ↗</button>　${esc(r.k)}　<span>${r.change>0?'+':''}${r.change}%</span>
        <p><strong>热度 ${r.score??'—'}</strong>　${d.rows.indexOf(r)<3?'模拟候选':'仅跟踪'}　${esc(paper?.watch[r.k]||'待下一交易日')}<br><small>题材 / 强度 / 资金 / 收盘 / 趋势 / 共振 / 广度<br>${r.factors?.join('　')||'评分缺失'}</small></p>
        <p>龙头分 ${r.leader??'—'}　承接分 ${r.quality??'—'}　方向差 ${r.pressure??'—'}%</p>
        <p>收盘 ${r.c.toFixed(2)}　最高 ${r.h.toFixed(2)}　MA5 ${r.line.toFixed(2)}　${r.amt} 亿</p>
        <p>${esc(r.why)}</p><div>${r.kind}观察 · ${plan}</div>
        <p>${t?'次日最高 '+t.peak.toFixed(2)+'%　收盘 '+t.close.toFixed(2)+'%':d.result?'次日无有效报价':'等待次日收盘验证'}</p></article>`
      }
      const group=route=>{
        const stats=verified.filter(x=>x.route===route)
        const rows=d.rows.filter(r=>r.route===route)
        return `<h3>${route==='短线'?'01　短线热点':'02　真的不懂真的不会 · ZD 思路推演'}　<small>${rows.length} 只</small></h3>
        <div class="nightList">${rows.map(card).join('')||'无符合条件的股票'}</div>
        <p>截至本期验证日，近 30 期 · ${stats.length?stats.length+' 个有效样本，次日最高涨幅达 5% 的有 '+stats.filter(x=>x.hit).length+' 个，平均收盘涨幅 '+(stats.reduce((a,x)=>a+x.close,0)/stats.length).toFixed(2)+'%':'暂无已验证样本'}</p>`
      }
      box.innerHTML=`<section class="night"><select id="nightDate">${days.map((x,j)=>'<option '+(i===j?'selected':'')+'>'+esc(x.day)+'</option>').join('')}</select>
      <button id="nightReload">刷新最新</button>　收盘复盘 → ${esc(d.result?.day||'下一交易日')} · 仅模拟观察
      <h2>${weak?'防守优先，等待修复':ratio>.6?'普涨后看延续，防冲高回落':'震荡分化，观察板块确认'}　·　${esc(d.phase)}</h2>
      有效池 ${d.n}　上涨 ${d.up}　下跌 ${d.down}　涨幅中位数 ${d.mid}%　涨停 ${d.boards}
      <p>次日 09:45 看有效池上涨占比。低于 40% 只观察，40% 至 55% 等待，超过 55% 再看个股确认。高开超过 5%、封死无成交机会或同题材核心走弱均跳过。同方向只观察最强一只。</p>
      <small>本机收盘快照 · 不同来源的成交额和换手率可能有差异 · ${esc(d.warnings.join(' / ')||'无采集告警')}</small>
      ${days[i+1]?.result?'<p>上期 '+esc(days[i+1].day)+' · '+days[i+1].result.rows.filter(x=>x.hit).length+' / '+days[i+1].result.rows.length+' 只盘中达 5%，切换上期查看逐股复盘。</p>':''}
      <div class="nightAccount"><b>晚选独立模拟 · 原序前三</b>　${paper?esc(paper.day)+'　已完成 '+paper.count+' 柱　净值 '+num(paper.nav/1000000,4)+'　现金 '+num(paper.cash,0)+'　持仓 '+esc(Object.keys(paper.book).join('、')||'空仓'):'初始资金 100 万 · 等待次日采样'}
      <p>全部候选跟踪，09:45 广度超过 55% 才启用。09:45、10:00 检查价量和形态，下一柱模拟买入。各 30% 上限，最多三只，下一交易日 09:45 后尝试退出。卡片的题材观察计划供人工复盘，账户执行规则见下方。</p>
      ${paper?nightOrders(paper.events):''}</div>
      <details open><summary>早盘独立账户 · 预测前三与逐笔节点</summary>
      ${grid('实验 预测顺序 净值 状态',Object.entries(d.experiments||{}).map(([m,{picks,state:s}])=>[m,picks.join(' / ')||'无数据',num((s.nav??1000000)/1000000,4),s.day?esc(Object.entries(s.watch).map(([k,v])=>k+' '+v).join(' · ')):'待开盘']))}
      ${Object.entries(d.experiments||{}).map(([m,a])=>a.state.events?.length?'<div data-exp="'+m+'">'+m+nightOrders(a.state.events)+'</div>':'').join('')}</details>
      ${group('短线')}${group('ZD')}
      ${d.result?'<h3>次日复盘 · 池外强股</h3><p>'+esc((d.result.missed||[]).map(x=>x[1]+' '+x[0]+' +'+x[2]+'%').join('　')||'暂无记录')+'</p><p>沪深非 ST、成交至少 3 亿、收涨至少 5% 的池外前五，仅作漏选复查。</p>':''}
      <div id="nightResult"></div>
      <details><summary>筛选方法与验证口径</summary>
      <p>短线取 S1、S2、S4、S6、S8 命中数优先，再按成交额排序。涨幅至少 2%，成交至少 3 亿，收在日内振幅上部 30% 且不低于均价。与 ZD 重复时归入 ZD。</p>
      <p>ZD 为项目推演，非本人荐股。用近 20 日涨停原因多标签构组，至少 10 只，五日强度前 20% 或涨停至少 3 只且增加。取组内五日涨幅前三、站上 MA20 的主板股，每标签一只。相邻题材可能重叠。突破看近五日有板且非末三日连续板，回踩看近期新高且站上 MA5。</p>
      <p>评分上限按 25 / 20 / 15 / 15 / 10 / 10 / 5 分配，非上涨概率。模拟要求早盘涨幅在 (0,5%]、强于前柱且在均价上方，突破须过昨高，承接或回踩须触及前收或 MA5 上方 1% 内。高开超 5% 跳过。人工板块判断不参与撮合。</p>
      <p>次日最高和收盘均相对当日前收参考价，未扣成本，不代表可成交收益。阈值为研究假设，按期冻结，缺报价不计分。</p></details></section>`
      box.onclick=e=>{
        const order=e.target.closest('[data-order]')
        if(order){
          const [day,k]=order.dataset.order.split('|')
          const exp=order.closest('[data-exp]')
          return nightChart(k,day,exp?d.experiments[exp.dataset.exp].state.events:paper.events)
        }
        const el=e.target.closest('[data-night]')
        if(el)nightChart(el.dataset.night,paper?.day||d.day,paper?.events||[])
      }
      if(result)nightResults(result)
      $('nightDate').onchange=e=>render(e.target.selectedIndex)
      $('nightReload').onclick=()=>evening(box)
    }
    render(0)
    nightRefresh=setInterval(async()=>{
      if(page!=='晚间选股'){clearInterval(nightRefresh);return}
      if(document.hidden||document.querySelector('.nightDialog')||$('nightDate')?.selectedIndex!==0)return
      try{
        const next=await (await fetch('/night',{cache:'no-store'})).json()
        if(page!=='晚间选股'||!next.length||$('nightDate')?.selectedIndex!==0)return
        if(JSON.stringify(next)!==JSON.stringify(days)){days.splice(0,days.length,...next);render(0)}
      }catch{if($('nightReload'))$('nightReload').textContent='更新失败 · 点击重试'}
    },60000)
  }catch(e){if(page==='晚间选股')box.textContent='晚间选股读取失败 · '+e.message}
}


function nightOrders(events){
  return events.length?grid('日期 柱末 股票 操作 价格 数量 依据 已实现盈亏',events.map(x=>x.map((v,i)=>i===2?'<button data-order="'+x[0]+'|'+v+'">'+v+' ↗</button>':esc(v??'—')))):'<p>暂无成交</p>'
}

function nightResults(result){
  const box=$('nightResult')
  const modes=Object.keys(result.models).filter(k=>k!=='主力验证'||result.models[k].total.stats[0][0])
  const cell=x=>x[1]==null?'—':x[1]+'% / '+x[0]
  function metrics(k,r){
    return [k,...r.stats.map(cell),r.stats[1][2]+'%',r.ret+'%',r.dd+'%',r.sells,r.win==null?'—':r.win+'%']
  }
  const head='版本或年度 前1命中/样本 前3命中/样本 前5命中/样本 前3收盘均涨幅 净收益 最大回撤 卖出笔数 胜率'
  box.innerHTML=`<h3>历史检验　${result.begin} — ${result.end} · ${result.days} 日</h3>
    <p>次日最高涨幅 ≥ 5% 记为命中，要求 48 柱均有量。净收益为独立账户扣费后结果。缺标签或增量告警 ${result.gaps} 日，广度缺失 ${result.wideMissing} 日。历史题材由当日涨停原因代理。</p>
    ${grid(head,modes.filter(k=>!k.endsWith('滚动')&&k!=='主力验证').map(k=>metrics(k,result.models[k].total)))}
    <h3>同期对照 · 2024 年起</h3>
    ${grid(head,modes.filter(k=>k!=='主力验证').map(k=>metrics(k,result.models[k].comparable)))}
    <p>早五、早十、早十五分别于 09:35 / 09:40 / 09:45 收柱确认，下一柱模拟。龙头、承接评分、方向流均以早十为基准。回踩确认要求第三柱放量收回均价。方向流为红绿柱成交额差占比，覆盖 ${result.coverage?.pressure} 个样本。主力净额覆盖 ${result.coverage?.main} 个候选样本，历史主力组只有整期齐全才排序，零完整期时不展示收益。</p>
    <p>早盘滚动 · ${Object.entries(result.early||{}).map(x=>x.join(' → ')).join('　')}</p>
    <p>原序先 ZD 再短线，热度按总分排序，控偏离扣除高于 MA5 的偏离百分点。突破复核是事后探索，只验证 10:00 越过前 15 分钟高点的突破股，样本少，未参与滚动选型。历史表现不保证未来收益。</p>
    <p>滚动仅用前两年净收益减最大回撤选型，按年锁定，跨年持仓延续。 ${Object.entries(result.folds).map(x=>x.join(' → ')).join('　')}</p>
    <h3>年度与成交 <select id="nightMode">${modes.map(k=>'<option>'+k+'</option>').join('')}</select></h3><div id="nightLedger"></div>`
  const select=$('nightMode')
  select.onchange=()=>{
    const model=result.models[select.value]
    const a=model.audit
    $('nightLedger').innerHTML='<p>前三名冲高命中 '+a.hits+' 次，其中高开超过 5% 有 '+a.open+' 次，09:45 前后首三柱已达标 '+a.early+' 次，收盘转跌 '+a.fade+' 次，同日模拟买入 '+a.bought+' 次。各项可重叠。</p>'+grid(head,Object.entries(model.annual).map(([y,r])=>metrics(y,r)))+nightOrders([...model.events].reverse())
  }
  box.onclick=e=>{
    e.stopPropagation()
    const order=e.target.closest('[data-order]')
    if(!order)return
    const [day,k]=order.dataset.order.split('|')
    nightChart(k,day,result.models[select.value].events)
  }
  select.value='滚动'
  select.onchange()
  const panel=document.createElement('div')
  box.prepend(panel)
  nightExits(panel)
}

async function nightChart(k,d,orders){
  const el=document.createElement('dialog')
  el.className='nightDialog'
  el.innerHTML='<button style="float:right">关闭 ×</button><h3>'+esc(k)+' · '+esc(d)+'　未复权</h3><div id="nightForecast"></div><div id="nightTools">读取行情…</div><div id="mQuote"></div><div id="mPlot"></div><div id="nightTech"></div><div hidden id="mNotes"></div><div id="nightMarks"></div>'
  document.body.append(el)
  el.onclose=()=>el.remove()
  el.querySelector('button').onclick=()=>el.close()
  el.showModal()
  try{
    const x=await (await fetch('/night/'+k+'/'+d)).json()
    if(!el.open)return
    const events=orders.filter(r=>r[2]===k&&r[0]<=d)
    const marks=events.length?events:x.events
    const f=x.forecast,flow=x.flow
    const source=flow?.source||'东方财富'
    const src=/^https:\/\/(stock\.stockstar\.com|data\.eastmoney\.com)\/[a-zA-Z0-9/.]+$/.test(flow?.url)?'<a class="accent" target="_blank" rel="noopener" href="'+flow.url+'">'+esc(source)+' ↗</a>':esc(source)
    $('nightForecast').innerHTML=f?`<b>下一交易日 · ${esc(f.outlook)}</b>　成交 ${num(f.vol/10000)} 万股　较前五日均量 ${f.ratio} 倍　全天均价 ${f.avg}
      <br>${flow?'主力净'+(flow.main>=0?'流入':'流出')+' '+num(Math.abs(flow.main)/1e8)+' 亿 · 成交占比 '+flow.ratio+'%　'+src:'主力资金缺报 · 仅用量价研判'}
      ${x.touched?' · 触板信号已剔除':''}<br>次日观察价 ${f.high.toFixed(2)}，5 分钟收过前高且站上当日均价，再等回踩守住。跌回前高下方取消，封板无成交不追。
      <br><small>量价情景推演，未回测。B? 为当日首个放量回踩均价收回信号，仅供事后复盘。买 / 卖为模拟成交。</small>`:'尚无当日收盘数据，暂停次日研判'
    $('nightTools').innerHTML='<button>日 K</button> <button>5 分钟</button> <button>当日分时</button>　<span style="color:#ffbf61">MA5</span>　<span style="color:#60d7ed">MA10</span>　<span style="color:#d395ff">MA20</span>　点击柱查看指标'
    function draw(minute){
      const bars=minute?x.minute:x.bars
      if(!bars.length){
        $('mPlot').textContent='该日无可用行情'
        $('mQuote').textContent=$('nightTech').textContent=''
        return
      }
      marketChart({bars,news:[]})
      const plot=$('mPlot'),svg=plot.firstChild
      const low=Math.min(...bars.map(b=>b[3])),high=Math.max(...bars.map(b=>b[2]))
      const px=i=>60+(i+.5)*1110/bars.length,py=p=>207-178*(p-low)/(high-low||1)
      const c=bars.map(b=>b[4]/100)
      const avg=a=>a.reduce((s,v)=>s+v,0)/a.length
      const ma=(i,n)=>i<n-1?null:avg(c.slice(i+1-n,i+1))
      const ema=(a,n)=>a.reduce((z,v,i)=>{z.push(i?z[i-1]+2*(v-z[i-1])/(n+1):v);return z},[])
      const slow=ema(c,26),dif=ema(c,12).map((v,i)=>v-slow[i]),dea=ema(dif,9)
      const lines=[5,10,20].map((n,j)=>'<polyline fill="none" stroke="'+['#ffbf61','#60d7ed','#d395ff'][j]+'" points="'+c.map((_,i)=>i<n-1?'':px(i)+','+py(ma(i,n)*100)).join(' ')+'"/>')
      for(const r of marks){
        const i=bars.findIndex(b=>b[0]===(minute?r[0]+' '+r[1]:r[0]))
        if(i>=0)lines.push('<text x="'+(px(i)-7)+'" y="'+(r[3]==='买'?224:19)+'" fill="'+(r[3]==='买'?'#ff7185':'#40dcad')+'">'+r[3]+'</text>')
      }
      if(f&&f.high*100>=low-.01&&f.high*100<=high+.01){
        const y=py(f.high*100)
        lines.push(`<path d="M60 ${y}H1170" stroke="#ffbf61" stroke-dasharray="5 5"/><text x="66" y="${y+15}" fill="#ffbf61">次日观察 ${f.high.toFixed(2)}</text>`)
      }
      for(const [t,price] of x.tips){
        const i=bars.findIndex(b=>b[0]===(minute?d+' '+t:d))
        if(i>=0)lines.push(`<g fill="#60d7ed"><title>${t} 回踩均价收回，成交量高于前三柱均量</title><circle cx="${px(i)}" cy="${py(price*100)}" r="5"/><text x="${px(i)-18}" y="${py(price*100)+17}">B?</text></g>`)
      }
      svg.insertAdjacentHTML('beforeend',lines.join(''))
      function tech(i){
        const a=c.slice(Math.max(0,i-19),i+1),mid=avg(a),sd=Math.sqrt(avg(a.map(v=>(v-mid)**2)))
        const delta=c.slice(Math.max(1,i-13),i+1).map((v,j)=>v-c[Math.max(0,i-14)+j])
        const sum=delta.reduce((s,v)=>s+Math.abs(v),0)
        const rsi=sum&&i>=14?100*delta.reduce((s,v)=>s+Math.max(v,0),0)/sum:null
        const f=v=>v==null?'—':v.toFixed(2)
        $('nightTech').textContent=[5,10,20,60].map(n=>'MA'+n+' '+f(ma(i,n))).join('　')+'　成交量 '+num(bars[i][6],0)+' 股　RSI14（简单） '+f(rsi)+'　DIF '+f(dif[i])+'　DEA '+f(dea[i])+'　MACD '+f(2*(dif[i]-dea[i]))+'　BOLL20 '+(i<19?'—':[mid+2*sd,mid,mid-2*sd].map(f).join(' / '))
      }
      const click=plot.onclick
      plot.onclick=e=>{click(e);const rect=svg.getBoundingClientRect();tech(Math.min(c.length-1,Math.max(0,Math.floor(((e.clientX-rect.left)*1200/rect.width-60)*c.length/1110))))}
      tech(c.length-1)
    }
    $('nightMarks').textContent=marks.slice(-6).map(r=>r[0]+' '+r[1]+' '+r[3]+' '+r[4]+' × '+r[5]+' · '+r[6]).join('　')
    const views=$('nightTools').querySelectorAll('button')
    views.forEach((b,j)=>b.onclick=()=>{
      views.forEach(v=>v.classList.toggle('active',v===b))
      if(j===2)nightLine(x,d,marks)
      else draw(j===1)
    })
    views[x.line.length&&!orders.some(r=>r[2]===k)?2:0].click()
  }catch(e){if(el.open)$('nightTools').textContent='缺少本地行情或读取失败 · '+e.message}
}


function nightLine(x,d,marks){
  const a=x.line,plot=$('mPlot')
  if(!a.length){plot.textContent='分时数据不足';$('mQuote').textContent=$('nightTech').textContent='';return}
  const prices=a.flatMap(b=>[b[1],b[2]])
  const lo=Math.min(...prices),hi=Math.max(...prices),maxV=Math.max(1,...a.map(b=>b[3]))
  const axis=t=>Number(t.slice(0,2))*60+Number(t.slice(2))-570-(t>='1300'?90:0)
  const px=t=>65+axis(t)*4.5,py=v=>240-210*(v-lo)/(hi-lo||1)
  const s=['<svg viewBox="0 0 1200 370" width="100%" fill="#a7bfd3" font-size="15">']
  for(let i=0;i<=4;i++){
    const y=30+52.5*i
    s.push(`<path d="M65 ${y}H1145" stroke="#294058"/><text x="4" y="${y+4}">${(hi-i*(hi-lo)/4).toFixed(2)}</text>`)
  }
  for(const [j,t] of ['09:30','10:30','11:30 / 13:00','14:00','15:00'].entries()){
    const u=65+j*270
    s.push(`<path d="M${u} 30V334" stroke="#294058"/><text text-anchor="middle" x="${u}" y="358">${t}</text>`)
  }
  for(const j of [1,2])s.push(`<polyline fill="none" stroke="${j===1?'#60d7ed':'#ffbf61'}" stroke-width="2.5" points="${a.map(b=>px(b[0])+','+py(b[j])).join(' ')}"/>`)
  a.forEach(([t,p,,v],i)=>s.push(`<path d="M${px(t)} 334v-${76*v/maxV}" stroke-width="${x.detail?3:12}" stroke="${p>=(a[i-1]?.[1]??p)?'#ff7185':'#40dcad'}"/>`))
  for(const [t,p,label] of [...x.tips.map(b=>[...b,'B?']),...marks.filter(b=>b[0]===d).map(b=>[b[1],b[4],b[3]])]){
    const y=Math.max(25,Math.min(240,py(p)))
    s.push(`<circle cx="${px(t)}" cy="${y}" r="5" fill="#fff"/><text x="${px(t)-10}" y="${y-9}" fill="#fff">${label}</text>`)
  }
  plot.innerHTML=s.join('')+'<path id="nightCursor" stroke="#acbbcd" stroke-dasharray="4 4"/></svg>'
  function point(b){
    $('nightCursor').setAttribute('d','M'+px(b[0])+' 18V334')
    $('mQuote').textContent=b[0].slice(0,2)+':'+b[0].slice(2)+'　现价 '+num(b[1])+'　均价 '+num(b[2])+'　该时段成交 '+num(b[3]/10000)+' 万股'
  }
  plot.onclick=e=>{
    const r=plot.firstChild.getBoundingClientRect(),u=1200*(e.clientX-r.left)/r.width
    point(a.reduce((b,c)=>Math.abs(px(c[0])-u)<Math.abs(px(b[0])-u)?c:b))
  }
  point(a.at(-1))
  $('nightTech').textContent=(x.detail?'腾讯逐分钟 · 首笔含集合竞价':'五分钟采样 · 非逐分钟')+'　蓝线 价格　黄线 累计成交均价　下方 成交量　'+(x.tips.length?'B? '+x.tips[0][0]+' · '+x.tips[0][1]+' 元':'无回踩确认点')
}


async function nightExits(box){
  try{
    const models=await (await fetch('/night/exits')).json()
    if(!models||!box.isConnected)return
    const summary=Object.entries(models).map(([name,m])=>[name,m.total.ret+'%',m.total.dd+'%',m.total.sells,m.recent.ret+'%',m.recent.dd+'%',m.loss])
    box.innerHTML=`<h3>早盘亏损审计与尾盘建仓　<select aria-label="退出实验" id="nightExitMode"></select></h3>
      <p>使用上一交易日晚选原序前三，早十于 09:40、尾盘于 14:40 复核，下一柱模拟。定时在次日 09:45 后卖，开盘在 09:35 后卖。竞价代理用首柱开价及该柱成交量约束，不能证明竞价成交。续持要求高于昨收及累计均价，最迟午后首柱尝试卖出。</p>
      ${grid('实验 区间收益 最大回撤 完成笔数 2024起收益 同期回撤 亏损笔数',summary)}
      <p>滚动账户从 2024 年开始。每年用前两年净收益减回撤选退出规则，排除竞价代理。不同退出时点会影响资金占用和后续可买机会。</p>
      <div id="nightLoss"></div>`
    const select=box.querySelector('select'),detail=box.querySelector('#nightLoss')
    for(const name of Object.keys(models))select.add(new Option(name,name))
    select.onchange=()=>{
      const m=models[select.value]
      const stage=m.parts.map(n=>num(n/10000))
      detail.innerHTML=`<h3>${esc(select.value)} · 亏损分解</h3>
      <p>${m.loss} 笔亏损中 ${m.complete} 笔可拆分。仅统计亏损样本，各段按金额加总，正数代表该段回升。缺开盘或延迟至另一日卖出的记录不参与拆分。</p>
      ${grid('买入至收盘（万元） 隔夜跳空 开盘至卖出 合计',[stage])}
      <p>${Object.entries(m.folds).map(([y,s])=>y+' → '+s).join('　')}</p>
      ${grid('年度 收益 回撤 卖出 胜率',Object.entries(m.annual).map(([y,a])=>[y,a.ret+'%',a.dd+'%',a.sells,a.win==null?'—':a.win+'%']))}
      <details><summary>逐笔归因 · 按亏损额排序，点击代码查看 K 线</summary>
      ${grid('入场日 股票 入场至收盘 隔夜 开盘后 净损益 卖出日',[...m.trades].sort((a,b)=>a.net-b.net).map(t=>[t.entry,'<button data-order="'+t.end+'|'+t.k+'">'+t.k+'</button>',t.intra,t.exit==null?'—':t.gap,t.exit??'—',t.net,t.end]))}</details>
      <details><summary>全部买卖节点</summary>${nightOrders([...m.events].reverse())}</details>`
    }
    box.onclick=e=>{
      e.stopPropagation()
      const target=e.target.closest('[data-order]')
      if(!target)return
      const [d,k]=target.dataset.order.split('|')
      nightChart(k,d,models[select.value].events)
    }
    select.onchange()
  }catch{box.textContent='退出实验加载失败，请刷新。'}
}
