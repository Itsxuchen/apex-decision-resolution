# Public-method 证据已经闭环；Mercor 阶段应验证 reference replication 与 resolution-per-expert-hour

**研究证据与方法整合报告（2026-09-03）**

本报告是申请材料的当前 canonical evidence synthesis。它独立复算了 Claude 新增的
aggregation、acquisition 与 disclosure 分析；能复用的结果保留，estimand、权重或
反事实含义不一致的结果撤回。机器可读结果见
[`fellowship_evidence_synthesis.json`](fellowship_evidence_synthesis.json)，重算代码见
[`src/fellowship_evidence_synthesis.py`](../../src/fellowship_evidence_synthesis.py)。本轮没有新增
API 调用，也没有修改 `data/raw/`。

## 结论先行

1. **这个方向可以写进 fellowship proposal，但 novelty 必须重新定位。** “selective human
   audit + PPI/IPW”已经是拥挤赛道。可辩护的贡献不是新发明一个通用 estimator，而是为
   professional-agent benchmark 建立一套 **task-aligned、paired、multi-expert、decision-aware**
   的测量协议：criterion-level 信号用于路由，whole paired task 是抽样单位，三位专家定义
   reference，最终输出是模型差异“已分辨、等效、或仍未分辨”。
2. **现有数据已经证明一个 Mercor 相关问题存在。** 在 4 个完整 judge×domain runs、4,916 条
   criterion labels 上，task-level pass/fail disagreement 为 3.5%–19.5%；同一批 criterion
   labels 在 Mean Criteria 与 Pass@1 下产生不同大小的 score distortion。APEX-Agents 的公开
   边缘统计在联合 LP 中无法识别 8/8 个模型的修正方向，也无法识别 6/7 个相邻排序。
3. **现有数据尚未证明采用该方法能为 Mercor 节省专家成本。** 修正后的 20-split、等预算、
   frozen-policy 实验中，没有任何一个 judge×domain run 在两个相邻预算点同时满足 coverage、
   <1 pp bias 与至少 20% CI 缩窄。两个 run 在单一 20% 预算点出现正信号，但不能支持
   deployment claim，更不能支持 APEX 排名修正。
4. **最有价值的 fellowship 产出是 decision-resolution curve 和 recommended decision-audit release fields。**
   它们直接回答：在给定专家预算下，Mercor 能可靠区分多小的模型差异；为了让外部读者审计
   这个结论，benchmark 应保留并发布哪些 task-linked 字段。当前分析没有证明这些字段在数学上最小。

## 1. 证据边界

| 证据层 | 当前数据 | 可以说什么 | 不能说什么 |
|---|---|---|---|
| RuVerBench criterion gold | 494 tasks、2,458 instances；本项目完成 4 个 judge×domain runs | judge error 如何传播到 task verdict；公开数据上的 audit screening | gold 等于专家共识；APEX 的真实 expert disagreement |
| APEX-Agents 公开统计 | 480 tasks、平均 4.06 criteria、judge confusion matrix、模型 outcome margins | 在声明的 LP 假设下，公开信息是否识别修正和相邻排序 | 哪个模型真实排名反转；私有 task-level 修正量 |
| APEX-Accounting 公开统计 | 160 tasks；1,687 条 criterion 由 3 位专家独立标注并多数表决 | Mercor 已有 multi-expert reference 与 judge-selection protocol；proposal 必须在此基础上前进 | 三专家多数票本身没有测量误差；该 protocol 已解决 task-level decision uncertainty |
| 本项目 audit simulation | released gold 被隐藏后模拟 whole-task audits；20 个外层 splits | estimators 在固定 released population 上的 design-screening 表现 | prospective APEX 成本节省；paired model-gap coverage；跨 benchmark 外推 |

RuVerBench 的范围和 released-label 定义来自其[论文](https://arxiv.org/abs/2606.29920)与
[官方数据卡](https://github.com/THU-KEG/RuVerBench/blob/main/DATASET_CARD.md)。APEX 的数量与评测
流程来自 [APEX-Agents v3](https://arxiv.org/html/2601.14242v3) 和
[APEX-Accounting v2](https://arxiv.org/html/2607.27189)。

## 2. Claude 的新增工作：哪些保留，哪些撤回

| 模块 | 判断 | 原因 | 本报告如何处理 |
|---|---|---|---|
| raw Mean Criteria / Pass@1 comparison | **保留** | 直接由完整 criterion predictions 和 released gold 计算，task grain 明确 | 独立复算并绘图 |
| Mean Criteria 的 pooled-rate correction | **撤回为 headline** | metric 是 task-uniform mean，原 FNR/FPR 却按 criteria pooled；混合了 estimand grain | 改用每条 criterion 权重 `1/k_t`；同一总体内残差严格为 0，只是代数恒等式，不是 OOS 验证 |
| Pass@1 “promotion” correction | **撤回** | 结果依赖排序后先提拔哪些 failed task，不是识别 LP，也不是唯一 inversion | 只报告 observed bias/disagreement；修正量留给联合 LP 或真实 audit |
| “task + judge bootstrap” | **撤回** | 它用 gold 重新模拟一个 judge，并不传播现有 judge calibration uncertainty；区间甚至可能变窄 | 不再解释为 grader-uncertainty interval |
| calibration → freeze → held-out 框架 | **保留框架** | 这是 prospective claim 的必要结构 | 扩展为 20 outer splits，而不是一次 split |
| 原 verdict-doubt 公式 | **撤回** | 把 FPR/FNR 当成反向条件概率；judged-fail 还漏掉 judge-positive criteria | 改为 calibration split 上直接估计 `P(task verdict wrong | judged verdict, k, predicted failures)` 的平滑 cell score |
| human SRS / task-PPI / StratPPI / targeted HT baseline stack | **保留并重做** | baseline 组合正确，但原预算、variance target 与 interval 口径不统一 | 固定有限总体 estimand；固定设计精确预算；Poisson HT 的 inclusion probabilities 总和严格等于预期预算 |
| incremental-disclosure LP | **保留为条件敏感性，不当作真实收益** | 数值来自逐步施加反事实约束，不是观察到的披露或成本收益 | 报告 assumption ladder；产出称 recommended release fields，不称 mathematically minimal contract |
| joint feasibility LP | **保留为 conditional partial identification** | 所有模型共享同一 `k` capacity，直接优化相邻 gap，solver residual 通过 | 继续明确：bounds 依赖 beta-binomial、rho support、Wilson range 与 Fréchet coupling |

因此，历史文件
[`aggregation_sensitivity.md`](aggregation_sensitivity.md)、
[`audit_design.md`](audit_design.md) 和
[`disclosure_value.md`](disclosure_value.md) 仍保留作研究迭代记录，但其中的 correction、
“StratPPI 14/16 胜出”和 disclosure-value headline 不应进入 proposal。

## 3. 当前最可靠的实证结果

### 3.1 Aggregation 不是展示选择，而是 estimand 选择

![Aggregation changes score distortion](../figures/fellowship_aggregation_comparison.png)

| run | Mean Criteria bias | Pass@1 bias | task verdict disagreement |
|---|---:|---:|---:|
| DR Gemini 3.1 Pro | +4.48 pp | +2.11 pp | 3.52% |
| DR Qwen-plus | +14.41 pp | +8.80 pp | 10.92% |
| AC Qwen-plus | +4.95 pp | +10.00 pp | 19.52% |
| AC DeepSeek v4-pro | −0.80 pp | −0.95 pp | 14.29% |

这张图支持两个不同层次的结论。

- **观察事实：** 同一组 criterion judgments 经 task-uniform Mean Criteria 或 conjunction
  Pass@1 聚合后，score distortion 不同。它的符号也不是 conjunction 固有的；DeepSeek 在
  AgenticCoding 上两个 metric 都向下偏。
- **统计解释：** task-uniform Mean Criteria 是每个 task 的 criterion mean 再跨 task 平均。
  若用相同的 `1/k_t` 权重定义 FNR/FPR，Rogan–Gladen 在当前有限总体内恰好恢复 reference mean；
  四个 run 的残差都为数值零。这不是模型验证，而是同一数据上的代数恒等式。使用 pooled
  criterion rates 会留下 −0.08 至 +3.32 pp 的伪残差，原因是权重口径错配。
- **识别含义：** Pass@1 是 criterion labels 的乘积，其期望依赖 task 内联合误差分布。边缘
  FNR/FPR 不足以唯一反演，因此不能照搬 linear correction。

这也说明 APEX-Accounting 选择 Mean Criteria@3 是统计上更容易校正的，但**不说明 Mercor 应把
APEX-Agents 改成 Mean Criteria**。Pass@1 回答“一个任务是否全部完成”，Mean Criteria 回答“平均完成
多少 requirements”；它们是不同业务问题。

### 3.2 APEX 的公开边缘统计不能识别 close leaderboard decisions

联合 LP 强制八个模型共享一个满足 APEX 已发布 `k=1`、`k=2`、mean-k 与 support pins 的
criteria-count capacity，再联合扫描 FNR/FPR uncertainty、`rho` 与 cross-arm coupling。

- 8/8 个模型的 score correction sign 未识别。
- 7 个相邻 gap 中只有 Grok 4 vs GPT-OSS-120B 被识别；其 observed gap 为 10.5 pp，feasible
  gap 为 `[+7.70,+19.95]` pp。
- 顶部 Gemini 3 Flash vs GPT-5.2 的 observed gap 为 1.0 pp，但 feasible gap 为
  `[-8.58,+10.91]` pp。
- 54 个 scenarios 的最大 equality residual 为 `6.3e-11`，最大 inequality violation 为
  `5.8e-09`。

新增 assumption ladder 显示哪些结论来自结构、哪些来自参数限制：只有 published margins 与
`k` pins 时，平均 adjacent-gap set 宽 192.53 pp、0/7 ordering identified；point FNR/FPR、`rho=0`
与 Fréchet coupling 时缩到 6.47 pp、3/7 identified；primary Wilson-rate + `rho` grid + Fréchet
specification 为 16.08 pp、1/7 identified。去掉 printed-margin rounding 是 15.84 pp、1/7；把
cross-arm coupling 改成 independence 是 15.71 pp、1/7。因此 primary 的 unresolved 结论对这两项
变化稳定，但对 rate uncertainty 与 within-task dependence 明显敏感。

sharpness 必须分三层说：criterion marginals 下的 Fréchet–Hoeffding conjunction bounds 是
assumption-light sharp bounds；固定 LP scenario 的端点是该有限线性松弛内实际达到的 optima；跨
Wilson/`rho`/coupling scenarios 的 envelope 只是 conditional sensitivity set，不是 APEX data-
generating process 的 unconditional nonparametric sharp identified set。

![LP assumption ladder](../figures/lp_assumption_ladder.png)

这不是“APEX 排名错误”的证据。它证明的是：**仅凭已发布边缘统计，读者无法判断 judge-error
correction 是否会改变 close decision。** APEX-Agents 自己也报告顶部 1.0 pp 差异在 McNemar +
Benjamini–Hochberg 后不显著；proposal 应把这点写成 unresolved decision，而不是 rank reversal。

### 3.3 第二个 judge 不能代替专家 audit

本项目在两个 domain 上观察到 cross-judge error overlap 相对 marginal independence enrichment
分别为 **3.97×** 与 **4.58×**。在 DeepResearch 上，即使把所有 Gemini/Qwen disagreement
送给完美 oracle，也要触及 53.9% 的 tasks，却只捕获 30% 的 Gemini criterion errors；两位 judge
共同犯错的部分根本不会触发 disagreement routing。

这个结果只能识别 error dependence，不能区分共同 item difficulty、shared prompt failure、
training overlap 或 released-gold error。但它足以否定“再加一个 judge、只审分歧即可”的便宜方案。

### 3.4 修正后的 audit screen：exact SRS 修复了基线，并留下一个有限的连续预算信号

![Corrected audit screen](../figures/fellowship_audit_screen.png)

设计如下：每个 outer split 用 45% tasks 拟合 task-error risk cells、strata 与 residual variance，
随后冻结并在不重叠的 55% tasks 上做 750 次 probability sampling；共 20 splits。estimand 是每个
evaluation split 的 released-reference pass rate。固定设计精确审 10%、20% 或 40% whole tasks；
targeted HT 的正 inclusion probabilities 之和精确等于预期预算。coverage uncertainty 以 20 个
outer-split coverage rates 计算，而不是把 15,000 个条件抽样当独立 policy validations。

旧版 Human SRS 使用二元均值的对称 t interval。在 DeepResearch 10% budget 下，它的 coverage
只有 0.819，因此不能作为效率比较的有效基线。新版通过反演无放回抽样的 hypergeometric law，
对未知有限总体成功总数构造 exact equal-tailed interval；测试逐一枚举多个 N/n 下的所有可能总体
成功数，最小 coverage 不低于 95%。它在 DeepResearch 10% budget 的实测 coverage 为 0.988。
所有 width ratio 现均相对于这个保守 exact SRS 计算，旧 t interval 只保留为 undercoverage 诊断。

| run | held-out risk AUC | 满足全部单点 gate 的 method/budget | 是否连续两个预算通过 |
|---|---:|---|---|
| DR Gemini 3.1 Pro | 0.906 | none | no |
| DR Qwen-plus | 0.934 | nominal-95% screen: StratPPI 10%、20%；risk+HT 20% | **no after coverage matching** |
| AC Qwen-plus | 0.605 | none | no |
| AC DeepSeek v4-pro | 0.599 | risk+HT 20% | no |

单点 gate 要求：empirical coverage 在 93%–97%；outer-split Monte Carlo interval 包含 95%；
absolute bias <1 pp；CI width 比 equal-budget exact human SRS 至少窄 20%。

nominal-95% 结果是：

- DR Qwen StratPPI：10% audit coverage 0.943、width ratio 0.722；20% audit coverage 0.945、
  width ratio 0.647。
- DR Qwen、20% audit：risk+HT coverage 0.948、width ratio 0.652。
- AC DeepSeek、20% audit：risk+HT coverage 0.936、width ratio 0.747。

这组 improvement 是相对于 coverage 约 0.98 的保守 exact baseline。为排除这个不等口径比较，
新增的 coverage–width frontier 在相同 probability samples 上改变区间水平，并在 95% empirical
coverage 处用相邻程序的随机混合插值。10% budget 下 exact SRS 与 StratPPI width 分别为 23.15 与
23.44 pp（ratio 1.012）；20% 下分别为 17.94 与 13.52 pp（ratio 0.754，窄 24.6%）。因此 10% 的
优势消失，只剩 20% 的单点信号。

![Coverage-matched frontier](../figures/coverage_width_frontier.png)

同一 screen 还加入了 budget-matched two-judge disagreement + AIPW/HT baseline：第二个 judge 只影响
抽样概率，reference 和 residual correction 仍由 released gold 定义。它在 4 个 populations × 3 个
budgets 中没有一个通过全部 gate；coverage 最低约 0.63。这与 cross-judge shared-error enrichment 和
deterministic disagreement routing 漏错的结果一致：**第二个 judge 是可用 feature，不是 oracle。**

**正确结论：** public data 不再支持两个相邻预算的 efficiency gate。它只支持 DR Qwen StratPPI 在
20% budget 的一个 coverage-matched positive point，同时结果强烈依赖 judge、domain、budget 与
interval construction。它不支持 APEX paired model-gap 上已经验证好的通用 allocator。

### 3.5 外部 paired-gap 检查：pairing 很重要，但数据仍不等于 APEX model pair

![JudgmentBench paired-gap suitability](../figures/judgmentbench_paired_gap.png)

[JudgmentBench](https://huggingface.co/datasets/judgmentbench/JudgmentBench) 提供 30 个法律任务、
53 位律师的 rubric/comparative annotations，以及同一 assignments 上的 GPT-5.4 与 GPT-5.4-mini
annotations。本项目下载三个 rubric summary CSV、三份 item-score CSV 与 rubric-item 定义表；逐行
核对后得到每个 source 1,539 条完全对齐 annotations、23,487 条 item scores、513 个完整
expert-task triplets、30 个 tasks 和 49 位实际出现在 rubric 表中的专家。

以 `excellent` vs `good` 构造质量层级为 arms、以 total points 达到 rubric maximum 为严格 conjunction：

- human task-uniform paired gap 为 **−0.72 pp**，task-cluster bootstrap 95% interval
  `[−3.50,+2.11]`；
- human 两臂的 task means 有正协方差；paired SE 为 1.46 pp，而忽略协方差的 unpaired SE 为
  5.53 pp，ratio **0.263**；
- 固定 block-weighted estimand 并对 task 聚类后，paired SE 为 1.36 pp、删除 covariance 的同口径
  SE 为 5.78 pp，ratio **0.236**；因此 pairing gain 不是把 513 blocks 当独立样本造成的；
- task-uniform unweighted Mean Criteria 的 human gap 为 **+1.03 pp**、task-bootstrap interval
  `[−0.51,+2.64]`，strict conjunction 则为 **−0.72 pp**、`[−3.50,+2.11]`；aggregation 改变方向
  与精度，但两者都 unresolved；
- GPT-5.4 task-gap bias 只有 +0.32 pp，但 task-gap RMSE 为 8.71 pp、与 human task contribution
  correlation 为 −0.30；aggregate 接近不等于 item-level proxy 好。

这证明真实 paired structure 可以显著改变 precision，也证明 aggregation rule 会改变同一 comparison
的方向与 resolution。它不证明 Mean Criteria 已 resolved，也不证明 conjunction universally worse。
arms 是 constructed quality levels，不是 named solver models；也没有每个 identical
output pair 的三专家 reference。因此它是 external stress test，不是 APEX allocator 的 empirical
validation。准确的 Mercor-only gap 仍是：同一 task/rubric 下两个真实 model outputs 加独立多专家 labels。

### 3.6 Decision-curve 批评中可保留的洞察与必须纠正的数字

“margin 决定哪些 gap 可分辨”“active acquisition 应用于额外信息能改变 decision 的区间”是正确洞察，
但不能把 APEX observed judge gaps 直接代入 illustrative expert-reference curve。对 paired trinary outcome，
恒有 `|Delta| <= q_discordant`，所以 `q=10%` 与 10.5pp gap 不能同时成立；两个 judges 对同一 output 的
disagreement 也不估计两个 model arms 的 expert-reference discordance。

用与 Figure 5 相同的 exact interval 和 80% correct-resolution 口径，`q=10%`、realized gap=4.58pp 时，
40%/60%/80% audits 的 correct resolution 分别是 12.1%/50.1%/97.4%，不是“38% audit 即可”。批评中的
38% 是 normal half-width 刚好越过边界的近似，接近 50% power calculation。`Delta=delta_0` 时不能宣布
A better；有限样本正宽度 interval 通常 unresolved，但 full census 的点 interval 可判 equivalent，所以
“任何预算都不可能”也过强。

可写进 proposal 的结论应是：pair-specific `q`、expert-reference gap、margin 和 expert cost 必须在 pilot
中共同测量，用来选择一个 budget-sensitive comparison；现在不能宣布七个 named APEX pairs 中有六个在
40% 预算下不可分辨。

## 4. Mercor 已经做到了什么，proposal 还增加什么

### APEX-Agents

[APEX-Agents](https://arxiv.org/html/2601.14242v3) 已经采用：480 个现实 professional tasks；每个
model-task 运行 8 次；criterion 独立由 Gemini 3 Flash low-thinking grading；60 tasks、249 criteria、
3 solver outputs 共 747 labels 的 expert reference eval；judge accuracy 98.5%、FNR 1.9%、FPR 1.3%；
task-level bootstrap；paired McNemar 和 BH correction。它还明确说顶部两个模型的 1.0 pp 差异
不显著。

proposal 不应暗示 Mercor “没有验证 judge”或“没有 significance test”。缺口是：criterion confusion
matrix 与 task-level bootstrap 是两段分别正确的分析，但没有被连接成 **expert-reference pairwise
gap 的 audit design 与 resolution guarantee**。

### APEX-Accounting

[APEX-Accounting](https://arxiv.org/html/2607.27189) 更进一步：120 trajectories、1,687 criteria，每条
criterion 由三位专家独立标注并多数表决，即 **5,061 次 individual judgments**；raw agreement
92.8%、89.2% unanimous、Fleiss
`κ=0.857`；测试 10 个 judge，选择 DeepSeek-v4-Flash（accuracy 97.1%、F1 0.970）；以
Mean Criteria@3 为 primary metric；task bootstrap，并对 36 个 paired comparisons 做 BH correction。

公开 Hugging Face release 只有 10-task dev set，schema 不含上述 validation panel 的 individual labels。
如果 individual labels 及 task/model/run links 在内部被保留，它们是可复用资产；但不能在不知道 assignment
与 linking structure 时声称它们已经识别最终 leaderboard 的 fresh-panel flip probability。

所以“三专家 protocol”不是方法 novelty，而应被定义为 fellowship estimand 的 reference layer，
并在 APEX-Agents/未来专业 benchmark 上与 probability audit 和 decision resolution 接起来。

### 该研究的实际增量

| Mercor 当前组件 | 研究增加的接口 | 可操作产出 |
|---|---|---|
| expert-authored rubrics | 明确 expert-majority reference estimand 和 disagreement report | reference resolution / MDD |
| criterion-level judge validation | outcome-、k-、solver-conditioned calibration；task-linked clusters | 判断 validation 是否 transport 到 leaderboard population |
| task bootstrap | 同时纳入 audit design、calibration uncertainty 与 paired residual | honest pairwise interval / confidence sequence |
| pairwise significance tests | 专家预算下的 sequential resolution policy | resolve / equivalent / unresolved |
| benchmark publication | recommended decision-audit release fields | 外部可审计、内部可复用的 evaluation standard |

## 5. 业界方法可以融合，但每种方法只能承担它真正保证的工作

![Method fusion](../figures/fellowship_method_fusion.png)

### 两个 reference estimand：当前 panel 与协议复现

对 solver model `m`、task `t`、run `r`、criterion `j`，三位专家的多数票定义：

\[
Y^{(3)}_{mtrj}=\operatorname{Majority}(H_{mtrj1},H_{mtrj2},H_{mtrj3}),\qquad
Z^{(3)}_{mtr}=\prod_jY^{(3)}_{mtrj}.
\]

对实际分配的三位专家，冻结 benchmark 与 observed panel 条件下的 paired gap 是：

\[
\Delta^{(3,obs)}=\frac1N\sum_t\left[\frac1R\sum_r Z^{(3,obs)}_{Atr}-
\frac1R\sum_r Z^{(3,obs)}_{Btr}\right].
\]

它不是“metaphysical ground truth”。更强的目标是 protocol-replication estimand：从预先定义的
qualified-expert population 重新抽取三人 panel `P`，考察 `Delta^(3,P)` 的分布和
`P{Decision^(3,P) != Decision^(3,obs)}`。一组三人多数票只能测量 panel 内分歧，不能非参数识别
fresh-panel stability。Mercor 阶段应给所有 audited tasks 一个主三人 panel，并把一个 probability
sample 交给独立的第二个三人 panel；保留 individual labels、panel/expert IDs、pre-adjudication responses
和时间。这样才是 propagate expert-reference uncertainty，而不只是 report disagreement。

### 四层保证

1. **Identification。** 联合 LP 或 partial-identification analysis 回答：在还没购买新 expert labels
   前，现有公开边缘统计把 `Δ` 限制到多窄。Chen、Rambachan 与 Tamer 的
   [partial-identification work](https://arxiv.org/abs/2606.15031)说明，当 latent truth 与 correlated
   reports 缺少外部 calibration 时，点识别不能被默认。
2. **Design-based estimability。** whole paired tasks 以已知且正的 inclusion probability 被审计。
   [StratPPI](https://proceedings.neurips.cc/paper_files/paper/2024/hash/c9fcd02e6445c7dfbad6986abee53d0d-Abstract-Conference.html)
   提供固定分层的 valid PPI；[Active Statistical Inference](https://proceedings.mlr.press/v235/zrnic24a.html)
   提供 model-assisted active collection；[Ao et al.](https://arxiv.org/abs/2601.21471) 提供 biased proxy、
   selective audit、IPW residual 与 anytime-valid best-arm logic。proposal 应把它们当组件和 baseline，
   不把 selective audit 本身当 novelty。
3. **Inferential validity。** [Efficient Inference for Noisy LLM Judges](https://arxiv.org/abs/2601.05420)
   统一比较 misclassification correction、PPI 与 EIF；[Noisy but Valid](https://arxiv.org/abs/2601.20913)
   针对 calibration uncertainty 给 finite-sample Type-I control。需要根据 sampling design 与 target
   选择 estimator/interval，不能从“unbiased”跳到“95% CI valid”。
4. **Decision resolution。** [dynamic evaluation allocation](https://arxiv.org/abs/2608.03437)把 model
   ranking 写成 correlated-arm BAI；[Prediction-Powered Evaluation/PPSR](https://arxiv.org/abs/2608.26638)
   比较 paired/unpaired designs 并量化 annotation savings；[PRECISE](https://arxiv.org/abs/2606.05308)
   已把 PPI 应用于 hierarchical linear ranking metric。fellowship 要新增的是 professional-agent 的
   conjunctive, repeated-run, multi-expert paired decision interface，而非宣称 PPI 从未处理 hierarchy。

### 统一的四态错误控制

令 `C=[L_Delta,U_Delta]` 是 paired gap 的 confidence set，`delta_0` 在看结果前由业务损失确定。
若 `C` 在注册的抽样设计下 uniformly 覆盖真值至少 `1-alpha`，那么任何错误的非-unresolved 决策都
蕴含 `Delta` 不在 `C`；因此

\[
P\{\text{any wrong resolved declaration}\}\leq\alpha.
\]

这同时控制：当 `Delta<=delta_0` 时错误宣布 A better；当 `Delta>=-delta_0` 时错误宣布 B better；
以及当 `|Delta|>delta_0` 时错误宣布 equivalent。要求同一个 two-sided 95% interval 完全落入
equivalence band，比常见 5% TOST 更保守。exact paired-SRS interval 可给 design-based guarantee；
候选方法的 93%–97% Monte Carlo coverage 只是 empirical gate。若逐步增加 audit budget 并在第一次
resolved 时停止，则必须使用预设 terminal look、alpha-spending 或
[anytime-valid confidence sequence](https://arxiv.org/abs/1810.08240)，不能反复查看 pointwise CI。

JudgmentBench 也应按这个逻辑解释：strict human gap `-0.72 pp` 位于 `±1 pp` band 内，所以真参考状态
是 equivalent。97% 以上 unresolved 是 safe abstention，不是 false ordering；但它也不是 correct
equivalence resolution。正式评价必须分开报告 correct resolution、wrong resolution、abstention 和
resolved cases 内的 error rate。

融合后的 protocol 可以是：**partial-ID preflight → fixed probability pilot → cross-fitted risk strata →
paired whole-task expert audit → PPI/EIF/HT estimator chosen by design → finite-sample/anytime interval →
resolution stopping rule**。每一步可替换、可 ablate，也各自有 failure gate。

成本不能再用 criterion count 代理。主成本单位是 observed expert minutes，再按实际 rate 换算 dollar；
主 panel、repeat panel、adjudication、QC 与 rework 分项记录，judge/API cost 与 latency 另列。对冻结的
budget grid `B`，方法 `g` 的 cost-to-resolution 定义为在 coverage、bias、reference-stability gates
全部通过且得到非-unresolved 决策时的最小实测成本。若没有 budget 达标，结果就是 unresolved；若要
用 data-dependent first crossing，必须配套上述 sequential error control。

## 6. 当前数据能否说明对 Mercor 有增益

### 已被数据支持的增益

- **诊断增益：** criterion accuracy 不能单独认证 task decision；task disagreement 与 aggregation bias
  在两个 domain、三个 judge models 上均可测。
- **发布增益：** joint LP 精确指出公开字段不足；Mercor 可通过发布 task-linked validation records
  让外部读者区分 identified 与 unresolved claims。
- **实验设计增益：** random human audit、task-PPI、StratPPI 与 targeted HT 可以被放在同一 estimand、
  同一预算和同一 coverage gate 下比较；这会阻止“窄但不 cover”的方案被误报为 efficiency gain。
- **风险控制增益：** disagreement routing 会漏掉 shared errors，不能作为默认低成本修复。

### 只有初步迹象的增益

- calibration-fitted task-risk score 在 DeepResearch 上的 held-out AUC 为 0.906–0.934，显示公开的
  `k`、judged verdict 与 predicted failed count 中含有路由信息。
- coverage-matched 后只有 DR Qwen 的 20% audit 点保留 **24.6%** width reduction；这是单点 retrospective
  feasibility signal，不是相邻预算、跨 judge 或 prospective savings。

### 尚未被证明的增益

- APEX 上真实 expert-hours 或 dollar savings；
- close model pair 的 paired-gap coverage 与正确 selection probability；
- expert disagreement 纳入后仍能保持的 savings；
- prospective unseen tasks / unseen model snapshots 上的 policy transfer；
- leaderboard rank reversal 或 universal correction；
- 一个 method 在两个相邻预算点、两个 domain 都稳定通过 gate。

因此 proposal 可以说“public evidence establishes the measurement risk and motivates a Mercor-only
validation”，不能说“our method already reduces Mercor labeling cost by X%”。

## 7. Proposal 应如何改写

### Central question

> Under a fixed expert budget, how precisely can APEX resolve the paired performance gap
> between two professional agents once judge error and expert-reference uncertainty are
> propagated at the whole-task decision unit?

### 三个月 core

1. **Aim 1 — Define and diagnose.** 冻结一个 APEX version、一个 close model pair、一个 judge snapshot
   和专家抽样总体。全部 pilot tasks 用主三人 panel，一个 probability sample 再用独立三人 panel；报告
   observed-panel gap、repeat-panel instability、expert agreement、reference resolution 与 judge-only
   decision。20 个 APEX-Agents-style tasks 的 base panel 约需 487 次 individual judgments；保持每题 3
   ratings，但尽量让至少 6 位 distinct experts 以 balanced design 跨 task 分配。
2. **Aim 2 — Compare designs fairly.** 在预先冻结的 calibration tasks 上学习 risk strata；在 held-out
   paired tasks 上比较 human SRS、task-PPI、StratPPI、Ao-style active/IPW、EIF/noisy-judge correction
   与 full audit。所有方法用相同 expert-task cost 和相同 estimand。
3. **Aim 3 — Validate the decision.** 在 calibration 之外的 held-out tasks 上，以 exact/empirical coverage status、absolute bias、paired interval
   width、correct resolution、wrong resolution、abstention、panel stability、expert hours 和
   time-to-resolution 为 gates。新 model snapshot 是 Months 4–6 extension，不是 12 周 core 依赖。多次看预算时使用
   confidence sequence 或 alpha-spending。若 active method 不胜 standard baseline，交付 baseline 与
   negative result，而不是继续增加模型复杂度。

### 成功标准

- nominal 95% coverage 落在 93%–97%，且 outer-replication uncertainty 包含 95%；
- absolute bias <1 pp；
- 至少两个相邻预算点相对 human SRS 缩窄 ≥20%；
- paired close-gap decision 的 wrong resolved-decision rate 受控，正确分辨与安全弃权分开报告；
- savings 以 expert-task 或 expert-hours 计，不以 criterion count 混充；
- repeat-panel instability、panel variance 与 MDD 被报告。

### 不应再写入的主张

- “selective audit + PPI 是新方法”；
- “公开数据已经证明 Mercor 可节省 60%+ 专家成本”；
- “APEX leaderboard 排错了”；
- “grader uncertainty 只需加宽 task bootstrap”；
- “disagreement routing 能抓住大多数错误”；
- “三专家多数票是真值且无误差”。

## 8. 申请前还需要什么，哪些留到进组后

### 申请前现在即可补

1. **把 proposal 的 positive acquisition claim 换成这份 corrected screen。** 写成“single-budget
   feasibility signals, no adjacent-budget validation”。
2. **加入 reference estimand、四层保证和方法融合图。** 这能避免 reviewer 把项目理解为又一个 PPI
   variant。
3. **加入 Mercor existing-method comparison。** 特别承认 APEX-Accounting 已有三专家、judge model
   comparison、IRR 与 solver-conditioned checks；proposal 的价值是连接这些资产，而不是重复它们。
4. **把 disclosure ladder 改成 recommended release fields。** 建议字段：task/model/run/criterion IDs、`k`、
   predicted failed count、individual expert labels、judge label/score、audit inclusion probability、
   paired model outcomes、expert time/cost。没有真实 co-occurrence 值时不计算“disclosure value”。
5. **把 20-split public screen 放 appendix。** 实际 portal 明确要求 One-Page Proposal；提交版只保留一个
   preliminary figure、中心问题、三 aims 和 Why Mercor，其余进入 technical report/public paper。

### 必须依赖 Mercor 才能补

1. close model pair 的 paired trajectories 与 run structure；
2. task-linked individual expert annotations，而不只是 majority label；
3. judge-validation task cluster IDs、solver/run IDs 与 conditional confusion matrices；
4. expert annotation time/cost；
5. 一个在 calibration 后才生成的 prospective model snapshot 或 new task holdout。

这些不是“为了让项目看起来需要 Mercor”而列的数据愿望，而是当前 public evidence 无法识别
paired decision、protocol-replication stability 和 real cost savings 的必要实证层；当前分析不对字段
集合做数学最小性声明。

## 9. 不依赖 Mercor 的论文与依赖 Mercor 的论文必须分开

### 现在可独立完成的 public-only paper

可以独立写成一篇 bounded measurement-and-identification paper：**From Criterion Accuracy to Decision
Resolution in Rubric-Based Agent Benchmarks**。它使用四个 RuVerBench full runs、APEX released margins、
JudgmentBench paired stress test、Fréchet theorem/conditional LP、exact paired finite-population inference 和
decision-resolution curves。它能主张：(a) aggregation rule 是 estimand choice；(b) criterion margins
通常不足以识别 conjunction decision；(c) paired probability audits 与 explicit abstention 是合理发布
接口；(d) 给出 recommended release fields。它不能主张 Mercor expert-hours savings、APEX rank reversal、
fresh-panel stability 或 prospective policy transport。以目前证据足够发 arXiv；若投 peer-reviewed
venue，仍应补齐 standalone manuscript、formal proposition/proofs、registered simulation and code package、
license/provenance audit 和独立复现。

### 必须依赖 Mercor 的 prospective paper

Mercor paper 的新增证据是 close named-model paired outputs、主 panel + repeat-panel subset、真实 expert
minutes、registered cost grid、冻结 policy 和 unseen task/model snapshot。其核心 claim 才可能是：某种
audit stack 在控制 wrong resolution 与 panel instability 的同时降低 `C*`。如果 selective method 不胜
SRS，仍可发布“何时不该 active audit”的边界结果。

不建议把 exact Sterne interval 或 JudgmentBench 单独拆成第三篇：前者当前只是小 `N` proof-of-
implementation，后者是 adjacent-domain stress test；它们更适合作为 public paper 的 method/robustness
组成，而不是独立 novelty。

## 10. 最终研究定位

**新颖程度：fellowship 水平中上，method-paper 水平取决于进组后的结果。**

- 作为 fellowship：问题与 Mercor 资产高度匹配，三个月可交付，public MVP 已展示反证式研究能力，
  且所需私有字段具体、最小、可操作。
- 作为论文：单纯把 LP、StratPPI、HT、EIF 与 BAI 拼起来不构成新方法。更强 novelty 需要至少一个：
  conjunctive repeated-run paired estimand 的 finite-sample theorem；multi-expert reference uncertainty 与
  probability audit 的统一保证；或在真实 APEX professional benchmark 上首次证明 resolution-per-expert-
  hour 的可重复收益。
- 对 Mercor：最直接的产出不是“改一个 leaderboard 分数”，而是让每次 benchmark 发布都能回答：
  **这个模型差异在当前 expert budget 下究竟被分辨了吗？还需要审哪些 whole tasks、花多少专家时间？**

这比一个脆弱的 correction number 更 generalizable，也更接近 APEX 团队已经表现出的研究 taste：
现实专业任务、透明 quality control、跨模型对照、operational ablation 和谨慎解释 close rankings。
