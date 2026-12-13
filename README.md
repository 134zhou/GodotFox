# GodotFox · 酒狐与年糕狐

在 Windows 桌面运行的 Godot 2D 角色工程。酒狐和年糕狐共用白模与骨架，支持换装、独立狐耳、面部表情和动作叠加。可直接操作调试面板，也可以通过 Python 或 MCP 驱动角色。

![默认酒狐、桃花上衣招手与收势](docs/preview.png)

[实机动作演示](docs/motion.webp) · [白模与原画](docs/registration.png) · [鞋袜试穿](docs/feet.png)

## 环境

- Windows x64，Godot 4.7.2 标准版。工程内附酒狐袖筒使用的 Windows x64 原生扩展。其他系统需要移植并编译该扩展。
- 调试、重建和验收使用带 Tk 的 Python 3.13、Pillow、NumPy 和 pywin32。图形验收需要交互式桌面和微软雅黑字体。
- 可用 Krita 编辑 ORA。只有重新生成白模画片需要 Inkscape，验证版本为 1.4.3。
- 完整移植验收使用 Git 和 MCP SDK。无需大模型密钥。

## 快速启动

在工程根目录打开 PowerShell。将 Godot 加入 PATH 或把下方变量改为本机可执行文件路径。新克隆先导入资源，等待导入结束再启动面板。

```powershell
python -m pip install -r requirements.txt
$env:GODOT_BIN = (Get-Command godot).Source
& $env:GODOT_BIN --headless --path . --import
python debug_ui.py
```

也可用 Godot 编辑器打开 `project.godot`，按 F5 启动主场景。只运行 Godot 时不需要 Python。首次启动默认酒狐。调试面板与 MCP 共用本机 `127.0.0.1:48261`。关闭面板或 Agent 后窗口继续运行，关闭角色窗口即可结束。

## 调试与动作

在换装页选择整套外观或单独更换头饰、上衣、下裙、左右袜子和鞋。开启白模可检查姿势及接缝。滑块接管单个参数，释放后恢复下层动作。支持暂停、单步和 0.25 至 2 倍速。角色右侧位于画面左边。

| 键盘 | 动作 |
|---|---|
| W / K | 双手招手 / 右腿抬膝 |
| H / N | 左右换重心 / 点头 |
| M / B | 张嘴 / 眨眼 |
| T / Y / 1–3 | 换上衣 / 换下裙 / 换右袜 |
| S | 收势 |

`python demo.py` 与 `python peach_tea_demo.py` 使用独立的演示窗口。Python 控制程序可复用共享实例。

```python
from client import shared_player

with shared_player() as p:
    p.set_appearance("niangaohu")
    p.set_item("headwear", "peach_tea")
    p.play_action("wave_right")
    p.play_action("nod")
    print(p.command("debug_state")["outfit"])
```

动作播放一次。`shift_weight` 与 `nod` 各有独立时间轴，都可叠加到招手或抬膝上。招手与抬膝共用肢体动作通道。调用 `stop_action()` 后约 0.24 秒收势，手动参数继续生效。传 `None` 后，对应通道恢复当前动作值或默认站姿。

| set_pose 参数 | 输入及效果 |
|---|---|
| ParamBodyShiftX、ParamBodyLean | −1 到 1。正值向画面右侧移重心或倾身，站立脚底固定 |
| ParamHeadYaw、ParamHeadPitch、ParamHeadRoll | −1 到 1。正值依次向画面右侧转、低头、顺时针歪头 |
| ParamEarR、ParamEarL | -1 压低，0 自然，1 竖起。R 为角色右耳（画面左侧）。单耳释放传 None，恢复自动轻抖 |
| ParamBreath、ParamTailWag | 0 到 1。分别控制胸肩抬起程度和周期性主动摆幅。移重心也会牵动尾尖 |
| ParamMouthOpenY、ParamEyeLOpen、ParamEyeROpen | 0 到 1，控制开口和双眼开合 |
| ParamArmR、ParamPalmR、ParamKneeR | 0 到 1，控制双臂抬起、双手摊开和右腿抬膝 |
| ParamWristR | −1 到 1，控制双腕摆动 |
| ParamMouthForm | −1 到 1，控制嘴形 |

`set_item("top", "cocoa")` 和 `set_item("bottom", "niangaohu")` 可独立换装，两个位置均支持 niangaohu、cocoa。左右袜均支持 niangaohu、cocoa_short、cocoa_long。shoes 以双为单位，支持 niangaohu、cocoa。load_item(path) 可在动作中直接穿上外部文件夹中的款式。详见[衣物包制作](WARDROBE.md)。外部 PNG 按 `items/sock_right/cocoa_long/sock_right.png` 的尺寸与透明边界编辑。载入失败时 Python 异常给出文件路径，尺寸错误会同时给出预期和实测尺寸。

## MCP 接入

安装 `python -m pip install -r requirements-mcp.txt`。按 [MCP 使用说明](MCP.md) 配置支持 stdio 的客户端。八个工具支持读取状态、截图、查询能力、预设动作、限时姿势、停止、切换外观和换装。

## 自定义服装

[衣物包制作](WARDROBE.md) 说明了图层命名、绑定、材质与加载方式。工程包含 [独立梅子领结示例](examples/plum-ribbon/item.json)。在根目录运行 `python demo.py examples/plum-ribbon` 即可试穿。可将自己的扩展包放在工程旁边的 `clothes/` 目录。目录里同槽位同名款式优先于示例。

## 编辑源稿与重建

`art/`、`items/` 和 `templates/` 可直接运行。重建会覆盖对应生成资源，先在正式源稿中保存修改。默认从 `source/NianGaoHu.ora` 导出年糕狐和衣物包。酒狐使用 `source/jiuhu.ora`。桃花穿着版使用 `source/peach-tea.ora`，与年糕狐共用输出目录，修改共享图层时同步两份源稿。

```powershell
python tools/rebuild.py
python tools/rebuild.py --source source/jiuhu.ora
# 编辑桃花穿着版后单独执行
python tools/rebuild.py --source source/peach-tea.ora
```

白模生成脚本读取手部矢量源稿和年糕狐尾巴画片，生成 `source/mannequin.svg`、身材比例表和白模画片。轮廓及明暗的修改应同步至生成脚本。详见[腿足结构资料](source/leg-study.md)。

```powershell
$env:INKSCAPE_BIN = (Get-Command inkscape).Source
python tools/build_mannequin.py
& $env:GODOT_BIN --headless --path . --import
```

## 自动验收

在工程根目录运行对应的 Python 脚本。脚本在随机端口启动真实窗口，基准图保存在 `tools/baselines/`，新结果写入被 Git 忽略的 `checks/`。首次导入和专项测试不需要仓库外的图片、衣物或历史日志。

| 命令 | 验收内容 |
|---|---|
| `python tools/verify_body.py` | 身体动作、接地、换图及帧率对照 |
| `python tools/verify_wardrobe.py` | 衣物组合、外部包、桃花套装 |
| `python tools/verify_jiuhu.py` | 调试面板、酒狐、肩带及袖口 |
| `python tools/verify_face.py` | 眨眼、口型、发片与转头 |
| `python tools/verify_head.py` | 白模与角色对位、独立耳动 |
| `python tools/verify_ear_seam.py` | 连续摆耳接缝 |
| `python tools/verify_fit.py` | 染色穿透和白模加宽试穿 |
| `python tools/verify_fit_motion.py` | 连续抬臂、旧衣包与换袜 |
| `python tools/verify_mcp.py` | 两个 MCP 客户端、窗口生命周期 |
| `python tools/verify_relocation.py` | 按当前 Git 候选清单创建临时仓库和独立克隆，运行以上九项并核查工作树，结果复制到 `checks/relocation/` |

移植测试包含未被忽略的未跟踪文件，运行前先核对 `git status`。临时提交只存在于测试目录。酒狐碰撞与快速落臂测试见[袖筒扩展说明](native/sleeve_contact/README.md)。

## 第三方组件和许可

原生扩展目录包含 [godot-cpp 许可证](native/sleeve_contact/godot-cpp-license.md)、构建配置、C++ 源码和 Windows x64 DLL。该许可适用于对应第三方组件。工程代码与角色美术的发布授权待项目维护者分别确认。
