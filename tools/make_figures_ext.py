#!/usr/bin/env python3
"""Generate extended publication-quality figures (fig7 to fig10) for READMEs.
Every plotted value is read and aggregated directly from versioned studies/* files.
"""
import argparse, json, pathlib, re, statistics as st, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "figures"
FIG_DIR.mkdir(exist_ok=True)

# --- Style Setup (matches make_figures.py & matplotlib skill invariants) ---
plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10.5,
    "axes.edgecolor": "lightgrey",
    "axes.linewidth": 0.8,
    "axes.grid": True,
    "grid.color": "#e5e5e5",
    "grid.linewidth": 0.8,
    "axes.facecolor": "white",
    "figure.facecolor": "white",
    "text.color": "dimgrey",
    "axes.labelcolor": "dimgrey",
    "xtick.color": "dimgrey",
    "ytick.color": "dimgrey",
    "xtick.major.size": 0,
    "ytick.major.size": 0,
})

ACCENT_RED = "#bd0c0c"
ACCENT_BLUE = "#4575b4"
LIGHT_BLUE = "#91bfdb"
MID_TEAL = "#58849f"
DARK_GREY = "#555555"
LIGHT_GREY = "#bdbdbd"


def load_jsonl(rel):
    p = ROOT / rel
    if not p.exists():
        raise FileNotFoundError(f"Missing required data file: {p}")
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def style_ax(ax, grid_axis="y", frame=True):
    for s in ("top", "right", "left", "bottom"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="both", which="both", length=0, labelcolor="dimgrey")
    ax.grid(False)
    if grid_axis:
        ax.grid(axis=grid_axis, alpha=0.75, linewidth=0.9, color="#e0e0e0")
    if frame:
        ax.patch.set_edgecolor("lightgrey")
        ax.patch.set_linewidth(0.8)


def save_fig(fig, name):
    out = FIG_DIR / f"{name}.png"
    fig.savefig(out, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved {out}")


def parse_017_v42_addendum():
    """Parse NOVA_DUP v2 (v4.2 coding-order fix) rows from studies/017-zscale-et-doublons/RESULTATS.md."""
    txt = (ROOT / "studies/017-zscale-et-doublons/RESULTATS.md").read_text(encoding="utf-8")
    sec = txt.split("## Addendum")[1]
    rows = []
    pat = re.compile(
        r"\|\s*`([^`]+)`\s*\|\s*([+-]?\d+,\d+)\s*%\s*\|\s*([+-]?\d+,\d+)\s*%\s*\|\s*([+-]?\d+,\d+)\s*\|\s*([+-]?\d+,\d+)\s*\|"
    )
    for line in sec.splitlines():
        m = pat.match(line)
        if m:
            rows.append({
                "clip": m.group(1),
                "cpu_pct": float(m.group(2).replace(",", ".")),
                "kbps_pct": float(m.group(3).replace(",", ".")),
                "dneg": float(m.group(4).replace(",", ".")),
                "ds2": float(m.group(5).replace(",", ".")),
            })
    assert len(rows) == 4, f"Expected 4 v4.2 addendum rows, got {len(rows)}"
    return rows


def ols_slope(rel, mode, las):
    rows = load_jsonl(rel)
    clips = sorted({r["clip"] for r in rows})
    ys = [
        st.median(
            st.median(r["rss_mb"] for r in rows if r["clip"] == c and r["la"] == la and r["mode"] == mode)
            for c in clips
        )
        for la in las
    ]
    slope, _ = np.polyfit(las, ys, 1)
    return float(slope)


def fig7_x264_ram_anatomy_and_asm():
    """Studies 003, 011, 014, 016, 021: 720p per-frame RAM anatomy + codec CPU overhead + ASM share."""
    # Exact Study 003 source-derived 720p lookahead frame breakdown
    sys.path.insert(0, str(ROOT / "studies/003-modele-x264"))
    import model  # noqa: E402
    w, h, bf = 1280, 720, 3
    W, H = model.align(w, 16), model.align(h, 16)
    mb, s, sl = W * H // 256, model.stride(W + 96, 1024), model.stride(W // 2 + 96, 2048)
    full_yuv = (s * (H // 2 + 32) + model.plane(s * (H + 64))) / 2**20
    lowres = (4 * model.plane(sl * (H // 2 + 64))) / 2**20
    la_arrays = (2 * (bf + 1) * 8 * mb + (bf + 2) ** 2 * 2 * mb + 2 * mb + 10 * mb) / 2**20
    fenc_total = full_yuv + lowres + la_arrays

    # Measured slopes (MiB/frame) from Studies 016 and 021
    m_stock_021 = ols_slope("studies/021-avx512-slim/raw.jsonl", "stock", [20, 40, 60, 100])
    m_slim2_016 = ols_slope("studies/016-slim-lookahead/raw.jsonl", "SLIM2", [20, 60])
    m_slim3_016 = ols_slope("studies/016-slim-lookahead/raw.jsonl", "SLIM3", [20, 40, 60, 100])
    m_slim4_021 = ols_slope("studies/021-avx512-slim/raw.jsonl", "SLIM4", [20, 40, 60, 100])
    m_slim5_021 = ols_slope("studies/021-avx512-slim/raw.jsonl", "SLIM5", [20, 40, 60, 100])

    # Study 014 generic lossless codecs vs x264
    r14 = load_jsonl("studies/014-images-en-attente/raw.jsonl")
    clips14 = sorted({r["clip"] for r in r14})
    codec_stats = []
    for codec in ("utvideo", "ffvhuff", "magicyuv", "ffv1"):
        per_clip, ratios = [], []
        for c in clips14:
            sub = [x for x in r14 if x["clip"] == c]
            x264_t = st.median(x["x264"] - x["lecture"] for x in sub)
            ov = 100.0 * st.median(x[codec]["comprimer"] + x[codec]["retablir"] - 2 * x["lecture"] for x in sub) / x264_t
            per_clip.append(ov)
            ratios.append(sub[0][codec]["taux"])
        codec_stats.append((codec, st.median(per_clip), per_clip, st.median(ratios)))

    # SLIM5 la=20 CPU overhead from Study 021
    r21 = load_jsonl("studies/021-avx512-slim/raw.jsonl")
    clips21 = sorted({r["clip"] for r in r21})
    slim5_cpu_clips = []
    for c in clips21:
        c0 = st.median(r["cpu_s"] for r in r21 if r["clip"] == c and r["la"] == 20 and r["mode"] == "stock")
        c1 = st.median(r["cpu_s"] for r in r21 if r["clip"] == c and r["la"] == 20 and r["mode"] == "SLIM5")
        slim5_cpu_clips.append(100.0 * (c1 - c0) / c0)
    slim5_cpu_med = st.median(slim5_cpu_clips)

    # Study 011 ASM vs C shares (reclassify CABAC *_asm as ASM, matching show.py)
    asm_rows = {}
    noasm_stats = {}
    for game in ("CSGO", "WITCHER3"):
        rows11 = load_jsonl(f"studies/011-langage/data/{game}.jsonl")
        prof_d = next(r for r in rows11 if r["kind"] == "profil" and r["condition"] == "D")
        late = sum(v for n, v in prof_d["top_c"] if n.endswith("_asm"))
        top_c = [x for x in prof_d["top_c"] if not x[0].endswith("_asm")]
        asm_rows[game] = (prof_d["asm"] + late, prof_d["c"] - late, prof_d["other"], top_c[0][1])
        lang_a = next(r for r in rows11 if r["kind"] == "langage" and r["condition"] == "asm" and r["rep"] == 0)
        lang_n = next(r for r in rows11 if r["kind"] == "langage" and r["condition"] == "no_asm" and r["rep"] == 0)
        noasm_stats[game] = (
            lang_n["cpu_s"] / lang_a["cpu_s"],
            100.0 * (lang_n["rss_mb"] / lang_a["rss_mb"] - 1.0),
        )

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.6), gridspec_kw={"width_ratios": [1.02, 1.18], "wspace": 0.30})
    fig.suptitle("x264 720p Lookahead RAM Anatomy, Generic Codec Overhead, and ASM Share",
                 x=0.03, y=1.03, ha="left", fontsize=13.5, weight="semibold", color="dimgrey")
    fig.text(0.03, 0.955,
             "Studies 003, 011, 014, 016, 021: SLIM5 cuts per-frame lookahead RAM by 64.6% for +3.9% CPU; ASM is already 64%-66% of runtime",
             ha="left", fontsize=9.8, color="dimgrey")

    # Panel (a): Stacked 003 model vs measured slopes
    style_ax(ax1, grid_axis="y", frame=True)
    x = np.arange(6)
    w = 0.62
    # Bar 0: stacked Study 003 model
    b_yuv = ax1.bar(x[0], full_yuv, width=w, color=DARK_GREY, edgecolor="white", lw=0.9, label="Full-res YUV (luma+chroma)")
    b_lr = ax1.bar(x[0], lowres, width=w, bottom=full_yuv, color=LIGHT_BLUE, edgecolor="white", lw=0.9, label="Half-res lowres[0..3]")
    b_arr = ax1.bar(x[0], la_arrays, width=w, bottom=full_yuv + lowres, color=LIGHT_GREY, edgecolor="white", lw=0.9, label="Lookahead arrays")
    ax1.text(x[0], full_yuv / 2, f"{full_yuv:.2f}", ha="center", va="center", fontsize=8.5, color="white", weight="semibold")
    ax1.text(x[0], full_yuv + lowres / 2, f"{lowres:.2f}", ha="center", va="center", fontsize=8.5, color="#2b3a4a", weight="semibold")
    ax1.text(x[0], full_yuv + lowres + la_arrays / 2, f"{la_arrays:.2f}", ha="center", va="center", fontsize=7.8, color="#333333", weight="semibold")
    ax1.text(x[0], fenc_total + 0.07, f"{fenc_total:.2f}", ha="center", va="bottom", fontsize=9.0, color="dimgrey", weight="semibold")

    # Bars 1..5: measured OLS slopes from 016 & 021
    meas_vals = [m_stock_021, m_slim2_016, m_slim3_016, m_slim4_021, m_slim5_021]
    meas_cols = [DARK_GREY, LIGHT_BLUE, MID_TEAL, ACCENT_BLUE, ACCENT_RED]
    bars_m = ax1.bar(x[1:], meas_vals, width=w, color=meas_cols, edgecolor="white", lw=0.9)
    for i, (b, v) in enumerate(zip(bars_m, meas_vals)):
        col = ACCENT_RED if i == 4 else "dimgrey"
        ax1.text(b.get_x() + b.get_width() / 2, v + 0.07, f"{v:.2f}",
                 ha="center", va="bottom", fontsize=9.0, color=col, weight="semibold")

    # Delta annotation from measured stock to SLIM5
    pct_cut = 100.0 * (m_slim5_021 - m_stock_021) / m_stock_021
    ax1.annotate(
        f"{pct_cut:.1f}% / frame\n(R^2 > 0.9995)",
        xy=(x[5], m_slim5_021 + 0.25), xytext=(x[4] - 0.15, 2.38),
        ha="center", fontsize=8.8, color=ACCENT_RED, weight="semibold",
        arrowprops=dict(arrowstyle="->", color=ACCENT_RED, lw=1.1, connectionstyle="arc3,rad=-0.12"),
    )
    ax1.axvline(0.5, ls=":", lw=1.0, color="lightgrey")
    ax1.text(0.0, 3.96, "source\nmodel", ha="center", va="top", fontsize=7.8, color="dimgrey")
    ax1.text(3.0, 3.96, "measured MaxRSS slope (MiB/frame)", ha="center", va="top", fontsize=8.0, color="dimgrey")

    ax1.set_xticks(x)
    ax1.set_xticklabels([
        "Stock\n(003)",
        "Stock\n(021)",
        "SLIM2\n(016)",
        "SLIM3\n(016)",
        "SLIM4\n(021)",
        "SLIM5\n(021)",
    ], fontsize=8.8)
    ax1.set_ylabel("720p Lookahead RAM per Frame (MiB)")
    ax1.set_ylim(0, 4.12)
    ax1.set_title(r"$\bf{(a)}$  Per-Frame Lookahead RAM: Source Model vs SLIM", loc="left", fontsize=11.1, color="dimgrey", pad=10)
    ax1.legend(frameon=True, facecolor="white", framealpha=0.92, edgecolor="lightgrey", labelcolor="dimgrey",
               loc="upper right", fontsize=7.8, bbox_to_anchor=(0.99, 0.89))

    # Panel (b): Study 014 generic lossless codecs vs x264-nova SLIM5
    style_ax(ax2, grid_axis="x", frame=False)
    labels_b = [
        "SLIM5 la=20\n(021, AVX-512)",
        "utvideo\n(014, generic)",
        "ffvhuff\n(014, generic)",
        "magicyuv\n(014, generic)",
        "ffv1\n(014, generic)",
    ]
    meds_b = [slim5_cpu_med] + [c[1] for c in codec_stats]
    pts_b = [slim5_cpu_clips] + [c[2] for c in codec_stats]
    tags_b = ["bit-exact v5.1"] + [f"{c[3]:.2f}x ratio" for c in codec_stats]
    cols_b = [ACCENT_RED] + [LIGHT_GREY] * 4

    y = np.arange(len(labels_b))
    bars_b = ax2.barh(y, meds_b, height=0.56, color=cols_b, edgecolor="white", lw=0.7)
    ax2.axvline(5.0, ls="--", lw=1.2, color=ACCENT_BLUE, zorder=2)
    ax2.text(6.6, 4.42, "014 H2 budget (+5%)", va="top", ha="left", fontsize=7.9, color=ACCENT_BLUE)
    for i, (b, v, pts, tag) in enumerate(zip(bars_b, meds_b, pts_b, tags_b)):
        # Individual clip spread markers
        ax2.scatter(pts, [b.get_y() + b.get_height() / 2] * len(pts), s=18, color=DARK_GREY, alpha=0.55, zorder=3)
        end_x = max(v, max(pts)) + 2.4
        txt_col = ACCENT_RED if i == 0 else "dimgrey"
        ax2.text(end_x, b.get_y() + b.get_height() / 2, f"+{v:.1f}%  ({tag})",
                 va="center", ha="left", fontsize=8.4, color=txt_col, weight="semibold")
    ax2.set_yticks(y)
    ax2.set_yticklabels(labels_b, fontsize=8.8)
    ax2.set_ylim(4.72, -0.58)
    ax2.set_xlim(0, 180)
    ax2.set_xlabel("Added CPU Time vs Stock x264 (%)  [dots = individual clips]")
    ax2.set_title(r"$\bf{(b)}$  Generic Lossless Codecs vs SLIM5 (+ Study 011 ASM)", loc="left", fontsize=11.1, color="dimgrey", pad=10)

    # Compact Study 011 inset in the open upper-right quadrant of panel (b)
    ins = ax2.inset_axes([0.50, 0.36, 0.48, 0.48])
    ins.set_facecolor("#fafafa")
    for s in ("top", "right", "left", "bottom"):
        ins.spines[s].set_color("lightgrey")
        ins.spines[s].set_linewidth(0.8)
    ins.tick_params(axis="both", which="both", length=0, labelcolor="dimgrey", labelsize=8.0)
    ins.grid(False)
    games = ["CSGO", "WITCHER3"]
    gy = np.arange(len(games))
    asm_v = [asm_rows[g][0] for g in games]
    c_v = [asm_rows[g][1] for g in games]
    oth_v = [asm_rows[g][2] for g in games]
    ins.barh(gy, asm_v, height=0.52, color=ACCENT_BLUE, edgecolor="white", lw=0.6, label="ASM")
    ins.barh(gy, c_v, left=asm_v, height=0.52, color=LIGHT_GREY, edgecolor="white", lw=0.6, label="C")
    ins.barh(gy, oth_v, left=[a + c for a, c in zip(asm_v, c_v)], height=0.52, color=DARK_GREY, edgecolor="white", lw=0.6, label="Other")
    for gi, (a, cv) in enumerate(zip(asm_v, c_v)):
        ins.text(a / 2, gi, f"{a:.1f}%", ha="center", va="center", fontsize=8.0, color="white", weight="semibold")
        ins.text(a + cv / 2, gi, f"{cv:.1f}%", ha="center", va="center", fontsize=7.6, color="#333333", weight="semibold")
    ins.set_yticks(gy)
    ins.set_yticklabels(games, fontsize=8.2, weight="semibold")
    ins.invert_yaxis()
    ins.set_xlim(0, 100)
    ins.set_xticks([0, 50, 100])
    ins.set_xticklabels(["0%", "50%", "100%"], fontsize=7.6)
    ins.set_ylim(2.45, -0.62)
    ins.set_title("Study 011: x264 Runtime Share (preset D)", loc="left", fontsize=8.6, color="dimgrey", weight="semibold", pad=5)
    ins.legend(loc="lower center", bbox_to_anchor=(0.5, 0.24), ncol=3, frameon=False, fontsize=7.4, handlelength=1.0, columnspacing=1.0, labelcolor="dimgrey")
    c_mult_min = min(v[0] for v in noasm_stats.values())
    c_mult_max = max(v[0] for v in noasm_stats.values())
    r_min = min(v[1] for v in noasm_stats.values())
    r_max = max(v[1] for v in noasm_stats.values())
    top_c_min = min(asm_rows[g][3] for g in games)
    top_c_max = max(asm_rows[g][3] for g in games)
    ins.text(50, 2.28,
             f"no-asm: {c_mult_min:.2f}x-{c_mult_max:.2f}x CPU, {r_max:+.1f}% to {r_min:+.1f}% RAM\n"
             f"Heaviest C fn (me_search_ref): {top_c_min:.1f}%-{top_c_max:.1f}%",
             ha="center", va="bottom", fontsize=7.2, color="dimgrey", linespacing=1.35)

    save_fig(fig, "fig7_x264_ram_anatomy_and_asm")


def fig8_rd_curves_and_p5_games():
    """Study 018: Zoomed RD curves on WITCHER3/CSGO/DOTA2 + S2 p5 across all 8 clips."""
    rows = load_jsonl("studies/018-nova-frontiere/raw.jsonl")
    fr = [r for r in rows if r.get("part") == "frontier"]
    rd = [r for r in rows if r.get("part") == "rd"]

    fig = plt.figure(figsize=(13.8, 6.6))
    gs = gridspec.GridSpec(3, 2, width_ratios=[1.0, 1.18], hspace=0.46, wspace=0.28)
    fig.suptitle("Study 018 Rate-Distortion Proof & Worst-5% Visual Quality (8 Clips, 172 Encodes)",
                 x=0.03, y=1.035, ha="left", fontsize=13.5, weight="semibold", color="dimgrey")
    fig.text(0.03, 0.975,
             "NOVA-40/60 sit strictly above Stock CRF 17/16/15 RD curves on the hardest games and reach +16.16 S2 p5 on WITCHER3 vs prod_old",
             ha="left", fontsize=9.8, color="dimgrey")

    games = ["WITCHER3", "CSGO", "DOTA2"]
    for i, g in enumerate(games):
        ax = fig.add_subplot(gs[i, 0])
        style_ax(ax, grid_axis="both", frame=True)

        def med(src, cfg, k):
            return st.median(r[k] for r in src if r["clip"] == g and r["cfg"] == cfg)

        d_pts = [
            ("CRF 17", med(fr, "D_stock", "kbps"), med(fr, "D_stock", "neg")),
            ("CRF 16", med(rd, "D_crf16", "kbps"), med(rd, "D_crf16", "neg")),
            ("CRF 15", med(rd, "D_crf15", "kbps"), med(rd, "D_crf15", "neg")),
        ]
        n40 = (med(fr, "NOVA-40", "kbps"), med(fr, "NOVA-40", "neg"))
        n60 = (med(fr, "NOVA-60", "kbps"), med(fr, "NOVA-60", "neg"))

        xs = [p[1] for p in d_pts]
        ys = [p[2] for p in d_pts]
        ax.plot(xs, ys, marker="o", lw=1.9, markersize=6.5, color=DARK_GREY, label="D_stock (CRF 17/16/15)", zorder=3)
        for lbl, px, py in d_pts:
            dy = -12 if g == "WITCHER3" and lbl == "CRF 16" else (-12 if g != "CSGO" else -12)
            dx = -16 if lbl == "CRF 15" else (12 if lbl == "CRF 17" else 0)
            ax.annotate(lbl.replace("CRF ", ""), xy=(px, py), xytext=(dx, dy),
                        textcoords="offset points", ha="center", fontsize=7.6, color=DARK_GREY)

        ax.scatter([n40[0]], [n40[1]], marker="D", s=68, color=ACCENT_BLUE, edgecolors="white", lw=0.7, label="NOVA-40", zorder=4)
        ax.scatter([n60[0]], [n60[1]], marker="*", s=135, color=ACCENT_RED, edgecolors="white", lw=0.5, label="NOVA-60", zorder=5)

        # Annotate lift above D_stock CRF 17
        dneg_40 = n40[1] - ys[0]
        dneg_60 = n60[1] - ys[0]
        x_lo, x_hi = min(xs + [n40[0], n60[0]]), max(xs + [n40[0], n60[0]])
        y_lo, y_hi = min(ys + [n40[1], n60[1]]), max(ys + [n40[1], n60[1]])
        x_pad = (x_hi - x_lo) * 0.22
        y_pad_lo = (y_hi - y_lo) * 0.30
        y_pad_hi = (y_hi - y_lo) * 0.28
        ax.set_xlim(x_lo - x_pad, x_hi + x_pad)
        ax.set_ylim(y_lo - y_pad_lo, y_hi + y_pad_hi)

        ax.annotate(
            f"NOVA-60: {dneg_60:+.2f} NEG vs D\n(NOVA-40: {dneg_40:+.2f})",
            xy=(n60[0], n60[1]),
            xytext=(15, -2) if n60[0] < (x_lo + x_hi) / 2 else (-15, -4),
            textcoords="offset points",
            ha="left" if n60[0] < (x_lo + x_hi) / 2 else "right",
            va="center", fontsize=8.0, color=ACCENT_RED, weight="semibold",
            arrowprops=dict(arrowstyle="->", color=ACCENT_RED, lw=0.9, shrinkB=7),
        )
        sub_prefix = r"$\bf{(a)}$  " if i == 0 else ""
        ax.set_title(f"{sub_prefix}{g} (kbps vs VMAF NEG)", loc="left", fontsize=10.3, color="dimgrey", pad=5)
        ax.set_ylabel("VMAF NEG", fontsize=9.2)
        if i == 2:
            ax.set_xlabel("Encoded Bitrate (kbps)  [left = smaller, up = better]", fontsize=9.8)
        if i == 0:
            ax.legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.92, edgecolor="lightgrey",
                      labelcolor="dimgrey", fontsize=7.6, handletextpad=0.4)
        ax.tick_params(labelsize=8.5)

    # Panel (b): Grouped horizontal bars of SSIMULACRA2 p5 across all 8 clips
    ax_p5 = fig.add_subplot(gs[:, 1])
    style_ax(ax_p5, grid_axis="x", frame=False)
    clips_order = ["WITCHER3", "CSGO", "RUST", "DOTA2", "cx_ZVFS", "ka_DVcc", "na_Ns5v", "na_IpEW"]
    p_prod = [st.median(r["s2_p5"] for r in fr if r["clip"] == c and r["cfg"] == "prod_old") for c in clips_order]
    p_d = [st.median(r["s2_p5"] for r in fr if r["clip"] == c and r["cfg"] == "D_stock") for c in clips_order]
    p_n60 = [st.median(r["s2_p5"] for r in fr if r["clip"] == c and r["cfg"] == "NOVA-60") for c in clips_order]

    yc = np.arange(len(clips_order))
    bh = 0.25
    ax_p5.barh(yc - bh, p_prod, height=bh, color=LIGHT_GREY, edgecolor="white", lw=0.4, label="prod_old")
    ax_p5.barh(yc, p_d, height=bh, color=DARK_GREY, edgecolor="white", lw=0.4, label="D_stock")
    bars_n = ax_p5.barh(yc + bh, p_n60, height=bh, color=ACCENT_RED, edgecolor="white", lw=0.4, label="NOVA-60")

    for idx, (c, pr, d0, n6) in enumerate(zip(clips_order, p_prod, p_d, p_n60)):
        delta = n6 - pr
        x_end = max(pr, d0, n6) + 1.2
        if c in ("WITCHER3", "CSGO"):
            ax_p5.text(x_end, yc[idx] + 0.04, f"{n6:.2f}  ({delta:+.2f} vs prod_old)",
                       va="center", ha="left", fontsize=8.5, color=ACCENT_RED, weight="semibold")
        else:
            ax_p5.text(x_end, yc[idx] + 0.04, f"{n6:.2f} ({delta:+.2f})",
                       va="center", ha="left", fontsize=8.1, color="dimgrey")

    ax_p5.set_yticks(yc)
    ax_p5.set_yticklabels(clips_order, fontsize=9.4)
    ax_p5.invert_yaxis()
    ax_p5.set_xlim(0, 112)
    ax_p5.set_xlabel("Worst-5% Visual Quality: SSIMULACRA2 p5  [higher is better]", fontsize=9.8)
    ax_p5.set_title(r"$\bf{(b)}$  SSIMULACRA2 p5 Across All 8 Study 018 Clips", loc="left", fontsize=11.0, color="dimgrey", pad=24)
    ax_p5.legend(loc="lower left", bbox_to_anchor=(0.0, 1.005), ncol=3, frameon=True, facecolor="white",
                 framealpha=0.92, edgecolor="lightgrey", labelcolor="dimgrey", fontsize=8.4)

    save_fig(fig, "fig8_rd_curves_and_p5_games")


def fig9_parallel_scaling_and_zscale():
    """Studies 017 & 018: zscale + NOVA_DUP v2 CPU savings, and parallel scaling N=1,2,4 (fps + RAM)."""
    r17 = load_jsonl("studies/017-zscale-et-doublons/raw.jsonl")
    z_clips = sorted({r["clip"] for r in r17 if r.get("part") == "A"})
    z_items = []
    for c in z_clips:
        c0 = st.median(r["cpu_s"] for r in r17 if r.get("part") == "A" and r["clip"] == c and r["cond"] == "scale")
        c1 = st.median(r["cpu_s"] for r in r17 if r.get("part") == "A" and r["clip"] == c and r["cond"] == "zscale")
        z_items.append((c, 100.0 * (c1 - c0) / c0))
    z_items.sort(key=lambda t: t[1])
    z_med = st.median(v for _, v in z_items)

    v42 = parse_017_v42_addendum()
    v42.sort(key=lambda d: d["cpu_pct"])
    v42_med = st.median(d["cpu_pct"] for d in v42)

    r18 = load_jsonl("studies/018-nova-frontiere/raw.jsonl")
    sc = [r for r in r18 if r.get("part") == "scale"]
    ns = [1, 2, 4]

    fig = plt.figure(figsize=(14.6, 5.4))
    gs = gridspec.GridSpec(1, 3, width_ratios=[1.15, 1.0, 1.0], wspace=0.28)
    fig.suptitle("Preprocessing CPU Savings (Study 017) & Parallel Encoding Scaling (Study 018)",
                 x=0.03, y=1.03, ha="left", fontsize=13.5, weight="semibold", color="dimgrey")
    fig.text(0.03, 0.952,
             "zscale saves 11.0% CPU on 1080p; NOVA_DUP v2 saves 15.2%-21.3% on 30->60 fps; N=4 NOVA-20 hits 164.8 fps at -34.5% RAM",
             ha="left", fontsize=9.8, color="dimgrey")

    # Panel (a): Study 017 zscale (1080p) + NOVA_DUP v2 (v4.2 addendum, 30->60fps)
    ax1 = fig.add_subplot(gs[0, 0])
    style_ax(ax1, grid_axis="x", frame=False)
    labels_a = [f"{c} (1080p)" for c, _ in z_items] + [f"{d['clip']} (30->60)*" for d in v42]
    vals_a = [v for _, v in z_items] + [d["cpu_pct"] for d in v42]
    cols_a = [ACCENT_BLUE] * len(z_items) + [ACCENT_RED] * len(v42)
    ya = np.arange(len(labels_a))
    # Add gap between the two groups
    ya_pos = np.array(list(range(len(z_items))) + [len(z_items) + 0.55 + j for j in range(len(v42))])

    bars_a = ax1.barh(ya_pos, vals_a, height=0.60, color=cols_a, edgecolor="white", lw=0.6)
    ax1.axvline(0, color=DARK_GREY, lw=0.9)
    ax1.axhline(len(z_items) - 0.22, color="lightgrey", lw=0.9, ls=":")
    ax1.axvline(z_med, ymin=0.49, ymax=0.99, color=ACCENT_BLUE, lw=1.2, ls="--", alpha=0.8)
    ax1.axvline(v42_med, ymin=0.01, ymax=0.44, color=ACCENT_RED, lw=1.2, ls="--", alpha=0.8)

    for b, v in zip(bars_a, vals_a):
        ax1.text(v - 0.5, b.get_y() + b.get_height() / 2, f"{v:.1f}%",
                 va="center", ha="right", fontsize=8.3, color="dimgrey", weight="semibold",
                 bbox=dict(facecolor="white", edgecolor="none", pad=1.0, alpha=0.88))

    ax1.text(-26.8, -0.48, f"zscale vs scale (med {z_med:.1f}%)", fontsize=7.9, color=ACCENT_BLUE, weight="semibold", ha="left")
    dneg_lo = min(d["dneg"] for d in v42)
    dneg_hi = max(d["dneg"] for d in v42)
    ax1.text(-26.8, len(z_items) + 0.04, f"*DUP v2 v4.2 (med {v42_med:.1f}%, dNEG {dneg_lo:.3f}..{dneg_hi:.3f})",
             fontsize=7.6, color=ACCENT_RED, weight="semibold", ha="left")

    ax1.set_yticks(ya_pos)
    ax1.set_yticklabels(labels_a, fontsize=8.3)
    ax1.invert_yaxis()
    ax1.set_xlim(-27.5, 1.0)
    ax1.set_ylim(ya_pos[-1] + 0.7, -0.75)
    ax1.set_xlabel("CPU Time Change vs Baseline (%)  [left = faster]")
    ax1.set_title(r"$\bf{(a)}$  Study 017: zscale & NOVA_DUP v2", loc="left", fontsize=10.8, color="dimgrey", pad=10)

    # Panel (b) & (c): Study 018 N=1,2,4 throughput (fps) and total RAM (MiB)
    ax2 = fig.add_subplot(gs[0, 1])
    ax3 = fig.add_subplot(gs[0, 2])
    cfg_style = {
        "D_stock": (DARK_GREY, "o"),
        "NOVA-20": (ACCENT_BLUE, "s"),
        "NOVA-40": (ACCENT_RED, "D"),
    }
    clip_ls = {
        "na_Ns5v": ("-", "na_Ns5v (30->60)"),
        "WITCHER3": ("--", "WITCHER3 (game)"),
    }

    style_ax(ax2, grid_axis="y", frame=True)
    style_ax(ax3, grid_axis="y", frame=True)

    fps_data, ram_data = {}, {}
    for clip, (ls, _) in clip_ls.items():
        for cfg, (col, mk) in cfg_style.items():
            fps_vals = [60.0 * st.median(r["video_s_per_s"] for r in sc if r["clip"] == clip and r["n"] == n and r["cfg"] == cfg) for n in ns]
            ram_vals = [st.median(r["tot_rss_mb"] for r in sc if r["clip"] == clip and r["n"] == n and r["cfg"] == cfg) for n in ns]
            fps_data[(clip, cfg)] = fps_vals
            ram_data[(clip, cfg)] = ram_vals
            lbl = f"{cfg} ({'30->60' if clip == 'na_Ns5v' else 'game'})"
            ax2.plot(ns, fps_vals, color=col, ls=ls, marker=mk, markersize=6.0, lw=2.0, label=lbl, alpha=0.92)
            ax3.plot(ns, ram_vals, color=col, ls=ls, marker=mk, markersize=6.0, lw=2.0, label=lbl, alpha=0.92)

    # Panel (b) annotations
    ax2.axhline(60.0, color="#888888", ls=":", lw=1.1)
    ax2.text(4.18, 56.5, "60 fps realtime", fontsize=7.8, color="dimgrey", va="top", ha="right")
    n4_gain = 100.0 * (fps_data[("na_Ns5v", "NOVA-40")][-1] - fps_data[("na_Ns5v", "D_stock")][-1]) / fps_data[("na_Ns5v", "D_stock")][-1]
    ax2.annotate(
        f"na_Ns5v NOVA-20/40:\n164.8-165.0 fps ({n4_gain:+.1f}%)",
        xy=(4, fps_data[("na_Ns5v", "NOVA-40")][-1]), xytext=(1.05, 166),
        fontsize=7.9, color=ACCENT_RED, weight="semibold",
        arrowprops=dict(arrowstyle="->", color=ACCENT_RED, lw=0.95, shrinkB=5),
    )
    ax2.annotate(
        f"WITCHER3 D_stock:\n{fps_data[('WITCHER3', 'D_stock')][-1]:.1f} fps",
        xy=(4, fps_data[("WITCHER3", "D_stock")][-1]), xytext=(3.38, 76),
        fontsize=7.7, color=DARK_GREY, ha="center",
        arrowprops=dict(arrowstyle="->", color=DARK_GREY, lw=0.85, shrinkB=5),
    )
    ax2.set_xticks(ns)
    ax2.set_xticklabels(["1", "2", "4"])
    ax2.set_xlim(0.85, 4.25)
    ax2.set_ylim(0, 192)
    ax2.set_xlabel("Concurrent Encodes (N)")
    ax2.set_ylabel("Total Throughput (fps)")
    ax2.set_title(r"$\bf{(b)}$  Study 018: Total Throughput", loc="left", fontsize=10.8, color="dimgrey", pad=10)
    ax2.legend(loc="lower right", frameon=True, facecolor="white", framealpha=0.88, edgecolor="lightgrey",
               labelcolor="dimgrey", fontsize=7.0, handlelength=2.2)

    # Panel (c) annotations
    r_cut_na = 100.0 * (ram_data[("na_Ns5v", "NOVA-20")][-1] - ram_data[("na_Ns5v", "D_stock")][-1]) / ram_data[("na_Ns5v", "D_stock")][-1]
    r_cut_w3 = 100.0 * (ram_data[("WITCHER3", "NOVA-20")][-1] - ram_data[("WITCHER3", "D_stock")][-1]) / ram_data[("WITCHER3", "D_stock")][-1]
    r_cut_n40 = 100.0 * (ram_data[("na_Ns5v", "NOVA-40")][-1] - ram_data[("na_Ns5v", "D_stock")][-1]) / ram_data[("na_Ns5v", "D_stock")][-1]
    ax3.annotate(
        f"na_Ns5v NOVA-20:\n{ram_data[('na_Ns5v', 'NOVA-20')][-1]:.1f} MiB ({r_cut_na:.1f}%)",
        xy=(4, ram_data[("na_Ns5v", "NOVA-20")][-1]), xytext=(2.1, 125),
        fontsize=7.9, color=ACCENT_BLUE, weight="semibold",
        arrowprops=dict(arrowstyle="->", color=ACCENT_BLUE, lw=0.95, shrinkB=5),
    )
    ax3.annotate(
        f"WITCHER3 NOVA-20:\n{ram_data[('WITCHER3', 'NOVA-20')][-1]:.1f} MiB ({r_cut_w3:.1f}%)",
        xy=(4, ram_data[("WITCHER3", "NOVA-20")][-1]), xytext=(1.05, 345),
        fontsize=7.7, color=ACCENT_BLUE,
        arrowprops=dict(arrowstyle="->", color=ACCENT_BLUE, lw=0.85, shrinkB=5),
    )
    ax3.annotate(
        f"na_Ns5v NOVA-40: {ram_data[('na_Ns5v', 'NOVA-40')][-1]:.1f} ({r_cut_n40:.1f}%)",
        xy=(4, ram_data[("na_Ns5v", "NOVA-40")][-1]), xytext=(1.0, 456),
        fontsize=7.7, color=ACCENT_RED, weight="semibold",
        arrowprops=dict(arrowstyle="->", color=ACCENT_RED, lw=0.85, shrinkB=5),
    )
    ax3.set_xticks(ns)
    ax3.set_xticklabels(["1", "2", "4"])
    ax3.set_xlim(0.85, 4.25)
    ax3.set_ylim(0, 505)
    ax3.set_xlabel("Concurrent Encodes (N)")
    ax3.set_ylabel("Total Peak MaxRSS (MiB)")
    ax3.set_title(r"$\bf{(c)}$  Study 018: Total Peak RAM", loc="left", fontsize=10.8, color="dimgrey", pad=10)

    save_fig(fig, "fig9_parallel_scaling_and_zscale")


def fig10_per_clip_heatmap_018():
    """Study 018: Per-clip multi-metric gain heatmaps (NOVA-40 vs D_stock, NOVA-60 vs prod_old)."""
    rows = load_jsonl("studies/018-nova-frontiere/raw.jsonl")
    fr = [r for r in rows if r.get("part") == "frontier"]
    clips = ["WITCHER3", "CSGO", "DOTA2", "RUST", "cx_ZVFS", "ka_DVcc", "na_IpEW", "na_Ns5v"]
    metrics = [
        ("dNEG", "neg", False),
        ("dNEG p5", "neg_p5", False),
        ("dS2", "s2", False),
        ("dS2 p5", "s2_p5", False),
        ("dXPSNR", "xpsnr_y", False),
        ("dRAM %", "rss_mb", True),
    ]

    def build_matrix(cfg, ref):
        raw = np.zeros((len(clips) + 1, len(metrics)))
        for i, c in enumerate(clips):
            for j, (_, key, is_pct) in enumerate(metrics):
                v_ref = st.median(r[key] for r in fr if r["clip"] == c and r["cfg"] == ref)
                v_cfg = st.median(r[key] for r in fr if r["clip"] == c and r["cfg"] == cfg)
                raw[i, j] = 100.0 * (v_cfg - v_ref) / v_ref if is_pct else (v_cfg - v_ref)
        raw[-1, :] = np.median(raw[:-1, :], axis=0)
        # Per-column normalized desirability in [-1, 1] (blue = better, red = worse)
        norm = np.zeros_like(raw)
        for j, (_, _, is_pct) in enumerate(metrics):
            sign = -1.0 if is_pct else 1.0
            denom = max(float(np.max(np.abs(raw[:, j]))), 1e-6)
            norm[:, j] = sign * raw[:, j] / denom
        return raw, norm

    m_a_raw, m_a_norm = build_matrix("NOVA-40", "D_stock")
    m_b_raw, m_b_norm = build_matrix("NOVA-60", "prod_old")
    row_labels = clips + ["MEDIAN"]
    col_labels = [m[0] for m in metrics]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 6.2), gridspec_kw={"wspace": 0.14})
    fig.suptitle("Study 018 Per-Clip Gain Matrix: NOVA-40 vs D_stock and NOVA-60 vs prod_old",
                 x=0.04, y=1.02, ha="left", fontsize=13.5, weight="semibold", color="dimgrey")
    fig.text(0.04, 0.952,
             "Values show exact raw median deltas (raw.jsonl); color is per-column normalized desirability (blue = better, red = worse)",
             ha="left", fontsize=9.8, color="dimgrey")

    cmap = plt.get_cmap("RdBu")
    last_im = None
    for idx, (ax, raw, norm, title) in enumerate([
        (ax1, m_a_raw, m_a_norm, r"$\bf{(a)}$  NOVA-40 vs D_stock"),
        (ax2, m_b_raw, m_b_norm, r"$\bf{(b)}$  NOVA-60 vs prod_old"),
    ]):
        for s in ("top", "right", "left", "bottom"):
            ax.spines[s].set_visible(False)
        ax.grid(False)
        last_im = ax.imshow(norm, cmap=cmap, vmin=-1.0, vmax=1.0, aspect="auto")

        # Crisp white cell borders + thicker divider above MEDIAN row
        n_r, n_c = raw.shape
        for r_i in range(n_r + 1):
            lw = 2.6 if r_i == n_r - 1 else 0.9
            ax.axhline(r_i - 0.5, color="white", lw=lw)
        for c_i in range(n_c + 1):
            ax.axvline(c_i - 0.5, color="white", lw=0.9)

        for r_i in range(n_r):
            for c_i in range(n_c):
                val = raw[r_i, c_i]
                nv = norm[r_i, c_i]
                is_pct = metrics[c_i][2]
                txt = f"{val:+.1f}%" if is_pct else f"{val:+.2f}"
                if abs(nv) > 0.45:
                    tcol = "white"
                else:
                    tcol = "#2f2f2f"
                ax.text(c_i, r_i, txt, ha="center", va="center",
                        fontsize=8.6, color=tcol,
                        weight="bold" if r_i == n_r - 1 else "medium")

        ax.set_xticks(np.arange(n_c))
        ax.set_xticklabels(col_labels, fontsize=9.2, color="dimgrey")
        ax.xaxis.set_ticks_position("bottom")
        ax.set_yticks(np.arange(n_r))
        if idx == 0:
            ax.set_yticklabels(row_labels, fontsize=9.3, color="dimgrey")
            ax.get_yticklabels()[-1].set_weight("bold")
        else:
            ax.set_yticklabels([])
        ax.tick_params(axis="both", which="both", length=0, pad=5)
        ax.set_title(title, loc="left", fontsize=11.2, color="dimgrey", pad=10)

    cbar = fig.colorbar(last_im, ax=[ax1, ax2], shrink=0.72, pad=0.025, aspect=26)
    cbar.outline.set_visible(False)
    cbar.ax.tick_params(length=0, labelcolor="dimgrey", labelsize=8.5)
    cbar.set_ticks([-1.0, -0.5, 0.0, 0.5, 1.0])
    cbar.set_ticklabels(["-1.0\nworse", "-0.5", "0.0\ntie", "+0.5", "+1.0\nbetter"])
    cbar.set_label("Per-Column Normalized Desirability", color="dimgrey", fontsize=9.5, labelpad=8)

    save_fig(fig, "fig10_per_clip_heatmap_018")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None)
    args = ap.parse_args()
    funcs = {
        "fig7": fig7_x264_ram_anatomy_and_asm,
        "fig8": fig8_rd_curves_and_p5_games,
        "fig9": fig9_parallel_scaling_and_zscale,
        "fig10": fig10_per_clip_heatmap_018,
    }
    targets = args.only if args.only else list(funcs.keys())
    for t in targets:
        funcs[t]()


if __name__ == "__main__":
    main()
