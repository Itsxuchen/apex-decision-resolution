# Completed Analysis Report：全部已执行分析与证据边界

## 技术摘要

截至 2026 年 9 月 8 日（美国太平洋时间），本仓库已经完成真实 LLM 评审运行、公开标签统计、条件模型和线性规划、审计回放与精确小总体验证、公开信息隐藏／恢复实验、两条候选路线筛选，以及知识迁移工程演练。**已有证据支持“评价目标、联合信息和审计设计会改变可得结论”；尚未证明专家劳动节省、真实知识迁移效果或 Mercor 模型排名修正。**

- **真实完整评审证据：**四个 judge×domain 运行，共 4,916 条判断，覆盖 2,458 个不同 criterion、494 个不同任务。任务通过／失败不一致为 3.52%–19.52%。这些是固定公开参考上的结果，不是 4,916 个独立任务，也不是四个被测 Agent 的能力排名。
- **当前可保留的统计证据：**冻结标签的信息披露回放、同一权重口径下的配对精度比较、明确条件下的 APEX LP，以及精确有限总体决策分析。审计方法的稳定效率优势仍未建立；一次覆盖匹配后的 20% 预算比较得到 24.59% 区间缩窄，10% 预算无相应收益。
- **必须保留的失败与撤回：**早期 GPT 快速样本不能代表全体；正式 GPT Batch 未成功执行；最初 APEX 点修正、若干“加上 judge uncertainty”的区间解释和早期审计优势已撤回或降级；接手实验材料筛选因答案泄漏撤回通过资格。
- **工程证据：**知识迁移模块完成三个合成工作流、18 个状态判定、三个输入重算探针及六条真实文件流。其提炼器和执行器是脚本；执行决策不受知识包内容影响，因此不是六次真实 Agent 迁移实验。

本报告按 **38 个证据家族**组织。家族是本次盘点单位，不是独立研究、独立样本或论文数量；同一数据在不同家族中被重复分析，不能累加样本量。所有可定位的实验家族、主要产物、代码入口和本轮核查记录另存于 完整证据清单（本地来源 `artifacts/reports/completed_analysis_inventory.json`；未随公开包分发）。新增该清单是为了让旧运行、失败记录、派生报告和工程产物都有明确归属，避免正文变成难读的文件目录。

## 1. 口径、范围与本轮核查方式

**公开范围：**这是一份完整工作区分析盘点，公开仓库只分发其中经过审查的子集。未随包分发的来源明确标注；原始提示词、成果文本、API 响应、参与者材料及用户提供的论文 PDF 均未上传。文中的两个本地复现命令适用于完整工作区；此公开仓库的独立入口为 `python -m src.verify_public_results`。

**“已执行”包括真实调用、确定性计算、保存的模拟、材料构建和软件检查；不等于已经完成真人研究。**来源审查和研究设计放在工程／方法记录中；尚未执行的独立面板采集、评分与澄清 RCT、专家知识采集和受体模型实验明确列为未来工作。第三方依赖、打包副本、同一结果的 PDF／图像不重复计为新分析。

主要单位如下：

| 单位或指标 | 本报告含义 |
|---|---|
| criterion | 一条任务要求；同题多个 criterion 不能默认独立 |
| judge×domain 运行 | 一个评审模型在一个域内评判冻结成果；不是新生成一套受体 Agent 成果 |
| Mean Criteria | 先计算每题满足要求的比例，再对任务等权平均；区别于将所有 criterion 混在一起平均 |
| Pass@1／严格合取 | 一题全部要求满足才通过；JudgmentBench 的“满分”二值化另按其 item 类型定义 |
| 偏差 | 自动评分减固定参考评分；披露回放的“修正”采用参考减自动，符号相反 |
| 可行范围 | 未公开信息的不同合法补全产生的范围；不是置信区间 |
| 覆盖率 | 指定模拟／概率抽样下区间包含指定目标的频率；须说明固定参考、目标总体和停止规则 |
| label 成本 | 揭示公开参考标签的数量；不等于专家分钟、美元或完整政策成本 |
| 工程通过 | 检查实现是否满足已写合同；不认证职业语义、因果效应或普遍外推 |

本轮首先读取 `AGENTS.md`、计划和完整相关进度记录，再清点 `artifacts/`、分析模块及对应测试。核心公开统计通过现有 `verify_public_paper.verify(run_lp=False)` 以只读模式重新计算；`verify_public_results.verify()` 重新计算四运行头条、指定决策曲线并重新求解 54 情景 LP。公开披露端点通过独立 CSV／item 算术和保存的 witness 重新核查。**没有重跑历史大规模 Monte Carlo，没有调用付费 API，没有重新招募或模拟真实专家。**

下文“本轮重算”限于这些算术／求解核查和明确说明的廉价计数；“读取保存结果”表示确认产物和口径存在，不能被误读为本轮重新执行。复现命令列出入口，不表示本轮全部运行；涉及 API 的入口只作历史出处，执行前需要单独预算和授权。

## 2. 真实评审调用：完整运行成立，早期样本与失败调用不隐藏

### F01：数据固定、提示词与预算预检

**输入／方法／单位：**固定 RuVerBench 上游版本 `0af0256870d6322490c7ab15eb6370779b898a37`，核对任务、criterion、参考标签、逐条提示词和唯一 ID；计算 token 清单、分片及费用上限。DeepResearch 有 284 题／1,615 criterion／631 个正参考；AgenticCoding 有 210 题／843 criterion／698 个正参考。

**结果与状态：**完整输入 inventory 为 54,886,671 token，5% 安全增量后 57,632,152。缩减正式设计为 74+50=124 题、410+185=595 criterion，实际清单输入为 12,800,196 token。旧的 862-criterion 位置切片不代表冻结 manifest，后续功效和预算已修正。提示词、无 gold 序列化、分片完整性、费用上限是工程检查，不能证明评审准确性或正式实验功效。

**产物／入口：**inventory（本地来源 `artifacts/runs/20260831_gpt54_mvp_001/inventory.json`；未随公开包分发）、冻结 manifest（本地来源 `artifacts/runs/20260831_gpt54_mvp_001/batch_manifest.json`；未随公开包分发）；`src.ruverbench_mvp`、`src.ruverbench_gpt` 的准备与验证流程。本轮读取清单；原始数据不改动。

### F02：GPT-5.4 快速样本——真实执行，但撤回总体推断

**输入／方法／单位：**2026-08-31 同步运行 90 criterion、19 个完整任务；其中 DR 77／14，AC 13／5。初始采样按输入长度和 criterion 数分层形成前缀，并非完整总体简单随机样本。

**结果：**零未决，原始实际费用 $3.469455。初始 DR task disagreement 14.3%、Pass@1 偏差 +14.3pp；AC 为 20.0%、−20.0pp。DR 的约 97.8% 是 pooled BAcc，98.26% 是历史 category-macro 口径，二者不能混写。

**当前解释：**这些数仅记录当时样本；快速样本的任务级 headline 已撤回。后续新样本不能证明最初记录“造假”或无效调用，但足以否定把它直接推广为完整域表现。不能由一次高分断言 published leaderboard 错误。

**产物／入口：**快速样本结果（本地来源 `artifacts/fast_lane_preliminary.json`；未随公开包分发）、修订说明（本地来源 `output/fast_lane_preliminary.md`；未随公开包分发）；`src.ruverbench_gpt`。本轮读取保存结果。

### F03：GPT 正式 Batch——准备与诊断完成，未产生正式评审结果

**输入／方法：**595 个请求、四个分片，冻结模型／effort／输出上限；核对文件哈希、项目路由、文件 ready 状态和零请求失败重试。保守 formal 上限 $53.3574，加快速样本与 $2 预留为 $58.8269。

**结果与状态：**SDK Batch 在文件访问验证阶段反复失败，记录为零执行请求／零使用量；raw REST 交接脚本完成 dry-run 和 submission 记录，但没有可用的正式 GPT 595-label 成果。因此完整四运行表不包含 GPT。不能把生成请求、上传成功或 `processed` 文件状态当评审完成，也不能把费用上限当实际花费。

**产物／入口：**正式 manifest（本地来源 `artifacts/runs/20260831_gpt54_mvp_001/batch_manifest.json`；未随公开包分发）、REST 交接记录（本地来源 `artifacts/runs/20260831_gpt54_mvp_001/manual_rest_submission.json`；未随公开包分发）；`src.submit_ruverbench_batches_rest`。本轮没有重试任何调用。

### F04：effort、样本构成与任务相关性的门槛诊断

**输入／方法：**同一 77 criterion 重新用 medium；另按固定随机种子抽完整任务，以 xhigh 评 77 criterion／13 题。另计算 category null 与含任务共享难度的模拟 null。这里历史实验标记 A／B 仅指两个 gate probe，与当前研究路线 A／B／C 无关。

**结果：**medium 的 macro BAcc 97.90%，新样本 93.13%；两次调用共 $3.286371。effort 配对正确性 73 项都对、各方向改变两项，McNemar p=1。历史独立 criterion null 的 p=.0071；任务相关性情景下 p 随假设变化至 .0046、.0158、.0385。

**当前解释：**没有检出 effort 差异，不是等价证明；新样本更接近 published performance，不是“选择机制导致差距”的因果识别。模拟 null 把公布 BAcc 转为特定 TPR/TNR，并加假设相关性，不能视作准确已知的数据生成过程。

**产物／入口：**gate JSON（本地来源 `artifacts/runs/20260901_gate_experiments/gate_experiments.json`；未随公开包分发）、完整修订报告（本地来源 `artifacts/reports/gate_experiments.md`；未随公开包分发）；`src.gate_experiments`。本轮读取并加总两项实际费用。

### F05：DeepResearch 的 Gemini／Qwen 完整评审

**输入／方法：**同一 284 题／1,615 criterion，逐 criterion 提示，无 gold；Gemini 四个分片，Qwen-plus 两个分片。原先尝试的 Qwen dated snapshot／alias 在所用地区 Batch 不支持，零请求失败被保留；最终结果来自 `qwen-plus`，不能冒称 Qwen3.5。

**结果：**两个完整运行均 1,615/1,615 对齐、零未决；Gemini category-macro BAcc 93.120%，Qwen-plus 83.937%。Gemini 错 120 criterion、10 题；Qwen 错 285 criterion、31 题。批量价格和 provider usage 对应保存账目约 $17.81 和 $3.08。

**边界：**这是新生成的评审判断，但成果和参考来自公开数据；Qwen 是较弱的敏感性／负对照，不是 APEX judge 的替代估计。模型快照、协议、公开参考局限仍然存在。

**产物／入口：**完整跨 provider 结果（本地来源 `artifacts/cross_provider/cross_provider_analysis.json`；未随公开包分发）；`src.ruverbench_provider_batches`、`src.cross_provider_analysis`。本轮由公开 CSV 独立重算。

### F06：AgenticCoding 的 Qwen 完整评审及失败恢复

**输入／方法：**210 题／843 criterion，同一冻结域；六个长输入在 Batch 返回 `InternalError.Algo`，后以相同模型与设定同步恢复。

**结果：**早期 837/843 是中间状态；最终 843/843、零未决。category-macro BAcc 70.339%，criterion 错误 102；31 题被错误判通过、10 题错误判失败，合计 41/210=19.524%，通过率偏差 +10pp。保存总账含同步恢复约 $8.86。

**边界：**六个 Batch 失败不能称为模型“无法评价此长度”；同一请求同步成功说明至少包含执行路径问题。不能比较只留成功 837 条的早期分母和当前完整总体。

**产物／入口：**最终 parse summary（本地来源 `artifacts/runs/20260901_qwen_ac_001/qwen_parse_summary.json`；未随公开包分发）、跨域报告（本地来源 `artifacts/reports/cross_domain_agenticcoding.md`；未随公开包分发）；`src.ruverbench_provider_batches`。本轮核对恢复说明及公开完整 CSV。

### F07：DeepSeek 的 probe、完整运行、输出上限恢复与 max-thinking 诊断

**输入／方法：**20 题／86 criterion 的成本探针，随后完整 843 criterion；输出上限由 2,048 增至 8,192，再恢复部分请求至 16,384。另保存 160 条 max-thinking 尝试，其中 159 条可配对，用于检查 published calibration gap。

**结果：**probe 有 80 resolved／6 unresolved；主运行 summary 保留 837 resolved／6 unresolved 的中间状态。最终 prediction 文件补齐为 843，criterion 错误 65；任务错误 30/210=14.286%，但通过率净偏差只有 −0.952pp，因为 14 次错误通过和 16 次错误失败抵消。探针 cache hit 72.34%，完整约 80.30%。max-thinking 五次预测改变，纠正一项、破坏四项，p=.375，另计约 $1.11。

**当前解释：**旧报告“thinking depth ruled out”“已诊断为协议差异”过强：这个小诊断只未检出显著差异，不能排除有意义的效应，也未因果确定与论文分数的差距来源。恢复后的混合输出 cap 应写入协议。当前保存费用总账包含所有已列 probe／retry／max-thinking，为 **$54.9315966**，不是较早日志的 $53.82；该账按历史价格和部分四舍五入项目计费，不是实时账单审计。

**产物／入口：**运行与 probe 说明（本地来源 `artifacts/reports/evidence_master.md`；未随公开包分发）、最终总账（本地来源 `artifacts/reports/consolidated_evidence.json`；未随公开包分发）、max-thinking 记录（本地来源 `artifacts/runs/20260902_deepseek_ac_001/maxthink_paired.jsonl`；未随公开包分发）；`src.deepseek_agenticcoding`、`src.consolidate_evidence`。本轮核对最终 CSV、attempt 数和保存账目；不展示原始回复内容。

### 四个完整运行的统一结果

以下数值本轮从 4,916 行公开 CSV 重算；每个域的两位 judge 评的是同一任务集合，任务数不能相加为 988 个独立任务。

| 运行 | 任务／criterion | macro BAcc | Mean Criteria 偏差 pp | Pass@1 偏差 pp | 错误通过／错误失败任务 |
|---|---:|---:|---:|---:|---:|
| DR Gemini 3.1 Pro | 284／1,615 | 93.120% | +4.478 | +2.113 | 8／2 |
| DR Qwen-plus | 284／1,615 | 83.937% | +14.409 | +8.803 | 28／3 |
| AC Qwen-plus | 210／843 | 70.339% | +4.949 | +10.000 | 31／10 |
| AC DeepSeek v4-pro | 210／843 | 88.048% | −0.804 | −0.952 | 14／16 |

来源：公开判断 CSV（本地来源 `data/processed/public_judge_predictions.csv`；未随公开包分发）。这张表描述误差传播与抵消，不能直接推出哪位受体 Agent 更强或有多少职业成果真正不合格。

## 3. APEX 条件推演、功效及模型敏感性

### F08：最早 Tier-0 点修正与后续 outer-set 修正

**输入／方法：**历史 APEX-Agents 公布的 747 项 judge confusion、480 题、平均 k=4.06、k=1／2 的计数和八模型 outcome margins；beta-binomial 误差、重建 k 分布和反演。早期统一 pooled-k、failed-count 和独立错误臂假设得到“全体向下偏、排序不变”。

**结果与撤回：**旧 Gemini 24.0%→25.59%、顶部 judge-only 半宽 1.86pp 等是模型情景，不是观测校正；不得解释为应加到官方区间的独立误差分量。后续允许 outcome-conditioned k/f、Wilson error-rate、rho 和不同 coupling，Gemini 的保守 outer set 为 22.21%–39.05%，八个修正方向均不能确认。之后由共享容量 LP 收紧。

**产物／入口：**Tier-0 JSON（本地来源 `artifacts/apex_propagation/apex_propagation.json`；未随公开包分发）、修订报告（本地来源 `artifacts/reports/apex_propagation_tier0.md`；未随公开包分发）；`src.apex_propagation`。本轮读取历史及当前限定；不把旧假设重算当官方数据更新。

### F09：k 分布的顶点与内部敏感性

**方法／结果：**在公布均值、k=1／2 与支持范围约束下枚举 15 个顶点、4,000 个内部样本，并比较最大熵、职业混合、RuVerBench 形状和点质量近似。修正 promotion 公式前后，rho=0 的 median level bias 情景由约 1.069–1.146pp 变为 1.078–1.155pp。

**状态与边界：**它检验特定 pooled-k 情景对 k 直方图的敏感性，不能处理 outcome-conditioned k／failed-count 的全部未知。因此保存 JSON 明确 `headline_eligible=false`；不能以“所有直方图都稳健”恢复已撤回的 APEX 排名结论。

**产物／入口：**k sensitivity（本地来源 `artifacts/apex_propagation/k_sensitivity.json`；未随公开包分发）；`src.apex_k_sensitivity`，对应 11 个历史契约测试。

### F10：rho 功效、跨 judge 共享及冻结设计修复

**输入／方法：**真实任务 k 结构配合假设误差率，beta-binomial、Tarone／likelihood 诊断；另模拟跨 judge 共享。保存 175 个初始情景与 140 个 domain-stratified 情景；每格模拟 500 次，修正版 null 校准每格 10,000 次。

**结果与状态：**冻结 124 题／595 criterion 设计在假设 rho=.0348 的 GPT 场景功效 .308；旧 .554 撤回。修正版 rho=.02／.05／.10／.25 功效为 .180／.508／.848／.994。完整 DR／AC／合并结构在同一假设下约 .730／.400／.800。早期跨 judge 模拟存在破坏边缘分布的数值缺陷，已用边缘保持测试纠正。

**边界：**rho=.0348 只是旧反演情景的交叉点，不是从 APEX 识别的真实效应；把 published BAcc 映射成误差率、成本和跨 judge 相关性都有假设。模拟功效不是实际专家实验的精度证明。

**产物／入口：**功效结果（本地来源 `artifacts/apex_propagation/rho_power.json`；未随公开包分发）、修订 design memo（本地来源 `artifacts/reports/rho_design_memo.md`；未随公开包分发）；`src.rho_power_run`。本轮读取，未重跑模拟。

### F11：合成 predict-then-check 发现公式遗漏与 coupling 风险

**输入／方法：**DR 真实 k／参考结构，模拟 judge；一半任务拟合、一半预测，独立错误臂与共享难度两种生成机制，每情景 200 次。

**结果：**最初 Partial→Pass promotion 漏掉“原本满足项没有 false negative”的因子，修正后旧中央情景约移动 .01pp。rho=.40、耦合生成时，自由 rho 模型预测误差 +1.45pp，强制独立 +.73pp。不同生成机制改变拟合 rho 的含义；142 个留出任务上的误差范围约 ±2.5–3.5pp 只是这些模拟条件下的精度。

**边界：**不能从 generator 与 estimator 同模型下校准，推出真实 APEX 可迁移；旧报告“任何真实运行都不会更精确”的普遍上限表述不成立。保存区间是模拟分布描述，不是所有设计的信息论下界。

**产物／入口：**合成检验（本地来源 `artifacts/apex_propagation/predict_then_check.json`；未随公开包分发）、报告（本地来源 `artifacts/reports/predict_then_check.md`；未随公开包分发）；`src.predict_then_check_run`。

### F12：共享容量 APEX 联合 LP

**输入／方法／目标：**选定的历史公布 outcome margins、k pins 和误差率范围；所有模型共享 k 容量，54 个 rate／rho／coupling 情景，直接优化 level 和相邻 gap。不是对所有可获得公开字段的穷尽分析，特别未纳入每模型 Mean score。

**本轮复算结果：**8/8 修正方向未识别；7 个相邻排序仅 Grok 4−GPT-OSS-120B 识别，6/7 未识别。顶部 observed gap 1pp 的条件可行差约 [−8.58,+10.91]pp；最大 equality residual 6.31e−11，inequality violation 5.80e−9。旧早期日志曾写 7/8 correction signs，当前 canonical 检验要求 8/8 未识别。

**边界：**每个有限 LP 的端点可达到，跨情景 envelope 仍依赖 transition 模型、支持和 rate 范围；不是置信区间、实际排名翻转或新的 APEX 1.1 验证。复用同一 LP 代码重算是结果再现，不是独立优化器证明。

**产物／入口：**joint LP（本地来源 `artifacts/apex_propagation/joint_lp.json`；未随公开包分发）；`src.apex_joint_lp`、只读 `src.verify_public_results.verify()`。

### F13：历史 disclosure-value／假设阶梯

**方法／结果：**依次固定 rho、收紧 rate、改变错误臂 coupling，历史平均 gap width 为 16.08→13.37→5.31→5.18pp，identified adjacent orderings 1→1→3→3。后续 P0 另列：仅 margins+k 的 192.53pp、point-rate/rho=0 的 6.47pp、主设定的 16.08pp、无 rounding 的 15.84pp、独立臂的 15.71pp。

**当前解释：**前者不是真实公布了新数据，而是加强结构或参数假设；特别“扩大 validation panel”在这里以精确 rate 情景代替，不是观察到一次新 panel 的信息价值。不能把区间收窄换算人工节省，也不能称所提字段数学上最小。它与 F27 的真实固定标签 hide/restore 是不同实验。

**产物／入口：**[历史阶梯](https://github.com/jy01294776/apex-decision-resolution/blob/main/artifacts/reports/disclosure_value.json)、[P0 结果](https://github.com/jy01294776/apex-decision-resolution/blob/main/artifacts/reports/p0_resolution_analysis.json)；`src.disclosure_value`、`src.p0_resolution_analysis`。

### F14：差异化 judge error 的合成通道与 JudgmentBench 描述

**输入／方法：**合成 480 题，295 pass、82 short-one、103 short-two，k=4；比较 FNR／FPR 小变化的精确期望与模拟；另对 JudgmentBench 已公开 item 标签按质量层计算混淆率。

**结果：**假设 FNR 增加 1pp，约少通过 10.97 题；FPR 增加 1pp，约多通过 .77 题。JudgmentBench GPT-5.4 的 Met recall 在 excellent 与 intermediate 间差 2.641pp；对应 excellent−intermediate accuracy 差 .423pp，**这不是三个质量层的 max−min accuracy range**。该差不能直接移植为 APEX 的模型特定 FNR。

**边界：**“1180 对 82 个机会”依合成人口；旧简易 z／p 忽略 task／rater 聚类，保留为历史诊断，不作为稳健总体检验。用法律域 recall 差除 APEX tolerance 得到的倍数只是尺度演示，不能证实官方排名误差。

**产物／入口：**差异错误结果（本地来源 `artifacts/reports/differential_judge_error.json`；未随公开包分发）；`src.differential_judge_error`。本轮读取混淆计数并核对差的定义。

## 4. 真实标签上的误差传播与审计策略

### F15：共享错误、分歧优先和完整任务 oracle 修复

**方法：**同域 judge 完整 criterion 对齐，统计共享错误；用真实参考替换预选位置。DR 共同错 84／并集 321，约为边缘独立期望的 3.967 倍；AC 共同错 36／并集 131，约 4.577 倍。

**本轮重算：**DR 两 judge 分歧触及 153/284 题。只修分歧 criterion 读 237 个标签，抓住 Gemini 36/120 个错误，留下 6 个错误任务；读相同 153 题的全部 criterion 为 959 个标签，抓住 85/120 个错误，留下 5 个错误任务。

**解释：**30% 和 70.83% 召回来自不同 label 预算，不能拿它们当等成本策略比较。两者假设免费完整获得第二 judge 的预测和无误参考揭示；没有人工修复、现场耗时或因果“共同困难”识别。共享错误倍数是无条件描述，不是 conditional-iid 检验。

**产物／入口：**oracle 与 overlap 核验（本地来源 `artifacts/reports/public_paper_verification.json`；未随公开包分发）；`src.verify_public_paper.overlap_statistics`、`disagreement_repair`。

### F16：aggregation、线性校正和 bootstrap 解释修复

**输入／方法：**四个完整运行同一标签分别计算任务等权 Mean Criteria 和合取；旧 pooled-rate correction、按失败任务排序的 promotion heuristic、重新模拟 judge 的 bootstrap，与修正的 task-weighted 校正比较。

**结果与状态：**原始两种 aggregation 偏差保留，见第 2 节。旧 pooled-rate 残差 −.082 至 +3.324pp 混合了 criterion 与 task 权重；改用每条 1/k 权重后，同一总体内线性反演四运行均恢复至数值零，这是代数恒等式。旧 Pass@1 promotion 顺序不是唯一反演；“task+judge bootstrap”重造一个 judge，不能解释为现有校准不确定性。

**边界：**线性与合取回答不同问题，不能说 Mean Criteria 因为易校正就应替代全部验收。合成 rho=.0→.3 下 MC 近乎不变、Pass@1 约增 3.87pp，是受控结构演示，不是现场改善。

**产物／入口：**[旧 aggregation 结果](https://github.com/jy01294776/apex-decision-resolution/blob/main/artifacts/reports/aggregation_sensitivity.json)、[修正 synthesis](https://github.com/jy01294776/apex-decision-resolution/blob/main/artifacts/reports/fellowship_evidence_synthesis.json)；`src.aggregation_sensitivity`、`src.fellowship_evidence_synthesis`。

### F17：真实数据 predict-then-check

**方法／单位：**四运行内按任务随机分半，一半拟合 pooled error／rho，预测另一半任务不一致与 Pass@1 bias；400 次 split，并比较自由 rho 与强制零 rho。

**保存结果：**自由 rho 的平均 task-disagreement 预测误差分别为 DR Gemini −.416pp、DR Qwen −2.905pp、AC Qwen +2.906pp、AC DeepSeek −.434pp；对应 RMSE 1.147、3.534、4.770、3.550pp。八个“运行×指标”的绝对平均偏差比较，自由 rho 七次较小，AC DeepSeek disagreement 是例外。

**边界：**这是同一公开总体内反复 split，非独立新域验证；上述 RMSE 与平均偏差是不同指标。“7/8”不能写成全部比较显著胜出，也不能推出可运输到 APEX。最初“三运行 rho 稳定”在 DeepSeek 增补后撤回。

**产物／入口：**OOS 保存结果（本地来源 `artifacts/apex_propagation/predict_then_check_real.json`；未随公开包分发）；`src.predict_then_check_real`。本轮读表，未重新抽样。

### F18：最初 retrospective acquisition 正结果——保留历史，撤回部署主张

**方法／结果：**在已有公开标签上比较随机、人审、分歧、influence 和 IPW。旧报告 DR 10% budget 的 influence+IPW width 7.69pp、coverage .948，20% 为 4.96pp／.969；naive influence+PPI 在 10% 偏差 −22.87pp、coverage 0，暴露选择校正的重要性。

**当前状态：**同一数据开发优先级、预算和方差目标不一致，导致该“证明存在更优策略”不能作为冻结留出后的效率保证。早期“balanced FNR/FPR 会消除偏差”也被合成反例否定。数值保留作方法研发记录；后续 F20/F21 优先。

**产物／入口：**旧 acquisition（本地来源 `artifacts/apex_propagation/acquisition_policy.json`；未随公开包分发）、历史报告（本地来源 `artifacts/reports/acquisition_policy.md`；未随公开包分发）；`src.acquisition_policy`。

### F19：首版单 split 冻结审计——框架保留，优越性数字降级

**方法：**一次 calibration／evaluation split，固定 doubt strata，比较 judge-only、human SRS、task-PPI、StratPPI、doubt-IPW 和 full audit，预算 5%／10%／20%／40%。

**保存发现：**小预算覆盖失败、候选 doubt-IPW 无普遍优势、AgenticCoding proxy 辨别力弱。旧报告“StratPPI 14/16 胜出”依当时单 split、区间及预算口径，不能进入当前申请。

**关键修正：**`src.audit_design.verdict_doubt` 把 FPR／FNR 当反向条件概率，最多是启发式，不是校准任务错误概率。后续 synthesis 已改为 calibration cell 上直接学习任务错误风险；不能把仍保存的旧函数误认作当前 corrected pipeline。

**产物／入口：**[首版审计](https://github.com/jy01294776/apex-decision-resolution/blob/main/artifacts/reports/audit_design.json)；`src.audit_design`。本轮对照新旧定义，未重跑。

### F20：修正的 20-split 审计与双 judge 强基线

**输入／方法：**四运行；DR 每 split 128 calibration／156 evaluation，AC 94／116；20 个 outer splits，每 split 750 次，10%／20%／40% 预算。每运行保存 24 行、共 96 行，包含 exact SRS、旧 asymptotic SRS、PPI、StratPPI、risk HT、双 judge HT、零审计及全审计。固定 finite-population target、概率权重和预期任务预算。

**本轮查表结果：**nominal screen 的四个通过单元是 DR Qwen StratPPI 10%／20%、DR Qwen risk HT 20%、AC DeepSeek risk HT 20%。双 judge HT 无通过单元。**因此不能写“所有 JSON 从未出现相邻预算通过”；后续覆盖匹配比较才撤回稳定效率结论。**高质量 DR Gemini 10% 的 task-PPI coverage 约 .457，说明窄区间本身不足以过关。

**边界：**93%–97% 加 outer interval 等 empirical gate 是筛选规则，不是严格 95% 保证；开发方法受此前数据观察影响，仍是 retrospective。这里估计指定成果集合在固定公开参考下的任务通过率（以单个 judge 作 proxy），不是固定三人面板的真实模型配对差。所有标签预算均非专家工时。

**产物／入口：**[当前审计 rows](https://github.com/jy01294776/apex-decision-resolution/blob/main/artifacts/reports/fellowship_evidence_synthesis.json)；`src.fellowship_evidence_synthesis`。本轮逐项枚举通过单元和行数，未重跑 20×750 模拟。

### F21：P0 coverage-matched frontier 将优势收窄为单预算信号

**方法：**在上述固定 DR Qwen 总体上，混合相邻区间程序，使比较落在相同 95% 经验覆盖，再比较宽度，而非直接比 nominal 95% 区间。

**结果：**10%：exact SRS 23.155pp，StratPPI 23.442pp，ratio 1.012，未改善；20%：17.935pp 对 13.525pp，ratio .754，缩窄 **24.591%**。

**状态与边界：**保留单一预算上的 retrospective 信号，不能恢复“两相邻预算稳定优越”、部署省人或未来覆盖保证。按保存经验 coverage 作随机混合是诊断性 frontier，不是外部验证的新算法。

**产物／入口：**[coverage-width 结果](https://github.com/jy01294776/apex-decision-resolution/blob/main/artifacts/reports/p0_resolution_analysis.json)；`src.p0_resolution_analysis`。本轮读取精确值并核对与 F20 的版本关系。

## 5. JudgmentBench、配对精度与决策分辨

### F22：公开法律评分的配对适用性与 aggregation 对照

**输入／方法：**human、GPT-5.4、GPT-5.4-mini 三个已有注释文件各 1,539 行；human 49 位标注者、513 个完整 expert-task block、30 个任务。比较 constructed excellent 与 good quality arms，不是两个具名 solver。主要按任务等权，并与 block 权重的 task-cluster 推断对照。

**本轮重算：**human strict gap −.7156pp，paired SE 1.4566pp；移除 covariance 后 5.5286pp，ratio .26347。Mean Criteria gap +1.0265pp、paired SE .8109pp。保存的任务 bootstrap 区间分别 [−3.50,+2.11] 与 [−.51,+2.64]pp；两者均不能解决人类参考下的比较。

**边界：**相同权重下配对的精度收益成立，但不证明合取总更差。constructed quality 标签不是独立真值；同一 rater 多任务、同题多个 block 不增加到 513 个独立任务。GPT 评分来自公开文件，不是本仓库新增 paid calls。

**产物／入口：**[paired suitability](https://github.com/jy01294776/apex-decision-resolution/blob/main/artifacts/reports/judgmentbench_paired_suitability.json)；`src.judgmentbench_paired_gap`、`src.verify_public_paper.judgmentbench_statistics`。

### F23：JudgmentBench 配对审计压力测试——主要为负结果

**方法：**固定 30 题参考与 proxy，Mean Criteria／strict 两指标，paired SRS、task-PPI、StratPPI、targeted HT，匹配预期任务预算，保存 36 个 CSV／JSON 单元；主要单元 20,000 次回放。

**结果：**strict 指标在 20%–80% 审计下仍约 97.1%–99.7% 未解决，没有稳定优于 paired SRS 的结果。部分程序 undercoverage；Mean Criteria 80% 的 targeted HT coverage .9077、wrong decision .05185，不能作为可靠策略。部分 Poisson 单元有效记录少于 20,000，例如 Mean Criteria 20% targeted HT 为 19,818，必须保留这个分母差异。

**边界：**本轮只核对 36 行 CSV／JSON 一致及 correct+wrong+unresolved=1，没有重跑回放；被排除／未形成区间的重复不能自动视作零成本正确。保存的渐近 replay 不继承 F24 精确二元支持区间的保证。

**产物／入口：**[stress CSV](https://github.com/jy01294776/apex-decision-resolution/blob/main/artifacts/reports/judgmentbench_paired_audit_stress.csv)、[closure JSON](https://github.com/jy01294776/apex-decision-resolution/blob/main/artifacts/reports/decision_resolution_closure.json)；`src.decision_resolution_closure`、`src.verify_public_paper.inspect_saved_stress`。

### F24：精确 SRS 与配对有限总体区间验证

**方法：**二元总体使用 hypergeometric inversion；配对 binary verdict 的差属于 {−1,0,1}，比较 unpaired arm Bonferroni、paired marginal Bonferroni 和 multivariate probability-ordered inversion。保存的 N=30、n=12 穷举全部 5,456 个 admissible 2×2 population tables。

**保存结果：**三者 minimum coverage 为 .98177、.98177、.95496；等权 population-table mean expected width 为 83.077、73.846、62.857pp。

**边界：**这是相应有限设计上的精确概率／穷举；mean width 的 table 等权不代表应用先验。非二元平均分、多次 Agent 运行均值、随机新 panel、自适应停止及不等概率审计不能直接套用。本轮读取穷举表；未重新遍历 5,456 个表。

**产物／入口：**[验证 CSV](https://github.com/jy01294776/apex-decision-resolution/blob/main/artifacts/reports/paired_inference_validation.csv)；`src.decision_resolution_closure`、`tests/test_decision_resolution_closure.py`。

### F25：四状态决策、几何边界与分辨率曲线

**方法／目标：**固定 practical margin，区间全部高于／低于门槛、落入等价带、或仍未解决；若区间确有 uniform coverage，任何错误已解决声明都蕴含未覆盖。另计算 |Δ|≤q 的二元配对支持约束和审计预算曲线。

**本轮重算：**在 N=480、discordance=10%、margin=1pp 的示意总体，达到 80% 正确分辨的最小 gap：40% 审计约 7.917pp，60% 为 5.833pp，80% 为 4.167pp。真实 gap 5pp、40% 审计的正确分辨概率 .17865。

**边界：**这是声明人口场景，不是 APEX 已观测的 q 或 gap。5% 错误声明上界是对预定抽样无条件、对固定参考条件的保证，不是 P(wrong|resolved)≤5%。反复看 pointwise interval 到首次显著不能继承保证。

**产物／入口：**[决策曲线](https://github.com/jy01294776/apex-decision-resolution/blob/main/artifacts/reports/decision_resolution_closure.json)；`src.decision_resolution_closure.build_decision_resolution_curve`、`src.verify_public_results.verify()`。

### F26：真实重复人评的可得性与参考变异描述

**输入／方法：**按 released output ID 对齐 human item labels；不同 ID 不假定相同文本，相同 ID 的多个标注者才计 repeated output。另按 excellent-good 精确输出对统计完整重复。

**本轮重算：**1,314 个不同 output ID 中 206 个有多人评分；覆盖 431 条 human annotations，33/206=16.02% 出现 strict pass 分歧。245 对人评中的不一致为 37/245=15.10%；output 等权 pairwise disagreement 为 15.37%，不能混用。511 个精确 excellent-good 输出对仅两对有两名人类重复，零对有三名。

**边界：**这是被公开且已重复子集的描述，没有随机抽 repeat 的代表性；human pairs 相互依赖。不能由 206 个 repeated outputs 宣称有 206 个独立三人面板或完整模型比较复制。

**产物／入口：**human repeat 核验（本地来源 `artifacts/reports/public_paper_verification.json`；未随公开包分发）；`src.verify_public_paper.repeated_human_disagreement`、`judgmentbench_statistics`。

## 6. 固定标签的信息隐藏／恢复实验

### F27：RuVerBench 的真实披露回放改变合取识别

**2026-09-10 公开补充：**当前 proposal 的 Fig. 1B（DR Gemini、五个选定阶段）现已公开必要输入、十个顺序、逐顺序端点、见证和重新求解入口，见[英文证据索引](fellowship_evidence.md#figure-1b-what-is-restored-and-what-the-range-means)。下文提到未分发的是原始完整四运行 F27 报告；不能据此误读为当前 Fig. 1B 仍只能重画数值。原分析与历史核验记录保留。

**输入／方法：**固定四运行全部参考位、机器位、任务结构与分组；D0 已包含 k-specific confusion counts 和 judged task map，D1 再加 criterion-category counts，然后按 10 个预设嵌套随机顺序恢复 0／10／25／50／75／100% 任务链接。用二元补全优化求 reference Pass@1 端点，Mean Criteria 作线性控制。

**结果：**DR Gemini feasible width 从 D0 的 12.676pp 到 D1 的 10.915pp；50% 链接平均 5.141pp，75% 为 1.655pp。75% 时三个运行在 10/10 顺序识别 correction sign，AC DeepSeek 为 0/10；全部链接恢复后四运行的精确参考分数恢复。线性控制在这里始终 point-identified。

**本轮核查：**248 条 RuVerBench release rows、7,192 个整数端点 witness、49,270 个 marginal-count constraints、257,192 个恢复链接等式均通过；独立检查不调用原 conjunction solver。

**边界：**这是固定真实标签上的信息增量，不是新的随机标签或信息干预 RCT。10 个顺序不是10个新 benchmark。witness 证实端点可行和达到，global optimality 仍依 solver gap／小实例穷举，不能称独立优化器认证。

**产物／入口：**披露回放（本地来源 `artifacts/reports/information_disclosure_replay.json`；未随公开包分发）、结果报告（本地来源 `artifacts/reports/information_disclosure_replay.md`；未随公开包分发）；`src.information_disclosure_replay`、只读 `src.verify_public_paper.independent_disclosure_check`。

### F28：JudgmentBench 的配对链接恢复改变精度，不改变固定均值差

**方法：**human／GPT-5.4／mini × Mean Criteria／strict，共六组比较；固定每臂 task-score 边缘，隐藏再恢复同题关联，用排序乘积界核对 covariance／SE 端点。

**结果：**human strict paired SE 可行范围 [0.704,6.811]pp，在全链接恢复为 1.457pp；固定样本 gap 一直是 −.716pp。六组比较在探索性 Wald interval 和 ±1pp margin 下均未解决。保存 360 条 pairing rows，本轮由 item CSV 独立恢复并检查。

**边界：**均值差已由边缘决定，不能说隐藏 pairing 后模型排序本身未识别；改变的是 paired variance 和面向任务总体的探索性推断。不是 confidence coverage 实验。初始 covariance 实现漏 factor 2，正式结果前已修正并由置换小例检查。

**产物／入口：**同一披露产物（本地来源 `artifacts/reports/information_disclosure_replay.json`；未随公开包分发）；`src.information_disclosure_replay`、`src.verify_public_paper.independent_disclosure_check`。

### F29：公开论文整合与独立数值复核

**执行内容：**整合 criterion→task→comparison 的不同目标，独立重算公开 CSV、item labels、共享错误、oracle 单位、repeat inventory、保存 audit rows 和 LP；原稿、数值表、来源哈希、局部 corruption tests 对齐。

**当前结果：**工作论文和可复算 supplement 已完成，本轮再次确认 4,916 判断／2,458 criterion／494 任务、四行主表、36 个 audit rows、六组配对和全部披露 witness。它不是第 5 个独立数据集，不能把重算次数累计成科学样本。

**边界：**文稿已写不等于投稿、同行评审、许可检查或公开仓库已经同步。没有通过此论文确认职业 construct validity、专家工时或任何 C 政策效果。

**产物／入口：**论文（本地来源 `output/public_evaluation_paper.md`；未随公开包分发）、独立验证（本地来源 `artifacts/reports/public_paper_verification.json`；未随公开包分发）；`src.verify_public_paper`。本轮调用其函数，不覆盖保存报告。

## 7. 两条历史候选筛选：一条因资格问题撤回，一条是有边界的负结果

### F30：电子表格接手筛选——工程夹具保留，参与者门槛未通过

**输入／方法：**公开 SpreadsheetBench 来源，六个候选任务各多个实例，按可支持静态操作筛选；独立重建参考，注入局部／系统错误，生成 worksheet 夹具、scratch／handoff／location 条件和计时日志。它是历史“screen route A”，不是本报告前述审计研究 A。

**结果与修正：**生成 90 个夹具 workbook；最初四题／12 实例／20 包通过，后来发现 61-4 三实例的输入中已含完整答案，均能重建 11 个非空目标行。排除后仅 `23-24`、`28-7`、`280-17` 三题／9 个候选实例／15 个 reviewed packets，低于四题门槛；`60-7`、`440-24` 的参考问题另隔离。历史20包目录保留，不表示仍可全部发给参与者。

**边界：**零人类会话、零实测人工时间；全部损坏是注入，不能估自然模型错误、返工效率或职业代表性。value pass 不等于完整交付验收，隐藏结果表等反例已促成最低结构修复；通用错误高亮的新颖性也撤回。

**产物／入口：**修正总表（本地来源 `artifacts/differentiation_screen/summary.json`；未随公开包分发）、独立 critical review（本地来源 `artifacts/differentiation_screen/critical_review.json`；未随公开包分发）、validation（本地来源 `artifacts/differentiation_screen/route_a/validation.json`；未随公开包分发）；`src.handoff_screen`、`src.differentiation_sources`。

### F31：Rubric 与 preference 流程筛选——主要选择不变，不能泛化为平台无价值

**输入／方法：**JudgmentBench assignment／annotations，3,393 行，53 位到达者，1,134 reached expert-task blocks、1,023 full blocks；四种 task/block 权重×保留/去除 >1,800 秒记录设定，skip-cost 敏感性、missing bounds、bootstrap 与 332 个删除影响检查。历史“screen route B”与当前面板诊断 B 无关。

**保存且复核的结果：**rubric 588 reached／513 full，preference 546／510；严格 order recovery 38.40% 对 66.86%。rubric 的 1,539 次比较为 591 对、468 错、480 平分；不能把平分当错误后与别的指标混称 accuracy。四主设定与 332 删除检查都保留 preference 选择。

**重要限定：**312 条 skipped 的劳动为零或未观察；分钟效率依赖额外假设。七个任务 rubric completion/reached 低于80%，是描述性覆盖缺口。若53人原计划各30题，1,590 slots 对1,134 reached 差456；不能将未到达 slots 全当退出或按方法均摊。相同 expert-task 两方法均做的块数为零，无法当自身配对因果实验。

**当前状态：**筛选 gate 未通过，停止将该已测排序结果升为新主线；这不证明平台流程没有其他研究价值。原实现增设的“大类别80%且四设定都换选择”是操作化限制，不能冒称用户原始要求的逐字规定。

**产物／入口：**platform results（本地来源 `artifacts/differentiation_screen/route_b/results.json`；未随公开包分发）、block CSV（本地来源 `artifacts/differentiation_screen/route_b/blocks.csv`；未随公开包分发）、当前筛选报告（本地来源 `output/differentiation_screen.md`；未随公开包分发）；`src.platform_protocol_screen`。本轮核对计数、四设置、保存影响检查；未重抽 bootstrap。

## 8. 知识迁移：实际工程执行与未发生的科学实验

### F32：三个合成工作流及独立数值验收

**输入／方法：**价格修订、同规则改布局、固定合同边界三个研究者合成 workbook+memo。每案五核心状态：正确、局部错误、系统错误、修复成功、修复损坏；另加合法变体。Artifact Tool 构建，LibreOffice 独立配置重算实际提交，Python 独立算目标。

**结果：**15/15 核心状态、3/3 合法变体判定符合合同；3/3 输入变动探针实际重算通过。固定合同正确收入18,000，错误套新单价25,000被检测；历史实际值及跨文件一致性有检查。六个输入／正确视图完成外观 QA。

**边界：**不是正式职业案例或真实 model outputs；只验指定数字、basis、公式存在和固定事实，不认证自由 prose、所有公式变体或未来输入。六案／三十状态专业门槛仍未通过。

**产物／入口：**workflow validation（本地来源 `artifacts/knowledge_transfer/workflow/researcher/validation.json`；未随公开包分发）、workflow manifest（本地来源 `artifacts/knowledge_transfer/workflow/manifest.json`；未随公开包分发）；`src.transfer_workbooks.mjs`、`src.transfer_acceptance`。本轮查保存18条 fixture与3 probes，不重算 workbook。

### F33：共同材料、联合评分信息及真实／合成来源分离

**方法：**G0/G1/G2 的共同源文件和 summary 哈希一致；G2 多给 within-output joint report。财务两种 3×3 矩阵具有相同逐项汇总、全项通过人数分别1和0，是人为算术反例。

**公开实证：**另从 JudgmentBench 重复 human 输出中按固定 ID 规则选例；206 个 repeated outputs 中30个仅凭 full-credit marginal counts 无法确定全项通过人数。选中 `output_000024` 的两条真实人评给出边缘全通过人数界 [0,1]、实际值1。

**边界：**公开例来自法律评分，不是新的财务专家数据，不使 G2 的真实财务信息 gate 通过；示例不是随机代表性样本。共同二元均值和人数已恢复票数，重复展示票数本身不是新信息。

**产物／入口：**materials manifest（本地来源 `artifacts/knowledge_transfer/materials/manifest.json`；未随公开包分发）、公开 joint example（本地来源 `artifacts/knowledge_transfer/materials/researcher/public_joint_example.json`；未随公开包分发）；`src.transfer_evidence`。

### F34：封包、异常、输入隔离与失败路径演练

**方法／结果：**确定性 compiler 构建 G0 demo、G1/G2 cards、partial、empty 五种 packet；格式失败两次后保留 technical_failure；禁止 raw G2／target feedback，拒绝特定重复提交。源哈希、磁盘 input.json 参数、路径逃逸、额外缓存、嵌套报告 bypass 和 packet freeze 都有验证；源／代码变化生成新 build。

**边界：**这是接口／枚举文件表面检查，不是任意文本语义泄漏证明或操作系统级 sandbox。script timestamps 不是专家时间。G1/G2 卡片由开发者写，不能称真实专家知识。

**产物／入口：**pipeline drill（本地来源 `artifacts/knowledge_transfer/pipeline/drill.json`；未随公开包分发）、整包 verification（本地来源 `artifacts/knowledge_transfer/verification.json`；未随公开包分发）；`src.transfer_evidence`。

### F35：六条真实文件流——执行发生，但知识没有驱动决策

**方法：**记录源文件改动与哈希，将脚本轨迹送入 mock compiler；G0/G1/G2 各在两个目标目录读取冻结 packet，实际生成 workbook+memo，再独立评分，共六条 linked execution。

**结果：**六条均满足合成合同；保存字段 `knowledge_affects_executor=false`、`real_model_runs=0`、`real_expert_sessions=0`。脚本 wall-clock 约 .65–.67秒，重算约 .52–.53秒。

**解释：**不能以全通过声称三种知识采集方法有效、等效或 G0 强基线已验证。脚本按内置规则执行，memory 只用于接口；时间不包括真实推理、专家劳动或部署等待。

**产物／入口：**六条 linked report（本地来源 `artifacts/knowledge_transfer/pipeline/linked_demo/report.json`；未随公开包分发）；`src.transfer_evidence` 的 linked-demo／verify-only 流程。

### F36：72／48 donor 分配、ITT／缺失演练及资源精度情景

**方法：**两个技能层×六源批次，共 12 区组；三臂设计各 24 名 donor、总计 72 名，两臂备选各 24 名、总计 48 名。每个区组内各研究臂分配 2 名 donor；三张测试表×8题×两次运行。三组计划1,152 main+192 ablation+48 baseline=1,392；两组768+96+48=912。设计 CSV 已生成，24 个 target ID 仍是空任务槽，不是已完成材料。

**结果：**两份 allocation／target／run 清单结构验证通过；最终双评规划2,784／1,824。合成 complete／missing outcome drills 分别保留 empty fallback、timeout、withdrawal 和 technical missing；先按题再按 donor 平均。合成三组 G1−G0=11.198pp、G2−G1=3.646pp；两组 G1−G0=8.854pp，**均为人为生成的程序演练数，不是观察到的 treatment effect**。

**推断与资源边界：**Neyman normal interval 是近似，conditional sharp-null permutation p 不是 mean-effect CI；未知结果 [0,1] bounds 不是 CI，不能用 complete-case 替代 ITT。三组工时情景771.12–993.84、两组618.72–764.64小时含未实测 overhead；$100/h 是假设。每组24人，假设 donor SD .15／.25 的半宽约三组9.71／16.18pp、两组8.49／14.15pp，不是已证实功效。

**产物／入口：**72 donor audit（本地来源 `artifacts/knowledge_transfer/design/full_72/audit.json`；未随公开包分发）、48 donor audit（本地来源 `artifacts/knowledge_transfer/design/fallback_48/audit.json`；未随公开包分发）；`src.transfer_design`。本轮读表并加总实际已生成 design slots，未重跑合成 permutation。

## 9. 工程、研究审查和近期数学检查

### F37：测试、契约刷新、外部复现包、报告与提案构建

**实际执行：**源版本／license／prompt／安全预算检查，parser、retry、spend ceiling、whole-task sharding、等价计数、数学小例、文件隔离、图像／PDF 文本与链接验证；形成公开 release、技术报告和多版 one-pager。报告重绘与相同 JSON 的图像副本不算新的科学实验。

**历史里程碑：**真实评审阶段 suite 从14发展至138等；exact／paired阶段179、188；readiness阶段 full196、额外 verifier13、isolated public122 passed/22 raw-data skips；screen阶段237 passed/13环境skip及另环境补测；知识模块95 distinct targeted checks通过（含另环境18个 openpyxl checks）。这些是不同代码时点／环境，**不能相加为累计独立测试总数，也不能称本轮完整 suite 通过。**

**本轮实际检查：**公开函数核查成功；bundled Python 首次因无 matplotlib 无法导入完整 verifier，换现有 `.venv` 后成功，未安装依赖。另在公开发布 checkout 执行 headline verifier，通过后运行测试：122 passed、22 skipped，后者为 19 项缺 RuVerBench 原始数据与 3 项缺 JudgmentBench；49 个科学代码、测试、数据及旧报告文件前后哈希一致。这只验证公开子集，不是全部历史实验重现。readiness contract refresh 保存四份旧 JSON 数值 hash 不变；它只更新解释，不新增数值实验。知识 release 的 code/publication 检查证明可分发原型，不证明专家迁移效果。已做的 literature／fellowship 条款和七路线比较是研究审查，不是运行过的 C RCT。

**产物／入口：**readiness checks（本地来源 `artifacts/reports/research_readiness_checks.json`；未随公开包分发）、[公开 headline 核验](https://github.com/jy01294776/apex-decision-resolution/blob/main/artifacts/reports/public_headline_verification.json)、知识 release 记录（本地来源 `output/knowledge_transfer_repository_release.md`；未随公开包分发）、完整日志（本地来源 `work/progress.md`；未随公开包分发）；`src.refresh_evidence_contracts`、`src.verify_public_results`、`src.verify_public_paper` 及各对应 tests。

### F38：两阶段 panel 估计的微型精确算例

**执行内容：**近期 roadmap 的可选附录定义固定任务上的 expected-panel paired gap：独立 Bernoulli 抽任务，再收预先固定数量的独立完整三人面板；核对差分估计器的均值、方差和 expected-cost allocation 代数。两任务离散算例枚举得到均值3/20、方差101/400，与公式一致。

**边界：**这是小例代数检查，非新理论、新算法性能或真人 panel 结果。要求 task inclusion 相互独立、panel 同一抽样机制且跨任务无共享随机效应；fixed-size sampling、共享专家和自适应 r 需要协方差／联合概率。增加原始票数再多数表决会改变目标，不能替代平均固定三人 panel 结果。

**产物／入口：**roadmap 附录（本地来源 `output/project_research_roadmap.md`；未随公开包分发）。该算例本轮未重新执行；没有单独保存可复跑脚本，故复现完整性低于核心公开 verifier，不作为实证 headline。

## 10. 当前允许使用与必须停止使用的表述

| 可以据现有结果写 | 必须改正的旧表述 |
|---|---|
| 同一 criterion 判断在不同任务 aggregation 下产生不同分数偏差 | 合取一定向下偏，或所有模型统一向上校正后排序不变 |
| 在声明假设与选定公布字段下，APEX LP 留下6/7相邻排序未识别 | 官方真实排名错了、一定发生翻转，或已审完全部公开信息 |
| 名义审计筛选曾出现相邻预算通过，匹配覆盖后只保留20%预算信号 | 已证明普遍／稳定节省人工，或从未出现任何正结果 |
| 237 labels 和959 labels 是不同 oracle 审核范围 | 同样预算的人工完整审题只能抓30%错误 |
| 固定边缘分数的 pairing 影响协方差与精度 | 没有 pairing 时固定均值排序本身未知 |
| repeated output 描述参考不一致 | 已有充分独立三人面板，可识别全榜新panel翻转概率 |
| 接手原型剩3题／9实例／15 reviewed packets | 四题／20包仍通过全部参与者资格 |
| 三个合成工作流和六条脚本文件流通过指定合同 | G0/G1/G2真实受体模型效果已得到验证 |
| 72／48 donor 是已生成且检查的未来设计 | 已招募这些专家、执行1392／912个模型运行或证实工时节省 |

**仍未执行的核心研究：**独立校准后的新 paired-residual／cost-aware 审计候选；新职业成果的完整主 panel 与概率复 panel；以当前成熟 grader 为起点的追加评分 versus 来源支持澄清 RCT；真实 G0 自动提炼与受体预试；随机专家知识采集、未见任务执行、盲态终末验收。它们可以利用上述代码与经验，但必须独立记录新数据、预算和验证结果。

## 11. 复现、遗漏边界与后续动作

核心只读检查可从仓库目录运行：

```bash
.venv/bin/python -c 'from src.verify_public_results import verify; print(verify())'
.venv/bin/python -c 'from src.verify_public_paper import verify; r=verify(run_lp=False); print(r["inventory"]); print(r["independent_disclosure_check"])'
```

第一条重新解 LP 和指定精确决策场景；第二条读取公开 CSV／item labels／保存 witness，不重跑 audit Monte Carlo，也不覆盖已有报告。完整 historical runner 可能写回产物或触发模型调用，应先读入口和预算规则，不宜盲目批量运行。

本报告没有逐行重新验证每份 provider 原始文本、每条历史日志和全部动态网页，也没有重复所有 costly simulation。历史费率和账单字段不等于当前官方价格；本报告不更新价格。若一个结果仅在历史日志中而无独立产物，已明确降低复现地位。机器清单将实际命中的文件／代码和本次排除的包装副本分开，避免声称逐文件审完第三方依赖。

下一步按 v9 的 A+B 主目标完成专业任务可得性、参考协议和精度预试，再冻结正式样本量与成本比较。保留阴性结果和撤回记录；新的 A+B 或 B+C 计划不能将这些旧结果改名为前瞻效果。C 和真实 G0/G1 保留为有单独资源门槛的后续研究。

完整本地证据路径见配套清单；文档展示、公开发布范围与最终交付检查另见[发布记录](https://github.com/jy01294776/apex-decision-resolution/blob/main/docs/release_validation.md)。本次整理没有改写原始数据或保存的科学结果数值。
