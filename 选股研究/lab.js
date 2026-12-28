let schema=null,labBusy=false,labResult=null,baseData=null
function versionList(){
  try{return JSON.parse(localStorage.getItem('researchVersions')||'[]')}catch{return []}
}
async function lab(box){
  if(!data.annual){box.innerHTML='<section><p>参数实验使用年度历史样本，请切换数据集。</p></section>';return}
  if(!schema)schema=await (await fetch('/schema')).json()
  if(page!=='参数实验')return
  const s=strategy,defs=schema.defaults[s],keys=Object.keys(schema.ranges)
  const fields=keys.map((key,i)=>'<label>'+schema.labels[i]+'<input type="number" id="p_'+key+'" min="'+schema.ranges[key][0]+'" max="'+schema.ranges[key][1]+'" step="'+(['top','ttl'].includes(key)?1:'any')+'" required></label>').join('')
  const opts='<option value="">不扫描</option>'+keys.map((key,i)=>'<option value="'+key+'">'+schema.labels[i]+'</option>').join('')
  box.innerHTML='<section><form id="form"><h3>'+s+'　'+names[s]+'　<small>参数来源 · 项目量化推导，修改仅用于实验</small><span class="space"></span><button type="button" id="restore">恢复初始值</button></h3>'+
    '<div class="row filters">参数路线<select id="route">'+Object.keys(defs).map(k=>'<option>'+k+'</option>').join('')+'</select><select id="versions"></select><button type="button" id="saveV">保存版本</button><button type="button" id="readV">载入版本</button></div>'+
    '<div id="inputs">'+fields+'</div><p>排名 0 表示不限，题材 −100 表示不额外过滤。'+(s==='G'?'G 的仓位与风险上限适用全账户，止损、止盈、回撤跟踪与期限只覆盖选中的子路线。':s==='S5'?'单股、总仓、风险及退出参数只覆盖所选高低位路线。':'')+'滞后一天的选股结果与基准相同。</p>'+
    '<div class="row filters">'+[1,2].map(i=>'扫描轴 '+i+' <select id="axis'+i+'">'+opts+'</select><input id="values'+i+'" placeholder="例如 3,5,7" size="14">').join('')+'<button id="execute" class="active">运行实验</button></div></form><p id="message"></p></section><div id="results"></div>'
  function set(route,p){
    $('route').value=route
    keys.forEach(k=>$('p_'+k).value=p[k])
  }
  function reset(){
    set($('route').value,defs[$('route').value])
    for(const i of [1,2]){$('axis'+i).value='';$('values'+i).value=''}
  }
  if(s==='G')$('route').value='S7'
  $('route').onchange=$('restore').onclick=reset
  reset()
  function versions(){
    $('versions').innerHTML='<option value="">本机参数版本</option>'+versionList().map((v,i)=>v.strategy===s?'<option value="'+i+'">'+esc(v.label)+'</option>':'').join('')
  }
  versions()
  function config(){
    const scan={}
    for(const i of [1,2]){
      const key=$('axis'+i).value
      if(!key)continue
      if(scan[key])throw Error('请选择两个不同参数')
      const values=$('values'+i).value.trim().split(/[,，\s]+/)
      if(values.some(v=>!v||!Number.isFinite(Number(v))))throw Error('请填写有效的扫描数值')
      scan[key]=[...new Set(values.map(Number))]
    }
    return {strategy:s,route:$('route').value,params:Object.fromEntries(keys.map(k=>[k,Number($('p_'+k).value)])),scan}
  }
  $('saveV').onclick=()=>{
    if(!$('form').reportValidity())return
    try{
      const c=config(),v=versionList()
      v.unshift({...c,label:s+' / '+c.route+' · '+new Date().toLocaleString()})
      localStorage.setItem('researchVersions',JSON.stringify(v))
      versions();$('versions').value='0';$('message').textContent='已保存到当前浏览器'
    }catch(e){$('message').textContent=e.message}
  }
  $('readV').onclick=()=>{
    const c=versionList()[$('versions').value]
    if(!c||c.strategy!==s)return
    reset();set(c.route,c.params)
    Object.entries(c.scan).forEach(([k,v],i)=>{$('axis'+(i+1)).value=k;$('values'+(i+1)).value=v.join(',')})
    $('message').textContent='已载入 '+c.label
  }
  $('execute').disabled=labBusy
  $('form').onsubmit=async ev=>{
    ev.preventDefault()
    if(labBusy)return
    const msg=$('message')
    try{
      const c=config()
      labBusy=true;$('execute').disabled=true
      msg.textContent='计算中 · 基准结果保留，首次读取分钟数据需要几秒'
      const res=await fetch('/experiment',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(c)})
      if(!res.ok)throw Error('本地服务无法处理此次请求')
      const out=await res.json()
      if(out.error)throw Error(out.error)
      labResult=out
      msg.textContent='实验完成'
      if(page==='参数实验'&&strategy===s)displayLab(out)
    }catch(e){msg.textContent=e.message}
    finally{labBusy=false;if($('execute'))$('execute').disabled=false}
  }
  if(labResult?.request.strategy===s)displayLab(labResult)
  const previous=await (await fetch('/studies')).json()
  if(!previous.length||strategy!==s||page!=='参数实验')return
  box.insertAdjacentHTML('beforeend','<section><h3>已完成的九策略时间检验 <small>单路线止损 3%、5%、7% · 点击策略载入相同扫描</small></h3><p>2025-12-26 至 2026-08-04 训练，2026-08-05 至 12-25 检验。检验期零成交不代表策略有效。每轮滚动检验从空仓开始。</p>'+grid('账户 路线 止损 检验收益 回撤 成交笔数 滑点0.4% 滚动1 滚动2 滚动3 滚动4',previous.map(([k,r,id,stop,ret,dd,n,stress,...wins])=>['<button class="accent" data-experiment="'+esc(k)+'">'+esc(k)+'</button>',esc(r),num(+stop)+'%',+n?pct(+ret):'无成交',num(+dd)+'%',+n,pct(+stress),...wins.map(x=>pct(+x))]))+'</section>')
  box.querySelectorAll('[data-experiment]').forEach(b=>b.onclick=()=>{
    const target=b.dataset.experiment
    if(!Object.hasOwn(names,target))return
    select(target)
    $('axis1').value='stop'
    $('values1').value='3,5,7'
    $('message').textContent='已载入该组实验配置，点击运行实验查看详细结果。'
    $('form').scrollIntoView()
  })
}
function displayLab(out){
  const {id,train,cases,best,valid,stress,windows,request,account}=out
  const metrics=t=>[t.begin+' — '+t.end,t.trades,pct(t.ret),num(t.dd)+'%',t.open]
  const head='区间 成交笔数 收益率 最大回撤 未平仓'
  const option=i=>i==null?'固定值':'方案 '+(i+1)
  const show=p=>Object.keys(request.scan).map(k=>schema.labels[Object.keys(schema.ranges).indexOf(k)]+' '+p[k]).join('，')||'单组固定参数'
  $('results').innerHTML='<section><h3>实验 '+id+' · '+request.strategy+' / '+request.route+' <span class="space"></span><button id="inspectRun" class="active">查看实验交易节点</button></h3>'+
    '<p>前 60% 交易日训练，仅从至少 10 笔成交的方案按收益减回撤择优。没有合格方案时保留输入值。末段从空仓独立检验，不用检验结果重选参数。重复查看同一检验期会降低独立性。</p>'+
    grid('方案 参数 '+head,train.map((t,i)=>[option(i)+(i===best?' ✓':''),show(cases[i]),...metrics(t)]))+
    '<h3>时间外检验 · '+option(best)+'　<small>全年重算 '+pct(account.stats[2])+'　与检验期分开展示</small></h3>'+
    grid('固定参数 '+head,[[show(out.chosen),...metrics(valid)]])+
    '<h3>检验期滑点压力</h3>'+grid('单边滑点 '+head,stress.map(t=>[t.slip+'%',...metrics(t.result)]))+
    '<h3>滚动检验　<small>每轮训练80日，向前检验40日，独立空仓起步</small></h3>'+grid('训练选择 '+head,windows.map(t=>[option(t.index),...metrics(t.result)]))+'</section>'
  $('inspectRun').onclick=()=>{
    const source=baseData||data
    baseData=source
    data={...source,accounts:{...source.accounts,[request.strategy]:account},rules:out.rules,slip:out.slip,experiment:request.strategy}
    $('scope').innerHTML='<b>实验 '+id+'　'+request.strategy+' / '+request.route+'　年度行业样本，仅此账户替换为实验结果</b>　<button id="backBase">恢复年度基准</button>'
    $('backBase').onclick=()=>run()
    view('交易复盘')
    code=null
    select(request.strategy)
  }
}

