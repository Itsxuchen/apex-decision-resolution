# 从 criterion accuracy 到 decision resolution

## Mercor APEX Fellowship 项目完整技术报告

**版本：2026-09-03**  
**证据范围：公开数据、公开 APEX 统计、本地可复现分析；不包含未公开 Mercor expert labels**

## 执行摘要

这个项目最终要解决的不是“LLM judge 准不准”，而是一个更接近 Mercor 实际决策的问题：

> **当 benchmark 用 criterion-level LLM judging、task-level aggregation 和 close-model ranking 时，现有证据能否支持一个错误率受控的模型决策；如果不能，需要购买哪些 whole-task expert audits，花多少实测专家时间，才能把结果判为 A 更好、B 更好、实际等效，或仍未分辨？**

公开研究已经完成了问题发现、识别审计、方法筛选和推断工具验证四个环节：

1. 四个完整 RuVerBench judge×domain runs 共 4,916 条 criterion judgments 显示，task verdict
   disagreement 为 3.52%–19.52%，且 Mean Criteria 与 Pass@1 对同一批错误给出不同 score distortion。
2. Fréchet–Hoeffding 结果和 APEX released margins 的联合 LP 显示：criterion-level 边缘错误率一般不能
   识别 conjunction task score。主 sensitivity specification 下，8/8 模型的 correction sign 未识别，
   7 个相邻排序中 6 个未识别。这不是排名反转证据，而是 released aggregates 的识别边界。
3. 严格 calibration→freeze→held-out 的审计回放没有找到跨两个相邻预算都稳定胜过 human SRS 的方法。
   覆盖率匹配后，仅 DR Qwen 的 20% budget 保留 24.6% 单点 width reduction；不能声称 Mercor 已可省钱。
4. JudgmentBench 证明 paired covariance 可以显著提高精度，但 strict human gap 为 −0.72 pp，位于
   ±1 pp illustrative equivalence band 内。97% 以上 unresolved 是安全弃权，不是错误排序；同时它也
   不是正确完成等效判定。
5. 一个 exact paired finite-population interval 在声明的 SRS 设计下可提供错误率保证；候选 PPI/HT
   方法的 93%–97% Monte Carlo coverage 只是一项 empirical gate，不能冒充 exact guarantee。

所以 public-method 侧已经闭环。下一步不是继续堆模拟，而是由 Mercor 数据验证两个公开数据无法回答的
问题：重新抽取 expert panel 会不会改变决策，以及哪种审计设计能以最低的**实测 expert minutes**得到
有效的非-unresolved 决策。

### 数据与执行账本

| 阶段 | 范围 | 状态与用途 | 费用/边界 |
|---|---|---|---|
| RuVerBench release pin | 494 tasks / 2,458 criteria；DR 284/1,615，AC 210/843 | gold alignment、prompt inventory、data contracts 完成 | `data/raw/` 保持只读 |
| GPT-5.4 synchronous fast lane | 19 complete tasks / 90 criteria | 只用于 parser、truncation 与成本预检 | $3.469；非正式结果 |
| frozen OpenAI formal sample | 74 DR + 50 AC tasks / 595 criteria | 四个 shards 在 validation 前失败，0 requests、0 usage；不得当作实验结果 | $58.83 只是未执行的 conservative ceiling |
| full DeepResearch cross-provider | Gemini 3.1 Pro 与 Qwen-plus 各 284 tasks / 1,615 criteria | 六个 shards 全部完成、strict parse 1,615/1,615 | provider-reported Batch usage $20.90 |
| four complete populations | DR Gemini、DR Qwen-plus、AC Qwen-plus、AC DeepSeek v4-pro | 4,916 criterion judgments，构成 aggregation/audit analysis 主数据 | gold 是 released reference，不是 expert consensus |
| APEX public application | 480-task published margins、judge confusion counts、`k` pins | joint LP/partial-ID；不接触私有 trajectories | 只能推识别边界，不能重排榜单 |
| JudgmentBench | 30 legal tasks、513 complete blocks、每 source 1,539 annotations | paired/aggregation/exact-decision stress test | constructed quality arms；非 named solvers |

OpenAI formal sample 的失败属于 infrastructure history，不是 statistical evidence。后续所有 headline
empirical claims 只来自完整且 strict-parse 通过的 populations；历史 fast-lane 数字不与 Batch 数字混合。

![Identification to resolution](../figures/identification_to_resolution.png)

**图 1. 项目的因果次序。** 先问 score 是否由现有信息识别，再问 probability audit 是否使其可估，
然后验证 interval，最后才把 interval 映射为业务决策。 acquisition optimization 不能先于 resolution。

## 1. 最终研究对象是什么

### 1.1 评测管线

对 model `m`、task `t`、run `s`、criterion `j`，自动 judge 给出
`\hat Y_mtsj ∈ {0,1}`。两个常见聚合目标是：

\[
\widehat{MC}_{mts}=\frac{1}{k_t}\sum_{j=1}^{k_t}\widehat Y_{mtsj},
\qquad
\widehat Z_{mts}=\prod_{j=1}^{k_t}\widehat Y_{mtsj}.
\]

`Mean Criteria` 问“平均完成了多少 requirements”；conjunctive `Pass@1` 问“是否全部完成”。前者是线性
平均，后者是乘积。两者不是同一个 score 的两种展示，而是两个不同 estimands。

两模型真正的 decision unit 是同一个 task 上的 paired contribution：

\[
D_t=Z_{At}-Z_{Bt},\qquad \Delta=N^{-1}\sum_t D_t.
\]

如果同一 task 的两条 model outputs 被分开抽样或分开做区间，就丢失了能提高精度的 covariance，也会让
audit unit 与最终决策不一致。

### 1.2 四态而不是强制排名

给定在结果前固定的 practical margin `δ0>0` 和 confidence set `C=[LΔ,UΔ]`：

\[
d(C)=
\begin{cases}
A\text{ better}, & L_\Delta>\delta_0;\\
B\text{ better}, & U_\Delta<-\delta_0;\\
\text{equivalent}, & C\subseteq[-\delta_0,\delta_0];\\
\text{unresolved}, & \text{otherwise.}
\end{cases}
\]

这里 unresolved 不是失败后的模糊措辞，而是正式输出。它防止 benchmark 在证据不够时强制制造排序。
但 unresolved 也不自动等于成功：当真值位于 equivalence band 内时，目标是正确判为 equivalent；
unresolved 只是 safe abstention。

### 1.3 这套 rule 到底保证什么

如果 `C` 在注册的 sampling design 下 uniformly 满足
`P(Δ∈C)≥1−α`，任何错误的非-unresolved decision 都意味着 `Δ∉C`，因此：

\[
P\{\text{any wrong resolved decision}\}\leq\alpha.
\]

具体包括：

- 当 `Δ≤δ0` 时错误宣布 A better 的概率不超过 `α`；
- 当 `Δ≥−δ0` 时错误宣布 B better 的概率不超过 `α`；
- 当 `|Δ|>δ0` 时错误宣布 equivalent 的概率不超过 `α`。

用同一个 two-sided 95% interval 做 equivalence inclusion，比传统 5% TOST 更保守；这是为了让四个输出
共享一个简单的统一错误事件，而不是声称该 rule 的 equivalence power 最优。TOST 的经典来源是
[Schuirmann (1987)](https://pubmed.ncbi.nlm.nih.gov/3450848/)。

还有一个关键限制：在 10%、20%、40% budget 反复查看普通 95% CI，并在第一次 resolved 时停止，会产生
optional-stopping error。可接受的实现只有三种：一个 pre-specified terminal budget、固定 looks 的
alpha spending，或 [Howard et al. 的 anytime-valid confidence sequence](https://arxiv.org/abs/1810.08240)。

### 1.4 Exact guarantee 与 empirical gate

| 证据 | 能保证什么 | 不能保证什么 |
|---|---|---|
| paired SRS exact finite-population interval | 在指定无放回概率抽样设计下 uniform coverage，因此四态 wrong-resolution ≤ α | 不自动扩展到 adaptive/unequal-probability design |
| small-grid multivariate exact enumeration | 在 `N=30,n=12` 的全部 finite populations 上验证实现 | 不证明 APEX-sized implementation 的最短性或可扩展性 |
| Monte Carlo coverage 93%–97% 且 outer interval 包含 95% | 候选方法在 frozen retrospective population 上通过 empirical screen | 数学保证、未来 APEX snapshot coverage、或经过 model selection 后的无偏保证 |
| prospective held-out run | 检查冻结政策在新 tasks/snapshot 上的 transport | 不证明跨所有 domain 的 universal validity |

## 2. 为什么要做过去两天的每一步实验

下面的表不是“越多实验越好”，而是按 logical assumption 排列。每一步只验证一个会决定 proposal 是否
成立的前提。

| 分析 | 被质疑的前提 | 技术 | 结果 | 它证明什么 | 它不证明什么 |
|---|---|---|---|---|---|
| RuVerBench 全量复现 | judge error 在真实 rubric data 上是否存在 | 四个完整 judge×domain populations，strict parser，released gold | task disagreement 3.52%–19.52% | criterion error 会到达 task verdict | APEX 自身的 flip rate |
| Aggregation sensitivity | 同一 criterion BAcc 是否决定所有 leaderboard metrics | task-uniform Mean Criteria 与 conjunction 重算 | bias 的大小和符号随 domain/judge/metric 改变 | aggregation 是 estimand choice | Pass@1 必然更差 |
| Mean Criteria weighted correction | 线性 metric 能否由 confusion rates 校正 | 与 `1/k_t` 对齐的 Rogan–Gladen identity | 当前 finite population residual 为数值零 | 线性目标可在 matching weights 下代数恢复 | out-of-sample validity 或 novelty |
| Correlated-error simulation | `1-(1-ε)^k` 是否等于 task flip | beta-binomial/ρ sensitivity | exposure 与 flip 分离 | dependence 与 gold pattern 决定 conjunction error | 某一个 ρ 是 APEX 真值 |
| APEX joint LP | published margins 是否足够确定 score correction | shared-capacity LP、Wilson rate ranges、ρ grid、Fréchet coupling | 8/8 correction signs、6/7 adjacent orders 未识别 | release information insufficiency | observed rank reversal |
| Assumption ladder | LP headline 是否由某个隐藏 assumption 驱动 | 逐层改变 rate/dependence/coupling/rounding | mean gap width 192.53→6.47→16.08 pp 等 | rate uncertainty 与 within-task dependence 很关键 | 每一层都是真实 DGP |
| Cross-judge overlap | “再加一个 judge，只审分歧”是否足够 | error-union overlap 与 oracle capture | shared-error enrichment 3.97×/4.58×；DR disagreement routing 只抓 30% Gemini criterion errors | second judge 只是 feature | shared-error 的原因 |
| Cross-fitted audit screen | selective audit 是否稳定省 labels | 20 outer splits，45% calibration，frozen held-out policy；SRS/PPI/StratPPI/HT | 无方法在相邻 budgets 稳定过 gate | public data 不支持 deployment claim | active audit 永远没用 |
| Coverage matching | 变窄是否只是 under/overcoverage 口径差 | coverage–width frontier 与 randomized interpolation | DR Qwen 10% gain 消失；20% 保留 24.6% | 单一 nominal CI 宽度比较会误导 | prospective savings |
| JudgmentBench paired audit | paired structure 是否只是模拟产物 | 同 task/annotator/quality arms，task-cluster SE | paired/unpaired SE ratio 0.263；fixed block grain 0.236 | covariance value is real in adjacent data | named APEX model comparison |
| JudgmentBench aggregation | aggregation 是否会改变真实 expert contrast | 23,487 item scores/source；Mean Criteria vs strict conjunction | +1.03 pp vs −0.72 pp，均 unresolved | aggregation affects sign/precision in this dataset | either metric is universally correct |
| Exact paired interval | small-budget SRS 是否可有 finite-population guarantee | hypergeometric inversion；paired trinary capacity | conservative design-based interval | exact baseline exists | shortest exact interval |
| Multivariate Sterne audit | paired exact set能否在 small N 收紧 | 全枚举 5,456 population tables | min coverage .9550；mean width 62.86 vs 73.85 pp | implementation proof and possible precision gain | uniform dominance or large-N practicality |
| Decision-resolution curve | “需要审多少”能否直接从 BAcc 得到 | exact probability over declared `N,qdiscord,δ0,budget` | `q=.10,δ=1pp` 时 40% audit 的 80% MRD≈7.92 pp | resolution depends on gap, discordance, budget, margin | APEX 的真实 qdiscord |

![Aggregation sensitivity](../figures/fellowship_aggregation_comparison.png)

**图 2. Aggregation sensitivity。** 图中是已完成 populations 的事实性重算。它支持“指标定义决定错误后果”，
不支持把 RuVerBench gold 当作专家共识或把结果直接移植到 APEX。

![LP assumption ladder](../figures/lp_assumption_ladder.png)

**图 3. Identification 对 assumptions 的敏感性。** 最宽一层是弱约束 LP relaxation；主结果是带 Wilson
rates、ρ grid 和 Fréchet coupling 的 conditional sensitivity set。只有 structural Fréchet bound 在
给定 marginals、unrestricted copula 时是 assumption-light sharp。

![Coverage-width frontier](../figures/coverage_width_frontier.png)

**图 4. Coverage-matched comparison。** 这张图推翻了最初“10% 和 20% 都节省”的漂亮结论。10% 时
StratPPI 反而比 exact SRS 宽 1.2%；20% 时才保留 24.6% 单点优势。

![JudgmentBench paired evidence](../figures/judgmentbench_paired_gap.png)

**图 5. Paired covariance 与 aggregation 是两个问题。** 左图说明 metric 会改变 contrast；右图在两个
固定 weighting grains 下都保留 paired precision gain。

![Decision-resolution curve](../figures/decision_resolution_curve.png)

**图 6. Resolution 而非强制 ranking。** 左图是情景设计计算；右图是小 `N` retrospective stress test。
后者的高 unresolved rate 主要是 safe abstention，但 correct equivalence resolution 仍接近零。

### 2.1 对 Opus/Fable 新批评的数学复核

批评抓对了三个方向：proposal 必须是一页、`unresolved` 应上升为产品输出、并且 practical margin、paired
discordance 与 audit budget 共同决定可分辨性。但其“七对里六对不可分辨”和“4.6pp 只需约 38% audit”
不能直接采用，原因如下。

1. 对 `D_t in {-1,0,+1}`，恒有 `|Delta| <= q_discordant`。因此在 `q=10%` 情景里放入 10.5pp
   gap 是不可行的 population；旧代码的 silent clipping 已改为显式报错。
2. APEX 公开表中的 1.0、4.6、10.5pp 是 automated-judge leaderboard gaps，不是 design curve 中的
   expert-reference `Delta`。在没有 task-linked paired expert outcomes 时，不能把 named model pair 贴到曲线
   上宣布“可分辨/不可分辨”。
3. 两个 judges 对同一 output 的 task verdict disagreement 不是 `q_discordant=P(D_t!=0)` 的 proxy。
   前者是 grader disagreement；后者是同一 task 上两个 model arms 的 expert-reference outcome 不同。
4. 批评中的 38%/78% 来自 normal half-width 刚好越过 margin 的近似，接近 50% power boundary；Figure 5
   的口径是 conservative exact interval 下 **80% correct resolution**。

按项目的 exact finite-population procedure 重算：

| paired discordance | realized expert gap | 40% audit | 60% audit | 80% audit |
|---:|---:|---:|---:|---:|
| 10% | 2.92pp | 1.7% | 7.2% | 33.0% |
| 10% | 4.58pp | 12.1% | 50.1% | 97.4% |
| 10% | 7.92pp | 84.4% | 100.0% | 100.0% |
| 10% | 10.00pp | 99.9% | 100.0% | 100.0% |
| 20% | 10.42pp | 77.9% | 99.7% | 100.0% |

表内是正确分辨概率，不是 coverage；gap 的离散化由 `N=480` 和 discordant count 的 parity 决定。它证明
selective acquisition 的潜在价值位于“额外信息可能跨越 decision boundary”的区间，但该区间不能仅按
公开 observed gap 固定为 3-5pp，必须由 pilot 的 pair-specific `q`、reference gap、margin 与 expert cost
共同选择。

当 `Delta=delta_0` 时，规则永远不能宣布 A better；正宽度区间通常 unresolved。但 full census 给出点区间
`[delta_0,delta_0]` 时可以宣布 equivalent，因此“即使审计 100% 也原则上不可能”也过强。更准确的说法是：
margin 边界在非完整审计下形成严重的 finite-sample resolution dead zone。

## 3. 使用了哪些技术，它们分别来自哪里

### 3.1 已有方法，必须主动承认

| 技术 | 文献来源 | 本项目怎么用 | 不是本项目的 novelty |
|---|---|---|---|
| PPI residual correction | [Angelopoulos et al.](https://arxiv.org/abs/2301.09633) | machine proxy + probability-sampled human residual | “少量人类 + 大量预测” |
| StratPPI | [Fisch et al., NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/c9fcd02e6445c7dfbad6986abee53d0d-Abstract-Conference.html) | pre-specified strata baseline | 分层 PPI 本身 |
| Active Statistical Inference | [Zrnic & Candès](https://arxiv.org/abs/2403.03208) | adaptive acquisition comparator | 主动买 label + valid inference |
| selective audit / BAI / CS | [Ao et al.](https://arxiv.org/abs/2601.21471) | biased proxy、IPW residual、anytime decision baseline | human-limited best-arm allocation |
| noisy-judge correction | [Efficient Inference for Noisy LLM Judges](https://arxiv.org/abs/2601.05420) | RG/PPI/EIF comparison boundary | generic judge measurement-error estimator |
| calibration-aware testing | [Noisy but Valid](https://arxiv.org/abs/2601.20913) | distinguish calibration uncertainty from fixed confusion rates | imperfect-judge Type-I control |
| hierarchical additive PPI | [PRECISE](https://arxiv.org/abs/2606.05308) | closest hierarchy baseline | PPI for additive Precision@K-style target |
| paired prediction-powered ranking | [Prediction-Powered Ranking](https://proceedings.neurips.cc/paper_files/paper/2024/hash/cd47cd67caa87f5b1944e00f6781598f-Abstract-Conference.html) | ranking literature boundary | proxy-assisted ranking as a general idea |
| G-theory | [Brennan](https://us.sagepub.com/en-us/nam/generalizability-theory/book9413) | task/rater/run/interaction variance facets and D-study | reliability decomposition |
| crowd/LLM quality control | [Yahav et al., ISR](https://pubsonline.informs.org/doi/10.1287/isre.2023.0426) | IS lineage: worker/LLM reliability, iterative quality control | AQER for short fact questions |
| partial identification | [Imbens & Manski](https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1468-0262.2004.00555.x) and [Chen & Tamer](https://arxiv.org/abs/2606.15031) | report identified sets when released margins do not point-identify truth | partial-ID logic |

### 3.2 真正的研究增量

可辩护的增量不是把上述方法相加，而是定义并验证一个目前在 professional-agent benchmark 中没有闭合的
接口：

> **conjunctive/repeated-run task estimand → paired whole-task probability audit → multi-expert protocol
> replication → design-matched interval → practical-equivalence/abstention decision → measured expert-cost
> resolution frontier。**

这项贡献有三层：

1. **Measurement contribution：** 证明 criterion validation 与 task decision 之间存在 aggregation 和
   identification gap，并规定 benchmark 必须报告什么才能让该 gap 可审计。
2. **Design contribution：** 所有 acquisition methods 在同一 paired estimand、同一 expert-task budget、
   同一 reference protocol 和同一 coverage rule 下比较。
3. **Operational contribution：** 输出不是更漂亮的 leaderboard，而是何时排序、何时等效、何时 abstain，
   以及达到有效 decision 的实测专家成本。

## 4. 两个 expert reference estimands 必须分开

### 4.1 Observed-panel estimand

主 panel 的三位专家独立评分，majority 得到 `Y^(3,obs)`，再形成 task conjunction 和 paired gap
`Δ^(3,obs)`。这回答：**这一次按注册 protocol 实际执行后，benchmark decision 是什么？**

### 4.2 Protocol-replication estimand

把 qualified expert population、资格标准、抽样方式和 adjudication rule 先定义，再从中抽 fresh panel
`P`。研究对象是 `Δ^(3,P)` 的分布与：

\[
q_{panel}=P_P\{d(\Delta^{(3,P)})\ne d(\Delta^{(3,obs)})\}.
\]

这回答：**如果重复同一个专家协议，decision 稳不稳定？**

### 4.3 为什么一组三人不够

一组三人可以给 unanimity、pairwise agreement、Fleiss κ 和 rater variance 的有限信息；但多数票被压成
一个 label 后，不能识别下一组三人会不会给不同多数。要真正传播 reference uncertainty，需要：

- 所有 sampled tasks：primary panel 3 人；
- 预先概率抽取的 task subset：independent replication panel 3 人；
- 尽量不重叠专家；所有 labels 在 adjudication 前保存；
- 保存 expert ID、panel ID、task/model/run/criterion ID、time、confidence、ambiguity code；
- 用 hierarchical/G-theory model 估 task、rater、panel、run 和 interaction components；
- 报告 observed-panel gap、panel-to-panel variance、decision-change probability 与 MDD。

`U_task + U_judge + U_expert + U_run` 只能作为概念清单，不能把四个标量直接相加。正式 variance 必须用
law of total variance 或多面 G-theory/hierarchical decomposition，并保留 covariance/interactions。

## 5. 成本与“最低成本分辨”如何定义

对 task `t`、expert `e`，记录 `minutes_te` 和实际 hourly rate。主成本：

\[
C(b)=\sum_{(t,e)\in S_b}\mathrm{minutes}_{te}\times\mathrm{rate}_e/60
+C_{adjudication}+C_{QC/rework}.
\]

API cost、wall-clock latency 和 operational failures 单列，不能与 expert cost 混成一个不透明数字。
criterion count 可用于预测时间和分层，但不能冒充 cost outcome。

对 method `g` 和预设 budget grid `B`：

\[
C_g^*=\min_{b\in B}\{C_g(b):d_g(b)\ne unresolved,\;
coverage/bias/reference\ stability\ gates\ all\ pass\}.
\]

如果集合为空，正确报告是“该方法没有证明可分辨”，不是给一个外推成本。若 `C*` 由 sequential first
crossing 定义，就必须使用 CS 或 alpha spending。

## 6. Mercor 已经做了什么，本研究增加什么

### 6.1 必须按版本说明的事实

- [APEX-Agents v3](https://arxiv.org/abs/2601.14242) 报告 480 个 professional tasks、criterion-level
  LLM judging、expert validation、task-level uncertainty 与 paired significance analysis。论文版本使用
  repeated trials；[当前 methodology 页面](https://www.mercor.com/apex/methodology/)的运行数可能随产品
  版本更新，因此 proposal 应标明来源版本，而不能把 live protocol 与 paper protocol 混写。
- APEX-Agents 的 judge validation 是 60 tasks × 3 solver outputs、共 747 criterion labels；公开 confusion
  matrix 为 TP=208、FN=4、FP=7、TN=528。它认真验证了 judge，但公开边缘表没有把 criterion error 与
  close pair 的 expert-reference task gap 连接起来。
- [APEX-Accounting](https://arxiv.org/abs/2607.27189) 有 160 tasks、10 environments、42 位 accounting
  experts；judge-selection sample 包含 120 trajectories/1,687 criteria，每条由三位专家评分并 majority，
  即 5,061 次 individual judgments。
  raw agreement 92.8%、unanimity 89.2%、Fleiss κ=.857；部署的 DeepSeek-v4-Flash 相对 majority reference
  F1=.970、accuracy=.971。三专家与 judge comparison 已经存在，所以不能作为本项目 novelty。公开 HF
  release 是 10-task dev set；其 schema 不含这 1,687-criterion validation panel 的 individual labels。
- Mercor 的 [Enterprise Evals](https://www.mercor.com/enterprise-evals/) 强调 quality/cost frontier，但该
  cost 主要是 inference/harness 选择。本项目增加的是 measurement cost-resolution frontier：为了证明
  close decision，有多少 expert audit cost 是必要的。

### 6.2 增量接口

| Mercor 现有资产 | 尚未闭合的接口 | Fellowship 输出 |
|---|---|---|
| expert-authored rubrics | observed panel 与 fresh-panel stability 未分开 | primary + repeat-panel protocol |
| criterion judge validation | error 如何传播到 named close pair | task-linked paired calibration |
| task bootstrap / pairwise tests | judge calibration、audit sampling、expert panel 是否进入同一 interval | design-matched CI/CS |
| repeated agent runs | run variance 与 grading/reference variance 如何区分 | multi-facet variance decomposition |
| model and cost benchmarking | expert evidence的 cost-to-resolution 未知 | `C*`, expert minutes, decision curve |
| benchmark release | 外部无法复算 task-linked correction | recommended decision-audit release fields |

若 APEX-Accounting 的 individual labels、task/model/run identifiers 在内部仍被保留，它们是 Aim 1 可复用的
高价值资产；但是否足以直接估计最终 leaderboard decision 的 fresh-panel flip probability，仍取决于
assignment、task linking 和 panel sampling design，不能仅由论文中的聚合 agreement 统计断言。

## 7. GPT 附件的理解审计

### 7.1 理解正确的部分

附件正确抓住了项目主轴：criterion validation 不是最终对象，final object 是 task/leaderboard decision；
identifiable 不等于 resolvable；aggregation rule、paired design、expert uncertainty 和 cost 都必须与 final
estimand 对齐。它也正确判断：PPI、StratPPI、Active Statistical Inference 和 Ao 都应作为组件或 baseline，
不是 novelty；公开数据可以支撑 measurement/identification paper，但 Mercor-only evidence 才能支撑
real expert-cost claim。

它对每一步实验的解释大体正确：RuVerBench 验证 aggregation risk；APEX LP 验证 public margins 的识别
边界；cross-fitted audits 验证 candidate 是否在相同 coverage 下省宽度；JudgmentBench 验证 pairing 和
aggregation；exact interval 与 resolution curve把统计区间变成 operational decision。

### 7.2 需要修正的部分

1. **“第一次 CI 进入 decision region 就停止”不自动有效。** 若反复看 ordinary CI，整体 wrong-decision
   rate 会膨胀。必须改成 terminal look、alpha spending 或 anytime-valid CS。
2. **三人 majority 不等于 propagate expert uncertainty。** 它只定义 observed-panel outcome；必须有
   independent repeat-panel subset 才能估 protocol replication。
3. **四类 uncertainty 不能直接相加。** `U_task+U_judge+U_expert+U_run` 是概念图，不是 variance formula；
   正式模型要包含 interactions/covariances。
4. **“minimum release contract”说得过强。** 当前 LP 给出字段的条件性信息价值，没有证明集合最小；应称
   recommended decision-audit release fields。
5. **“exact paired interval materially improves precision”要限定。** 只在 exhaustive `N=30,n=12`、对所有
   admissible 2×2 populations 等权的 diagnostic 中 mean width 更小；不是 uniform dominance，也不是
   APEX-sized optimality theorem。
6. **JudgmentBench unresolved 的语义要更细。** 真 gap 在 equivalence band 内，所以 unresolved 是 safe
   abstention，但正确 target 是 equivalent；必须把 correct resolution、wrong resolution、abstention
   分开。
7. **APEX 数量必须绑定来源版本。** live methodology、APEX-Agents paper 和 APEX-Accounting protocol 不应
   拼成一个似乎永远不变的系统。

### 7.3 附件没有证明、不能写进申请的内容

- 已经找到能节省 Mercor 专家时间的方法；
- APEX leaderboard 排错或必然发生 rank reversal；
- three-expert majority 是 ground truth；
- one favorable 20% audit point 可跨 domain/provider 泛化；
- recommended fields 在数学上最少；
- calibrated abstention 已在多种 true-gap regimes 下完成 prospective validation。

## 8. 辩证判断：还应该改进什么，什么应停止

### 8.1 已完成、不应无限追加的 public P0

- aggregation sensitivity、matching-weight linear correction 与 conjunction non-identification；
- joint LP、assumption ladder、rounding/coupling sensitivity；
- cross-fitted fair baselines、coverage matching、two-judge baseline；
- JudgmentBench grain/aggregation audit；
- exact paired finite-population validation与 decision-resolution sensitivity grid。

再增加相似 simulator、更多 arbitrary ρ grid 或更多 post-hoc risk features，不会改变中心结论，反而增加
researcher degrees of freedom。新的 public analysis 只有在能改变 claim 或修复 validity flaw 时才值得做。

### 8.2 申请前仍要完成的非实验工作

1. 冻结 technical definitions、source/version table 与 exact-vs-empirical language；本报告已完成。
2. 把 proposal 改成 observed-panel + protocol-replication design、统一错误控制与真实 expert-minute cost；
   已同步完成，并依据申请 portal 的 **One-Page Proposal** 字段压缩为一页版。
3. 写成 standalone public manuscript，而不是直接把 proposal 上传 arXiv。
4. 做最终 license/provenance audit，确保 RuVerBench/JudgmentBench/APEX figures 和 derived tables 可发布。
5. proposal 只保留一个中心问题、一个 preliminary figure、三个 aims 和 Mercor-specific deliverables；完整
   定理、LP ladder、negative acquisition result 与 exact-inference implementation 留在技术报告/论文。

### 8.3 进组后的最小可执行 protocol

**Weeks 1–4 — Reference pilot**

- 冻结 benchmark、close model pair、judge snapshot、run aggregation、`δ0` 与 expert population。
- 20-task stratified pilot；APEX-Agents 平均 4.06 criteria、两个 model arms、三次评分约为 **487 次
  individual criterion judgments**，另加预设概率 subset 的独立 repeat panel。
- 每个 criterion 保持 3 ratings 以兼容 Mercor protocol，但在全部 tasks 上使用至少 6 位 distinct experts
  的 balanced assignment（可行时），并为 variance components 报 profile/bootstrap uncertainty。三人每题
  不是“只有三个 rater levels”的必要同义词；若实际只能使用三位专家，rater-facet precision 必须降为
  sensitivity 而非 headline。
- 保存 individual pre-adjudication labels 与 expert minutes。
- 输出 `Δ^(3,obs)`、repeat-panel task/criterion instability、panel variance 的区间、MDD 和 cost distribution。
  20 tasks 不足以承诺精确的最终 leaderboard-flip probability；第一个月应交付带区间的 pilot 数和
  resolution curve，而不是一个虚假精确的 `q_panel` 点估计。

**Weeks 5–8 — Design comparison**

- calibration tasks 上拟合 risk strata 后冻结。
- held-out paired tasks 同预算比较：human SRS、full audit、task-PPI、StratPPI、targeted HT/AIPW、
  Active Statistical Inference/Ao-style method、noisy-judge EIF（假设适配时）。
- 检查 positive inclusion probabilities、overlap、weight tails、effective sample size、bias/coverage。
- 审计量必须写成同一单位。例如 40% of 480 tasks 在 4.06 criteria、2 arms、3 ratings 下约 **4,677
  individual judgments**；APEX-Accounting 的 1,687 criteria x 3 是 **5,061 individual judgments**。
  不能把 4,677 次评分与 1,687 个 criteria 直接比较。

**Weeks 9–12 — Frozen held-out decision**

- 在 calibration 之外的 unseen tasks 上运行冻结方案；不把等待新 model snapshot 作为 core 依赖。
- 输出 correct resolution、wrong resolution、abstention、interval width、panel instability 和 `C*`。
- 若 candidate 不胜 SRS，保留 SRS 与 negative result，不修改 gate。

**Months 4–6 — Conditional extension**

- 仅在 expert throughput 和 model availability 允许时，增加新 model snapshot 或第二 domain 的 prospective
  transport。这样三个月保证交付 Aim 1 + held-out Aim 2/3，而不是把不可控 release schedule 写进承诺。

## 9. 哪些成果不需要 Mercor 数据就能独立发文章

### 9.1 推荐的 public-only arXiv paper

**暂定题目：From Criterion Accuracy to Decision Resolution in Rubric-Based Agent Benchmarks**

主文应只有一根 spine，而不是七个并列 findings：

- RuVerBench 四个 full judge×domain runs 的 criterion→task aggregation audit；
- **classical Frechet-Hoeffding conjunction bound → paired-arm ordering corollary → APEX public-margin
  conditional LP → RuVerBench 实证量级**。

必须主动承认相邻谱系：[Nelsen 的 copula 专著](https://link.springer.com/book/10.1007/0-387-28678-0)
系统整理 Frechet-Hoeffding bounds；conjunctive Pass@1 类似
[NIST reliability handbook 的 series system](https://www.itl.nist.gov/div898/handbook/apr/section1/apr182.htm)；
biostatistics 的 [composite primary endpoint](https://pmc.ncbi.nlm.nih.gov/articles/PMC4306200/) 也明确说明
component correlation 会改变 effect 和 sample-size planning。
论文增量不是重新发现交集概率界，而是：(i) 证明 rubric agent benchmark 落在此 regime；(ii) 给出 paired
leaderboard ordering corollary；(iii) 显示真实 benchmark 尺度上 identified set 足以跨越 decision regions；
(iv) 导出 task-linked audit/release implication。acquisition negative screen、JudgmentBench 与 exact interval
放 appendix 或 companion evidence，避免稀释主贡献。

可主张：“criterion accuracy alone cannot certify task-level close decisions under nonlinear aggregation；
public reporting should distinguish identification, estimation, interval validity and decision resolution。”

不可主张：“某 allocator 已为 Mercor 节省 X% 专家成本”“APEX 排名应被改写”“fresh expert panel 稳定”。

### 9.2 是否已经足够发 arXiv

**证据上足够，稿件形态上尚未完成。** 目前不是缺新实验，而是缺一篇独立 manuscript：formal
propositions/proofs、related-work novelty boundary、统一 notation、registered robustness table、完整
reproduction instructions 和 license/provenance statement。完成这些后，即使 fellowship 未录取，也可以
作为 bounded audit/design paper 发 arXiv，并优先考虑 evaluation/measurement workshop 或 benchmark
methodology venue。

不能直接承诺发布“4,916 条逐实例 predictions + 上游文本”。RuVerBench-created annotations/taxonomy 是
CC BY-NC 4.0，但其 license 明确说明 mixed files 中的 upstream content 不被统一 relicensed，并要求在
redistributing derived versions 前逐项检查来源条款。当前安全路线是先发布 code、aggregate tables、hash/
opaque-ID keyed predictions 与 provenance manifest 的候选包，再完成 upstream 和 provider output terms
审计；审计未完成前不公开 prompt、reference answer 或混合源文本。

NeurIPS 2026 已将原 Datasets & Benchmarks 方向命名为 Evaluations & Datasets，其 scope 很匹配 critical
evaluation/audit，但本年度截止日已经过去。路线应写成“先发 narrow arXiv；再根据当时开放 call 选择下一届
NeurIPS Evaluations & Datasets、ACL/EMNLP evaluation track 或 workshop”，而不是把已关闭 venue 当成
可立即投稿目标。

### 9.3 不建议单独拆出的成果

- exact Sterne interval：目前是实现验证，不足以单独宣称新 exact-inference method；
- JudgmentBench：是相邻领域 stress test，不是 named-model、multi-expert APEX audit；
- single favorable StratPPI point：证据不稳定，不能单独成 efficiency paper。

### 9.4 必须依赖 Mercor 的第二篇

只有 Mercor 能补齐：named close-model paired trajectories、task-linked individual expert labels、independent
repeat panels、unreleased/prospective holdout 和实际 expert minutes。第二篇才能检验“在 reference panel
不确定且允许 abstention 时，哪种 acquisition design 最小化 valid decision 的成本”。

## 10. 对 fellowship 的最终判断

### Novelty

作为“新 estimator”不新；作为 professional-agent benchmark 的 **decision-valid measurement system**，
novelty 为中上。最强点是把已有但分离的 judge validation、task aggregation、paired audit、expert panel
和 business margin 合成一个同 estimand、可失败、可 abstain 的 validation contract。必须继续主动引用
PPI、StratPPI、Active Statistical Inference、Ao、noisy-judge inference 和 G-theory，避免组合式 novelty。

### Mercor fit

fit 很强：APEX 已经有 professional tasks、expert rubrics、criterion judges、repeated runs、significance
analysis 和 cost-performance orientation。项目不重复这些资产，而是补上“这些组件是否支持当前 close
decision，以及再买哪一个 expert audit 最有价值”的层。

### Feasibility

三个月 core 可完成，因为方法不再要求建一个庞大 latent-rater platform。20-task panel pilot、一个 close
pair、有限 baseline stack、一次 frozen prospective run 和明确 failure gate 都有边界。Months 4–6 才扩
domain、更多 model pairs 或 richer hierarchical model。

### 现有证据带给 Mercor 的真实价值

现在已经能给 Mercor三项不依赖 speculative savings 的增益：

1. **诊断：** 不用 criterion BAcc 代替 task decision validity；
2. **发布：** 推荐保留 task-linked calibration/audit fields，使 close claims 可复算；
3. **治理：** 允许 “unresolved” 成为经过错误率控制的正式 benchmark output。

尚待 Mercor 验证的第四项是经济价值：在相同 wrong-decision 和 panel-stability 标准下，active audit 是否
比 uniform paired SRS 降低 `C*`。

## 11. Reproducibility map

| 结论 | Canonical artifact | 生成/验证入口 |
|---|---|---|
| P0 coverage/LP/paired inference | [P0 report](p0_resolution_analysis.md) | `src/p0_resolution_analysis.py` |
| machine-readable P0 | [P0 JSON](p0_resolution_analysis.json) | same build pipeline |
| JudgmentBench data/grain | [JudgmentBench report](judgmentbench_paired_suitability.md) | `src/judgmentbench_paired_gap.py` |
| decision curve/exact audit | [Decision closure](decision_resolution_closure.md) | `src/decision_resolution_closure.py` |
| full evidence boundary | [Evidence synthesis](fellowship_evidence_synthesis.md) | local audit + cited source artifacts |
| application narrative | [Proposal](../../output/proposal.md) | manually curated from canonical evidence |

核心公开数据来源是 [RuVerBench dataset card](https://github.com/THU-KEG/RuVerBench/blob/main/DATASET_CARD.md)、
[RuVerBench paper](https://arxiv.org/abs/2606.29920)、
[JudgmentBench](https://arxiv.org/abs/2605.25240)、
[APEX-Agents](https://arxiv.org/abs/2601.14242) 与
[APEX-Accounting](https://arxiv.org/abs/2607.27189)。所有 headline numbers 应从上述 machine-readable
artifacts 回算，而不应从旧报告中的 PASS 标记或历史文字复制。

## 12. 一句话结论

这个项目最可发表、最适合 Mercor、也最不容易被新论文抢跑的版本是：

> **先证明 benchmark 的 close decision 在现有 measurement contract 下是否可识别和可分辨；只有在
> exact 或 prospectively validated error control 成立后，才优化 acquisition，并用 panel replication
> 与 observed expert minutes 衡量真正的 cost-to-resolution。**
