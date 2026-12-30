# 电路精灵 · CircuitSprite

> 面向嘉立创 EDA 专业版（v4.1.128+）的原理图拓扑巡检可视化、故障注入实验室与量化评测套件。

## 边界声明

本项目聚焦**静态拓扑连通性 + 规则/AI 辅助排障**，**不是**物理 SPICE 电流仿真，不替代实物打板与上电验证。

## 核心架构（双工作空间）

1. **工作空间 A · 电路精灵（`web/`）**：在原理图底图上叠加轻量 HTML5 Canvas，基于真实导线与拓扑图展示巡检路径、故障定位气泡、AI 大白话诊断与副本安全修复。
2. **工作空间 B · 精灵实验室（`eval/`）**：自动化故障注入（变异测试）、独立真值回归、策略优化与退化回退、多模型横评（召回率 / 误报率 / 修复成功率 / 耗时）。

## 优先级（P0–P3）

- **P0（保底）**：CLI/接口实测、`.eprj3` 离线解析与坐标读取；精灵走线与故障定位；故障注入实验室与自动评测；AI 对话与诊断建议。
- **P1（冲奖）**：副本修复、复检与回退；规则/Prompt 策略迭代与多模型横评。
- **P2 / P3（延后）**：动画精修、知识库扩充、版本对比；简单电路自动生成。

## 目录结构

```text
circuit-sprite/
├── README.md
├── LICENSE
├── pyproject.toml
├── docs/
│   ├── proposal.md          # 立项申请书（基于 4.1.128 实测）
│   └── cli-probe.md         # 本机 lceda-pro CLI 实测记录
├── src/circuit_sprite/
│   ├── cli.py               # 本地 CLI 入口
│   └── parser.py            # .esch2 / .epcb2 V3 追加日志离线解析器
├── web/                     # 工作空间 A：HTML5 Canvas 精灵可视化（P0 待建）
├── kb/                      # 轻量工艺规范知识库（P0 待建）
├── skills/circuit-sprite/   # Agent Skill 定义（P1 待建）
├── examples/                # 可复现 .eprj3 示例工程
├── eval/                    # 工作空间 B：故障注入与批量评测
└── tests/                   # 最小单测
```

## 快速开始

```powershell
# 需 Python 3.11+（开发验证环境：Python 3.13.9）
$env:PYTHONPATH = "src"
python -m circuit_sprite inspect examples/minimal_probe/sch/Schematic2/P1.esch2
```

## 开源协议

[MIT](LICENSE)

## 参赛验收与开发记录

#嘉立创EDA AI生态热身赛

详见 [目标验收表](docs/acceptance.md)。第一阶段实际 EDA 样例的端点路径追踪、内存断路注入与回归测试，原图不改；最终三份独立 EDA 工程尚待制作。

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

## 安装和三个基线案例

安装 Python 3.11 或更高版本。克隆仓库，在根目录运行 PowerShell。直接加载源码，无第三方运行依赖。



```powershell
$env:PYTHONPATH = "src"
$sample = "examples/minimal_probe/sch/Schematic2/P1.esch2"
python -m circuit_sprite trace $sample --net NET_PROBE --start 100 100 --end 300 200
python -m circuit_sprite trace $sample --net NET_PROBE --start 100 100 --end 300 200 --drop-segment 6fb88a9c73b374b4
python -m circuit_sprite trace $sample --net NOT_A_NET --start 100 100 --end 300 200
python -m unittest discover -s tests -v
```

预期：正常可达并返回两段路径；注入断路不可达且原始图纸不变；无效网络明确报错、退出码2。Python 3.11+，无需第三方依赖。

## 架构与开发规范

CLI 负责参数和 JSON 输出。解析层按图页重放日志。追踪层只消费解析结果。设计要求须独立提供，禁止从待测连接生成真值。实验室使用副本，测试不修改原件。

每次提交只处理一个功能。先写回归用例，再运行全套测试。发布前检查历史中的个人路径、密钥、账号标识及素材来源。私有工程、盲测答案和本机索引不得提交。

## 阶段记录

2026-12-30 复核基线，保留两笔原始开发记录的作者、时间与顺序。公开版本已替换本机目录与工程账号标识，提交哈希随之改变。阶段以[验收表](docs/acceptance.md)为准，立项书保留原始设想。
