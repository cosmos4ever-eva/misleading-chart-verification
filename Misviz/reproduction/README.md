# Misviz 提示词敏感性实验

目标是把作者附录 P 的实验设计迁移到 DeepSeek Flash，测量同一批开发图上的变化。作者在验证集使用两个开源权重模型，本实验不接触验证集和测试集的模型预测。标签只用于评分，已在开发样本上探索，不能据此声称改善了泛化性能。

## 如何复跑

进入此目录，使用 Python 3.10 以上版本，需要 requests、Pillow、scikit-learn 和 scipy。上级目录保留匿名图、开发集答案和旧版预测。upstream 为 https://github.com/UKPLab/acl2026-misviz 的检出，提交 6a6612b4a3216ea4eaef157043347c0405d70f0a。

- 仅重算指标和报告可运行 `python evaluate_dev.py`，无需密钥，结果见 report.html 与 metrics.json。
- 运行 `python run.py` 会用环境变量 DEEPSEEK_API_KEY 访问官方付费 API，自动跳过已有预测。也可以运行 `python run.py default` 只补默认组。每一组的 prompt.txt 对应本次实际发送的文本。模型版本可能随 API 更新而变化。
- 旧版结果来自 ../baseline/deepseek-flash，旧版请求见 ../deepseek_run.py。JSON 旧版没有标签数上限，输出上限 1200 tokens。其余四组指令限制至多三个标签，输出上限 200 tokens。所有组均使用非思考模式、温度 0，图片经最长边限制 1536 像素后按质量 94 转为 JPEG。
- 默认组用抽象语法树提取 upstream/src/mllm_inference/misleader_detection_MLLM.py 中非框选模式的 prompt 字符串。名称组与定义组根据附录 P 的描述构造，定义组删除 e.g. 开头的示例，保留原定义中的其他文字。证据组为本项目追加的对照，模型仅输出标签，无法从结果确认其内部是否执行检查。
- 两种评分都使用 upstream/src/evaluate.py。先用原始字符串，再去除标签边缘空格重算。EM 和 PM 的分母是 83 张风险图。旧版 JSON 无原始逗号列表，按无空格逗号拼接。报告中的异常标记包括超出三个标签的情况，旧版不受此限制。
- 统计检验只衡量配对二分类差异，p 值为未校正的探索性结果。每组只运行一次，同一提示词重复运行也可能不同。
