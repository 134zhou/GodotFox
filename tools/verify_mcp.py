"""Exercise two stdio servers against a real, isolated Godot window."""
import asyncio
import base64
from contextlib import asynccontextmanager, closing
from io import BytesIO
import os
import socket
import sys
import tkinter as tk
import time

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from PIL import Image
import win32api
import win32con
import win32event

from harness import ROOT, check_dir, grid, advance, running_player
from client import Player, SLOTS, engine_path, shared_player
from debug_ui import DebugPanel

TOOLS = {"fox_"+s for s in ("get_state", "get_capabilities", "capture", "play_action", "set_pose",
                            "set_appearance", "set_item", "stop")}
out = check_dir("mcp")


@asynccontextmanager
async def session(port):
    server = StdioServerParameters(command=sys.executable, args=[str(ROOT/"mcp_server.py")],
        cwd=ROOT, env={"PYTHONUTF8":"1","GODOT_BIN":str(engine_path()),"GODOTFOX_PORT":str(port)})
    async with stdio_client(server) as streams, ClientSession(*streams) as mcp:
        await mcp.initialize()
        assert {t.name for t in (await mcp.list_tools()).tools} == TOOLS
        yield mcp


async def call(mcp, tool, **args):
    result = await mcp.call_tool("fox_"+tool, args)
    assert not result.isError, (tool, result.content)
    if tool == "capture":
        image = result.content[0]
        assert image.mimeType == "image/png"
        return Image.open(BytesIO(base64.b64decode(image.data))).convert("RGB")
    return result.structuredContent


def timing():
    with running_player(verify=True) as (p, _):
        p.set_appearance("niangaohu")
        p.command("agent_pose",params={"ParamHeadYaw":1,"ParamPalmR":1},transition=.3,hold=.5,release=.4)
        for dt, target in [(.15,.5),(.15,1),(.50,1),(.2,.5),(.2,0)]:
            state = advance(p,dt)
            for key in ("ParamHeadYaw","ParamPalmR"):
                assert abs(state["pose"][key]-target)<.0001,(dt,key,state["pose"][key],target)
        assert not state["agent_pose"]
        p.command("agent_pose",params={"ParamHeadYaw":1},transition=.2,hold=1,release=.4)
        half = advance(p,.1)["pose"]["ParamHeadYaw"]
        replaced = p.command("agent_pose",params={"ParamHeadYaw":-1},transition=.3,hold=0,release=10)
        assert replaced["pose"]["ParamHeadYaw"] == half
        advance(p,.4)
        p.play_action("knee_raise_right")
        p.command("agent_stop")
        state = advance(p,.25)
        assert not state["agent_pose"] and state["action"]=="knee_raise_right",state
        print("PASS 120 Hz interpolation, replacement, selective stop and release",flush=True)


async def verify():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1",0))
        port = probe.getsockname()[1]
    os.environ["GODOTFOX_PORT"] = str(port)
    process = None
    try:
        async with session(port) as a, session(port) as b:
            with socket.socket() as probe:
                assert probe.connect_ex(("127.0.0.1",port)) != 0, "discovery launched a window"
            sa,sb = await asyncio.gather(call(a,"get_state"),call(b,"get_state"))
            pid = sa["pid"]
            process = win32api.OpenProcess(win32con.PROCESS_TERMINATE|win32con.SYNCHRONIZE,False,pid)
            assert pid == sb["pid"] and sa["appearance"]=="jiuhu", (sa,sb)
            print("PASS lazy shared startup", pid,flush=True)
            caps = await call(a,"get_capabilities")
            assert set(caps["slots"])==set(SLOTS) and "ParamEarR" in caps["parameters"]
            original = await call(a,"capture")
            assert original.size==(640,960),original.size
            assert (await call(a,"set_appearance",name="niangaohu"))["appearance"]=="niangaohu"
            for style in ["plum_ribbon","peach_tea"]:
                assert (await call(b,"set_item",slot="top",style=style))["outfit"]["top"]==style
            for name,args in [("fox_set_item",dict(slot="top",style="../test")),
                              ("fox_set_pose",dict(params={"ParamEarR":1.1}))]:
                assert (await a.call_tool(name,args)).isError
            with shared_player() as ui:
                assert ui.command("debug_state")["pid"]==pid
                root=tk.Tk()
                root.withdraw()
                DebugPanel(root,ui)
                root.update()
                root.destroy()
                ui.set_pose(ParamEarR=.75)
                ui.play_action("shift_weight")
                await call(a,"play_action",name="wave_right")
                await call(b,"play_action",name="nod")
                await call(a,"set_pose",params={"ParamHeadRoll":.6,"ParamEarR":-.8},hold=3)
                await call(b,"set_pose",params={"ParamEarL":-1},hold=3)
                state=await call(a,"get_state")
                assert state["action"]=="wave_right" and set(state["tracks"])=={"nod","shift_weight"},state
                assert state["pose"]["ParamEarR"]==.75 and len(state["agent_pose"])==3
                await call(b,"stop")
                state = await call(a,"get_state")
                stop_step=state["completed_steps"]
                while state["completed_steps"]-stop_step<32:
                    state=await call(a,"get_state")
                    assert not state["paused"]
                assert state["manual"]=={"ParamEarR":.75} and "shift_weight" in state["tracks"],state
                assert not state["agent_pose"] and not state["action"] and "nod" not in state["tracks"],state
                ui.set_pose(ParamEarR=None)
                ui.stop_action()
            print("PASS UI, screenshot, clothes, parallel tracks and selective stop",flush=True)
            await call(a,"play_action",name="wave_right")
            await call(b,"set_pose",params={"ParamHeadRoll":.55,"ParamEarR":-1,"ParamEarL":.7},hold=1.25)
            frames=[]
            times=[]
            last_step = -1
            while True:
                frames.append(await call(a,"capture"))
                times.append(time.monotonic())
                state=await call(a,"get_state")
                if not state["agent_pose"] and not state["action"]:
                    break
                if state["completed_steps"] != last_step:
                    last_step=state["completed_steps"]
                    changed=time.monotonic()
                assert time.monotonic()-changed<5,state
            assert len(frames)>3, len(frames)
            frames[0].save(out/"motion.webp",save_all=True,append_images=frames[1:],loop=0,
                           duration=[round((y-x)*1000) for x,y in zip(times,times[1:])]+[180],lossless=True)
            demo=grid([original,frames[len(frames)//2],frames[-1]],3)
            demo.save(out/"demo.png")
            demo.thumbnail((840,420))
            demo.save(out/"preview.png")
        await asyncio.sleep(.5)
        with closing(Player(port)) as ui_player:
            assert ui_player.command("debug_state")["pid"]==pid,"closing clients killed Godot"
        async with session(port) as c:
            assert (await call(c,"get_state"))["pid"]==pid
            print("PASS reconnect after both MCP clients exit",flush=True)
            win32api.TerminateProcess(process,0)
            assert win32event.WaitForSingleObject(process,5000)==win32event.WAIT_OBJECT_0
            process.Close()
            process=None
            restarted=await call(c,"get_state")
            process=win32api.OpenProcess(win32con.PROCESS_TERMINATE|win32con.SYNCHRONIZE,False,restarted["pid"])
            assert restarted["pid"]!=pid and restarted["appearance"]=="jiuhu",restarted
            print("PASS restart after window closes",flush=True)
    finally:
        if process:
            if win32event.WaitForSingleObject(process,0)==win32event.WAIT_TIMEOUT:
                win32api.TerminateProcess(process,0)
            process.Close()


if __name__=="__main__":
    timing()
    asyncio.run(verify())

