"""Compose registered 640x960 player frames; all overlays use recorded viewport coordinates."""
import json

import numpy as np
from PIL import Image, ImageDraw

from harness import check_dir, font, strip

OUT = check_dir("jolt", "drop")
CROP = (0, 135, 277, 560)
CASES = [("default60", "默认参数"), ("after60", "3 kg 低刚度")]
INK = "#25262a"
PAPER = "#f3f1ec"


def read(case):
    return {r["label"]: r for r in json.loads((OUT / case / "trace.json").read_text())}


def picture(case, label, traces, overlay=False):
    im = Image.open(OUT / case / (label + ".png")).convert("RGB")
    if overlay:
        row = traces[case][label]
        d = ImageDraw.Draw(im)
        for ring in row["rings"][::3]:
            xy = list(map(tuple, ring))
            d.line(xy + xy[:1], fill="#796d99", width=1)
        rim = list(map(tuple, row["rings"][-1]))
        d.line(rim+rim[:1], fill="#005db5", width=3)
        d.line(list(map(tuple, row["previous_arm"])), fill="#a18d85", width=2)
        d.line(list(map(tuple, row["arm"])), fill="#df7014", width=3)
        if row.get("wrist_path"):
            d.line(list(map(tuple, row["wrist_path"])), fill="#14754b", width=2)
    return im.crop(CROP)


def compare(label, traces, caption, overlay=False):
    row = strip([picture(case, label, traces, overlay) for case, _ in CASES],
                [title for _, title in CASES])
    out = Image.new("RGB", (row.width, row.height+32), PAPER)
    out.paste(row, (0, 0))
    ImageDraw.Draw(out).text((8, row.height+5), caption, font=font(13), fill=INK)
    return out


def main():
    trace = {c: read(c) for c in ["after60", "after30", "default60", "default30"]}
    frames, delays = [], []
    for height in (61, 100):
        for suffix in ["hold-10"]+[f"drop-{i:02d}" for i in range(1,17)]:
            name=f"{height}-{suffix}"
            row=trace["after60"][name]
            caption=f"从 {height/100:g} 急落   |   物理步 {row['step']}   |   实收抬臂 {row['pose']:g}"
            frames.append(compare(name,trace,caption))
            delays.append(650 if suffix=="hold-10" else 100)
    frames[0].save(OUT/"fast-drop.gif",save_all=True,append_images=frames[1:],duration=delays,loop=0,disposal=2)
    held=[compare(f"61-hold-{i:02d}",trace,f"右臂 0.61   |   保持 {i} / 10 秒",True) for i in range(11)]
    held[0].save(OUT/"hold-10s.gif",save_all=True,append_images=held[1:],duration=[500]*10+[1100],loop=0,disposal=2)
    key="100-drop-01"
    compare(key,trace,"蓝：袖口　橙：当前手臂　灰：落臂前　绿：腕点实际子步轨迹",True).save(OUT/"drop-overlay.png")
    compare(key,trace,"高举后急落的第一个物理步（1345）").save(OUT/"drop-detail.png")

    report={}
    for case, rows in trace.items():
        hold=[rows[f"61-hold-{i:02d}"] for i in range(11)]
        centres=np.array([np.mean(r["rings"][-1],axis=0) for r in hold])
        shoulder,elbow,wrist=np.array(hold[-1]["arm"])
        toward=(shoulder-elbow)/np.linalg.norm(shoulder-elbow)
        report[case]={
            "arm_axis_side_intersections_on_recorded_frames":sum(r["crossings"] for r in rows.values()),
            "first_recorded_arm_axis_crossing":next((dict(label=r["label"],step=r["step"]) for r in rows.values() if r["crossings"]), None),
            "hold_last_3s_net_toward_shoulder_px":float((centres[-1]-centres[7])@toward),
            "hold_last_3s_max_motion_px":float(np.linalg.norm(centres[7:]-centres[-1],axis=1).max()),
            "final_mouth_centre_to_elbow_px":float(np.linalg.norm(centres[-1]-elbow)),
            "forearm_length_px":float(np.linalg.norm(wrist-elbow))}
        drops=[rows[key] for key in ("61-drop-01","100-drop-01")]
        report[case].update(
            worst_measured_face_overlap_px=max(r["max_depth_px"] for r in rows.values()),
            max_accumulated_deep_face_overlaps=max(r["total_breaches"] for r in rows.values()),
            outside_mouth_and_sleeve_frames=sum(r.get("enclosure")=="outside" for r in rows.values()),
            max_seam_px=max(r["seam_px"] for r in rows.values()),
            drop_substeps=[r["substeps"] for r in drops],
            right_sleeve_contact_cpu_ms_at_drop=[r["contact_ms"] for r in drops])
    (OUT/"results.json").write_text(json.dumps(report,indent=2),encoding="utf8")


if __name__=="__main__":
    main()
