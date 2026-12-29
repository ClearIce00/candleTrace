// 用独立样本检验名单暂退、恢复和同股去重，运行 node check_points.js。
const assert=require('node:assert/strict')
const vm=require('node:vm')
const fs=require('node:fs')
const context={esc:String,grid:()=>''}
vm.runInNewContext(fs.readFileSync(__dirname+'/live.js','utf8'),context)
const rows={}
for(let i=0;i<21;i++)rows['k'+i]=[{}, {ret:100-i,dd:2,count:12}]
const caps={periods:{'全期':rows}}
const first=m=>context.shortlist(caps,rows,{k0:m})
assert.equal(first().length,20)
assert.equal(first({n:19,ret:-6})[0],'k0')
assert(!first({n:20,ret:-6}).includes('k0'))
assert(first({n:20,score:62,dd:3,ret:2}).includes('k0'))
assert(!first({n:20,score:39}).includes('k0'))
assert(first({n:20,ret:-6,alerts:['行情缺口']}).includes('k0'))
const signals=[[2,'甲','000001','买'],[2,'乙','000001','买'],[2,'丙','000001','卖'],[3,'甲','000001','买']]
const merged=context.mergePoints(signals,signals.map(()=>Array(9).fill('示例')))
assert.equal(merged.length,3)
assert.match(merged[0][2],/2 个账户/)
console.log('重点名单、恢复和去重检查通过')
