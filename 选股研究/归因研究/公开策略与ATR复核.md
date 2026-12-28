# 公开策略筛选与 G 退出复核

2026-12-27。优先选择可以读到规则和成本配置的项目。更新日期是 PyPI 包发布时间，GitHub 接口证书校验失败，未核实最后提交。下列研究与仓库均未在本机完整复现，不能把作者表现计入 G 收益。

## 优先级与实现边界

1. [VeighNa CTA 示例源码](https://github.com/vnpy/vnpy_ctastrategy/blob/main/vnpy_ctastrategy/strategies/atr_rsi_strategy.py) · [MIT](https://github.com/vnpy/vnpy_ctastrategy) · [1.5.1，2026-12-21](https://pypi.org/project/vnpy-ctastrategy/1.5.1/)。示例以 ATR 超过自身均线筛选波动状态，结合 RSI 决定方向。多头退出使用持仓最高价回落 0.8%。可借鉴将入场波动与退出分开验证。股票需关闭做空，单独配置费率、滑点和隔日卖出约束。直接套用盘中百分比可能加剧早退。
2. [微软 Qlib 的沪深300实验配置](https://github.com/microsoft/qlib/blob/main/examples/benchmarks/DoubleEnsemble/workflow_config_doubleensemble_Alpha360.yaml) · [MIT](https://github.com/microsoft/qlib) · [0.9.7，2025-08-15](https://pypi.org/project/pyqlib/0.9.7/)。TopkDropout 持仓目标 50，每轮替换参数 5，开平费率 0.05% 和 0.15%。可研究换手缓冲，保留 G 硬止损。依赖历史成分和训练特征，按日期分割训练验证。G 有候选的日子少，不能照搬持股数或把历史沪深300样本外推到全市场。
3. [聚宽单因子分析](https://github.com/JoinQuant/jqfactor_analyzer) · [MIT](https://github.com/JoinQuant/jqfactor_analyzer/blob/master/LICENSE) · [1.1.0，2025-01-13](https://pypi.org/project/jqfactor-analyzer/1.1.0/)。用于检查行业相对强度、分组收益和信息系数衰减。只作诊断，因子收益没有模拟涨跌停排队与最低佣金，仍需原撮合器复核。行业资料缺失时应报告覆盖率。
4. [Daniel 与 Moskowitz 的动量崩溃研究](https://www.nber.org/papers/w20439)指出大跌、高波动后的反弹可能伴随动量亏损。可预先区分持续下跌和下跌后的反弹，检查弱股退出是否集中在反弹之前。原研究多空结构与 A 股多头账户不同。
5. [AQR 的长期趋势研究](https://www.aqr.com/insights/research/journal-article/a-century-of-evidence-on-trend-following-investing)提供跨市场、跨周期验证的参考。趋势时间尺度要与持仓匹配，历史跨资产收益不能移植到 A 股五分钟信号。

## 本机独立核验

[同一买点的26笔退出](ATR同买点归因.csv)使用 2025-12-26 至 2026-12-25 的实际行情模拟。匹配证券、首次成交日与五分钟柱，排除跨除权交易。ATR 触发的 26 笔中仅 6 笔卖价优于基准，平均变化 −3.25%，中位数 −2.34%。16 笔在基准中由目标止盈退出。触发时三倍 ATR 占收盘峰值的中位数为 2.30%，单向止盈线可能更紧。五分钟波动与跨日持仓的时间尺度错配是待检验的解释。配对均值未按资金加权，不能直接解释 10.77 个百分点的账户收益差。应分别隔离提前触发与延迟原止盈的影响，暂不修改默认规则。
