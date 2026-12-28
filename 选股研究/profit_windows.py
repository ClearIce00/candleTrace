"""季度独立起算与单日贡献核验，使用相同交易逻辑，不继承前段仓位。"""
import focus_lab as lab
from research import Rows,simulate,np,save,m,corp,load,CASH,days
from versions import configs,layers

def run():
    lab.factors_by_day=lab.factors()
    out=[]
    for s in ('S7','S8','G'):
        for v in ('base','regime',*layers):
            seq=lab.sequence(s,v)
            a=load('独立实验',s+'-'+v)['accounts'][s]
            nav=np.array([CASH]+[r[2] for r in a['curve']])
            daily=nav[1:]/nav[:-1]
            best=int(daily.argmax())
            row=[s,v,days[best],100*(daily[best]-1),100*(np.delete(daily,best).prod()-1)]
            start=0
            for end in ('2026-03-31','2026-06-30','2026-09-30',days[-1]):
                stop=sum(d<=end for d in days)
                sub=seq[start:stop+1]
                assert sub[1][0]==days[start] and sub[-1][0]==days[stop-1]
                stats=simulate(s,sub,[],Rows(),Rows(),markets=m,actions=corp,config=configs.get(v))
                row.append(stats[2])
                start=stop
            assert start==len(days)
            print(row,flush=True)
            out.append(row)
    save('独立起算','账户 版本 最佳日 当日收益 去最佳日 第一段 第二段 第三段 第四段',out)
if __name__=='__main__':run()
