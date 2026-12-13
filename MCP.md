# 用 MCP 控制酒狐与年糕狐

## 接入

服务使用 Windows 交互式桌面、Godot 4.7.2 和 Python 3.13。先按[工程说明](README.md)完成首次资源导入，再安装官方 MCP SDK 与项目依赖。

```powershell
python -m pip install -r requirements-mcp.txt
```

Codex 用户可将 [TOML 示例](examples/codex.toml) 的服务条目合并到受信任项目的 `.codex/config.toml`，把尖括号占位符替换为本机绝对路径。保留已有配置，重新加载项目后查看 MCP 工具列表。首次可让 Agent 调用 `fox_get_state`，再用 `fox_capture` 查看窗口。

其他支持 stdio 的客户端可参照 [JSON 示例](examples/mcp.json) 设置启动命令和环境变量。服务由客户端启动，标准输出只传输 MCP 消息。

## 窗口与控制权

- 每个客户端启动自己的 stdio 服务。各服务和 `python debug_ui.py` 使用同一个 `127.0.0.1:48261` 角色窗口。端口仅供本机角色协议使用。首次启动由 Windows 桌面打开酒狐，启动锁按端口共享。共享实例日志在 `%TEMP%/godotfox-48261-*.log`。
- 已有实例保留当前穿着、动作和播放速度。关闭面板或 Agent 后角色继续运行。关闭角色窗口后，下一次工具调用会启动新的酒狐。升级前已经运行旧版播放器时，先关闭旧窗口一次。
- 用户手动滑块优先，其次为限时姿势、预设动作、待机和默认值。同一通道的新姿势从当前生效值开始，其他通道继续计时。手动接管期间下层时钟仍运行。释放滑块后显示当时的下层值。
- 一个主动作和两个叠加轨道可同时运行。用户正在播放的主动作和同名叠加轨道不能被 Agent 替换。Agent 之间同轨道后发的指令生效。所有计时使用角色的动画秒，暂停时冻结，倍率调整后随之变速。
- 角色左右以角色自身为准。现有手臂、手腕和手型参数使用 R 后缀，实际控制双侧。左右耳和眼睛可单独控制。

## 工具

| 工具 | 参数与结果 |
|---|---|
| `fox_get_capabilities` | 返回动作、外观、参数上下限和当前值，按槽位列出 `items/`、`examples/` 与可选的 `../clothes/` 的已登记款式。每次查询重新读取目录。 |
| `fox_get_state` | 返回 `pid`、`appearance`、`outfit`、`pose`、`manual`、`agent_pose`、动作、轨道、暂停、倍率及白模状态。 |
| `fox_capture` | 返回下一帧 Godot 视口的 PNG 图片。只截取角色视口，工具不保存图片。 |
| `fox_play_action` | `name` 可选主动作 `wave_right` 或 `knee_raise_right`，也可指定叠加轨道 `nod` 或 `shift_weight`。提交后立即返回。 |
| `fox_set_pose` | `params` 为参数名到数值的映射。进入、保持和释放由 `transition`、`hold`、`release` 指定，默认分别为 0.3、2、0.4 秒。允许 0 秒。 |
| `fox_stop` | 平滑释放所有 Agent 发起的动作与姿势。保留用户控制、穿着和窗口。 |
| `fox_set_appearance` | `name` 为 `jiuhu` 或 `niangaohu`，同时恢复该外观的默认套装。 |
| `fox_set_item` | 传入 `slot` 和对应的 `style`。只接受目录中的款式 ID。返回换装后的实际穿着。 |

依次调用 `fox_play_action` 和 `fox_set_pose` 可组合招手与歪头。下面是第二次调用的参数。

```json
{
  "params": {"ParamHeadRoll": 0.35, "ParamHeadYaw": -0.2, "ParamEarR": 0.9, "ParamEarL": -0.25},
  "transition": 0.35,
  "hold": 1.8,
  "release": 0.6
}
```

用 `fox_get_state` 确认进度。主动作播放时 `progress` 从 0 向 1 变化，`action` 为空且 `returning` 为假表示主动作已结束。查看 `tracks` 确认点头和移重心，`agent_pose` 中每个通道有目标和剩余秒数。只有指令返回成功时还不能认定动作已完成。需要检查屏幕效果时再截图。

## 验收

在 GodotFox 目录使用配置中的 Python 和 GODOT_BIN 运行 `python tools/verify_mcp.py`。脚本使用独立随机端口和真实 stdio 客户端，测试结束时只回收测试窗口。新结果位于 `checks/mcp/`，发布示例见[窗口拼图](docs/preview.png) 和 [动作演示](docs/motion.webp)。物理与美术专项仍使用 `running_player(verify=True)` 的独立时钟。

