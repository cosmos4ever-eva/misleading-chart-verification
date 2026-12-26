# Misviz 真实集
[UKPLab 原始标注](https://github.com/UKPLab/acl2026-misviz/tree/main/data/misviz) 和 DATA_README.md，作者标示 CC BY-SA 4.0。仅使用真实集。report.html 与 pilot 目录放在一起查看，inventory.json 记录来源、下载状态、尺寸及像素哈希。缺图见 missing.json。没有 HF 授权包校验，原站内容可能变化。

在本目录用 Python 安装 requests、Pillow，依次运行以下命令。下载只补本地不存在的文件，后两次使用 Wayback 图片及原始响应。img 下为 PNG 编码，保留标注原路径，包括部分 jpg 后缀。report.py 会运行 eda.py。替换图后使用 --refresh 重算缓存。

```
python fetch.py
python fetch.py archive
python fetch.py raw
python report.py --refresh
```

仅将 pilot/inputs.json 列出的图片交给模型。dev_key.json 是评分答案，禁止输入原文件名、域名、人工框或标签。重复组见 duplicates.json，一组跨 val/test，另有一组 test 内标签不一致。正式评测保留原划分，提前排除验证集中与测试集重复的图片，另报重复组敏感性分析。框超界需核对原图尺寸后才能做定位评测。
