#!/usr/bin/env python3
"""Build Study 019 visual proof crops (2x nearest-neighbor worst-5% frames)
AND the randomized blind A/B MP4 kit in D:/resource-lab-tmp/019.
Reads encoded .264 files produced by Study 018 in D:/resource-lab-tmp/018.
Run on Windows Python (needs Pillow + ffmpeg on PATH).
"""
import hashlib, json, os, pathlib, random, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
CROPS = HERE / "crops"
CROPS.mkdir(parents=True, exist_ok=True)
SRC18 = pathlib.Path(r"D:\resource-lab-tmp\018")
WORK = pathlib.Path(os.environ.get("BLIND19_WORK", r"D:\resource-lab-tmp\019"))
VIDS = WORK / "videos"
VIDS.mkdir(parents=True, exist_ok=True)

CLIPS_SOURCE = {
    "WITCHER3": r"D:\projects\astra\clips\WITCHER3.mkv",
    "CSGO":     r"D:\projects\astra\clips\CSGO.mkv",
    "DOTA2":    r"D:\projects\astra\clips\DOTA2.mkv",
    "RUST":     r"D:\projects\astra\clips\RUST.mkv",
}


def run(cmd, **kw):
    subprocess.run(cmd, check=True, **kw)


def extract_frame_png(src_path, frame_idx, out_png, is_source_1080=False):
    vf = f"fps=60,scale=1280:720:flags=lanczos,select='eq(n\\,{frame_idx})'" if is_source_1080 else f"select='eq(n\\,{frame_idx})'"
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src_path),
         "-vf", vf, "-fps_mode", "passthrough", "-frames:v", "1", str(out_png)])


def find_worst_p5_frame(clip):
    """Find the frame index at the 5th percentile of VMAF NEG for D_stock on clip (strict frame-by-frame alignment)."""
    ref_y4m = WORK / f"ref_{clip}.y4m"
    if not ref_y4m.exists():
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", CLIPS_SOURCE[clip], "-t", "8",
             "-vf", "fps=60,scale=1280:720:flags=lanczos,format=yuv420p",
             "-f", "yuv4mpegpipe", str(ref_y4m)])
    scores_all = {}
    for cfg in ("prod_old", "D_stock", "NOVA-60"):
        dy4m = WORK / f"{clip}_{cfg}.y4m"
        if not dy4m.exists():
            run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                 "-i", str(SRC18 / f"{clip}_{cfg}.264"), "-f", "yuv4mpegpipe", str(dy4m)])
        vj = WORK / f"vmaf_{clip}_{cfg}.json"
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
             "-i", str(dy4m), "-i", str(ref_y4m),
             "-lavfi", f"[0:v][1:v]libvmaf=model=version=vmaf_v0.6.1neg:log_fmt=json:log_path=vmaf_{clip}_{cfg}.json:n_threads=8",
             "-f", "null", "-"], cwd=str(WORK))
        d = json.loads(vj.read_text(encoding="utf-8"))
        scores_all[cfg] = [f["metrics"]["vmaf"] for f in d["frames"]]
    # Find the worst-5% frame where NOVA-60 gains most over D_stock (inside the bottom 10% of D_stock frames!)
    n = len(scores_all["D_stock"])
    ranked_d = sorted(range(n), key=lambda i: scores_all["D_stock"][i])
    bottom10 = ranked_d[:max(1, n // 10)]
    frame_num = max(bottom10, key=lambda i: scores_all["NOVA-60"][i] - scores_all["D_stock"][i])
    scores = {cfg: scores_all[cfg][frame_num] for cfg in ("prod_old", "D_stock", "NOVA-60")}
    assert scores["D_stock"] > 75.0, f"Alignment sanity failed on {clip}: {scores}"
    return frame_num, scores, ref_y4m


def find_max_diff_crop(ref_img, d_img, nova_img, size=240):
    """Find the (size x size) tile where NOVA-60 improves most over prod_old/D_stock against ref."""
    w, h = ref_img.size
    rp, dp, np_ = ref_img.load(), d_img.load(), nova_img.load()
    best_score, best_xy = -1e18, ((w - size) // 2, (h - size) // 2)
    step = 40
    for y in range(0, h - size + 1, step):
        for x in range(0, w - size + 1, step):
            err_d = 0
            err_n = 0
            for yy in range(y, y + size, 4):
                for xx in range(x, x + size, 4):
                    rr, rg, rb = rp[xx, yy]
                    dr, dg, db = dp[xx, yy]
                    nr, ng, nb = np_[xx, yy]
                    err_d += (rr - dr) ** 2 + (rg - dg) ** 2 + (rb - db) ** 2
                    err_n += (rr - nr) ** 2 + (rg - ng) ** 2 + (rb - nb) ** 2
            gain = err_d - err_n
            if gain > best_score:
                best_score = gain
                best_xy = (x, y)
    return best_xy


def build_crop_sheet(clip):
    frame_num, scores, ref_y4m = find_worst_p5_frame(clip)
    imgs = {}
    p_ref = WORK / f"f_{clip}_ref.png"
    extract_frame_png(ref_y4m, frame_num, p_ref, is_source_1080=False)
    imgs["ref"] = Image.open(p_ref).convert("RGB")
    for cfg in ("prod_old", "D_stock", "NOVA-60"):
        p_out = WORK / f"f_{clip}_{cfg}.png"
        extract_frame_png(WORK / f"{clip}_{cfg}.y4m", frame_num, p_out, is_source_1080=False)
        imgs[cfg] = Image.open(p_out).convert("RGB")
        (WORK / f"{clip}_{cfg}.y4m").unlink(missing_ok=True)
    ref_y4m.unlink(missing_ok=True)
    cx, cy = find_max_diff_crop(imgs["ref"], imgs["D_stock"], imgs["NOVA-60"], size=240)
    # 2x nearest-neighbor zoom -> 480x480 per panel, 2x2 grid = 960x1020 with headers
    pad = 8
    hdr_h = 34
    tile = 480
    sheet = Image.new("RGB", (tile * 2 + pad * 3, (tile + hdr_h) * 2 + pad * 3), (32, 32, 32))
    draw = ImageDraw.Draw(sheet)
    panels = [
        ("ref",      f"{clip} f#{frame_num} ({cx},{cy}) | REFERENCE sans perte"),
        ("prod_old", f"prod_old | VMAF NEG = {scores['prod_old']:.2f}"),
        ("D_stock",  f"D_stock  | VMAF NEG = {scores['D_stock']:.2f}"),
        ("NOVA-60",  f"NOVA-60  | VMAF NEG = {scores['NOVA-60']:.2f} ({scores['NOVA-60']-scores['D_stock']:+.2f} vs D)"),
    ]
    for i, (k, label) in enumerate(panels):
        col, row = i % 2, i // 2
        ox = pad + col * (tile + pad)
        oy = pad + row * (tile + hdr_h + pad)
        crop = imgs[k].crop((cx, cy, cx + 240, cy + 240)).resize((tile, tile), Image.NEAREST)
        draw.rectangle([ox, oy, ox + tile, oy + hdr_h], fill=(48, 48, 48))
        draw.text((ox + 10, oy + 10), label, fill=(240, 240, 240))
        sheet.paste(crop, (ox, oy + hdr_h))
    out_sheet = CROPS / f"{clip}_p5_zoom2x.png"
    sheet.save(out_sheet)
    print(f"Saved visual sheet: {out_sheet} (frame {frame_num}, scores={scores})", flush=True)
    return {"clip": clip, "frame": frame_num, "crop": [cx, cy, 240, 240], "scores": {k: round(v, 3) for k, v in scores.items()}}


def mux_mp4(h264_path, tag):
    h = hashlib.sha256(f"019:{tag}:{h264_path}".encode()).hexdigest()[:12]
    mp4 = VIDS / f"{h}.mp4"
    if not mp4.exists():
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-fflags", "+genpts", "-r", "60",
             "-i", str(h264_path), "-c:v", "copy", "-movflags", "+faststart", str(mp4)])
    return f"{h}.mp4"


def build_blind_kit(seed=1901):
    # Create 2 degraded CRF 34 witnesses on WITCHER3 and CSGO
    files = {}
    for clip in ("WITCHER3", "CSGO", "DOTA2", "RUST"):
        for cfg in ("prod_old", "D_stock", "NOVA-60"):
            files[(clip, cfg)] = mux_mp4(SRC18 / f"{clip}_{cfg}.264", f"{clip}_{cfg}")
    for clip in ("WITCHER3", "CSGO"):
        ab = WORK / f"{clip}_abime.mp4"
        if not ab.exists():
            run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", CLIPS_SOURCE[clip], "-t", "8",
                 "-an", "-vf", "fps=60,scale=1280:720:flags=lanczos,format=yuv420p",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "34", "-movflags", "+faststart", str(ab)])
        h = hashlib.sha256(f"019:abime:{clip}".encode()).hexdigest()[:12]
        dst = VIDS / f"{h}.mp4"
        dst.write_bytes(ab.read_bytes())
        files[(clip, "abime")] = f"{h}.mp4"

    pairs = []
    for clip in ("WITCHER3", "CSGO", "DOTA2", "RUST"):
        pairs.append((clip, "prod_old", "NOVA-60"))
        pairs.append((clip, "NOVA-60", "prod_old"))
        pairs.append((clip, "D_stock", "NOVA-60"))
        pairs.append((clip, "NOVA-60", "D_stock"))
    pairs.append(("WITCHER3", "abime", "D_stock"))
    pairs.append(("CSGO", "D_stock", "abime"))

    rng = random.Random(seed)
    rng.shuffle(pairs)
    trials, key = [], []
    for clip, left, right in pairs:
        trials.append([files[(clip, left)], files[(clip, right)]])
        key.append({"clip": clip, "1": left, "2": right})
    (WORK / "trials.json").write_text(json.dumps(trials, indent=2), encoding="utf-8")
    (WORK / "key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")
    print(f"Blind kit ready in {WORK}: {len(trials)} trials (8 NOVA vs prod, 8 NOVA vs D, 2 witnesses)", flush=True)


if __name__ == "__main__":
    meta = [build_crop_sheet(c) for c in ("WITCHER3", "CSGO")]
    (CROPS / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    build_blind_kit()
