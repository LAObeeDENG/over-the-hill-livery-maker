# 在车型自己的 UV 上画

## 找到模板与硬件轮廓

1. 先找已有的官方模板包或已解出的目标车型 PSD，放到作品目录的 `templates/`。比如做卫士可直接用 `Protector_skin.psd`。
2. 本地缺模板时，打开官方指南第 4 节 **Preparing the texture**，在 **Download the livery templates** 下点 **Download from Google Drive**，把 ZIP 下载到项目的 `templates/`。如果直达链接变更，以指南上的入口为准。[官方涂装指南](https://mod.io/g/over-the-hill/r/official-livery-modding-guide) · [指南所链接的模板包](https://drive.google.com/file/d/1OpPvbBMt0BfWtaGPjOJ2EZZSwvpurqtJ/view?usp=sharing)
3. 打开 ZIP，核对目标车的 PSD 文件名，解出后复制一份作为工作稿。例如包里有 `Timberbox.psd`、`BullV1_skin.psd`，文件名与车库显示名可能不同。若最新包中仍找不到该车，按官方指南向游戏美术团队索取对应模板。官方模板、网格和拆出的图层留作本地制作与核对，发布包只带游戏运行所需的成品。

从图层表找可喷漆的车身和车顶、玻璃、灯、轮毂、线框。命令使用[独立环境](setup.md)中的变量；已有兼容的离线依赖目录时，可用 `--library` 显式指定。

```powershell
& $python -B "$kit/scripts/uv_layers.py" $template
```

输出含原始画布尺寸、图层编号、可见状态和边界。需要对齐时带 `--layer <编号> --output guide.png`，可得到与原画布同尺寸的单层。加 `--alpha` 导出该像素层的原始透明度蒙版。图层边界只是包围盒，玻璃开孔、零件投影和后装配件都可能出现在框内。

在工作副本上先给车身和车顶的候选漆层各填一种对比强烈的临时色，再在两侧各放不同的短字和朝车头的箭头。把定位图投上原车，从左、右、后上方记录每种颜色实际覆盖的板件、字的朝向和会被挡住的位置。记录用的是原图像素坐标还是缩略图坐标。正式绘制时移除试色和记号。

例如 Rust Ox 的官方模板里，名为 `roofcolour1` 的层投到原车后同时覆盖车顶、窗框和部分后侧钣金。单靠层名分配主图，可能把字或色块画到意料之外的板件。双开尾门要按两扇门内的有效面积排字，给中缝和拉手留位。

### 手头只有官方模板时

可先做一张无主题的定位图。以下命令按实际画布生成 8 × 8 格号。把它画到候选漆层，再从原车两侧寻找同一格号和箭头；若反读、倒置或被把手盖住，就能据此调整正式画稿。

```powershell
@'
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont
with Image.open(sys.argv[1]) as template:
    width, height = template.size
probe = Image.new("RGBA", (width, height), (30, 120, 145, 255))
draw = ImageDraw.Draw(probe)
font = ImageFont.load_default(size=max(12, min(width, height) // 64))
for row in range(8):
    for col in range(8):
        x, y = col * width // 8, row * height // 8
        draw.rectangle((x, y, (col+1)*width//8-1, (row+1)*height//8-1), outline="white", width=3)
        draw.text((x+6, y+6), f"{chr(65+row)}{col+1} ->", font=font, fill="white")
Path("paint").mkdir(exist_ok=True)
probe.save("paint/probe.png")
'@ | & $python -B - $template
```

从 `uv_layers.py` 的输出取**当前车型**可见车身层和线框层的编号，赋给 `$bodyId`、`$uvId`，然后执行下面一行。若模板没有可见线框，省略 `--hide $uvId`。导出定位稿并观察六视图后，换成自己的正式图层，重新生成母图、贴图、图标和 ZIP。

```powershell
& $python -B "$kit/scripts/paint_atlas.py" $template --hide $uvId --paint $bodyId paint/probe.png --output build/master.png
```

## 把参考拆成可移动的画稿

先用两三块明暗色画到车身轮廓上，缩成追车大小，决定哪一块跨门、哪一块遇到轮拱收束。画主图时保留独立透明底，分别安排左右两侧的位置和朝向；文字标志单独排字，逐字校核用户给的拼写。底漆、主要色块、主图、字标、次级纹理分层。需要时可用图像生成做人物或插画部件，线条和精确文字可用矢量源绘制。始终保留明确的字标、主体轮廓和一块让眼睛休息的区域。

可以在 PSD 编辑器中按模板顺序分层绘制，用各层蒙版约束笔触。画在玻璃上的图案单独留一层，方便调整位置。隐藏线框及定位记号，保存可编辑主稿和最新兼容性合成图。

脚本作画时也可以把底漆／图案渲染为与模板同尺寸的透明 PNG，由 `paint_atlas.py` 按原图层顺序将它们裁入指定漆区，再合成原尺寸的交付母图。例如已读出某份模板的车身、屋顶和 UV 线框编号后：

```powershell
& $python -B "$kit/scripts/paint_atlas.py" $template --hide $uvId --paint $bodyId paint/body.png --paint $bodyId paint/lettering.png --paint $roofId paint/roof.png --output build/master.png
```

每个目标层按命令中的先后次序叠画，余下区域保留原模板可见像素。相同车型重做可沿用脚本和定位信息；换车后重新读图层编号和 UV。保留这条合成命令、原始分层美术和模板来源，即可从头重建。该合成器处理普通 RGB 8 位像素层；遇到组蒙版、混合模式或图层效果等复杂合成时，在 PSD 编辑器中完成合并，之后接同一套导出和实车预览流程。

## 把车窗纳入构图

车窗是整车涂装中可单独设计的一块表面。比如做拟人赛车，可以借整个前挡的轮廓画一双眼睛，从正面看，眼神和下方的格栅一起构成车的表情。做抽象涂装时，一条色带也可以从后侧窗斜穿车门；在侧视图里调接缝两端的高度，让色带连得起来。

定位时，在选中的窗格各放一个不同的数字和箭头，绕原车认清前挡、左右前后侧窗和后挡风玻璃的位置与朝向。如果同一标记在多扇窗上重复或反读，设计时就要考虑它们共用或镜像的贴图区域。按图案所在位置检查雨刷、窗柱和尾门附件的遮挡。Protector 的像素司机样张就是用原车模型核对前挡落位的一个例子。

用脚本时，把画稿放在整张模板对应的位置，用 `--paint` 指定这款车实际可绘的玻璃图层。画稿可以覆盖整块窗面，也可以让透明处透出原有窗色。最终导出的贴图整体不透明。进游戏后再看玻璃反光下的效果。
