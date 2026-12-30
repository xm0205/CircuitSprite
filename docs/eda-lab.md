# S2 真实 LED 工程副本实验

使用 Python 3.11 或更高版本。在仓库根目录运行。官方校验需要 PATH 中有 lceda-pro，此处实测专业版 4.1.128。命令在系统临时目录创建独立工程，每次执行都使用新目录。

```powershell
$env:PYTHONPATH = "src"
$dest = Join-Path $env:TEMP ("CircuitSpriteLab-" + [guid]::NewGuid())
foreach ($fault in 'open','short','resistance') {
    python -m circuit_sprite.eda_lab examples/led "$dest/$fault" $fault --validate
}
Write-Output $dest
python -m unittest discover -s tests -p test_eda_lab.py -v
```

每次成功会返回 verified 对应的故障名及 format_valid 为 true。缺少 CLI 时可去掉 --validate，format_valid 将为 null，官方测试跳过。每个目录包含 CircuitSpriteLED.eprj3 和 sch/LED 下的配置、原理图。输出目录已存在或位于源目录内时拒绝运行。若复检或格式校验失败，保留现场，使用新目录重试。

| 故障 | 追加记录 | 复检预期 |
| --- | --- | --- |
| open | 将 l1 的终点横坐标从 280 改为 260 | R1.2 与 D1.1 间出现 20 个坐标单位的缺口 |
| short | 添加 l3 连接 (180, 200) 与 (220, 200) | VCC 与 LED_A 并网，导线旁路 R1 |
| resistance | 将 a9 的 Value 从 330 改为 3300 | R1 偏离该样本指定的 330 Ω，连接不变 |

仅适用于仓库的单页 LED 固定样本。实验针对最后一段 SCH_PAGE 追加 ticket 91，不更改原件。验证器不读取注入类别，重读图页后按元件位号和引脚号比较三组端点的连接与隔离，并核对 R1 的 Value。仅处理此样本的显式端点，不能替代通用巡检。三类各运行一次，另有原件完整性、禁止覆盖和官方格式校验测试。官方命令验证 .esch2 文件结构，未验证编辑器显示、保存回读或电气安全。
