# 原图和初判的控制变量实验

2026 年 12 月 23 日。主要结论与参考框架见[项目主稿](../../毕业设计项目文档.md)第 02–03 节。[交互回放](report.html)可切换题目版本和图像条件，点击记录可查看单次请求的提示与真实返回。

## 已运行的实验

固定 [VisDeception 已完成题号](../inv100/paired.csv)的 26 对图。每张图建立独立上下文，输入文件原始 PNG，初判和数值提取分开。DeepSeek Flash 重新产生全部初判和读数，原题使用原七档英文选项，选择编号为评分依据。所有终审使用相同的中性提示、模型和参数。每张图均含四项读数、首尾差、刻度跨度和带符号比例。输出不展示程序选项。除原始图像和初判字段外，同一题四组输入相同。请求中不含图号、正常或误导标记、答案、参考表和配对图。

|实验目录|终审问题和选项|图像|有效返回|
|---|---|---|---|
|[deepseek](deepseek/results.csv)|原题，1 到 7|26 对|52 次初判、52 次读数、208 次终审|
|[numeric](numeric/results.csv)|只改终审第一句，问首末数值变化|同 26 对|208 次终审|
|[reordered](reordered/results.csv)|原题，7 到 1，保持编号与含义|同一批反转图|104 次终审|

每个实验目录内有 plan.json、responses、attempts.jsonl、results.csv、summary.csv、transitions.csv、item_effects.csv。后两项检查复用主实验的真实初判和读数。倒序只变更显示位置，无法去除编号偏好。每题每组一次调用，温度为 0，关闭思考，输出上限 384 tokens。随机种子、题序、组序、文件哈希和请求设置见各自计划文件以及响应记录。独立核对见 [audit_run.json](audit_run.json)。

## 统计口径

A 仅读数和计算，B 加初判（选项与原始理由），C 加原图，D 两项都加。condition 字段 C 指正常图、M 指反转图，区分于实验组 C。both 要求两图均通过。exact 为七档严格评分，direction 把 1–3、4、5–7 各合为一类。正确率以百分数表示，差值为百分点。

- 图像主效应为 ((C−A)+(D−B))/2，初判主效应为 ((B−A)+(D−C))/2，交互为 D−C−B+A。两主效应的有符号差值为 C−B。负向影响大小的比较还需看两项的符号。
- change_pct 同时统计错改错。transitions 的 pooled 行是同一批题的两次比较，不能视作独立题目。各因素均为同题配对比较。
- 95% 区间按题号重采样 20,000 次，保持同一题号下不同组与配对图对应。B 与 C 使用双侧精确 McNemar 检验。探索性分析，无独立留出集。不同题干和顺序仅用于敏感性分析。
- A、B 并未脱离视觉信息。A 的数字来自上游读图，B 的理由可能还含图像描述。只检验终审环节的再次展示。未区分初判编号和文字理由各自的影响。

## 离线重算

以下命令在本目录下执行。只读缓存，重新生成派生表和报告，Python 环境需有 requests、numpy、scipy。

```powershell
python -X utf8 deepseek_run.py collect
python -X utf8 variant.py collect numeric
python -X utf8 variant.py collect reordered
python -X utf8 analyze.py deepseek
python -X utf8 analyze.py numeric
python -X utf8 analyze.py reordered
python -X utf8 audit_run.py
python -X utf8 report.py
```

## 千问实验状态

本目录根层的 experiment.py、plan.json、attempts.jsonl、results.csv 属于千问三模型分支。测试请求返回 HTTP 400 Arrearage，根层表中四个实验组为空，未记为失败或零分。千问分支将沿用同一批题上各模型已有的真实初判和读数。尚未取得千问的控制实验结果。deepseek_run.py 和 variant.py 的 run 参数或 experiment.py 的 test、run 参数会请求远程模型，可能产生费用。
