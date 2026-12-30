# S4 预览和采用 R1 修复

仅支持 [LED 故障实验](eda-lab.md) 创建的 resistance 副本。该样本独立设计值为 330 Ω。候选修复只允许 c1 上的 a9 属性从 3300 改回 330。存在断线、并网或属性不唯一时拒绝处理。请勿用于其他工程。

在仓库根目录使用 Python 3.11 或更高版本。采用前请将 lceda-pro 加入 PATH。先在临时目录建立实验样本并查看预览。

```powershell
$env:PYTHONPATH = "src"
$lab = Join-Path $env:TEMP ("CircuitSpriteRepair-" + [guid]::NewGuid())
python -m circuit_sprite.eda_lab examples/led "$lab/resistance" resistance --validate
$plan = python -m circuit_sprite.repair "$lab/resistance" | ConvertFrom-Json
$plan
```

确认 component 为 R1，before 为 3300，after 为 330，单位为 Ω。预览只读。确认采用该差异时，再执行以下命令。

```powershell
python -m circuit_sprite.repair "$lab/resistance" --adopt "$lab/fixed" --approve $plan.sha256
python -m unittest discover -s tests -p test_repair.py -v
```

摘要绑定工程入口、原理图配置和图页三个文件。只复制这三个文件。目标父目录必须存在，目标目录必须全新且位于源目录之外。工具先将副本放在目标目录旁的临时目录，核对摘要，追加 ticket 92，重新解析并检查阻值和三组端点，最后运行官方 format validate。成功时 verified 和 format_valid 均为 true，结果保留在 fixed 目录。失败时丢弃临时副本。原件和故障样本均保持不变。

测试覆盖正常采用、摘要失效、禁止覆盖、拒绝断线样本以及模拟官方校验失败后的清理。无官方 CLI 时跳过正常采用测试。尚未验证 GUI 保存回读、电气性能或通用修复策略。
