# LED 原理图实测

[工程文件](../examples/led/CircuitSpriteLED.eprj3) 使用自绘符号，包含 3.3 V 电源端、330 Ω 电阻、LED 和接地端。电源端和接地端只表示网络边界。样例没有封装、仿真模型和器件手册，不能据此判断实际亮度或投板。

## 复现

在仓库根目录运行 PowerShell。专业版会双向同步文件，以下操作只打开临时副本。

```powershell
$check = lceda-pro format validate --file "$PWD\examples\led\sch\LED\P1.esch2" | Out-String | ConvertFrom-Json
$check.value.summary
$copy = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
Copy-Item examples/led $copy -Recurse
$opened = lceda-pro open --headless --path "$copy\CircuitSpriteLED.eprj3" | Out-String | ConvertFrom-Json
$sid = $opened.value.sessionId
lceda-pro invoke --session $sid --code "const pages=await eda.dmt_Schematic.getAllSchematicPagesInfo();const tab=await eda.dmt_EditorControl.openDocument(pages[0].uuid);return tab" | Out-String
```

若返回空标签页 ID，等工程加载后重试最后一条命令。确认得到非空 ID 再继续。

```powershell
lceda-pro invoke --session $sid --code "await eda.dmt_EditorControl.waitForDocumentReady('abc0000000000002');const c=await eda.sch_PrimitiveComponent.getAll();const w=await eda.sch_PrimitiveWire.getAll();return [c.map(v=>v.getState_Designator()),w.map(o=>o.getState_Line())]" | Out-String
```

专业版 4.1.128.eafc08c8 实测 82 条记录，0 错误、0 警告。单文件校验另有 1 条信息 REF_UNVERIFIABLE，外部原理图 ID 记录在同目录 LED.ecfg。编辑器返回 V1、R1、D1、GND1 和以下 3 条线。六个引脚的坐标均由 getAllPinsByPrimitiveId 回读。

| 网络 | 引脚 | 线段 ID | 分组 ID | 起止 X | Y |
|---|---|---|---|---|---|
| VCC | V1.1、R1.1 | l0 | w0 | 120、180 | 200 |
| LED_A | R1.2、D1.1（阳极） | l1 | w1 | 220、280 | 200 |
| GND | D1.2（阴极）、GND1.1 | l2 | w2 | 320、380 | 200 |

[官方导出 SVG](../examples/led/LED.svg) 来自 sch_ManufactureData.getSvgFile，三条 polyline 均保留 id、data-group-id，X 不变，Y 为 -200。

## 旋转与镜像

仅在临时副本中执行。以下命令改变电阻朝向，会使接线关系发生变化。

```powershell
lceda-pro invoke --session $sid --code "const r=[];for(const mirror of [false,true])for(const rotation of [0,90,180,270]){await eda.sch_PrimitiveComponent.modify('c1',{rotation,mirror});const pins=await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId('c1');r.push([rotation,mirror,pins.map(p=>[p.getState_PinNumber(),p.getState_X(),p.getState_Y()])])}return r" | Out-String
```

R1 中心 (200,200)，引脚 1 局部坐标 (-20,0)。按 0°、90°、180°、270° 的顺序，编辑器返回以下坐标。

- 镜像关闭时为 (180,200)、(200,180)、(220,200)、(200,220)。
- 镜像开启时为 (220,200)、(200,180)、(180,200)、(200,220)。

这些结果符合先逆时针旋转、再将旋转后的 X 分量取反（开启镜像时）、最后平移。另将 90° 镜像状态保存到副本，写盘字段为 rotation=90 和 isMirror=true。
