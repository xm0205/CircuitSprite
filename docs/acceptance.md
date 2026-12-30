# 参赛目标与验收表

#嘉立创EDA AI生态热身赛

| 阶段 | 目标 | 验收方法 | 状态 |
| --- | --- | --- | --- |
| S1 离线解析 | 实际 .esch2 导线、网络和坐标 | inspect 输出与原工程对比 | 最小样例已验证 |
| S2 静态追踪 | 正常线路可达，断路不可达，图纸不改，非法参数有提示 | trace CLI 与自动测试 | 2026-12-30 实际5项回归通过 |
| S3 巡检可视化 | 原 EDA SVG 上按坐标显示精灵路径与断点；缩放适配 | 截图和坐标核验 | 未开始 |
| S4 规则与示例 | 三份独立 .eprj3 示例，基础属性、断路、短路等明确真值 | 工程实开、格式校验和规则结果 | 未开始 |
| S5 故障实验室 | 批量注入、召回率/误报率/耗时、复现 | 独立样例自动评测 | 未开始 |
| S6 AI 诊断 | 中文解释基于实际图元和规则，异常可回退 | 样例回归 | 未开始 |
| S7 提交 | 中文 README、连续真实提交、安装/运行/预期结果、演示视频及参赛话题 | 仓库、视频最终回读 | 未完成 |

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
