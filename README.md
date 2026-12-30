# 电路精灵 · CircuitSprite

> 面向嘉立创 EDA 专业版（v4.1.128+）的原理图拓扑巡检可视化、故障注入实验室与量化评测套件。

## 边界声明

本项目聚焦**静态拓扑连通性 + 规则/AI 辅助排障**，**不是**物理 SPICE 电流仿真，不替代实物打板与上电验证。

## 从真实 LED 原理图开始

安装 Python 3.11 或更高版本，克隆仓库并在根目录打开 PowerShell。核心功能仅依赖标准库，也可用 `python -m pip install .` 安装。

```powershell
$env:PYTHONPATH = "src"
python -m circuit_sprite audit examples/led design/led.json
python -m circuit_sprite.view examples/led design/led.json --svg examples/led/LED.svg --output led.html
```

打开 led.html，点击“开始巡检”。正常图有 6 个引脚、3 条路径，issues 和 pending 均为空。可暂停、回放或点击引脚定位。HTML 是本地快照，图纸变化后需重新生成。单页 SVG 须匹配元件位置与属性。

## 三种故障复现

每次创建新目录。已安装专业版并配置 PATH 时，可在 eda_lab 命令末尾追加 --validate。

```powershell
$env:PYTHONPATH = "src"
$lab = Join-Path $env:TEMP ("CircuitSprite-" + [guid]::NewGuid())
foreach ($case in "open","short","resistance") {
    python -m circuit_sprite.eda_lab examples/led "$lab/$case" $case
    python -m circuit_sprite audit "$lab/$case" design/led.json
}
python -m circuit_sprite.view "$lab/open" design/led.json --svg examples/led/LED.svg --output "$lab/open.html"
```

| 案例 | 预期结果 |
| --- | --- |
| open | R1.2 与 D1.1 不通，D1.1 悬空，回放停在线端 (260, 200) |
| short | 供电与 LED 阳极意外并网，报告一组 short |
| resistance | R1 实际属性 3300，独立预期 330，报告 value_mismatch |

[自绘 LED 工程](docs/led.md)和[三种故障的编辑器回读](docs/eda-lab.md)属于同一工程家族。[七类故障实验室](docs/lab.md)使用结构化开发样本，成绩不能外推到未知工程。[副本修复](docs/repair.md)仅支持上述 R1 变异。

## 工具与数据流

- inspect 重放图页日志，解析内嵌符号和引脚。输入工程目录或单个 .esch2 文件。
- trace 沿指定网络的显式端点追踪。[基线命令](docs/acceptance.md)覆盖可达、断开及无效参数。
- audit 对照[独立设计要求](design/led.json)。nets 的每组引脚应相连，不同组应隔离。values 比较原始字符串，不换算单位。allow_floating 列出允许悬空的引脚。同页同名导线标签默认相连，跨页需明确声明 `"scopes":{"VCC":"project"}`。尚未自动识别所有层次端口。
- JSON schema 1 输出 pins、paths、issues、pending。坐标依次为图页、X、Y。标签跳转的 segment_id 为空。electrical 始终是 unverified。
- [只读 MCP 服务](docs/mcp.md)与[Agent Skill](skills/circuit-sprite/SKILL.md)供宿主助手查询工程。默认不连接外部模型。请勿将私人工程交给云端助手。

## 开源协议

[MIT](LICENSE)

## 参赛验收与开发记录

#嘉立创EDA AI生态热身赛

详见[目标验收表](docs/acceptance.md)。[比赛官网](https://oshwhub.com/activities/ai-hardware-tool-ecosystem)列出的截止日为 2027 年 2 月 12 日。视频简介也须包含上方完整话题。

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

缺少专业版 CLI 或可选 MCP SDK 时相关测试会跳过，请核对跳过数量。

## 架构与开发规范

CLI 负责参数和 JSON 输出。解析层按图页重放日志。追踪层只消费解析结果。设计要求须独立提供，禁止从待测连接生成真值。实验室使用副本，测试不修改原件。

每次提交只处理一个功能。先写回归用例，再运行全套测试。发布前检查历史中的个人路径、密钥、账号标识及素材来源。私有工程、盲测答案和本机索引不得提交。

## 阶段记录

2026-12-30 复核基线，保留两笔原始开发记录的作者、时间与顺序。公开版本已替换本机目录与工程账号标识，提交哈希随之改变。阶段以[验收表](docs/acceptance.md)为准，立项书保留原始设想。
