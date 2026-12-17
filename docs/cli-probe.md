# 嘉立创 EDA 专业版 CLI 实测记录（Day 1）

- **实测日期**：2026-12-18
- **系统环境**：Windows 11 x64，Python `3.13.9`，Git `2.56.1.windows.1`
- **安装路径**：`<EDA_HOME>/  lceda-pro.exe`（已自动加入系统 `PATH`）
- **客户端版本**：`JLCEDA Pro 4.1.128.eafc08c8`（`version` 文件：`v41.2.1-jlc-sa-win-x64.6`）
- **运行模式**：`HALF_OFFLINE`（默认，`mode query` 返回）

## 1. 已验证的 CLI 命令

| 命令 | 实测结果 | 备注 |
| :--- | :--- | :--- |
| `lceda-pro --help` | 通过 | 列出 `open`、`doctor`、`session`、`mode`、`invoke`、`functions`、`doc`、`format`、`--mcp` |
| `lceda-pro open --headless` | 通过（`2026 ms`） | 无 GUI、无登录弹窗直接返回 `sessionId` 与 `renderId` |
| `lceda-pro doctor` | 通过（`9 ms`） | 启动后返回 `connected: true, versionMatch: true, resultChannel: true` |
| `lceda-pro mode query` | 通过（`1 ms`） | 返回 `HALF_OFFLINE` |
| `lceda-pro invoke --session <id> --code-file <js>` | 通过（`8851 ms` 整套探针） | 返回统一 JSON 信封 `{ok, value, logs, durationMs}` |
| `lceda-pro format validate --file <path>` | 通过（`~450 ms`） | 对 `examples/minimal_probe/sch/Schematic2/P1.esch2` 返回 `ok: true, error: 0` |
| `lceda-pro --mcp stdio\|http` | 通过（`--help` 已确认） | 原生内置 MCP 服务 |

## 2. 已验证的关键 API 与产物

- **创建工程**：`eda.dmt_Project.createProject(..., 'eprj3')` -> 落盘在 `<Documents>/              LCEDA-Pro\projects\<name>\`（内含 `<name>.eprj3` 清单文件、`sch/`、`pcb/`、`panel/` 与 `eprj3-intro.md`）。
- **打开图页**：`eda.dmt_EditorControl.openDocument(pageUuid)` 后**必须**调用 `eda.dmt_EditorControl.waitForDocumentReady(tabId || pageUuid)`（不传参数会报 `INVALID_PARAM`）。
- **创建与读取导线**：
  - `eda.sch_PrimitiveWire.create([[100, 100, 300, 100], [300, 100, 300, 200]], 'NET_PROBE')` -> 返回 `id: "8d529e324eeddddc"`，`getState_Line()` 返回 `[[300,200,300,100],[300,100,100,100]]`。
  - **异步落盘坑**：刚 `create` 完立刻调用 `getAll()` 返回了空数组 `[]`；保存（`eda.sch_Document.save()`）后再次调用 `getAll()` 与 `getAll('NET_PROBE')` 均返回 `1` 条，且 `getState_Line()` 返回扁平数组 `[300,200,300,100,300,100,100,100]`（代码需同时兼容 `number[]` 与 `number[][]`）。
- **导出 SVG 底图**：
  - `eda.sch_ManufactureData.getSvgFile('probe')`（注意会自动追加 `.svg`，传 `'probe.svg'` 会得到 `'probe.svg.svg'`）。
  - 单页返回 `image/svg+xml`（`59290` 字节），多页按官方文档返回 `schematic.zip`。
  - `SYS_FileSystem.saveFile` 在 CLI 下会弹保存框，推荐在 `invoke` 内直接 `await svgFile.text()` 返回文本。
- **离线 `.esch2` 与 SVG 坐标系（100% 精确对齐）**：
  - `.esch2` 内 `SCH_PAGE` 记录（`yAxisDirection: "up"`，单位 `10 mil`）：
    - `WIRE`（`id: 8d529e324eeddddc`）作为分组，`LINE` 通过 `lineGroup` 挂在 `WIRE` 下，`ATTR`（`key: "NET"`）通过 `parentId` 挂在 `WIRE` 下。
    - 示例线段：`(300, 200) -> (300, 100)` 与 `(300, 100) -> (100, 100)`。
  - 导出 SVG 对应标签（`viewBox="-10.5 -835.5 1191 846"`）：
    - `<polyline points="300 -200 300 -100" id="6fb88a9c73b374b4" data-group-id="8d529e324eeddddc" .../>`
    - `<polyline points="300 -100 100 -100" id="f252009dec3231e6" data-group-id="8d529e324eeddddc" .../>`
  - **结论**：**`svgX = edaX`，`svgY = -edaY`**，且 SVG 直接携带图元 `id` 与 `data-group-id`（即 `WIRE` ID），可直接复用 SVG `viewBox` 实现任意缩放下的零误差叠层。

## 3. Windows / PowerShell 注意事项

- PowerShell 直接 `$x = & lceda-pro ...` 或 `>` 重定向会得到空输出；必须接 `| Out-String` 或使用 `Start-Process -RedirectStandardOutput`（Python `subprocess.run(..., capture_output=True)` 走管道正常）。
- `.esch2` 同一个文件内包含多个 `DOCHEAD` 段（如 `SYMBOL`、`DEVICE`、`BLOB`、`SCH_PAGE`），离线解析必须按段隔离 `docType` 与 `doc_uuid`。
- **实测删行格式坑**：官方文档写作 `||""`，但 4.1.128 实际写盘的删除记录为 `|||`（`||` 后直接为空再接行尾 `|`），解析器需把空载荷视作删除而非 `json.loads`。
