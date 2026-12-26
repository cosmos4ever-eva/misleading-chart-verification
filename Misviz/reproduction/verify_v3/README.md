# 柱长与坐标轴核验实验

[逐图结果](report.html) · [128张对照](audit.csv) · [指标](scores.json) · [推断基线](axis_fit.json)

原始 V2 缓存作为起点，不含 V2 事后间距规则。128 张匿名图全量送 deepseek-flash，非思考，温度 0，最长边 1536。RapidOCR 复用 40 张缓存、新算 88 张。33 张返回非空柱形标注，22 张匹配至少两个候选矩形，11 张满足单独的比例异常触发条件。55 张有候选数值序列，22 张触发轴异常检查。40 张接受二次视觉复核。两轮有效返回共 166,945 tokens。运行只使用开发集，评分读取官方答案，开发集已用于选题及调试。

## 判定与结果

OpenCV 用色彩聚类和连通域测量矩形。最长边限制 1800 像素。比较归一化柱长和归一化数值，若有明确非零基线先减基线。填充条另查彩色部分占比。标注和柱定位依赖模型，不能将所有识别的矩形当成人工确认的柱子。OCR 寻找同一行或列的至少三个单调数值，检查方向和单位数值对应的像素间距，结合模型读取的非零起点复核。候选可包含非刻度注释，亦可能漏掉未标出的基线。

- V3 采用原始 V2 不撤销标签。比例异常要求起点一致、相对偏差超过 10 个百分点或至少两个填充条偏差超过 7 个百分点，且 DeepSeek 复核为 high。坐标轴标签也需相应候选和复核。每张最多三个标签。
- V3+ 在看到自由职业图的复核错误后增加规则。要求百分比轨道、至少三根可测，且至少 60% 偏差达到 10 个百分点，整条按 100% 解读。存在其他量程时这一假设可能失效。该结果不代表独立验证。
- 比例失真真阳性/假阳性/假阴性从 27/10/16 变为 30/11/13，再到 31/11/12。43 张中仍有 12 张的具体风险未命中，即使它们已被其他标签报警。全图漏报 2→1→0，误报均为 18。V3 相比 V2 增加 3 个正确、1 个错误比例标签，V3+ 再增 1 个正确比例标签。没有同预算纯模型对照，不能把提升全部归因于像素工具。
- 刻度不一致、截断、反转命中始终为 0/7、10/12、2/2。独立的事后诊断 axis_fit.py 用长度对标注作带截距线性拟合。05a3f2bfa3df 的推断起点约 29.48，R²≈0.986，提示可能截断；b335b903ff41 约 99.02，与模型读出的 100 起点接近。拟合不能证明截断，未计入评分。
- LED 61% 对应 336/374 像素。自由职业 40% 对应 87/100 像素，五根红条彼此长度比接近标注比例，问题取决于白色余段含义。LED 个别分母受文字干扰被过滤。

## 运行

在此目录使用此前 V2 的环境。按顺序运行 python screen.py、python extract.py、python judge.py、python score.py、python axis_fit.py。前三步使用已有缓存，缺少视觉预测时会产生 DeepSeek API 费用。python test_tools.py 执行离线测试。若改提示词，请用新目录保存新实验。policy.py 的 L 和 O 在本版代表截断、反转，与 V2 的短码不同。

## Qwen 北京区

进入[百炼 API Key](https://bailian.console.aliyun.com/cn-beijing/model/settings/api-key)，开通服务，创建 Key，复制仅显示一次的密钥，确认模型访问权限。获取[同一业务空间 ID](https://help.aliyun.com/zh/model-studio/obtain-the-app-id-and-workspace-id)。本项目选择 qwen3-vl-8b-instruct，实际可用性和计费以业务空间为准。无需把 Key 发到聊天或写入代码。

在此目录运行 python qwen_check.py，按提示输入 ID 和密钥，使用一张程序生成的红蓝柱图发送一次请求，预期 red。凭证只在进程内有效。要在同一 PowerShell 7 终端中复用凭证，可先执行以下命令，再运行测试。测试不启动批量任务，V2 已支持替换视觉分支，V3 本轮使用 DeepSeek。

~~~powershell
$env:DASHSCOPE_WORKSPACE_ID = (Read-Host 'Workspace ID').Trim()
$env:DASHSCOPE_API_KEY = (Read-Host 'API Key' -MaskInput).Trim()
python .\qwen_check.py
~~~

使用完毕关闭终端。参考[官方鉴权](https://help.aliyun.com/zh/model-studio/get-api-key)和[接口地址](https://help.aliyun.com/zh/model-studio/compatibility-of-openai-with-dashscope)。
