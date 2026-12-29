"""生命周期研究，仅离线运行，所有变体相对同一早退基线。"""
from core_run import ROOT,part,execute

DEST=ROOT/'生命周期'
OPTIONS={
    'Base':({},'早退基线，保留原仓位及退出。'),
    'Entry':({'edge_entry':True},'首次信号柱个股涨幅须超过同期行业涨幅，缺值放弃。'),
    'Probe':({'first_fraction':.3},'S7 首笔由计划仓位的50%降为30%，不改变加仓。'),
    'Pyramid':({'ladder':True},'S7 首次加仓最多目标的25%，后续交易日再次上穿五日线且浮盈至少3%才补余仓。'),
    'Failure':({'gap_wait':'高开','gap_strength':True},'S7 首日趋势或承接失败，次日平高开且开盘柱开价高于成本93%时最多等三柱，后续须守住开盘和均价。'),
    'Runner':({'hold':'relative'},'止盈或到期时，盈利且强于均价和五日线、五日线高于二十日线、跑赢非负行业时续持，最多延长5个交易日。'),
    'Protect':({'guard_profit':True},'五分钟收盘峰值浮盈达5%保护成本，达10%保护一半峰值利润，保留原退出。'),
    'Partial':({'slice_profit':True},'首次达到目标涨幅一半且可卖时卖约一半，余仓按原规则。')
}
PLANS={'S78':{k:dict(fragile=True,**v) for k,(v,_) in OPTIONS.items()}}


def run(a,b,prior,data=None):
    part(a,b,prior,data,plans=PLANS,folder=DEST)


def report(end):
    from life_report import build
    build(end)


if __name__=='__main__':
    execute('life.py',report,run)
