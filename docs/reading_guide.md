# Mercor fellowship 文献阅读指南：把 A+B 做成可辩护的增量研究

更新：2026-09-08。本文服务于当前选择：**A「固定参考下的高效审计」与 B「独立参考复评诊断」作为主申请；C「追加评分与 rubric 澄清的等预算实验」及 B+C 保留为条件扩展。**阅读目的不是证明尚无人研究 grader uncertainty，而是明确哪些方法必须继承、哪些验证仍能产生新证据。

这是有针对性的原始文献指南，不是系统综述，也不据此保证新颖性或录用。出版年份区分预印本、在线发表和正式卷期；章节依下方链接版本。已有设计与证据分别见[当前提案](fellowship_proposal.md)、[证据概览](fellowship_evidence.md)和[完整分析报告](completed_analysis_report.md)。这些文件中的建议不等于已完成结果。

## 阅读顺序：先找最强反问，再读方法

建议先安排约半小时预读下面的背景材料；这是阅读安排建议，不是实测耗时。八篇核心按 **Gao → Riley → Guerdan → PPI++ → StratPPI → Active → Ao → Wang** 阅读；第一遍只读指定章节、图表与局限，第二遍再核实现所需证明。前面三篇决定“为什么还值得做”，中间四篇决定“怎样正确做”，Wang 决定“统计改善有什么决策价值”。熟悉 PPI 的读者可以先跳过第 4 篇。

后面的补充材料按需要读：涉及专家质量与终末验收，读 IS/MS/POM 组；决定启动 C，再精读 MicroTalk、CSCW 2018 与 Huynh。不要在一页申请中塞进所有文献。

## 背景预读：Mercor 已经做到哪里，我们的公开数据代表什么

**APEX 与 APEX-Agents。**先看 [APEX 官方方法页](https://www.mercor.com/apex/methodology/)，再读 Bertie Vidgen 等的 [*APEX-Agents*](https://arxiv.org/html/2601.14242v3)（2026 预印本），重点 §3.3 的 rubric/gold output、§3.5 的独立专家执行基线，以及评估方法和 judge 验证。它说明职业任务如何从产出变成评分，也显示独立专家检验和实际完成时间并非空白。**任务完成工时不能当作评分工时**；原版论文的验证样本和榜单不能当作 1.1 的当前结果。我们借用其任务、资料与验收语境，不把自己的 RuVerBench 结果外推为 APEX 的错误率。

**必须补读当天的新公告。**Austin Bennett、Bertie Vidgen、Arnav Garg、Akul Datta 的 [*Introducing APEX-Agents 1.1*](https://www.mercor.com/blog/introducing-apex-agents-1-1/) 是 **2026-09-08 的官方技术公告，非同行评审论文**。读 “Task updates” 与 “Judge model changes”：三轮领域专家审查修改任务资料；GEPA 优化 judge；共手标 1,407 个 rubric item，**其中 354 个作为留出验证集**，并比较三位独立人工评分者。公告同时报告 false negative rate 从 5.3% 升至 8.0%，表明不同风险可能需要权衡。

这已经覆盖“澄清任务、独立人工评分、优化 judge”的实际应用。**我们的解释：**公告同时修改任务输入、solver 指令和 judge，不能识别冻结成果上“买追加评分还是买澄清”的因果效果。A+B 应提出审计推断与参考敏感性的明确检验；C 若开展，应识别动作选择及其风险和成本，不声称首次将专家带入评估。

**RuVerBench。**Yangda Peng 等的 [*Can LLM-as-a-Judge Reliably Verify Rubrics in Agentic Scenarios?*](https://arxiv.org/html/2606.29920v1)（2026 预印本），优先读 §3 的数据与人工标签、实验和策略分析；对照[作者数据卡](https://github.com/THU-KEG/RuVerBench/blob/main/DATASET_CARD.md)。公开评分总体含 494 个案例、2,458 个 rubric 验证项，涵盖 Deep Research 与 Agentic Coding。它适合验证逐项 grader 表现及固定参考下的回放。我们已有工作可研究项级验证如何连接到任务分数和比较；**公开最终标签没有自动提供独立专业面板或真实评分分钟**。不能把标签揭示次数称作节省人力的实测结果。

## 八篇核心精读

### 1. Gao、Sicilia、Shi：先回答“固定参考下，你比现成方法多了什么？”

Mingqi Gao、Anthony Sicilia、Weiyan Shi，[*Which Metrics Save the Most Human Annotation? Prediction-Powered Evaluation and Meta-Evaluation*](https://arxiv.org/html/2608.26638v2)。2026-08-27 首发、08-30 v2；[arXiv 作者记录](https://arxiv.org/abs/2608.26638v2)注明 EMNLP 2026 Main 接收，本指南未核到正式 proceedings 条目。**读 §4、§5、§§6.2–6.4、Limitations、Appendix C。**

它已将 PPI 用于系统比较，分析配对/非配对设计，并以 PPSR 衡量自动指标可节省的人工标注；六个 WMT 数据集提供完整人工分数上的回放验证。局限包括小标签样本的校准问题、估计 λ 后忽略其影响可能造成乐观方差，以及未直接建模评分者分歧。

**借用：**把同任务的模型差作为目标，复现有竞争力的方法和保存未解决结果。**不能宣称：**首次用少量人工校正模型比较，或首次发现配对有价值。A 的增量要落到职业任务、正确抽样、实际成本与小样本表现；B 才进一步考察参考变化。开发期冻结 λ 是设计保护，不是单独的方法发明，也不自动解决所有覆盖问题。

### 2. Riley 等：B 最直接的设计前例

Parker Riley 等，[*Finding Replicable Human Evaluations via Stable Ranking Probability*](https://aclanthology.org/2024.naacl-long.275/)，**NAACL 2024，4908–4919**。[全文](https://arxiv.org/html/2404.01474)：**读 §4.2、§5、§6.1.5、§7.4。**

该文用专业译者 MQM 数据研究重复评价的排序稳定性，定义 Stable Ranking Probability，并在固定标注次数下比较“更多不同项目”与“同一项目更多评分”。因此，排名复现、评分者配置和普通标注预算比较已有直接研究。其比较主要从已有评分表构造重复研究；不同重抽样不等于新招募的独立面板，标注次数也不等于同工时预算。

**借用：**明确重复研究的单位、同题模型配对、评分者分配和任务覆盖。**不能宣称：**首次研究换评分者后排名稳定，或首次比较多题与多评分者。B 更有价值的问题是：预先冻结的审计优先级，是否对应在独立职业参考中仍可重复的任务级偏离，而非只重算整体相关系数。

### 3. Guerdan 等：人类分歧不全是可被平均掉的错误

Luke Guerdan、Solon Barocas、Kenneth Holstein、Hanna M. Wallach、Steven Z. Wu、Alexandra Chouldechova，[*Validating LLM-as-a-Judge Systems under Rating Indeterminacy*](https://papers.nips.cc/paper_files/paper/2025/hash/a309239c11a28c597d050bd4a1752d32-Abstract-Conference.html)，**NeurIPS 2025**。[全文](https://arxiv.org/html/2503.05965)：**读 §3、§§4.1–4.2、Appendix G。**

它区分一个评分者可认为合理的多个答案与强制单选结果，研究 elicitation、aggregation 和一致性指标如何影响 judge 选择及下游结论。实验中真实人类 response set 不可直接观测，因此包含从强制选择数据重构集合和敏感性分析；不能把所有实验视为直接采集的新面板完整 response set。

**借用：**保留可接受的替代解释、无法判断和参考协议，不仅保存多数票。**不能宣称：**首次考虑人类参考不确定性。B 的重复偏离是相对于指定参考机制，不是客观真理；第二面板不能自动裁定第一面板错了。单靠分歧大小也无法识别究竟是知识不足、规范模糊还是合法偏好差异。

### 4. PPI++：明白估计器为什么有效，以及保证是什么层级

Anastasios N. Angelopoulos、John C. Duchi、Tijana Zrnic，[*PPI++: Efficient Prediction-Powered Inference*](https://arxiv.org/html/2311.01453v2)，**2023 预印本，2024-03-26 v2**；本指南不附未经核实的会议归属。**读 §2、§4、§6 的 power tuning 和 §7 实验；实现前核对附录条件。**

其核心是预测辅助的残差校正及 λ 调节，提高推断效率。文中明确有标签与无标签样本的分布、独立性和渐近条件；数据依赖 λ 有相应理论，不能据此承诺任意很小样本的精确覆盖。

**借用：**成熟估计器、human-only 退化基线及与目标相符的方差。我们的任务结果即使由多条 criterion 合取形成，其跨任务均值仍可用合适的均值推断。**不能宣称：**非线性评分使 PPI 不适用，或任务级 PPI 是新方法。固定有限总体无放回抽样与文中总体抽样设定需分别处理，不能只换数据后照搬区间。

### 5. StratPPI：分层与“把标签给更有用的组”已有正式基线

Adam Fisch、Joshua Maynez、R. Alex Hofer、Bhuwan Dhingra、Amir Globerson、William W. Cohen，[*Stratified Prediction-Powered Inference for Effective Hybrid Evaluation of Language Models*](https://proceedings.neurips.cc/paper_files/paper/2024/hash/c9fcd02e6445c7dfbad6986abee53d0d-Abstract-Conference.html)，**NeurIPS 2024**。题名采用 proceedings 记录；[PDF](https://proceedings.neurips.cc/paper_files/paper/2024/file/c9fcd02e6445c7dfbad6986abee53d0d-Paper-Conference.pdf)标题存在措辞差异。**读 §3、§4，尤其 §4.3；再读实验和附录中的 Chatbot Arena 比较。**

它结合分层、层内调节参数与标注预算分配，处理不同组的 proxy 质量差异；固定参数下的最优分配及渐近推断有明确设定。文中的预算首先是标注样本配置，不自动覆盖全部专业劳动成本。

**借用：**开发期确定分层、明确层权重、保留正采样概率，比较同目标下的覆盖和宽度。**不能宣称：**首次按 grader 风险分层或优化人审分配。若当前数据没有收益，应报告适用边界；不能把一次负结果说成选择性审计普遍无效，也不能忽略覆盖下降只宣称区间更窄。

### 6. Active Statistical Inference：选择性采样必须和推断共同设计

Tijana Zrnic、Emmanuel J. Candès，[*Active Statistical Inference*](https://proceedings.mlr.press/v235/zrnic24a.html)，**ICML 2024，PMLR 235，62993–63010**。[arXiv 最新 v3](https://arxiv.org/html/2403.03208v3)为 2026 修订，不能把修订年份当作首次发表年份。**读 §§4–7，尤其 §7.2；§8 检查真实数据应用及失败情形。**

论文已研究用预测残差相关的不确定性指导采样，以及非均匀采样下的 batch/sequential 推断。其应用包含调查、人口普查与蛋白质组数据；最新修订还展示不佳预测模型可能使主动采样劣于均匀 PPI。采样收益依赖预测和设计，不是“越不确定越值得审”的普遍规则。

**借用：**明确采样概率、学习与评估的边界、所用置信区间的条件。**不能宣称：**主动残差配置或训练分离本身新颖。对 A 应预测模型配对差的残差，而不是任一单份答案的错误；同题两个模型共同被高估可能在比较中抵消。

### 7. Ao 等：只在真的需要序贯选择时继承其保证

Ruicheng Ao、Hongyu Chen、Siyang Gao、Hanwei Li、David Simchi-Levi，[arXiv 记录题名 *Best Arm Identification with LLM Judges and Limited Human*](https://arxiv.org/abs/2601.21471v1)，**2026 预印本**；[正文标题](https://arxiv.org/html/2601.21471v1)末尾另有 “Audits”。**读 §§3–5 的时序、校正和置信序列，§6 实验，Appendices C–E。**

该文处理有偏 LLM proxy、有限人审与 best-arm identification，包含逆概率残差校正和 anytime-valid 推断。§6 是合成环境；关键分配结果固定 arm 和平均审计率，并依赖条件残差二阶矩。主流程先选择 arm，再得到 context。

**借用：**有偏 proxy 不能直接决定模型胜负，选择性人审需有效校正；若做序贯停止，按原时序验证或重新证明。**不能宣称：**首次有限人审下可靠选模型。看完 context 再选择 arm、改成有限总体无放回或加入非均一工时，都不能仅靠保留权重就继承全部原保证。当前 A 优先固定预算，序贯版本可后置。

### 8. Wang、Ipeirotis、Provost：把“更准”变成有定义的决策收益

Jing Wang、Panagiotis G. Ipeirotis、Foster Provost，[*Cost-Effective Quality Assurance in Crowd Labeling*](https://doi.org/10.1287/isre.2016.0661)，**ISR 28(1)，2017，137–158**。**读 §§3.1–3.2（p141）、§§5.3–5.4（pp145–146）、§§6–8（pp146–155）。**

论文先定义误分类成本，再研究标签获取与质量保障；CostV 衡量预期绝对成本变化，因此最不确定的项目未必有最高追加标注价值。验证包含模拟、真实标签池回放，也有 120 位 oDesk worker 的随机定价实验，不能说它完全没有真实成本干预。

**借用：**事前区分错误接受、错误拒绝、未解决及成本；C 的追加评分组必须是可信且有竞争力的政策。**不能宣称：**首次比较预算下的质量改善，或把 CostV 移植一下就解决 rubric 澄清的价值。总体模型排序与单份成果验收是不同决策，两者的损失函数和有效基线不能混用。

## 补充一：参考校准与真实成本的最近边界

这组用于防止把已有技术换一个名字当作增量，不要求在主申请逐篇展开。

| 来源与优先读的位置 | 已研究、验证边界 | 我们借用什么；不能宣称什么 |
|---|---|---|
| Chen Feng 等，[*Noisy but Valid: Robust Statistical Evaluation of LLMs with Imperfect Judges*](https://arxiv.org/html/2601.20913v1)，2026；[OpenReview 条目](https://openreview.net/forum?id=hEhxreaLdU)，ICLR 2026。读 §§3–5 的认证设定/理论、实验、Appendix E 的校准代价。 | 用有限人工校准数据估计 judge TPR/FPR，把这些估计的不确定性带入失败率认证；真实数据含 Jigsaw、Hate Speech、SafeRLHF。其人类校准参照的可靠性仍是设定的一部分。 | 校准成本及其不确定性不能忽略。这里的 calibration uncertainty 不等于 B 的新专家面板变异；不能宣称首次有噪 judge 的统计认证，也不能把单模型阈值认证直接当成我们的完整配对方案。 |
| Anastasios N. Angelopoulos、Jacob Eisenstein、Jonathan Berant、Alekh Agarwal、Adam Fisch，[*Cost-Optimal Active AI Model Evaluation*](https://arxiv.org/html/2506.07949v1)，2025 预印本。读问题设定、成本约束与分配算法、实验。 | 不同质量和成本评价源的主动配置已有直接方法；目标依赖所指定的高质量评价源。本文未核实其后续正式会议状态。 | 比较真实工时前应读。加一个 cost 变量或配置弱/强评价源不够新；它也不等于源资料约束下的 rubric 澄清 RCT。 |
| Abhishek Divekar、Anirban Majumder，[*PRECISE: Reducing the Bias of LLM Evaluations Using Prediction-Powered Ranking Estimation*](https://doi.org/10.1609/aaai.v40i47.41427)，AAAI 2026；另见 Divekar 的 [2026 扩展摘要](https://arxiv.org/html/2606.05308v1)，§3。 | 检索排序中的 PPI、领域专家时间与生产验证已有先例。扩展摘要报告 100 份人工标签约需两小时及生产对照。扩展摘要和双作者正式论文须分开引用。 | 真实分钟和部署验证本身不构成首次贡献。可借用操作指标与生产决策验证思路，但其检索目标不是职业交付合取验收；不得混称同一实验。 |

Noisy but Valid 的 arXiv 记录注明 ICLR 2026 接收，前轮已核到会议 PDF；本次重开 OpenReview 返回浏览器验证页，正文核对使用上表 arXiv 全文，不声称本次重新读过评审讨论。

## 补充二：用户提供的 IS/MS/POM 文献如何进入设计

这组最重要的共同启示是：**不把真值输入算法，仍然需要某种外部依据验证算法；专家之间更一致，也不等于更接近正确。**它们能帮助设计能力平衡、独立验收与过程记录，却不能替我们证明真实职业成果中任何人类聚合都可靠。

| 文献、出版状态与读法 | 已解决和验证边界 | 对 A+B / C 的具体用途 |
|---|---|---|
| Junming Yin、Jerry Luo、Susan A. Brown，[*Learning from Crowdsourced Multi-labeling: A Variational Bayesian Approach*](https://doi.org/10.1287/isre.2021.1000)，ISR 32(3)，2021，752–773。读 §3（pp757–758）、§5（pp762–768）、§6.3（pp770–771）。 | 学习多标签与 worker 质量；shared structure 指同一 worker 跨标签共享质量参数，不是任意多位 worker 的相关错误。真人部分每题收十份标签再重抽；重复模拟并非独立新面板。 | 记录 rater ID、每题重复数与共享资料，分清任务数、评分次数和独立专家数。借用质量建模思路；不能把标签节省写成专业分钟节省。 |
| Tomer Geva、Maytal Saar-Tsechansky，[*Who Is a Better Decision Maker? Data-Driven Expert Ranking Under Unobserved Quality*](https://doi.org/10.1111/poms.13260)，**POM** 30(1)，2021，127–144。读 §3（pp133–135）、§4（pp136–137）、§6.1（p141）。 | 通过留一专家伪参考评价专家；与真实质量的关系依赖共同案例分布、独立误差及参考准确率条件。主要验证含真实案例上的模拟专家；独特正确意见可能被共识低估。 | 不把多数票当自动真值，不仅靠“与其余人一致”评价独立专家。它属于 POM，不能误写为 ISR；也没有解决任意相关错误下的可靠排名。 |
| Wanxue Dong、Maytal Saar-Tsechansky、Tomer Geva，[*A Machine Learning Framework for Assessing Experts’ Decision Quality*](https://pubsonline.informs.org/doi/10.1287/mnsc.2021.03357)，**MS：online 2024-10-15；2025 卷期 71(7)，5696–5721**。读 §§3–5、§6.3.3、§7–8。 | 历史上不同专家处理互不重叠案例，结合少量真值估计决策质量。真人研究为 40 位 AMT worker 的评论分类；质量和相关错误操纵主要为半合成，医疗例子不是临床 RCT。 | 用独立事前校准帮助能力平衡，保留直接准确率基线与小样本不确定性。评分能力不等于澄清能力；不能按 C 的终末结果给专家排名，再用同一结果证实该排名。 |
| Inbal Yahav、Anat Goldstein、Tomer Geva、Shahar Meir、Onn Shehory，[*Quality Control for Crowd Workers and for Language Models: A Framework for Free-Text Response Evaluation with No Ground Truth*](https://pubsonline.informs.org/doi/10.1287/isre.2023.0426)（AQER），**ISR，online 2025-09-23**。当前核到 Articles in Advance，未确认正式 2026 卷期。读 §2、§§4.1–4.4、§§5.1–5.2、§6.1.3、§6.2、§7.2。 | 算法不读取真值，验证仍用教师/专家评分；新增真人数据的评分专家也参与问题构建。适用事实型短回答、一个正确答案可多种表述；严重相关错误及实质多解有边界。 | 借鉴无真值质量估计及压力测试。终末参照应说明来源、盲态和独立程度；独立外部验收是我们的额外设计，不是 AQER 已保证职业产出的客观真值。 |
| Dov Te’eni 等，[*Reciprocal Human-Machine Learning: A Theory and an Instantiation for the Case of Message Classification*](https://pubsonline.informs.org/doi/10.1287/mnsc.2022.03518)（RHML），**MS：online 2023-11-14；2026 卷期 72(1)，167–192**。读 §4.2、§§5.1–5.2、§6.2；[正式卷期](https://pubsonline.informs.org/toc/mnsc/72/1)。 | 设计科学迭代和三位参与开发的专业人员重复测量，保留末批未见数据；不是跨专家随机对照。知识表示与行为变化提供过程证据，专家标签仍是弱参照。 | C 若开展，记录澄清依据、知识变化和证据使用，另做盲态终末验收。注意力/行为变化不能单独证明因果机制；作者 2026 卷期不代表研究到 2026 才出现。 |

这些文献在申请中的作用应以设计动作体现：事前能力平衡、独立参照、相关错误压力测试和完整成本记录。仅在 related work 加上六个引文，不会补上这些验证。

## 补充三：只有启动 C / B+C 时才需第二轮精读

**MicroTalk 是必须正面比较的已有动作选择。**Ryan Drapeau、Lydia B. Chilton、Jonathan Bragg、Daniel S. Weld，[*MicroTalk: Using Argumentation to Improve Crowdsourcing Accuracy*](https://ojs.aaai.org/index.php/HCOMP/article/view/13270)，**HCOMP 2016，4(1)，32–41**。[原文 PDF](https://aiweb.cs.washington.edu/ai/pubs/drapeau-hcomp16.pdf)：读算法、Experimental Setup（PDF pp5–6）与预算实验（pp8–9）。它比较独立收集答案与异步交换理由/重审，在固定规则和已有 gold 下评估准确率。主要预算图按每题美元，而不是固定工作分钟；Assess、Justify、Reconsider 各付 $0.05，另有奖励，全部奖励是否纳入预算曲线的口径尚未完全确认。主要预算曲线由真实收集结果回放形成。

**借用：**把“再买标签”与“买交流/理由”作为完整政策比较，并报告训练、奖励、讨论和重审成本。**不能宣称：**首次在等预算下比较两种专家动作。C 更窄的区别在于职业资料约束、可复用澄清、冻结成果和独立终末参照；这些区别仍需显示有实质效果。

**CSCW 2018 已提出按分歧原因设计不同处理。**Mike Schaekermann、Joslin Goh、Kate Larson、Edith Law，[*Resolvable vs. Irresolvable Disagreement: A Study on Worker Deliberation in Crowd Work*](https://doi.org/10.1145/3274423)，**PACM HCI 2(CSCW)，Article 154，2018**。[原文](https://cs.uwaterloo.ca/~klarson/papers/CSCW2018.pdf)：读 §§2.2–3、§§8.2–8.3、§9.2。论文区分可消解与不可消解分歧，分析 deliberation，并讨论根据分歧来源改变支持方式；若干原因指标为讨论后的自报。这里已有“诊断之后采取不同动作”的概念，不能把 B+C 泛称为首次。

**借用与边界：**B 的观测分歧只能形成待验证的预测指标，不能直接命名为某种因果来源。真正有价值的 B+C 需要处理前冻结的诊断、随机化动作，以及留出任务上的政策价值比较；讨论后自报不能替代这条证据链。

**Huynh 等把 rubric 修改直接连接到 human–autorater agreement。**Jessica Huynh 等，[*Quantifying the Statistical Effect of Rubric Modifications on Human-Autorater Agreement*](https://arxiv.org/html/2605.06283v1)，**2026-05-07 预印本**。读 Figure 1、§§3–5 和文末限制：作者以既有人类评分为参照，主要给 autorater 使用修改后的 rubric，并非让独立专家在各处理组重新盲评的职业干预试验。我们可借鉴修改分类和配对比较；不能声称首次研究 rubric 改写，也不能把更高一致性等同于标准更有效。

**C / B+C 应承诺的增量是以下可检验的问题，而非已有动作的重新命名：**在原验收标准不变、正式成果冻结、专家资源口径相同的条件下，追加独立评分和源资料支持的可复用澄清，分别改善哪些错误接受、错误拒绝和未解决结果？哪一种处理前诊断能够在新任务上选对动作，并在计入诊断成本后优于全部追加评分、全部澄清和固定混合政策？

B 的原目标是模型配对差，C 的主要结果是单份成果验收风险，两者必须先对齐分析单位与结果。B 的任务级残差变异不是免费的 C 处理效应预测器；追加评分组也不能同时自动充当 B 的独立同分布参考面板。预试若不能产生稳定、资料支持的澄清或足够精度，应保留 A+B，停止扩大承诺。

## 一页 proposal 应引用什么

当前已交付的 [v9 proposal](fellowship_proposal.md) 使用 **Bennett、Ao、Gao、Riley、Peng 五个来源**。下表解释这五篇各自承担的作用；核心精读清单服务于研究设计，不要求全部挤入一页。参考文献不能替代算法比较或新的独立数据。

| 申请中的一句话要证明什么 | v9 对应引用 | 如何写出真正的区别 |
|---|---|---|
| Mercor 的职业评估已有独立专家复核和持续维护 | **Bennett et al. 2026：APEX-Agents 1.1 官方公告** | 研究其维护流程仍需回答的推断、参考敏感性与资源问题，不暗示 Mercor 尚未验证 judge。 |
| 选择性人工审计与可靠模型选择已有直接近邻 | **Ao et al. 2026** | 承认问题与方法上的近邻。此引用不代表 v9 采用其序贯算法，也不把其 anytime-valid 保证转移给我们的固定预算设计。 |
| 有限人工已可辅助 prediction-powered 模型比较 | **Gao et al. 2026** | 明确配对目标和有竞争力的既有基线；近邻不能只被引用却不参与方法比较。 |
| 更换评价配置会影响排序稳定性 | **Riley et al. 2024** | 把 B 定位为独立职业参考下、围绕审计优先级的预注册诊断；不要声称首次排名复现。 |
| 已有 preliminary evidence 的数据从何而来 | **Peng et al. 2026：RuVerBench** | 必须标明原始数据来源。我们报告的是自己在其公开任务与参考标签上的 grader 运行和分析；这些结果不是 APEX 的错误率或真实专家工时证据。 |

**因此，当前一页引用保持 Bennett、Ao、Gao、Riley、Peng。**StratPPI、PPI++ 与 Active 仍是长版方法和实际基线实现必须说明的基础；Guerdan 仍是 B 参考解释与测量边界的核心精读。Wang、Noisy but Valid、IS 专家质量组和 C 组放入长版研究说明或面试准备；若未来正式承诺 C，长版应正面比较 MicroTalk。阅读重要性与一页中是否列出，是两种不同排序。

## 读完后应能说清楚的四件事

1. **A 的目标是什么？**固定参考下的模型差、未来任务均值、未来面板结果是不同 estimand。换面板后区间不覆盖新差值，不自动证明原区间失效。
2. **B 的额外证据是什么？**同一冻结成果、明确专家抽样与分配机制、独立盲态复评、任务级关联及留出验证。不重叠专家不自动同分布，少量复评不能保证全榜对任意面板稳健。
3. **怎样知道节省是有效的？**同目标下同时检查覆盖、偏差、区间宽度、错误决策、正确解决、未解决和完整成本。公开标签回放只支持所声明的标签揭示预算。
4. **如果加入 C，是否真的多回答一个问题？**要有公平政策对照、原标准保真、独立验收和处理前诊断。仅有总体改善、共识提高或几段访谈，不足以证明“按不确定性来源配置专家劳动”的机制。

对当前 A+B 的判断是：方法部件大多已有，值得争取的是严谨、可复现的职业外部验证，以及审计收益在参考变化下的任务级诊断。是否形成会议级贡献，取决于这些新证据和近邻比较的实际结果；专业标签、真实时间或第二面板任何单一要素都不能提前保证新颖性。

## 核实范围与尚未确认事项

本指南使用原始论文的相关方法、实验和局限章节，结合项目内已有原文审查；本轮刷新了关键题名、作者、卷期/在线年份、2026 修订与 Mercor 新公告。未重跑论文作者代码，未穷尽文献，也未将搜索摘要当作阅读全文。章节细节应按链接版本复现；若版本改变，应重新核对。

按作品去重，共 **23 项主阅读来源：22 项学术文献（包含 8 篇核心精读）与 1 篇 Mercor 官方公告**。PRECISE 正式论文与扩展摘要作为不同学术条目分别计数；同一论文的 arXiv、DOI、proceedings 页面不重复计数。另链接 3 个辅助网页（APEX 方法页、RuVerBench 数据卡、RHML 卷期目录），以及 4 份本地项目文档；它们不计入主阅读来源。

- Gao 的 EMNLP 2026 Main 接收来自作者 arXiv 记录，正式 proceedings 未核到；Ao、PPI++、Cost-Optimal、RuVerBench、Huynh 此处不附未经核实的后续会议身份。
- AQER 已确认 ISR 在线发表，当前页面显示 Articles in Advance；不采用旧笔记中未核实的“ISR 2026 卷期”写法。RHML 已核实 2023 在线、2026 卷期。
- MicroTalk 预算图是否完整包含所有额外奖励/培训开支仍需追查，不能把其美元曲线当成全成本工时曲线。
- 官方 1.1 公告说明了团队报告的开发与验证流程；本文没有其全部原始评分数据，不能独立重算公告表现，也不从该公告推断 fellowship 录取概率或资源承诺。
