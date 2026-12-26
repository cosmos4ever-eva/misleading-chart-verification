# 反转轴图的独立测量和冲突复核

这是图表核验工具原型和历史模型输出的离线回放。无网络请求，无付费推理。实验取舍与正式评测方案见[项目主稿](../../毕业设计项目文档.md)第 02、05 节。

## 输入和控制

仅适用于本地 VisDeception 反转轴这一类单序列、圆点标记、蓝色折线或面积图，假定横轴从左到右、纵轴线性、同一量纲。第一步使用上一轮模型初判和同模型独立提取的首值、末值、上方和下方刻度。模型不重跑。没有复现两篇论文完整系统。所有图片都预先测量以便作每题核验对照。触发数来自离线决策。下文另列本地计时和按历史输出推算的调用需求。

[geometry.py](geometry.py) 只看像素。识别左侧轴和短刻度线，用 RapidOCR 识别标签，检查刻度方向、间距、拟合相关性和单位。对蓝色线条做距离变换，取局部峰值定位两端标记。由标注刻度跨度和方向计算带符号的相对变化。若两端各移动两个像素能跨分档边界，工具不给确定结论。这里的像素幅度和 OCR 阈值属于开发期启发式参数，未经过统计校准。

[replay.py](replay.py) 的 decide 接收候选编号、模型读数和工具函数。初判与读数分档不同，或变化的绝对值距 0、25%、75% 之一不超过 5 个百分点时调用一次工具。若工具通过检查就采纳其分档，否则回退模型读数的程序分档。当前固定任务无需从自然语言动态解析问题，也未读取浏览器控件或执行提交。题号、图像版本及真值不参与路由和测量。原标签仅用于评分。

## 结果文件

- [summary.csv](summary.csv) 记录各组答对张数。rule 为按模型读数固定分档。chosen 为条件触发。tool_if_always 对所有图都测量，无把握仍回退 rule。fixed、harmed 是相对 rule 的改对、改错张数。trigger 为触发数，accepted 为采用工具的次数。
- [cases.csv](cases.csv) 保存逐题决策。C 是正常图，M 是反转图。common 为千问三模型共同齐全的单图，反转图 57 张、正常图 50 张。paired26 指两侧均齐全的 26 对，已经包含在上述样本中。DeepSeek 单列这 26 对。总共 388 条千问缓存和 52 条 DeepSeek 缓存，不代表 440 张独立图。
- [pixels.json](pixels.json) 为 200 张图片的几何证据与哈希。[geometry_scores.csv](geometry_scores.csv) 按工具单独评估，未出具确定结论的图不计正确。未启用任何模型兜底。
- [sensitivity_summary.csv](sensitivity_summary.csv) 和 [sensitivity_cases.csv](sensitivity_cases.csv) 为事后检查。conflict_only 只看初判是否冲突，boundary_only 只看接近边界，either 为两种触发的并集，always 为每题调用工具。dual_span 额外检查采用绘图区高度或标注刻度跨度时，分档是否一致，若不一致则回退 rule。此举对不同模型有不同影响，不能在此数据上挑最佳方法报成验证结果。

## 离线复核

从毕业设计目录运行以下命令。使用现有 Misviz/reproduction/verify_v2/localdeps 中的 OpenCV 和 RapidOCR。第一步重新生成像素缓存，后续步骤可以直接使用已保存的缓存。

```powershell
python -X utf8 AgentPilot/decision_check/geometry.py
python -X utf8 AgentPilot/decision_check/replay.py
python -X utf8 AgentPilot/decision_check/sensitivity.py
python -X utf8 AgentPilot/decision_check/test_policy.py
```

结果仍需用不同图表风格、不同数据来源及含真持平的任务独立验证。未测用户信任或网页行动准确率。

## 2026-12-24 补充对照

在项目根目录用系统 Python 3.11 环境运行。第一步重测单轮耗时并覆盖下列时间记录，复核存档结果时可跳过。后两步均无模型 API 请求。

```powershell
python -X utf8 AgentPilot/decision_check/benchmark_local.py
python -X utf8 AgentPilot/decision_check/cascade.py
python -X utf8 AgentPilot/decision_check/applicability.py
```

- [逐张耗时](latency.csv)和[汇总](latency.json)来自本机单进程串行计时。每张从读取文件开始，到测量结束，含 PNG 解码与本地 OCR，不含事后哈希、计分和结果写盘。固定种子打乱顺序，先用 M2770 预热一次。批处理时间含循环等额外开销。CPU 秒计入多线程，不等于墙钟时间。重新运行会核对 200 张的哈希、状态和可用选项，耗时因设备和负载而异。
- [按策略回放](cascade.csv)中 all 为 107 张、M 57 张、C 50 张，paired26 是其中配齐的 52 张。read 是每张请求独立模型读数再分档。conditional 每张另要初判，符合触发条件才测量。first_geometry 每张先测，只有未通过检查时才用同一模型读数分档。每行对一个模型独立计分。correct 是答对图数，calls 是所需有效模型返回数，measurements 是所需本地测量数。fixed_vs_read 和 harmed_vs_read 以 read 为参照。每图复核与 first_geometry 的最终选择逐张一致。
- 历史[请求记录](../inv100/requests.csv)中的 seconds、tokens 仅汇总最终有效返回。中位耗时取所有相应图片的 extract，fallback_success_tokens 只取回退图的 extract。没有重放实际网络等待、重试或推理账单。图表问答评分以选项为准，未计完整文字理由和网页操作。
- [200 张状态与逐图答案](cascade_full.csv)中 tool 空白表示工具未给确定答案。各模型列空白表示需要回退但没有该模型的 extract 记录。回退读取原始 JSON 的四个数并用十进制分档，和共同样本缓存做一致性断言。空白不得视为答对，也不能用别的模型填补。1055、2150 两对与官方标签不符，保留原评分。
- [跨数据集适用性](misviz_applicability.csv)筛选 Misviz 验证集可读取、图类型字段仅含 line chart、像素哈希唯一、无框警告且排除本地开发集的图片，不调参，不访问测试集。状态为函数返回的第一处失败。未出具结论不代表原图没有坐标轴或题目不可答。这批图没有统一的七档趋势答案，不能报告七档准确率。
