# Regime Lab · 数据修订与回测偏差

[![Tests](https://github.com/jinxiu0705g/regime-lab/actions/workflows/tests.yml/badge.svg)](https://github.com/jinxiu0705g/regime-lab/actions/workflows/tests.yml) · [逐期审计表](output/vintages.csv) · [真实数据实验](vintages.py) · [Apache 2.0](LICENSE)

**如果决策日期和观测月份都不变，只换成后来修订的失业率，历史仓位会改变几次？** 2022 年 1 月至 2024 年 12 月的 36 个月末快照形成 35 个持有区间。16 期的三个月失业率变化值发生修订，其中 **6 期改变了目标仓位**。

![原始版本与后续修订版的仓位对照，底色标出六处差异](output/revisions.svg)

```bash
python -m unittest discover
python vintages.py --fetch
python revision_chart.py
```

Python 3.11+，仅用标准库。首次运行下载 37 份失业率快照和 1 份汇率序列，之后可以离线重跑。输入按日期和值计算摘要，与 [sources.json](sources.json) 校验。数据源变化时先审查差异，确认更新研究版本后才使用 `--record-manifest`。

## 真实数据实验

每个自然月末，从当日 [ALFRED 失业率快照](https://alfred.stlouisfed.org/series?seid=UNRATE) 找到最新已发布的观测月，取该月与三个月前的失业率之差。若差为正、零、负，欧元目标仓位依次为 25%、50%、75%。该规则只用于把修订映射到可观察的交易差异。

| 取数方式 | 期末净值 | 检验目的 |
| --- | ---: | --- |
| 当时可见的失业率 | 0.930580 | 每期严格使用该月末快照 |
| 2025-12-30 快照回填 | 0.932475 | 保留两个观测月份，只替换数值，故意引入未来修订 |
| 每期固定 50% | 0.956871 | 对照同一条汇率路径 |

月末后首个有报价的交易日调仓，持有至下一月末后首个报价。使用美联储 [DEXUSEU 美元兑每欧元报价](https://fred.stlouisfed.org/series/DEXUSEU)，美元现金利息、欧元利息均设为零。初始净值 1，单边费用 10 个基点。两组动态路径共用汇率、日期和[调仓成本计算](backtest.py)。表中的差异反映这条规则对修订的敏感度，不能据此推断超额收益。

**复核示例**　打开 [CSV](output/vintages.csv)，定位 2022-07-31、2022-09-30、2023-05-31、2023-06-30、2023-12-31 和 2024-01-31。对照 `observed`、`comparison` 和两列权重。快照是月末可见版本，可能已含更早的修订。外汇序列使用事后下载的统一价格路径，未建模报价修订、真实成交滑点和利差。

数据出处为美国劳工统计局经圣路易斯联储 [ALFRED](https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=UNRATE&vintage_date=2022-07-31) 发布的 UNRATE，以及美联储理事会经 [FRED](https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXUSEU&cosd=2022-01-01&coed=2025-02-28) 发布的 DEXUSEU。原始快照不随仓库分发。

## 合成数据对照

**一条宏观信号究竟在哪一期能用？** 这个小型回测把观测期和可交易期分开记录。改变发布时间，就能看出一条漂亮的净值曲线里可能藏着多少前视偏差。

![同一组合成数据下，按发布时间回测、固定仓位以及故意提前取数的净值曲线。橙色虚线含未来信息。](output/nav.svg)

仅使用 Python 标准库与合成数据。数据生成器刻意让当期收益和当期宏观变量相关，以便暴露时间错误。图中所有数值仅用于检查回测逻辑，不代表真实资产表现。

### 复现实验

Python 3.10+，无外部数据、账户或 API。

```bash
python -m unittest -v
python experiment.py
python experiment.py --delay 0 --out output/instant
python experiment.py --bps 0 --out output/frictionless
```

默认 120 期，随机种子为 7，延迟两期，单边费率为 10 个基点。初始净值为 1，持有一只虚构风险资产和零收益现金。

| 取数方式 | 期末净值 | 最大回撤 | 使用未发布数据的期数 |
| --- | ---: | ---: | ---: |
| 按发布时间 asof | 1.2783 | −18.22% | 0 |
| 每期调回 45% 的固定仓位 | 1.1072 | −21.25% | 0 |
| 故意提前取数 leaky | 1.7565 | −18.26% | 120 |

**如何判断差距来自时间处理？** 把延迟设成 0，asof 与 leaky 的整条路径都相同。再把第 20 期观测值的增长方向反转，按发布时间计算的前 22 行不变。两个检查都在 [测试](test_backtest.py) 中。去掉交易成本后，默认延迟下 asof 的期末净值为 1.3047。

### 逐期核对

[回测引擎](backtest.py) · [导出逻辑](experiment.py)

1. 每期开盘，释放 `available <= period` 的观测，按经济观测期保留其中最新的一条。早期资料晚到时不能覆盖更新的观测。尚无信号则持有现金。
2. 用增长和通胀两个合成变量的正负划分四个模拟状态。复苏、过热、滞胀、衰退各对应 85%、55%、20%、15% 的目标权重。零按非负处理，参数固定。
3. 设交易前风险资产占比为 `w`、目标为 `a`、费率为 `c`。求解 `w + x = a × (1 − c × |x|)`，其中 `x` 为相对调仓前净值的带符号成交额。扣费后计算当期收益，并把漂移后的权重带入下一期。
4. `output/asof.csv` 和 `output/leaky.csv` 每行都记录观测期、可用期、目标权重、成交比例、费用、净值和回撤。检查 `available > period` 即可定位提前取数。

合成实验范围限定为单资产、离散期、每期一次发布，支持发布乱序。未模拟数据修订、冲击成本、停牌和订单簿。
