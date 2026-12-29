"""固定成对实验，保留同条件对照，不写模拟账本。"""
from core_run import ROOT,part,execute
from life import OPTIONS

DEST=ROOT/'入场交叉'
FACTORS={
    'Base':({},'原始早退。'),
    'Double':({'transfer':'双柱'},'S7 趋势破坏或首三柱失效需紧邻前一柱有量且也低于对应参考线，分别为二十日线的98%和100%。'),
    'Confirm':({'confirm15':True},'S7 开仓起连续三根有量五分钟柱，第三柱收价高于成本才允许后续隔日上穿五日线加仓。'),
    'Add15':({'add15':True},'S7 开仓起连续三柱有量且末价高于成本和当日均价时，下一柱尝试补至目标，关闭后续普通加仓。'),
    'Open':({'open_loss':True},'次日首柱有量且开价低于除权调整成本时，首柱结束排卖，最早第二柱开盘退出，已有退出优先。'),
    'Budget':({'allocation':20},'单股目标20%，总预算100%，最多三股。'),
    'Dynamic':({'allocation':20,'reduce':True,'recover':True},'单股目标20%，前收权益回撤达2.5%降至15%，达5%降至10%，回升按同阈值恢复，仅影响新单。'),
    'Pyramid':OPTIONS['Pyramid'],
    'Runner':OPTIONS['Runner'],
}
PLANS={'S78':{prefix+k:dict(fragile=True,edge_entry=bool(prefix),**cfg)
              for prefix in ('','Entry') for k,(cfg,_) in FACTORS.items()}}


def note(name):
    key=name[4:]
    prefix=OPTIONS['Entry'][1] if key.startswith('Entry') else ''
    return prefix+FACTORS[key.removeprefix('Entry')][1]


def run(a,b,prior,data=None):
    part(a,b,prior,data,plans=PLANS,folder=DEST)


def report(end):
    from life_report import build
    build(end)


if __name__=='__main__':
    execute('edge.py',report,run)
