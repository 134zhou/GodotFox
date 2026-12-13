"""Serve GodotFox tools over MCP stdio. Only Godot advances the animation clock."""
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ImageContent

from client import ACTIONS, GROUPS, NAMES, SLOT_LABELS, clothing_catalog, shared_player

mcp = FastMCP("godotfox")


@mcp.tool()
def fox_get_state() -> dict[str, Any]:
    """读取窗口实际姿势、动作进度、并行轨道、用户接管、Agent 剩余时间及穿着。"""
    with shared_player() as player:
        return player.command("debug_state")


@mcp.tool(structured_output=False)
def fox_capture() -> ImageContent:
    """获取下一帧角色窗口的 PNG 图像，不截取桌面，不写文件。"""
    with shared_player() as player:
        png = player.command("capture")["png"]
    return ImageContent(type="image", mimeType="image/png", data=png)


@mcp.tool()
def fox_get_capabilities() -> dict[str, Any]:
    """查询动作、姿势参数范围、角色外观以及六个衣物槽位当前登记的款式。"""
    with shared_player() as player:
        state = player.command("debug_state")
    return {
        "appearances": {key: NAMES[key] for key in ("jiuhu", "niangaohu")},
        "actions": ACTIONS,
        "parameters": {key: {"label": label, "min": low, "max": 1, "value": state["pose"][key]}
                       for entries in GROUPS.values() for key, label, low in entries},
        "slots": {slot: {"label": SLOT_LABELS[slot], "styles": {key: NAMES.get(key, key) for key in styles}}
                  for slot, styles in clothing_catalog().items()},
    }


@mcp.tool()
def fox_play_action(name: str) -> dict[str, Any]:
    """播放 wave_right（双手招手）、knee_raise_right、shift_weight 或 nod。后两者可叠加。"""
    with shared_player() as player:
        return player.command("agent_action", name=name)


@mcp.tool()
def fox_set_pose(params: dict[str, float], transition: float = .3, hold: float = 2., release: float = .4) -> dict[str, Any]:
    """按参数平滑进入、保持、释放，时间单位为秒。仅替换指定通道，手动控制优先。"""
    with shared_player() as player:
        return player.command("agent_pose", params=params, transition=transition, hold=hold, release=release)


@mcp.tool()
def fox_stop() -> dict[str, Any]:
    """平滑停止所有 Agent 的动作与限时姿势，保留用户控制、外观和服装。"""
    with shared_player() as player:
        return player.command("agent_stop")


@mcp.tool()
def fox_set_appearance(name: Literal["jiuhu", "niangaohu"]) -> dict[str, Any]:
    """切换酒狐或年糕狐，并穿上该外观的默认套装。"""
    with shared_player() as player:
        return player.set_appearance(name)


@mcp.tool()
def fox_set_item(slot: str, style: str) -> dict[str, Any]:
    """穿戴 fox_get_capabilities 中该槽位已登记的款式，只接受款式 ID。"""
    catalog = clothing_catalog()
    if slot not in catalog or style not in catalog[slot]:
        raise ValueError(f"未登记的衣物 {slot}/{style}")
    with shared_player() as player:
        return player.wear(slot, style, catalog)


if __name__ == "__main__":
    mcp.run(transport="stdio")
