# 袖侧三角面接触

播放器以 Jolt 推进软体，再由本扩展限制布边的伸长，检测并修正袖侧三角面与肩带、躯干及上臂、前臂、手掌凸体的接触。修正写回 Jolt 自由节点。显示网格、碰撞体和深度图使用同一套角色坐标。

工程附带 Windows x64 DLL。从源码构建时，在 x64 Visual Studio Developer Command Prompt 中使用 CMake、Ninja 和官方 godot-cpp 的 godot-4.5-stable 版本。在本目录执行以下命令，先将环境变量 GODOT_CPP 指向本地绑定源码。

    cmake -S . -B build -G Ninja -DGODOT_CPP="$env:GODOT_CPP" -DCMAKE_BUILD_TYPE=Release
    cmake --build build --target sleeve_contact

## 复测

在仓库根目录使用 PowerShell，先设好 `GODOT_BIN`。下面的命令按两档渲染帧率比较默认袖筒和高质量（3 kg）、低刚度的压力测试参数。每次执行渲染脚本前，先在同一批次运行四组采集。测试使用独立的随机端口，结果写入 `checks/jolt/drop/`。

```powershell
foreach ($fps in 60, 30) {
    foreach ($mode in 'default', 'after') {
        & $env:GODOT_BIN --path . --max-fps $fps --script res://tools/check_fast_drop.gd -- --verify --port=0 "--case=$mode$fps"
        if ($LASTEXITCODE) { throw "袖筒几何检查失败 $mode$fps" }
    }
}
python tools/render_fast_drop.py
```

要检查抬臂、急停、摆腕和反向运动，按顺序运行下列命令。

```powershell
& $env:GODOT_BIN --path . --max-fps 60 --script res://tools/check_jolt_sleeves.gd -- --verify --port=0
& $env:GODOT_BIN --path . --max-fps 60 --script res://tools/check_sleeve_reversals.gd -- --verify --port=0
python tools/render_sleeve_checks.py
```

max_depth_px 是将相交的袖侧面移出凸体所需距离的保守估计，换算为 640 × 960 视口像素。每个子步在接触修正后检查剩余相交，total_breaches 累计超过 0.0005 米的面数。contact_ms 记录右袖接触修正与复核的 CPU 耗时，包含该逻辑步的全部子步。