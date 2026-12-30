# 参赛目标与验收表

#嘉立创EDA AI生态热身赛

| 阶段 | 目标 | 验收方法 | 状态 |
| --- | --- | --- | --- |
| S0 工程整合 | 可追溯源码与环境 | Python 3.13.9，EDA 4.1.128，5 项基线测试通过 | 已建立基线 |
| S1 解析巡检 | 图页、引脚、网络、路径与独立设计预期 | 真实 LED 与九类回归 | 端点寻路已验证，完整验收待做 |
| S2 故障实验室 | 可复现变异与独立评测 | 正常对照、七类故障及盲测 | 开发中 |
| S3 交互教学 | 根据工程证据回答 | 多轮追问与无模型回退 | 待验收 |
| S4 副本修复 | 预览、复检与回退 | 校验原件不变、无新增问题 | 待验收 |
| S5 精灵 | 沿线行走、定位、回放 | 对照官方 SVG，缩放平移实测 | 待验收 |
| S6 交付 | 三例、视频、报告、复现 | 干净环境安装和授权复核 | 待验收 |

第一阶段仅判断同一网络显式导线端点的静态连通性，不含引脚、交叉点、跨页标签或物理 SPICE 模拟。故障仅在内存中模拟，不覆盖原始工程。以下三个程序级场景不是最终三份独立 EDA 示例。

## 第一阶段运行

```powershell
$env:PYTHONPATH = "src"
$sample = "examples/minimal_probe/sch/Schematic2/P1.esch2"
python -m circuit_sprite trace $sample --net NET_PROBE --start 100 100 --end 300 200
python -m circuit_sprite trace $sample --net NET_PROBE --start 100 100 --end 300 200 --drop-segment 6fb88a9c73b374b4
python -m circuit_sprite trace $sample --net NOT_A_NET --start 100 100 --end 300 200
python -m unittest discover -s tests -v
```

预期：正常可达并返回两段路径；注入断路不可达且原始图纸不变；无效网络明确报错、退出码2。Python 3.11+，无需第三方依赖。
