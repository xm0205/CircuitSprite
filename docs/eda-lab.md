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

仅适用于仓库的单页 LED 固定样本。实验针对最后一段 SCH_PAGE 追加 ticket 91，不更改原件。验证器不读取注入类别，重读图页后按元件位号和引脚号比较三组端点的连接与隔离，并核对 R1 的 Value。仅处理此样本的显式端点，不能替代通用巡检。三类各运行一次，另有原件完整性、禁止覆盖和官方格式校验测试。--validate 仅校验 .esch2 文件结构。

## 编辑器独立回读

在上方命令创建三个副本后，逐一将 $fault 设为 open、short、resistance，在同一 PowerShell 会话中执行以下步骤。使用专业版 4.1.128.eafc08c8 实测。

```powershell
$fault = 'open'
$opened = lceda-pro open --headless --path "$dest/$fault/CircuitSpriteLED.eprj3" | Out-String | ConvertFrom-Json
$sid = $opened.value.sessionId
lceda-pro invoke --session $sid --code "const pages=await eda.dmt_Schematic.getAllSchematicPagesInfo();if(!pages?.length)return null;return await eda.dmt_EditorControl.openDocument(pages[0].uuid)" | Out-String
```

会话建立时，工程可能仍在加载。若 value 为空，稍后重试最后一条命令。得到非空图页标签 ID 后读取导线、R1 属性和 SVG。

```powershell
lceda-pro invoke --session $sid --code "const w=await eda.sch_PrimitiveWire.getAll();const c=await eda.sch_PrimitiveComponent.get('c1');const f=await eda.sch_ManufactureData.getSvgFile('check');const s=await f.text();return [w.map(o=>[o.getState_Net(),o.getState_Line()]),c.getState_OtherProperty().Value,s.includes('260 -200'),s.includes('180 -200 220 -200'),s.includes('3300')]" | Out-String
```

| 副本 | 编辑器返回的关键数据 | SVG 三项匹配结果 |
| --- | --- | --- |
| open | LED_A 为 [220,200,260,200]，R1 为 330 | true, false, false |
| short | VCC 为 [120,200,180,200,180,200,220,200]，LED_A 起点为 (220,200)，R1 为 330 | false, true, false |
| resistance | 三条导线与原件相同，R1 为 3300 | false, false, true |

短接副本保留 VCC、LED_A 两个名称。新增线段在 (220,200) 与 LED_A 共端，构成几何短接。仅比较网络名会漏检。三次实测前后，源目录中四个文件的 SHA-256 均未改变。未执行编辑器重新保存、网表导出、电气仿真或安全验证。
