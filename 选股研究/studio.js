// 统一入口只读取历史档案，模拟账本沿用原独立服务。
const studioPages=['总览','策略中心','回测中心','逐笔复盘','策略诊断']
const sections=[
  ['总览'],['策略中心','选股研究','综合 G'],['回测中心','三股对照','策略对比','参数实验'],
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
          locate(Math.max(0,ns.findIndex(n=>n[0]===studyDay&&n[3]==='买')))
          studyDay=''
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
