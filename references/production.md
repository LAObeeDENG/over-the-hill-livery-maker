# 从车型画布到可安装的涂装

## 输入与制作目录

按[模板获取步骤](artwork.md)准备工作副本，保留画布尺寸、方向与 UV 岛的原位。用[新作品环境与车型核对](setup.md)中的 `$vehicle` 写清单，用 `$prefab` 做模型预览。

源工程、模板、参考图、多角度校样和发行目录各自存放。在作品目录下建一个名字稳定的包。新包名可以让同车的多款作品同时保留。包中的图像文件名用 ASCII 字母、数字、下划线或连字符，涂装显示名称支持中文。

## 命令

以下示例沿用新作品目录的 PowerShell 变量。

```powershell
& $python -B $tool init $build --car $vehicle --name '山地路线'
```

`init` 创建含 `liveries` 数组的根级清单。默认引用 `body.png` 与 `icon.png`，可用 `--texture`、`--icon` 指定文件名。已有清单可直接沿用。准备好新作品后导出已隐藏 UV 线和标注的合成画面。使用带预存合成图的 PSD（Photoshop 的「最大兼容性」）或已对齐模板的全尺寸 PNG。带宽色域配置的源稿须先转换至 sRGB。角色、字标和底漆继续保存在可编辑源文件中。

```powershell
$art = Join-Path $work 'build/master.png'   # 也可指向保存了兼容性合成图的 PSD
& $python -B $tool export $art --template $template --size 2048 --filter smooth --output "$build/body.png"
```

`export` 读取合成画布，与指定模板比对尺寸并检查底漆不透明，按长边等比输出带 sRGB 标记的 RGBA PNG。像素画用 `--filter pixel` 保留硬边，插画和斜向条带可用 `smooth` 并在车上看细线有无糊掉。4096 画布、2048 输出与 512 图标是本项目在 Protector 上跑通的组合，换车型时先核对画布和游戏约定。用[原车模型预览](preview.md)将新画面映到车身，输出图标至清单指定的位置。检查图标缩小后是否还看得出主视觉。

## 本地验车与发行包

```powershell
& $python -B $tool check $build --car $vehicle
& $python -B $tool pack $build --car $vehicle --output "$work/dist/$prefab-livery.zip"
```

`locate` 只读取并打印实际路径。Steam 实测结构为 `%USERPROFILE%\AppData\LocalLow\Funselektor\over the hill\Steam\<当前档号>\LocalLiveries`。路径优先级为显式 `--local-liveries <目录>`、环境变量 `OTH_LOCAL_LIVERIES`、自动识别。自动模式依次检查 `Player.log`、`Player-prev.log` 中最后一条 `[PROFILE] Profile & Save path selected:`，确认对应 Steam 档存在。没有可用日志时，仅在恰有一个数字档案目录时选它。出现多个候选时，可用目标账户启动一次游戏再定位，也可以指定路径。自定义存档根目录可传 `--game-data`。以上两项路径参数都适用于 `locate` 与 `install`。`--local-liveries` 填到库这一层，脚本会再加包目录名。

只演练时用 `& $python -B $tool install $build --car $vehicle --local-liveries "$work/test-library"`。实际验车时使用目标 Steam 档案：

```powershell
& $python -B $tool locate
& $python -B $tool install $build --car $vehicle
```

`install` 写入该包清单引用的文件，图片完成后才切换清单，保留目录中的其他文件。确认目标是本次新作品或其前一版，再做本地测试。车库中选对车型，进入 **Livery Mods → Show local mods → Refresh local mods**，选择清单中的显示名称。每次换图再刷新并重新选择涂装，在车库检查两侧和局部，再开出去看正常追车距离。如果本地列表为空，优先核对当前 Steam 档、包名与根级清单，随后检查 `car`、文件名和刷新开关。

`check` 与 `pack` 都解析清单、核对车型、打开每张引用图片，并拒绝重复的车型/贴图组合、子目录中的额外清单和无效图片。`pack` 只打入根级 `manifest.json` 和清单引用的文件，核对 ZIP 成员与 CRC 后才替换上一次的包。保留官方模板和本机游戏资源用于本地制作和预览，遵循随模板附带的素材许可。交付时附可编辑源稿位置、预览、ZIP 与实测情况。发布到 mod.io 属于另外的操作，由当次请求决定。
