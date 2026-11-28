# 在原车上检查构图

从本机已安装的 Windows 版《越过山丘》读取原车网格，用刚导出的游戏尺寸 PNG 渲染。下面命令沿用[新作品目录](setup.md)中的变量。

```powershell
$preview = Join-Path $kit 'scripts/preview_livery.py'
& $python -B $preview --game $game --vehicle $prefab --texture "$build/body.png" --output "$work/review/stock-views.png" --icon "$build/icon.png"
```

默认使用当前 Python 环境中的 UnityPy、NumPy 和 Pillow；已有本地工具链时也可用 `--packages` 指定兼容库的目录。`--icon` 可省略；指定时会用略俯视的左前视角输出 512 × 512 图标。渲染会替换显式指定的输出 PNG。

**选对网格**。用 `--list-vehicles` 查当前游戏版本的 prefab 名，并对照该车的官方 PSD。比如 Rust Ox 在模型列表中是 `RustOx`，Bull 的 PSD 却叫 `BullV1_skin.psd`。预览器沿 prefab 层级累乘位置、旋转和缩放，保留 LOD0 车身、轮辋及轮胎，按车身自己的 UV0 取色并翻转纹理 V 轴。左右轮实例及不对称部件会出现在各自的位置。更新后若报找不到车身，用包内实际的 prefab 和部件名排查，尤其检查非标准命名和前后轴差异。

**读六视图**。分别放大左右正侧，逐字读字标，查看人物眼口、徽章和号码是否被把手、门缝和轮拱切断。把手在两侧与图案的相对位置要分别判断。再看前、后四分之三角度的折面和接缝，检查屋顶图案朝向。最后按审图板中的远景尺寸看车尾和车顶，记录第一眼辨认出的主题。文字仍嫌小就从成品贴图局部重排，再用同一组机位比较。需要定位未知 UV 时，先在工作副本加带方向的不对称标记，用同一预览器核对后再画。

预览按 UV 读取车身和有 UV 的轮辋贴图，轮胎和缺 UV 的轮辋用中性色表现。本地预览采用简化灯光，省略可选附件、环境反射、泥水与动态镜头。游戏中的常用追车距离、实际配件遮挡、涂装列表和刷新效果在游戏内验收。交付可分享的涂装时，原车模型、游戏 bundle 和官方 PSD 留在本机。
