"""Python controller for a running Godot player, using newline-delimited JSON."""
from contextlib import contextmanager
import json
import os
import shutil
from pathlib import Path
import socket
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parent
SLOTS = ('headwear', 'top', 'bottom', 'sock_left', 'sock_right', 'shoes')
SLOT_LABELS = dict(zip(SLOTS, ("头饰", "上衣", "下裙", "角色左袜", "角色右袜", "双鞋"), strict=True))
NAMES = {"niangaohu": "年糕狐", "jiuhu": "酒狐", "jiuhu_straw_hat": "向日葵草帽与狐面", "cocoa": "可可", "cocoa_short": "可可短袜",
         "cocoa_long": "可可长袜", "peach_tea": "桃花茶会", "plum_ribbon": "梅子色领结"}
ACTIONS = {"wave_right": "双手招手", "knee_raise_right": "右腿抬膝",
           "shift_weight": "左右移重心", "nod": "点头"}
GROUPS = {
    "头脸与躯干": [
        ("ParamHeadYaw", "左右转头", -1), ("ParamHeadPitch", "抬头 / 低头", -1),
        ("ParamHeadRoll", "左右歪头", -1), ("ParamEyeLOpen", "左眼开合", 0),
        ("ParamEyeROpen", "右眼开合", 0), ("ParamMouthOpenY", "张嘴", 0),
        ("ParamMouthForm", "嘴形", -1), ("ParamBodyShiftX", "左右移重心", -1),
        ("ParamBodyLean", "侧倾", -1), ("ParamBreath", "呼吸", 0), ("ParamTailWag", "摆尾幅度", 0)],
    "狐耳": [("ParamEarR", "右耳压低 / 竖起", -1), ("ParamEarL", "左耳压低 / 竖起", -1)],
    "手臂与腿": [
        ("ParamArmR", "双臂抬起", 0), ("ParamWristR", "双腕摆动", -1),
        ("ParamPalmR", "放松手 / 摊掌", 0), ("ParamKneeR", "右腿抬膝", 0)]
}


def clothing_catalog():
    catalog = {slot: {} for slot in SLOTS}
    for library in (ROOT / 'items', ROOT / 'examples', ROOT.parent / 'clothes'):
        for path in sorted(library.rglob('item.json')):
            info = json.loads(path.read_text(encoding='utf-8'))
            catalog[info['slot']][info['style']] = path.parent
    return catalog


def resource_path(path):
    target = Path(path).resolve()
    if target.drive == ROOT.drive:
        return Path(os.path.relpath(target, ROOT)).as_posix()
    return target.as_posix()  # Explicit external file on a different volume.

def engine_path(choose_engine=None):
    engine = os.environ.get('GODOT_BIN') or shutil.which('godot') or shutil.which('godot4')
    if not engine and choose_engine:
        engine = choose_engine()
    if not engine:
        raise FileNotFoundError("Set GODOT_BIN to the Godot executable or add godot to PATH")
    engine = Path(engine).resolve()
    if engine.name.endswith('_console.exe'):
        engine = engine.with_name(engine.name.removesuffix('_console.exe')+'.exe')
    return engine

class Player:
    def __init__(self, port=48261):
        self.socket = socket.create_connection(('127.0.0.1', port), timeout=10)
        self.reader = self.socket.makefile('rb')

    def command(self, cmd, **fields):
        request = json.dumps(dict(cmd=cmd, **fields), ensure_ascii=False)
        self.socket.sendall((request+'\n').encode())
        line = self.reader.readline()
        if not line:
            raise ConnectionError("Godot 窗口已关闭")
        response = json.loads(line)
        if 'error' in response:
            raise ValueError(response['error'])
        return response

    def play_action(self, name):
        return self.command('play_action', name=name)

    def stop_action(self):
        return self.command('stop_action')

    def set_pose(self, **params):
        return self.command('set_pose', params=params)

    def set_appearance(self, name):
        return self.command("set_appearance", name=name)

    def set_item(self, slot, style):
        return self.command('set_item', slot=slot, style=style)

    def wear(self, slot, style, catalog):
        folder = catalog[slot][style]
        if folder == ROOT/'items'/slot/style:
            return self.set_item(slot, style)
        return self.load_item(folder)

    def load_item(self, path):
        return self.command('load_item', path=resource_path(path))

    def load_item_png(self, slot, style, path):
        return self.command('load_item_png', slot=slot, style=style, path=resource_path(path))

    def close(self):
        self.reader.close()
        self.socket.close()

def launch_player(port, log, window_rect, verify=False, choose_engine=None, shared=False):
    args = [str(engine_path(choose_engine)), '--path', '.', '--log-file', str(log)]
    if window_rect:
        x, y, w, h = window_rect
        args.extend(['--position', f'{x},{y}', '--resolution', f'{w}x{h}'])
    args.extend(['--', f'--port={port}'])
    if verify:
        args.append('--verify')
    if shared:
        # A Windows stdio client can own a kill-on-close job. The shared
        # desktop window must outlive that client and its server process.
        import pythoncom
        from win32com.client import Dispatch, VARIANT
        windows = Dispatch("Shell.Application").Windows()
        hwnd = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
        desktop = windows.FindWindowSW(0, 0, 8, hwnd, 1)  # SWC_DESKTOP, SWFO_NEEDDISPATCH
        desktop.Document.Application.ShellExecute(args[0], subprocess.list2cmdline(args[1:]), str(ROOT), "open", 1)
        process = None
    else:
        process = subprocess.Popen(args, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    deadline = time.monotonic()+30
    try:
        while True:
            if (process and process.poll() is not None) or time.monotonic()>deadline:
                raise RuntimeError(log.read_text(encoding='utf-8') if log.exists() else f"Godot 未就绪，端口 {port}，日志 {log}")
            if log.exists() and f'READY {port}' in log.read_text(encoding='utf-8', errors='replace'):
                return process
            time.sleep(.05)
    except BaseException:
        if process:
            if process.poll() is None:
                process.terminate()
            process.wait()
        raise


@contextmanager
def shared_player(window_rect=None, choose_engine=None):
    """Only serialize startup. Each controller owns its TCP connection."""
    import win32event
    port = int(os.environ.get('GODOTFOX_PORT', '48261'))
    directory = Path(tempfile.gettempdir())
    mutex = win32event.CreateMutex(None, False, f"Local\\GodotFox-{port}")
    if win32event.WaitForSingleObject(mutex, 35000) == win32event.WAIT_TIMEOUT:
        raise TimeoutError(f"等待 Godot 启动锁超时，端口 {port}")
    try:
        try:
            player = Player(port)
        except ConnectionRefusedError:
            log = directory/f'godotfox-{port}-{time.time_ns()}.log'
            launch_player(port, log, window_rect, choose_engine=choose_engine, shared=True)
            player = Player(port)
    finally:
        win32event.ReleaseMutex(mutex)
    try:
        yield player
    finally:
        player.close()


@contextmanager
def running_player(verify=False, window_rect=None):
    with socket.socket() as probe:
        probe.bind(('127.0.0.1',0))
        port=probe.getsockname()[1]
    with tempfile.TemporaryDirectory() as temp:
        process=launch_player(port, Path(temp)/'player.log', window_rect, verify)
        try:
            player=Player(port)
            try:yield player,process
            finally:player.close()
        finally:
            if process.poll() is None:process.terminate()
            process.wait()
