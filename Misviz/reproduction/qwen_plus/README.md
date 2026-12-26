# Misviz 开发集 · Qwen3-VL-Plus 对照

[结果和分歧案例](report.html) · [逐图表](audit.csv) · [统计与配对结果](scores.json)

北京区原定 qwen3-vl-8b-instruct 返回 404 model_not_found。当前空间列出 qwen3-vl-plus，红蓝柱图测试回答 red。使用 Plus 作为 Qwen-VL 对照，不代表论文中的 8B。旧 verify_v3/qwen_check.py 仍然面向 8B，本目录的 smoke.py 专测 Plus。

## 比较设计

- 直接检测固定 C 组 definitions/prompt.txt，128 张匿名图片按 RGB、最长边 1536、JPEG 94 处理，温度 0、关闭思考、最多生成 200 tokens。DeepSeek Flash 复用历史缓存，Qwen 重新调用。均未提供真值。模型别名可能随时间变化。
- V2 比较复用 DeepSeek 的 C 组和 V1 初判、相同 40 张触发图和 RapidOCR 结果。全图和两个局部输入视觉分支，Qwen 提取后交给 DeepSeek Flash 重新融合。对照使用 V2 原版缓存。另外 88 张不变。该对照包含融合调用的运行波动，不能单独估计视觉模型的因果效应。未运行纯 Qwen 多阶段或 V3。
- 评分按官方 compute_metrics，统一去掉标签分隔符旁空格。图级判断是否有任一风险，类型完全匹配率仅看有风险图片。逐类误报也包括在风险图上报错类型。配对检验按二分类结果计算，仅供探索。Token 为保存的有效返回，不含测试、重试，不能直接当成本。
- 直接检测在 43 张比例失真图上，Qwen 正确给出该标签 2 次，19 张报截断轴，15 张报饼图误用，5 张未报警，允许多标签。LED 图和自由职业图均报警但类型错。DeepSeek 正确给出比例失真标签 27 次。两种模型对 7 张刻度间距异常均未正确报出该标签。

## 重跑

使用既有 Python 环境，在此目录运行。需要环境变量 DASHSCOPE_API_KEY 与 DASHSCOPE_WORKSPACE_ID，混合分支还需 DEEPSEEK_API_KEY。不要把密钥写入代码。

1. python smoke.py 发送一张测试图，预期 red。
2. python run_plus.py direct 使用已有直接检测缓存，仅补缺失。
3. python run_plus.py hybrid 复用 V2 缓存并补全 Plus 视觉与 DeepSeek 融合。
4. python check.py 离线校验请求和缓存完整性，然后 python compare.py 离线评分。新一轮实验请另建目录，避免覆盖本次记录。
