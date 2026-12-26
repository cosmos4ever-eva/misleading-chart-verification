# 误导性图表问答中的证据核验与纠错

当图表中的数字、模型写出的趋势摘要和最终答案相互矛盾，怎样判断该重读图表、重新计算，还是保留原答？本仓库保存毕业设计的文献调研、实验代码、原始回答与评分记录。

**当前进度**　已在 A800 上复现 VisDeception 的反转纵轴子集，完成轴向字段和趋势摘要的控制实验。下一步验证按错误来源补充证据的效果。自主纠错闭环仍在设计中。

## 阅读入口

|想了解什么|从这里开始|
|---|---|
|研究背景、早期尝试及技术路线|[毕业设计项目文档](毕业设计项目文档.md)|
|已有研究和可能的创新点|[论文精读与选题定位](AgentPilot/review/论文精读与选题定位.md)|
|主实验方法、结果与复跑命令|[VisDeception 复现记录](AgentPilot/vis_repro/README.md)|
|逐图错误与干预效果|[错误归因](AgentPilot/vis_repro/error_trace.csv) · [趋势摘要对照](AgentPilot/vis_repro/trend_results.csv)|
|直接检查原图与回答|[双 Agent 报告](AgentPilot/vis_repro/report.html) · [三组摘要对照页](AgentPilot/vis_repro/trend_report.html)|
|工具的适用范围|[刻度识别、几何测量与回退策略](AgentPilot/decision_check/README.md)|

克隆后在本地浏览器打开 HTML 文件，即可按题号查看图表、初答、变更后的答案与解释。Word 和 PDF 文件保留作为早期讨论稿，最新结论以 Markdown 和逐图结果为准。

## 主实验

使用同一套 Qwen3-VL-2B-Instruct 权重。提取器先看原图，生成坐标轴、序列点值与趋势摘要。求解器再独立接收原图、完整提取记录与原题，给出七档选项及解释。正常图和反转图分开作答，标签和配对关系仅用于评分。

**直答与双 Agent**　同一批 99 对有效题中，反转图七档答对数从 0 增至 20。误导图相对正常图增加的平均档位误差（DS）从 2.55 降至 1.60。另有 1 对因求解回答截断未计入这个比较。

**趋势摘要控制实验**　固定 200 份提取原文和原图，只改变可处理的摘要字段，重新运行求解器 600 次。以下按全部 100 对统计，未解析计错。

|摘要处理|反转图七档正确|反转图方向正确|正常图七档正确|两图七档均正确|
|---|---:|---:|---:|---:|
|保留原文|20%|25%|35%|11%|
|置空|8%|15%|33%|2%|
|首末差算式|14%|29%|34%|6%|

程序摘要让反转图改对了 6 个选项，也改坏了 12 个。沿用已有测量结果的离线回放中，逐图测量、工具不确定时保留双 Agent 答案，能使 85/99 对的两图都选对。这是一项针对特定模板的强对照。后续应在未见模板上检验额外复查是否有净收益。

## 本地复算

主实验的图、模型回答、评分输入和缓存测量结果都已纳入版本控制。复算使用 Python 3.11，无需 GPU、模型权重或 API 密钥。

```bash
git clone --recurse-submodules https://github.com/cosmos4ever-eva/misleading-chart-verification.git
cd misleading-chart-verification
python -m pip install -r requirements-replay.txt
python -X utf8 AgentPilot/vis_repro/test_repro.py
python -X utf8 AgentPilot/vis_repro/audit.py
python -X utf8 AgentPilot/vis_repro/conflict_audit.py
python -X utf8 AgentPilot/vis_repro/trend_score.py
python -X utf8 AgentPilot/vis_repro/trend_report.py
```

只复算主实验时可以跳过子模块。重新生成模型输出前请阅读[复现配置](AgentPilot/vis_repro/README.md)，使用独立输出目录，保留原始基线。核对输入时会检查文件摘要，请保留数据、提示词和清单原有的换行符。

## 早期实验和资料

- [Misviz](Misviz/README.md) 保存误导风险分类、EDA、提示词比较和核验原型。[C 组误报分析](outputs/misviz-c-01a20c90/)包含逐图复核页和归因表。原始大图库及派生输入图片未纳入 Git，可按该目录说明重新获取。
- [MisVisAgentBench](AgentPilot/README.md) 保存 10 对网页任务预实验。[多模型对照](AgentPilot/qwen10/analysis.md)、[反转轴预实验](AgentPilot/inv100/README.md)和[控制变量分析](AgentPilot/factorial/README.md)与主复现分开汇报。
- [数据核对](outputs/research/)包含早期题目核查与跨库匹配。API 实验需按相应脚本配置本机环境变量。请勿提交密钥、登录信息、模型权重、缓存或独立 Python 环境。

## 数据与代码来源

|来源|使用范围|
|---|---|
|[VisDeception 原论文](https://arxiv.org/abs/2607.22600) · [固定版本](https://github.com/vis-nlp/visDeception/tree/a3649527692c46d0cd06baeb86f87895216cd62d/ExtendedBenchmark)|反转轴图片、题目、评测元数据及作者提示词。完整复现范围见主实验记录。|
|[MisVisAgentBench](https://github.com/leolys/MisVisAgentBench/tree/5095e690dc623635fc51e2d6a917373bd6b9c748) · [Misviz](https://github.com/UKPLab/acl2026-misviz/tree/6a6612b4a3216ea4eaef157043347c0405d70f0a)|早期工作用到的两个上游仓库以 Git 子模块固定版本。Misviz 数据来源及许可见[原说明](Misviz/DATA_README.md)。|
|[MisleadingChartQA](https://github.com/CinderD/MisleadingChartQA/tree/134b81e0a72606f3a4e8bf8bf56dc13d5740cc5b)|早期题目和表格核对材料。|

本仓库用于个人毕业设计维护。第三方代码、标注和图表的许可沿用各自来源。公开分享前应复核素材和内嵌图表的发布范围。
