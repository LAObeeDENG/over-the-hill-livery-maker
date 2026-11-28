# 在新作品目录开始

工具链按 Windows 64 位、CPython 3.13 和本机已安装的 Steam 版游戏验证。只做概念设计时直接读设计流程；第一次制图或运行原车预览时再准备环境。其他 AI 可以直接阅读 `SKILL.md`。绘图和导出需要目标车型的官方 PSD，六视图需要本机原车模型，进车库验收还需要运行游戏。

**在新作品目录打开 PowerShell。** 以下例子使用 Roamer；换车时换对应的模板、清单 ID、模型名和作品包名。自动执行时将两处 `Read-Host` 换成已定位的实际目录。后面三篇技术说明沿用同一组变量。

```powershell
$work = (Get-Location).Path
$kit = (Resolve-Path (Read-Host '含 SKILL.md 的目录')).Path
$game = (Resolve-Path (Read-Host '含 over the hill_Data 的游戏目录')).Path
$vehicle = 'Roamer'                        # manifest 的 car
$prefab = 'Roamer'                         # 原车模型名
$template = Join-Path $work 'templates/Roamer_skin.psd'
$build = Join-Path $work 'RoamerStudy'     # 只放清单、游戏贴图和图标
$tool = Join-Path $kit 'scripts/livery.py'
py -3.13 -m venv "$work/.venv"
$python = Join-Path $work '.venv/Scripts/python.exe'
& $python -m pip install --only-binary=:all: -r "$kit/requirements.txt"
& $python -m pip check
& $python -B "$kit/scripts/preview_livery.py" --game $game --list-vehicles
```

**核实三个名字。** 从官方指南第 7 节 **Car names** 取 `$vehicle`，例如车库中的 Rust Ox 在清单里写 `RustOx`。游戏比较清单 ID 时忽略大小写，名字里不能有空格。从上条命令的输出取 `$prefab`；再从官方模板包选 PSD，例如 Bull 对应 `BullV1_skin.psd`。模型列表验证的是预览用的模型，清单 ID 以官方表为准。[官方涂装指南](https://mod.io/g/over-the-hill/r/official-livery-modding-guide)

取得模板后，先用[UV 定位步骤](artwork.md)做一张带方向标记的母图，再按[导出步骤](production.md)初始化包并导出 `body.png`，用[六视图步骤](preview.md)生成审图板和 `icon.png`，最后回到导出步骤检查、打包。若只想验证脚本，可用 `install --local-liveries "$work/test-library"` 试装到临时库（完整命令见导出步骤）。车库能否识别该涂装，须在游戏实际使用的档案里验证。
