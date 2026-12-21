#!/usr/bin/env python3
"""Generate publication-quality figures for README.md, README.fr.md, and README.zh-CN.md.
Every data point is loaded and aggregated directly from versioned studies/*/raw.jsonl files.
"""
import argparse, json, pathlib, statistics as st
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "figures"
FIG_DIR.mkdir(exist_ok=True)

# --- Style Setup (matplotlib skill invariants) ---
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

CATEGORICAL = ["#d73027", "#4575b4", "#555555", "#fc8d59", "#91bfdb", "#1f253f", "#33a02c"]
ACCENT_RED = "#bd0c0c"
ACCENT_BLUE = "#4575b4"
DARK_GREY = "#555555"
LIGHT_GREY = "#bdbdbd"


def load_jsonl(rel):
    p = ROOT / rel
    if not p.exists():
        return None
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


def fig1_slim_scaling():
    """Studies 016 + 021: x264 MaxRSS and CPU overhead vs lookahead depth (stock, SLIM4, SLIM5 AVX-512)."""
    rows21 = load_jsonl("studies/021-avx512-slim/raw.jsonl")
    if not rows21:
        return
    clips = sorted({r["clip"] for r in rows21})
    las = [20, 40, 60, 100]
    ram = {m: [] for m in ("stock", "SLIM4", "SLIM5")}
    cpu_pct = {m: [] for m in ("SLIM4", "SLIM5")}
    for la in las:
        for m in ("stock", "SLIM4", "SLIM5"):
            vals = [st.median(r["rss_mb"] for r in rows21 if r["clip"] == c and r["la"] == la and r["mode"] == m) for c in clips]
            ram[m].append(st.median(vals))
        for m in ("SLIM4", "SLIM5"):
            dcs = []
            for c in clips:
                c0 = st.median(r["cpu_s"] for r in rows21 if r["clip"] == c and r["la"] == la and r["mode"] == "stock")
                c1 = st.median(r["cpu_s"] for r in rows21 if r["clip"] == c and r["la"] == la and r["mode"] == m)
                dcs.append(100.0 * (c1 - c0) / c0)
            cpu_pct[m].append(st.median(dcs))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.2), gridspec_kw={"wspace": 0.26})
    fig.suptitle("x264-nova SLIM5 (Zen 5 AVX-512 BP16-FOR) vs SLIM4 vs Stock x264 on 6 Real IRL Streams",
                 x=0.04, y=1.04, ha="left", fontsize=13.5, weight="semibold", color="dimgrey")
    fig.text(0.04, 0.965, "Study 021 (180 encodes): SLIM5 cuts RAM by 36% to 56% and nearly halves SLIM4 CPU overhead (100% bit-exact in v5.1)",
             ha="left", fontsize=10, color="dimgrey")

    # Panel (a): MaxRSS vs rc-lookahead
    style_ax(ax1, grid_axis="y", frame=True)
    ax1.plot(las, ram["stock"], marker="o", lw=2.2, color=DARK_GREY, label="Stock x264")
    ax1.plot(las, ram["SLIM4"], marker="s", lw=2.0, ls="--", color=ACCENT_BLUE, label="SLIM4 (SSE4.1/AVX2 BP16)")
    ax1.plot(las, ram["SLIM5"], marker="D", lw=2.6, color=ACCENT_RED, label="SLIM5 (AVX-512 BP16-FOR)")
    ax1.axhline(ram["stock"][0], ls=":", lw=1.2, color="#888888")
    ax1.text(99, ram["stock"][0] - 8, f"Stock la=20 ({ram['stock'][0]:.1f} MiB)", ha="right", va="top", fontsize=9, color="dimgrey")
    ax1.annotate(f"SLIM5 la=40: {ram['SLIM5'][1]:.1f} MiB\n(-13.8% under stock la=20!)",
                 xy=(40, ram["SLIM5"][1]), xytext=(48, 36), fontsize=9.2, color=ACCENT_RED, weight="semibold",
                 arrowprops=dict(arrowstyle="->", color=ACCENT_RED, lw=1.0))
    ax1.annotate(f"-55.9% RAM\n({ram['SLIM5'][-1]:.1f} vs {ram['stock'][-1]:.1f} MiB)",
                 xy=(100, ram["SLIM5"][-1]), xytext=(68, 225), fontsize=9.2, color=ACCENT_RED, weight="semibold",
                 arrowprops=dict(arrowstyle="->", color=ACCENT_RED, lw=1.0))
    ax1.set_title(r"$\bf{(a)}$  Peak Memory (MaxRSS) vs Lookahead Depth", loc="left", fontsize=11.5, color="dimgrey", pad=10)
    ax1.set_xlabel("rc-lookahead (frames)")
    ax1.set_ylabel("x264 Peak MaxRSS (MiB)")
    ax1.set_xticks(las)
    ax1.set_ylim(0, 395)
    ax1.legend(frameon=True, facecolor="white", framealpha=0.85, edgecolor="lightgrey", labelcolor="dimgrey", loc="upper left", fontsize=9)

    # Panel (b): CPU overhead vs stock (%)
    style_ax(ax2, grid_axis="y", frame=True)
    x = np.arange(len(las))
    w = 0.34
    b1 = ax2.bar(x - w/2, cpu_pct["SLIM4"], width=w, color=ACCENT_BLUE, alpha=0.85, label="SLIM4 (SSE4.1/AVX2)")
    b2 = ax2.bar(x + w/2, cpu_pct["SLIM5"], width=w, color=ACCENT_RED, alpha=0.90, label="SLIM5 (AVX-512 Zen 5)")
    ax2.bar_label(b1, fmt="+%.1f%%", padding=3, fontsize=9, color="dimgrey")
    ax2.bar_label(b2, fmt="+%.1f%%", padding=3, fontsize=9, color=ACCENT_RED, weight="semibold")
    ax2.set_title(r"$\bf{(b)}$  Median CPU Overhead vs Stock x264", loc="left", fontsize=11.5, color="dimgrey", pad=10)
    ax2.set_xlabel("rc-lookahead (frames)")
    ax2.set_ylabel("CPU Time Overhead vs Stock (%)")
    ax2.set_xticks(x)
    ax2.set_xticklabels([str(l) for l in las])
    ax2.set_ylim(0, 10.0)
    ax2.legend(frameon=True, facecolor="white", framealpha=0.85, edgecolor="lightgrey", labelcolor="dimgrey", loc="upper left", fontsize=9)

    save_fig(fig, "fig1_slim_ram_cpu_scaling")


def fig2_hypervisor_steal():
    """Study 015: Hypervisor steal amplification law on shared 4-vCPU VM."""
    rows = load_jsonl("studies/015-threads-instabox/raw.jsonl")
    if not rows:
        return
    seul = [r for r in rows if r.get("kind") == "seul"]
    clips = sorted({r["clip"] for r in seul})
    conds = ["auto/auto", "1/auto", "1/4", "1/3", "1/2", "1/1"]
    steal_med, wall_pct, cpu_pct, ram_pct = [], [], [], []
    for cond in conds:
        s_vals, w_vals, c_vals, r_vals = [], [], [], []
        for c in clips:
            ref = [r for r in seul if r["clip"] == c and r["condition"] == "auto/auto"]
            cur = [r for r in seul if r["clip"] == c and r["condition"] == cond]
            s_vals.append(100.0 * st.median(r["steal"] for r in cur))
            w_vals.append(100.0 * (st.median(r["seconds"] for r in cur) - st.median(r["seconds"] for r in ref)) / st.median(r["seconds"] for r in ref))
            c_vals.append(100.0 * (st.median(r["cpu_s"] for r in cur) - st.median(r["cpu_s"] for r in ref)) / st.median(r["cpu_s"] for r in ref))
            r_vals.append(100.0 * (st.median(r["rss_mb"] for r in cur) - st.median(r["rss_mb"] for r in ref)) / st.median(r["rss_mb"] for r in ref))
        steal_med.append(st.median(s_vals))
        wall_pct.append(st.median(w_vals))
        cpu_pct.append(st.median(c_vals))
        ram_pct.append(st.median(r_vals))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.0), gridspec_kw={"wspace": 0.28})
    fig.suptitle("Hypervisor Steal Amplification Law on Shared 4-vCPU VM (Study 015)",
                 x=0.04, y=1.04, ha="left", fontsize=13.5, weight="semibold", color="dimgrey")
    fig.text(0.04, 0.965, "Forcing 1/1 threads collapses hypervisor steal from 59.1% to 7.5%, beating 6-thread auto/auto in wall time, CPU, and RAM",
             ha="left", fontsize=10, color="dimgrey")

    x = np.arange(len(conds))
    style_ax(ax1, grid_axis="y", frame=True)
    colors = [LIGHT_GREY]*5 + [ACCENT_RED]
    bars = ax1.bar(x, steal_med, color=colors, width=0.58)
    ax1.bar_label(bars, fmt="%.1f%%", padding=3, fontsize=9.5, color="dimgrey", weight="semibold")
    ax1.set_title(r"$\bf{(a)}$  Measured Hypervisor CPU Steal (%)", loc="left", fontsize=11.5, color="dimgrey", pad=10)
    ax1.set_xticks(x); ax1.set_xticklabels(conds)
    ax1.set_xlabel("Thread configuration (decoder / x264)")
    ax1.set_ylabel("Hypervisor Steal (%)")
    ax1.set_ylim(0, 72)

    style_ax(ax2, grid_axis="y", frame=True)
    ax2.axhline(0, color="#888888", lw=1.0, ls="--")
    ax2.plot(x, wall_pct, marker="o", lw=2.3, color=ACCENT_RED, label="Wall-clock duration (%)")
    ax2.plot(x, cpu_pct, marker="s", lw=2.1, color=ACCENT_BLUE, label="CPU time (%)")
    ax2.plot(x, ram_pct, marker="^", lw=2.1, color=DARK_GREY, label="Peak RAM (%)")
    ax2.annotate(f"1/1 wins all 3:\nWall {wall_pct[-1]:+.1f}%, CPU {cpu_pct[-1]:+.1f}%, RAM {ram_pct[-1]:+.1f}%",
                 xy=(5, wall_pct[-1]), xytext=(1.2, 3.2), fontsize=9.0, color=ACCENT_RED, weight="semibold",
                 arrowprops=dict(arrowstyle="->", color=ACCENT_RED, lw=1.0))
    ax2.set_title(r"$\bf{(b)}$  Relative Change vs Default auto/auto (%)", loc="left", fontsize=11.5, color="dimgrey", pad=10)
    ax2.set_xticks(x); ax2.set_xticklabels(conds)
    ax2.set_xlabel("Thread configuration (decoder / x264)")
    ax2.set_ylabel("Change vs auto/auto (%)")
    ax2.set_ylim(-33, 8)
    ax2.legend(frameon=True, facecolor="white", framealpha=0.85, edgecolor="lightgrey", labelcolor="dimgrey", loc="lower left", fontsize=9)

    save_fig(fig, "fig2_hypervisor_steal_law")


def fig4_irl_corpus():
    """Study 020: Real IRL stream profile (optical flow p90 vs me=dia 1px radius, jitter J_rms, SI/TI)."""
    rows = load_jsonl("studies/020-irl-et-fluidite/corpus_raw.jsonl")
    if not rows:
        return
    names = [r["clip"] for r in rows]
    flow90 = [r["flow_p90_px"] for r in rows]
    jrms = [r["j_rms_ms"] for r in rows]
    si = [r["si_mean"] for r in rows]
    ti = [r["ti_mean"] for r in rows]
    fps = [r["eff_fps"] for r in rows]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 5.0), gridspec_kw={"wspace": 0.30})
    fig.suptitle("Real Anonymized IRL Broadcast Corpus: Why Synthetic Benchmarks Miss Motion & Stutter",
                 x=0.04, y=1.04, ha="left", fontsize=13.5, weight="semibold", color="dimgrey")
    fig.text(0.04, 0.965, "Study 020 (6 real IRL streams): global camera motion hits 7.1 to 15.4 px/frame (7x-15x beyond me=dia) with up to 4.40 ms VFR jitter",
             ha="left", fontsize=10, color="dimgrey")

    y = np.arange(len(names))
    style_ax(ax1, grid_axis="x", frame=False)
    bar_cols = [ACCENT_RED if f > 10 else (ACCENT_BLUE if f > 5 else LIGHT_GREY) for f in flow90]
    bars = ax1.barh(y, flow90, color=bar_cols, height=0.58)
    ax1.axvline(1.0, color=DARK_GREY, ls="--", lw=1.3)
    ax1.annotate("me=dia radius (1 px/step)", xy=(1.0, 3.35), xytext=(8.5, 3.35), fontsize=8.8, color=DARK_GREY,
                 va="center", arrowprops=dict(arrowstyle="->", color=DARK_GREY, lw=0.9))
    for idx, (b, v, f) in enumerate(zip(bars, flow90, fps)):
        ax1.text(v + 0.35, b.get_y() + b.get_height()/2, f"{v:.1f} px/fr ({f:.0f} fps)",
                 va="center", ha="left", fontsize=9.2, color="dimgrey", weight="semibold")
    ax1.set_yticks(y); ax1.set_yticklabels(names)
    ax1.invert_yaxis()
    ax1.set_xlim(0, 21.8)
    ax1.set_xlabel("Optical Flow p90 Magnitude at 720p (px/frame)")
    ax1.set_title(r"$\bf{(a)}$  Camera Motion Magnitude (p90)", loc="left", fontsize=11.5, color="dimgrey", pad=10)

    style_ax(ax2, grid_axis="both", frame=True)
    offsets = {
        "irl_01_motion60": (8, 5),
        "irl_02_walk60": (8, -4),
        "irl_03_night60": (8, 4),
        "irl_04_detail60": (-72, 10),
        "irl_05_walk30": (-32, -26),
        "irl_06_street30": (-68, 6),
    }
    for r in rows:
        col = ACCENT_RED if r["eff_fps"] < 40 else ACCENT_BLUE
        mk = "^" if r["eff_fps"] < 40 else "o"
        sz = 70 + r["j_rms_ms"] * 45
        ax2.scatter(r["si_mean"], r["ti_mean"], s=sz, color=col, marker=mk, alpha=0.88, edgecolors="white", linewidth=0.8)
        dx, dy = offsets.get(r["clip"], (6, 6))
        ax2.annotate(f"{r['clip']}\n(J={r['j_rms_ms']:.2f}ms)", xy=(r["si_mean"], r["ti_mean"]),
                     xytext=(dx, dy), textcoords="offset points", fontsize=8.4, color="dimgrey")
    ax2.set_xlabel("Spatial Information SI (texture richness)")
    ax2.set_ylabel("Temporal Information TI (frame-to-frame change)")
    ax2.set_xlim(22, 112); ax2.set_ylim(0, 13.5)
    ax2.set_title(r"$\bf{(b)}$  SI / TI Complexity & VFR Jitter (marker size = $J_{rms}$)", loc="left", fontsize=11.5, color="dimgrey", pad=10)

    save_fig(fig, "fig4_irl_corpus_profile")


def fig3_nova5_irl_pareto():
    """Study 022: x264-nova v5.1 Pareto frontier on 6 real IRL clips (MaxRSS vs VMAF NEG & S2 p5)."""
    rows = load_jsonl("studies/022-irl-adaptme-nova5/raw.jsonl")
    if not rows:
        return
    irl = [r for r in rows if r.get("part") == "irl"]
    clips = sorted({r["clip"] for r in irl})
    cfgs = ["prod_old", "D_stock", "NOVA5-20", "NOVA5-40", "NOVA5-60"]
    stats = {}
    for cfg in cfgs:
        sub_c = {c: [r for r in irl if r["clip"] == c and r["cfg"] == cfg] for c in clips}
        if any(not v for v in sub_c.values()):
            return
        stats[cfg] = {
            "rss": st.median(st.median(r["rss_mb"] for r in v) for v in sub_c.values()),
            "neg": st.median(st.median(r["neg"] for r in v) for v in sub_c.values()),
            "neg_p5": st.median(st.median(r["neg_p5"] for r in v) for v in sub_c.values()),
            "s2_p5": st.median(st.median(r["s2_p5"] for r in v) for v in sub_c.values()),
            "sigma_t": st.median(st.median(r["sigma_t"] for r in v) for v in sub_c.values()),
            "cpu": st.median(st.median(r["cpu_s"] for r in v) for v in sub_c.values()),
        }

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.2), gridspec_kw={"wspace": 0.26})
    fig.suptitle("x264-nova v5.1 Pareto Frontier on 6 Real IRL Streams (Study 022)",
                 x=0.04, y=1.04, ha="left", fontsize=13.5, weight="semibold", color="dimgrey")
    fig.text(0.04, 0.965, "SLIM5 + ADAPTME + VBVGUARD dominates both legacy prod_old and D_stock on quality, worst-5% p5, and peak RAM (SPS/PPS 6/6)",
             ha="left", fontsize=10, color="dimgrey")

    cols = {"prod_old": LIGHT_GREY, "D_stock": DARK_GREY, "NOVA5-20": "#91bfdb", "NOVA5-40": ACCENT_BLUE, "NOVA5-60": ACCENT_RED}
    mks = {"prod_old": "X", "D_stock": "o", "NOVA5-20": "s", "NOVA5-40": "D", "NOVA5-60": "*"}
    szs = {"prod_old": 110, "D_stock": 110, "NOVA5-20": 110, "NOVA5-40": 135, "NOVA5-60": 190}
    offs = {
        "prod_old": (-72, 10),
        "D_stock": (8, -22),
        "NOVA5-20": (-8, -32),
        "NOVA5-40": (-56, 12),
        "NOVA5-60": (8, 8),
    }

    for ax, yk, ylab, title in (
        (ax1, "neg_p5", "Median VMAF NEG p5 (worst 5% frames)", r"$\bf{(a)}$  Worst-5% Quality (VMAF NEG p5) vs Peak RAM"),
        (ax2, "s2_p5", "Median SSIMULACRA2 p5 (worst 5% frames)", r"$\bf{(b)}$  Worst-5% Visual Quality (SSIMULACRA2 p5) vs Peak RAM"),
    ):
        style_ax(ax, grid_axis="both", frame=True)
        vals_y = [stats[c][yk] for c in cfgs]
        yr = max(vals_y) - min(vals_y)
        ax.set_ylim(min(vals_y) - 0.14 * yr, max(vals_y) + 0.24 * yr)
        for cfg in cfgs:
            s = stats[cfg]
            ax.scatter(s["rss"], s[yk], s=szs[cfg], color=cols[cfg], marker=mks[cfg], zorder=4, edgecolors="white", lw=0.8)
            ax.annotate(f"{cfg}\n({s['rss']:.1f}M, {s[yk]:.2f})", xy=(s["rss"], s[yk]),
                        xytext=offs[cfg], textcoords="offset points", fontsize=8.6,
                        color=ACCENT_RED if cfg in ("NOVA5-40", "NOVA5-60") else "dimgrey",
                        weight="semibold" if "NOVA5" in cfg else "normal")
        ax.annotate("", xy=(stats["NOVA5-40"]["rss"], stats["NOVA5-40"][yk]),
                    xytext=(stats["prod_old"]["rss"], stats["prod_old"][yk]),
                    arrowprops=dict(arrowstyle="->", color=ACCENT_BLUE, lw=1.3, ls="--", alpha=0.7))
        ax.set_xlabel("x264 Peak MaxRSS (MiB)  [lower is better]")
        ax.set_ylabel(ylab + "  [higher is better]")
        ax.set_title(title, loc="left", fontsize=11.2, color="dimgrey", pad=10)
        ax.set_xlim(58, 148)

    save_fig(fig, "fig3_nova5_irl_pareto")


def fig5_fluidity_rife():
    """Study 023: Real IRL 30-in-60 discovery, RIFE v4.6 judder collapse across all 5 clips, and vidstab overlay trap."""
    rows = load_jsonl("studies/023-fluidite-rife-stabilisation/raw.jsonl")
    if not rows:
        return
    ra = [r for r in rows if r.get("part") == "A"]
    rb = [r for r in rows if r.get("part") == "B"]
    if not ra or not rb:
        return

    clips5 = ["irl_01_motion60", "irl_02_walk60", "irl_03_night60", "irl_05_walk30", "irl_06_street30"]
    dup_cv, rife_cv = [], []
    for c in clips5:
        d = [r for r in ra + rb if r["clip"] == c and r["method"] in ("dup_fps60", "dup_60")][0]
        rf = [r for r in ra + rb if r["clip"] == c and r["method"] in ("rife_v46", "rife_60")][0]
        dup_cv.append(d["flow_step_cv"])
        rife_cv.append(rf["flow_step_cv"])

    methods_b = ["dup_60", "rife_60", "stab_rife_60"]
    labels_b = ["dup fps=60\n+ NOVA5", "RIFE v4.6\n+ NOVA5", "vidstab + RIFE\n+ NOVA5"]
    shake_b = [st.median(r["shake_hf_rms"] for r in rb if r["method"] == m) for m in methods_b]
    ov_b = [st.median(r["overlay_l1_vs_dup"] for r in rb if r["method"] == m) for m in methods_b]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.2), gridspec_kw={"wspace": 0.28})
    fig.suptitle("IRL Frame Fluidity: Why '60 fps' IRL Streams Are 30-in-60 & How RIFE v4.6 Collapses Judder (Study 023)",
                 x=0.04, y=1.04, ha="left", fontsize=13.2, weight="semibold", color="dimgrey")
    fig.text(0.04, 0.965, "Nominal 60 fps IRL sources have 50%-72% frozen frames; RIFE v4.6 cuts judder by 44%-65% (5/5) while vidstab warps fixed chat overlays",
             ha="left", fontsize=10, color="dimgrey")

    y1 = np.arange(len(clips5))
    h = 0.36
    style_ax(ax1, grid_axis="x", frame=False)
    b_d = ax1.barh(y1 - h/2, dup_cv, height=h, color=LIGHT_GREY, label="dup fps=60 (50%-74% frozen)")
    b_r = ax1.barh(y1 + h/2, rife_cv, height=h, color=ACCENT_RED, label="RIFE v4.6 GPU + NOVA5")
    for idx, (dv, rv) in enumerate(zip(dup_cv, rife_cv)):
        red = 100.0 * (1.0 - rv / dv)
        ax1.text(dv + 0.03, idx - h/2, f"{dv:.2f}", va="center", ha="left", fontsize=8.8, color="dimgrey")
        ax1.text(rv + 0.03, idx + h/2, f"{rv:.2f} (-{red:.0f}%)", va="center", ha="left", fontsize=8.8, color=ACCENT_RED, weight="semibold")
    ax1.set_yticks(y1); ax1.set_yticklabels(clips5, fontsize=9.2)
    ax1.invert_yaxis()
    ax1.set_xlim(0, 2.35)
    ax1.set_xlabel("Motion Judder Coefficient flow_step_cv  [lower = smoother]")
    ax1.set_title(r"$\bf{(a)}$  Judder Collapse Across All 5 IRL Streams (5/5)", loc="left", fontsize=11.2, color="dimgrey", pad=22)
    ax1.legend(frameon=True, facecolor="white", framealpha=0.92, edgecolor="lightgrey", labelcolor="dimgrey",
               loc="lower left", bbox_to_anchor=(0.0, 1.005), ncol=2, fontsize=8.0)

    x2 = np.arange(len(methods_b))
    w = 0.34
    style_ax(ax2, grid_axis="y", frame=True)
    b_sh = ax2.bar(x2 - w/2, shake_b, width=w, color=ACCENT_BLUE, label="Step-jerk shake_hf_rms (px/fr^2)")
    b_ov = ax2.bar(x2 + w/2, ov_b, width=w, color=ACCENT_RED, label="Chat overlay shift L1 (/255)")
    ax2.bar_label(b_sh, fmt="%.2f", padding=3, fontsize=9, color=ACCENT_BLUE, weight="semibold")
    ax2.bar_label(b_ov, fmt="%.2f", padding=3, fontsize=9, color=ACCENT_RED, weight="semibold")
    ax2.annotate("RIFE alone: -91% jerk,\nchat stays sharp (L1=1.67)", xy=(1, 2.2), xytext=(0.18, 17.5),
                 fontsize=8.8, color=ACCENT_BLUE, weight="semibold",
                 arrowprops=dict(arrowstyle="->", color=ACCENT_BLUE, lw=1.0))
    ax2.annotate("vidstab REJECTED:\nwarps/crops chat overlay!", xy=(2 + w/2 - 0.17, ov_b[2] - 2.0), xytext=(0.35, 29.0),
                 fontsize=8.8, color=ACCENT_RED, weight="semibold",
                 arrowprops=dict(arrowstyle="->", color=ACCENT_RED, lw=1.0))
    ax2.set_xticks(x2); ax2.set_xticklabels(labels_b, fontsize=9.2)
    ax2.set_ylabel("Lower is Better (Jerk & Overlay Shift)")
    ax2.set_ylim(0, 41)
    ax2.set_title(r"$\bf{(b)}$  Native 30 fps Mobile IRL: Jerk vs Overlay Safety", loc="left", fontsize=11.2, color="dimgrey", pad=10)
    ax2.legend(frameon=True, facecolor="white", framealpha=0.85, edgecolor="lightgrey", labelcolor="dimgrey", loc="upper left", fontsize=8.5)

    save_fig(fig, "fig5_fluidity_rife_groundtruth")


def fig6_four_generations():
    """Study 024: 4-generation codec showdown at 3000 kbps (Quality vs Speed and Quality vs RAM)."""
    rows = load_jsonl("studies/024-quatre-generations-codecs/raw.jsonl")
    if not rows:
        return
    m3 = [r for r in rows if r.get("phase") == "main" and r.get("bitrate_target") == 3000]
    if not m3:
        return
    encs = [
        ("h264_prod_old", "H.264 prod_old", LIGHT_GREY, "X"),
        ("h264_nova5", "H.264 x264-nova v5", ACCENT_RED, "D"),
        ("hevc_x265_10b", "HEVC x265 10b", DARK_GREY, "s"),
        ("av1_svt_p8", "AV1 SVT p8 10b", ACCENT_BLUE, "o"),
        ("av1_svt_p6_fg", "AV1 SVT p6+FG 10b", "#91bfdb", "^"),
        ("vvc_vvenc_faster", "VVC VVenC 10b", "#1f253f", "*"),
        ("hevc_nvenc_10b", "HEVC NVENC p7 10b", "#33a02c", "P"),
    ]
    agg = {}
    for k, label, col, mk in encs:
        sub = [r for r in m3 if r["encoder"] == k]
        if not sub:
            continue
        agg[k] = {
            "label": label, "col": col, "mk": mk,
            "neg": st.median(r["neg"] for r in sub),
            "s2_p5": st.median(r["s2_p5"] for r in sub),
            "fps": st.median(r["wall_fps"] for r in sub),
            "rss": st.median(r["peak_rss_mb"] for r in sub),
            "kbps": st.median(r["kbps"] for r in sub),
        }

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.4, 5.5), gridspec_kw={"wspace": 0.28})
    fig.suptitle("4-Generation Codec Showdown on 6 Real IRL Streams at 3000 kbps (Study 024)",
                 x=0.04, y=1.04, ha="left", fontsize=13.5, weight="semibold", color="dimgrey")
    fig.text(0.04, 0.965, "1-pass live ABR at 3000k: x264-nova v5 (96 MiB) leads CPU codecs in S2 p5; SVT-AV1 p8 & NVENC p7 hit 250 fps; 10-bit cuts night banding 64x",
             ha="left", fontsize=9.8, color="dimgrey")

    off_a = {
        "h264_prod_old": (8, 4, "left"),
        "h264_nova5": (6, -28, "left"),
        "hevc_x265_10b": (0, -28, "center"),
        "av1_svt_p8": (4, -30, "right"),
        "av1_svt_p6_fg": (10, -4, "left"),
        "vvc_vvenc_faster": (8, 6, "left"),
        "hevc_nvenc_10b": (-6, 10, "right"),
    }
    style_ax(ax1, grid_axis="both", frame=True)
    ax1.axvline(60.0, ls="--", lw=1.3, color=ACCENT_RED, alpha=0.7)
    ax1.text(64.0, 87.75, "60 fps live\nthreshold", fontsize=8.8, color=ACCENT_RED, va="bottom")
    for k, v in agg.items():
        ax1.scatter(v["fps"], v["neg"], s=145 if k in ("h264_nova5", "vvc_vvenc_faster") else 110,
                    color=v["col"], marker=v["mk"], zorder=4, edgecolors="white", lw=0.8)
        ox, oy, ha_a = off_a[k]
        ax1.annotate(f"{v['label']}\n({v['fps']:.0f} fps, {v['neg']:.2f})", xy=(v["fps"], v["neg"]),
                     xytext=(ox, oy), textcoords="offset points", ha=ha_a, fontsize=8.2,
                     color=ACCENT_RED if k == "h264_nova5" else "dimgrey",
                     weight="semibold" if k in ("h264_nova5", "av1_svt_p6_fg", "hevc_nvenc_10b") else "normal")
    ax1.set_xscale("log")
    ax1.set_xlim(22, 340)
    ax1.set_ylim(87.55, 90.85)
    ax1.set_xlabel("Encoding Speed (wall fps, log scale)  [right of red line = live 60 fps]")
    ax1.set_ylabel("Median VMAF NEG at 3000 kbps")
    ax1.set_title(r"$\bf{(a)}$  Compression Quality vs Real-Time Speed", loc="left", fontsize=11.2, color="dimgrey", pad=10)

    off_b = {
        "h264_prod_old": (10, -4),
        "h264_nova5": (10, 4),
        "hevc_x265_10b": (10, -6),
        "av1_svt_p8": (10, -4),
        "av1_svt_p6_fg": (-108, 10),
        "vvc_vvenc_faster": (10, 4),
        "hevc_nvenc_10b": (10, -4),
    }
    style_ax(ax2, grid_axis="both", frame=True)
    for k, v in agg.items():
        ax2.scatter(v["rss"], v["s2_p5"], s=145 if k in ("h264_nova5", "vvc_vvenc_faster") else 110,
                    color=v["col"], marker=v["mk"], zorder=4, edgecolors="white", lw=0.8)
        ax2.annotate(f"{v['label']}\n({v['rss']:.0f} MiB, {v['s2_p5']:.1f})", xy=(v["rss"], v["s2_p5"]),
                     xytext=off_b[k], textcoords="offset points", fontsize=8.2,
                     color=ACCENT_RED if k == "h264_nova5" else "dimgrey",
                     weight="semibold" if k in ("h264_nova5", "hevc_nvenc_10b", "av1_svt_p6_fg") else "normal")
    ax2.set_xlim(40, 960)
    ax2.set_ylim(58.5, 73.2)
    ax2.set_xlabel("Peak RAM Footprint (MiB)  [lower is better]")
    ax2.set_ylabel("Median SSIMULACRA2 p5 at 3000 kbps")
    ax2.set_title(r"$\bf{(b)}$  Worst-5% Visual Quality vs Peak RAM", loc="left", fontsize=11.2, color="dimgrey", pad=10)

    save_fig(fig, "fig6_four_generations_codecs")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None)
    args = ap.parse_args()
    funcs = {
        "fig1": fig1_slim_scaling,
        "fig2": fig2_hypervisor_steal,
        "fig3": fig3_nova5_irl_pareto,
        "fig4": fig4_irl_corpus,
        "fig5": fig5_fluidity_rife,
        "fig6": fig6_four_generations,
    }
    targets = args.only if args.only else list(funcs.keys())
    for t in targets:
        funcs[t]()


if __name__ == "__main__":
    main()
