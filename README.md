# resource-lab: Doing More Video With Less CPU, Less RAM, and Higher Quality

[English](README.md) | [Français](README.fr.md) | [简体中文](README.zh-CN.md)

**Call for feedback and further research.** This is an open empirical systems and video-compression thesis, and I actively want peer reviews, methodological critiques, counter-examples, SIMD/C optimizations, perceptual evaluation runs, and independent replications on different CPUs, GPUs, codecs, or corpora. Open a [GitHub Discussion](https://github.com/kilworks/resource-lab/discussions) or file a structured peer review using [.github/ISSUE_TEMPLATE/peer-review.md](.github/ISSUE_TEMPLATE/peer-review.md) ([new issue link](https://github.com/kilworks/resource-lab/issues/new?template=peer-review.md)). Every rejected hypothesis, bench bug, and raw JSONL measurement is kept intact in this repository specifically so others can audit and break these claims.

---

## Table of Contents

1. [Executive Thesis, Production Constraints, and Experimental Rigor](#1-executive-thesis-production-constraints-and-experimental-rigor)
2. [Complete 24-Study Master Index (Studies 001 to 024)](#2-complete-24-study-master-index-studies-001-to-024)
3. [Memory Anatomy, Language Bounds, and Why Generic Lossless Codecs Fail](#3-memory-anatomy-language-bounds-and-why-generic-lossless-codecs-fail)
4. [`x264-nova` v5.1 Architecture: `SLIM1..5`, Zen 5 AVX-512 `BP16-FOR`, LRU Cache, and the FMA Root Cause](#4-x264-nova-v51-architecture-slim15-zen-5-avx-512-bp16-for-lru-cache-and-the-fma-root-cause)
5. [The Hypervisor Steal Amplification Law on Shared VMs (Study 015)](#5-the-hypervisor-steal-amplification-law-on-shared-vms-study-015)
6. [Preprocessing (`zscale`), Coding-Order `DUP` v2, and Parallel Scaling (`N = 1, 2, 4`)](#6-preprocessing-zscale-coding-order-dup-v2-and-parallel-scaling-n--1-2-4)
7. [Gaming and Production Frontier: Study 018, Rate-Distortion Proof, and Study 019 Visual Proof](#7-gaming-and-production-frontier-study-018-rate-distortion-proof-and-study-019-visual-proof)
8. [The Real IRL Branch: Corpus Characterization (Study 020) and `x264-nova` v5.1 Frontier (Study 022)](#8-the-real-irl-branch-corpus-characterization-study-020-and-x264-nova-v51-frontier-study-022)
9. [Solving IRL Frame Stutter: The 30-in-60 Discovery, RIFE v4.6 GPU, and Overlay Preservation (Study 023)](#9-solving-irl-frame-stutter-the-30-in-60-discovery-rife-v46-gpu-and-overlay-preservation-study-023)
10. [Four-Generation Codec Showdown on Real IRL Streams: H.264 vs HEVC vs AV1 vs VVC vs NVENC (Study 024)](#10-four-generation-codec-showdown-on-real-irl-streams-h264-vs-hevc-vs-av1-vs-vvc-vs-nvenc-study-024)
11. [Complete Catalog of Rejected Hypotheses, Dead Ends, and Bench Bugs Caught by Witnesses](#11-complete-catalog-of-rejected-hypotheses-dead-ends-and-bench-bugs-caught-by-witnesses)
12. [Complete Reproduction Guide, Repository Map, Citation, and License](#12-complete-reproduction-guide-repository-map-citation-and-license)

---

## 1. Executive Thesis, Production Constraints, and Experimental Rigor

### The Central Question

A continuous 24/7 H.264 rebroadcast pipeline pre-encodes video segments offline with `x264` and splices them into an unbroken RTMP session that never restarts. That single architectural requirement freezes a tight set of constraints:

- **Byte-identical SPS/PPS headers** across every encoded segment (an open RTMP session cannot renegotiate sequence or picture parameter sets mid-stream).
- **1280x720, 60 fps**, fixed keyframe interval of **2 s** (`keyint=120`, `min-keyint=120`, `no-scenecut`).
- **CRF 17 capped at 6000 kbps** with a **12000 kb VBV buffer** (`vbv-maxrate=6000`, `vbv-bufsize=12000`), targeting **< 8000 kbps** on any 2 s rolling window.
- **Unchanged AAC 160 kbps audio** (stream-copied or bit-identical).

The question investigated across 24 studies is straightforward and falsifiable: **under those fixed H.264 headers and bitrate cap, can an encoder produce higher measured perceptual quality while cutting both CPU time and peak RAM, and still scale cleanly under parallel multi-encode load?**

### The Defended Thesis

Standard x264 streaming presets misallocate three finite resources simultaneously:

1. **Memory**, spent holding uncompressed full-resolution frames and multi-plane lookahead arrays across internal frame threads. This cost is predictable directly from x264's source code without empirical fitting (Study 003: 21/21 cases within +/-10% or +/-2 MiB).
2. **CPU**, spent on cross-thread synchronization, cache contention, hypervisor preemption on shared VMs (Study 015), and high-cost motion search modes (`me=hex`) that do not pay for themselves on constrained 720p streams or fight with `swscale` (Study 017).
3. **Bits**, wasted by shallow lookahead (`rc-lookahead=10`), disabled trellis quantization (`trellis=0`), suboptimal VBV allocation during motion spikes, and duplicate 30-to-60 fps frames.

Removing intra-encode frame parallelism (`threads=1`, `sync-lookahead=0`) frees enough memory and CPU to pay for twice the lookahead (`rc-lookahead=20`) and trellis quantization (`trellis=1`), recovering machine throughput across concurrent encodes instead of inside one encode. Going beyond stock x264, `x264-nova` v5.1 introduces pure-SIMD bit-exact lookahead frame compression (`SLIM1..5`), an LRU cache for half-pel `lowres[1..3]` planes, a coding-order duplicate fast-path (`DUP` v2), and zero-header-change slice-level adaptation (`QPADAPT`, `ADAPTME`, `VBVGUARD`).

### At-a-Glance Frontier Across All Three Axes

| Configuration | Quality vs `prod_old` | CPU vs `prod_old` | RAM vs `prod_old` / `stock` | SPS/PPS Identical | Dominates Legacy Prod? |
|---|---|---|---|---|---|
| Legacy `prod_old` (`t=4`, `la=10`, `trellis=0`, `me=hex`, `aq=1.0`) | baseline | baseline | baseline | yes | baseline |
| Baseline `D` (`t=1`, `sync=0`, `la=20`, `trellis=1`, `me=dia`, `aq=0.8`) | +1.54 to +1.90 VMAF NEG (p5 up to +4.53) | -12% to -20% | -12% to -13% | yes (18/18) | **yes** (Studies 006, 009) |
| **`x264-nova` v4.2 (`NOVA-20/40/60`) + `zscale`** | **up to +16.16 S2 p5 on `WITCHER3` (`NOVA-60`; +5.66 vs `D`)** | **-11.0% (`zscale` 1080p) / -15.2% to -21.3% (`DUP` v2); x264 +3.6% (`NOVA-20`), +5.1% (`NOVA-40`), +9.3% (`NOVA-60`) vs `D`** | **vs `D_stock`: -32.2% (`NOVA-20`), -9.7% (`NOVA-40`), +8.3% (`NOVA-60`); equal-`la` `SLIM4 la=60` -51.1%** | **yes (8/8)** | **yes, dominates `D`** (Studies 016, 017, 018) |
| **`x264-nova` v5.1 (`SLIM5` AVX-512 + `ADAPTME` + `VBVGUARD`) on IRL** | **+0.19 NEG / +0.43 S2 p5 vs `D` (`NOVA5-40`); +1.76 NEG / +2.58 S2 p5 vs `prod_old` (`NOVA5-60`, +0.21/+0.48 vs `D`)** | **SLIM5 +3.4% at `la=40`; full `NOVA5-40` +7.5% med (up to +38.7% on `irl_02`); `NOVA5-60` +20.1% (up to +62.6%) vs `D`** | **vs `D_stock`: -35.7% (`NOVA5-20`), -13.1% (`NOVA5-40`, <100 MiB 6/6), +6.9% (`NOVA5-60`); equal-`la` `SLIM5` -36.2% to -55.9%** | **yes (6/6)** | **yes on RAM and quality; `irl_06` CPU -3.9% at `NOVA5-20`** (Studies 021, 022) |
| `medium`, `slow`, `slower` presets | higher | higher | higher | varies | no |
| Hardware `hevc_nvenc` p7 10-bit (Study 024) | highest overall at 6000k (`94.02` NEG, `84.99` S2) | GPU offloaded (`260.5 fps`) | 453.6 MiB 12-run med (4.7x `x264-nova` 96.3 MiB) | no (HEVC) | outside H.264 constraint |
| Lower CRF (`CRF 16`, `CRF 15`) | higher (+0.60 to +1.09 NEG) | +1.2% to +4.6% | flat | **no (0/8)** | no (breaks SPS/PPS & +12%..+24% bitrate) |

### Production Deployment Status and Honest Caveats

Setting `D` was deployed to production on 2026-12-20 at 15:16:

- **Main desktop PC (24 logical processors)**: `threads=1` when at least 7 other encodes are active, `threads=2` otherwise, and `threads=4` when a channel has under 4 hours of queued stock (added at 16:06 after discovering Windows thread-proportional scheduling gave `4-thread` jobs 2.7 CPUs vs 0.8 CPUs for `1-thread` jobs, starving an urgent channel).
- **Rented 4-vCPU VM**: same `D` coding options, but **without pinning thread count** (x264 auto-selects). That exact combination has not been measured in isolation; Study 015 subsequently proved pinning `1/1` on a throttled shared VM cuts steal from 59.1% to 7.5% and beats `auto/auto` on wall time, CPU, and RAM.
- **`x264-nova` v5.1 and `RIFE v4.6`** are research artifacts in this repository and have **not** been deployed to production ffmpeg builds without explicit operator sign-off.
- **Perceptual honesty**: on average frames in a single-viewer blind A/B test (Study 013, 16 trials), setting `D` was picked **9/16** times (no visible difference proven). The solid, indisputable wins of `D` are CPU and RAM reduction alongside higher metric scores; whether worst-5% (`p5`) gains (+3.15 to +5.24 VMAF NEG, up to +16.16 SSIMULACRA2 p5) or RIFE v4.6 fluidity improvements are consistently visible to human observers is staged in two ready-to-run blind servers (Study 019 on port `8843`, Study 023 on port `8844`).

### Experimental Rigor (`PROTOCOLE.md`)

Every study in `studies/` follows the 10 rules codified in [PROTOCOLE.md](PROTOCOLE.md):

1. **Question before measurement**: quantitative hypotheses and falsification thresholds stated upfront.
2. **Preregistration in git**: `PREENREGISTREMENT.md`, scripts, and thresholds committed before confirmatory runs. The commit hash is authoritative; post-hoc changes go into [JOURNAL.md](JOURNAL.md) and require a fresh run.
3. **Exploration vs confirmation separated**: exploratory screenings (004, 005, 008) generate hypotheses and never prove them.
4. **In-block control**: all conditions execute once per randomized block (logged seed). Deltas are computed pairwise against the control inside the same block.
5. **Validated instruments first**: every metric runner must hit its expected value on a lossless copy (`VMAF NEG` = `97.63` to `97.72`, `SSIMULACRA2` = `100.00`, `XPSNR Y` = `inf`) and turn red on a deliberate 1-frame shift (`VMAF NEG` = `49.19` to `75.94`, `SSIMULACRA2` = `-32.00` on 0%-dup games or `+1.21` / `p5 = -121.91` on 3.1%-dup IRL).
6. **Zero dropped runs**: failed or contaminated runs stay inside `raw.jsonl` and are counted explicitly (e.g., 12 deleted-source errors in Study 006, 14/60 v5.0 FMA mismatches in Study 021).
7. **Paired medians + 95% bootstrap CIs**: small-sample dispersion is reported via resampling, not mistaken for replication.
8. **Two quality tiers**: either exact bitstream identity (`md5 == stock`), or non-inferiority across validated perceptual metrics (`VMAF NEG`, `SSIMULACRA2`, `XPSNR`, `CAMBI`, `PSNR`, `SSIM`).
9. **Three verdicts**: confirmed, rejected, or inconclusive, strictly scoped to the tested hardware, versions, and clips.
10. **Cross-source / cross-machine replication** before stating any general rule (e.g., Study 009 across 10 games and 4 CPU architectures; Study 011 replicated on `WITCHER3`; Study 020 to 024 testing real anonymized IRL broadcasts rather than only game captures).

---

## 2. Complete 24-Study Master Index (Studies 001 to 024)

All 24 studies live under `studies/001-*` through `studies/024-*` with versioned `raw.jsonl` or `data/*.jsonl` logs. Note that raw video clips from production are not redistributed; gaming benchmarks come from the public Xiph Twitch corpus.

| # | Study | Core Question | Corpus / Scope | Measurements | Key Exact Result | Verdict |
|---|---|---|---|---|---|---|
| 001 | `001-encodage-ram` | Cut RAM with bit-exact identical output? | H.264, AV1, VP9 (`h264x1/x3`, `av1x1`, `vp9x1`) | 80 runs | `dec1_sync0`: -11% to -21% committed RAM, 5/5 bit-exact per codec, duration +11% to +33% | Confirmed |
| 002 | `002-playwright-mcp-ram` | Side study: Playwright MCP RAM duplication | 1 and 3 sessions | 40 runs | Shared HTTP server at 3 sessions: **129.1 MiB vs 774.9 MiB (-83%)**; no `npx`: 268.3 MiB (-65%) | Confirmed |
| 003 | `003-modele-x264` | Predict x264 RAM from source code alone | 360p, 720p, 1080p (`T2..T22`, `S0`, `L20`, `L40`) | 120 runs | **21/21 cases** within +/-10% or +/-2 MiB, predicted before measurement (commit `bae6a92`) | Confirmed (21/21) |
| 004 | `004-criblage` | Exploratory parameter screening | Real clips | 256 runs | Screened options leading to candidate `D` (after 120 discarded timebase-mismatch runs) | Exploratory |
| 005 | `005-combinaisons` | Exploratory option combinations + RD | Real clips | 91 runs | Selected `D_t1_la20_aq08` for preregistered confirmation | Exploratory |
| 006 | `006-confirmation` | Confirm `D` on unseen real videos (Windows PC) | 8 real videos (11 planned; 2 deleted by prod, 1 unmeasured) | 60 runs (12 errors) | NEG **+1.54** (8/8), RD **+1.01** (8/8), p5 **+1.71**, CPU **-20%**, RAM **-13%**, wall +147% | **7/7 confirmed** |
| 007 | `007-echelle` | PC parallel scaling | Deferred (PC busy with prod) | 0 runs | Replaced by scaling matrix S1/S2/S3 inside Study 009 | Never run |
| 008 | `008-affinage` | Fine-tune options around `D` | 4 games (`CSGO`, `GTAV`, `RUST`, `WITCHER3`) | 4 games | Identified `no_decimate`, `part_p8i8`, `subme7`, `psy04`, `no_chroma_me` | Exploratory |
| 009 | `009-replication` | Replicate `D` on new machines/sources + scaling | 10 Xiph games, 4 CPU models (`EPYC 7763/9V45/9V74`, `Xeon 8573C`) | 10 games | NEG **+1.90** (10/10), p5 **+4.53**, RD **+1.86** (8/10), CPU **-12%**, RAM **-12%**, 2x-load throughput **+3.6%** | **8/8 confirmed** |
| 010 | `010-combinaison` | Combine Study 008 winners on fresh games | 6 fresh games | 6 games | F: -6.3% CPU / -0.06 NEG (refused, tol -0.05); G: +0.05 NEG / -0.28 SSIM; H: +0.10 NEG; `D` unchanged | 2/4 rejected |
| 011 | `011-langage` | Assembly vs C vs Rust bounds in x264 | 2 games (`CSGO`, `WITCHER3`, AMD EPYC) | 2 games | **63.4% to 65.9% ASM**; no-ASM: CPU **4.63x to 4.68x**, RAM -2.5% to -2.9%, different bitstream; top C fn 7.4% to 9.0% | Confirmed (2/2) |
| 012 | `012-chaine-et-processus` | Full pipeline RAM & multi-encode single process | H.264, VP9, AV1 | 108 runs | Parts sum within 5% (`D` total 160 to 176 MiB); 4-in-1 saves 8.1% to 9.1% (19 MiB/enc); AV1 dec8 +23.9% | 3/4 confirmed |
| 013 | `013-aveugle` | Human blind test of `D` vs `prod_old` | 8 real clips, 16 trials + 2 controls, 1 viewer | 18 responses | `D` picked **9/16** (`P(>=9/16) = 40%` by chance, `p = 0.40`); controls judged properly; no visible diff proven | Rejected |
| 014 | `014-images-en-attente` | Compress waiting frames with generic FFmpeg codecs | 3 real clips x 4 codecs x 3 reps (`ibx-w5`) | 9 raw entries (36 encodes) | H1 confirmed (13.0% to 16.4% pipeline RAM), H2 rejected (**+14.4% to +124.3% CPU**) | Generic codecs fail |
| 015 | `015-threads-instabox` | Threads & parallelism on throttled 4-vCPU VM | 4 real clips (`ibx-w5`) | 88 runs (72+16) | **Steal law**: `1/1` drops steal **59.1% -> 7.5%**, wall **-4.2%** (4/4), CPU **-13.3%**, RAM **-27.5%** | H1-H3 ok, H4 flipped, H5 rej |
| 016 | `016-slim-lookahead` | In-encoder pure-SIMD `SLIM` + LRU `lowres[1..3]` | 3 prod + 3 games (`la=20, 40, 60, 100`) | 192 runs | **132/132 bit-exact**; `SLIM3 la=20`: **-34.7% RAM / +4.3% CPU**; `SLIM4 la=60`: **-51.1%**, `la=100`: **-55.6%** | **4/4 confirmed** |
| 017 | `017-zscale-et-doublons` | `zscale` (`libzimg`) & `NOVA_DUP` on 30->60 fps | 5x 1080p (A) + 4x 30->60 & 4x 60fps controls (B) | 78 runs (+2 wit) | `zscale`: **-11.0% CPU** (5/5), `dS2 +0.068`; `DUP` v1 rejected (-0.32..-1.30 NEG); v4.2 fix **-15.2%..-21.3% CPU** | H1,H2,H4 ok; H3 v1 rej |
| 018 | `018-nova-frontiere` | `x264-nova` v4.2 frontier + RD + `N=1,2,4` scaling | 8 clips (8 s / 4 GOP), 6 metrics | 172 runs (+2 wit) | `NOVA-20`: **-32.2% RAM**; `NOVA-40`: **+0.16 NEG (+0.126 RD)**, -9.7% RAM; `NOVA-60`: **+16.16 S2 p5** vs prod (`WITCHER3`) | 3/5 confirmed (H2,H3,H4) |
| 019 | `019-preuve-visuelle-p5` | 2x zoomed `p5` visual proof + targeted blind kit | `WITCHER3` #235, `CSGO` #469 + 15/18 responses | 2 crops + 15/18 trials | `WITCHER3` #235: `71.53 -> 82.52 -> 85.67`; `CSGO` #469: `84.85 -> 89.86 -> 95.10`; blind stopped at 4 truncated 0.6s `RUST` trials (ctrl 1/1; `3/6` vs `prod_old`, `1/4` vs `D` excl. `RUST`; `4/8` / `2/6` incl.) | Incomplete / Inconclusive |
| 020 | `020-irl-et-fluidite` | Characterize real anonymized IRL corpus | 6 real IRL streams (`irl_01`..`irl_06`) | 6 probes | Real VFR (`58.8`/`30.3 fps`), `J_rms` 0.58 to 4.40 ms, source dups up to **10.6%**, flow p90 **7.1 to 15.4 px/f** | Characterization complete |
| 021 | `021-avx512-slim` | Zen 5 AVX-512 `SLIM5` (`BP16-FOR`) on IRL | 6 IRL clips (`la=20, 40, 60, 100`) | 180 runs | RAM **-36.2% to -55.9%**, CPU nearly halved vs `SLIM4` (**+3.9%** at `la=20`, **+3.4%** at `la=40`); FMA root cause fixed in v5.1 | H3,H4 ok; v5.0 H1/H2 rej |
| 022 | `022-irl-adaptme-nova5` | `x264-nova` v5.1 (`SLIM5`+`ADAPTME`+`VBVGUARD`) on IRL | 6 IRL clips (8 s / 480 f) + RD curve | 102 runs (+2 wit) | SPS/PPS 6/6; `NOVA5-40`: **+0.19 NEG, +0.27 S2, +0.43 S2 p5, -13.1% RAM** (<100 MiB 6/6), RD **+0.114**; 0/0 FP on static scene | **3/4 confirmed** (H2 `irl_06` CPU) |
| 023 | `023-fluidite-rife-stabilisation` | IRL fluidity: `RIFE v4.6` GPU, `minterpolate`, `vidstab` | 5 IRL clips + 10/10 blind responses | 18 enc + 5 crops + 10 trials | 30-in-60 discovery (**49.9% to 72.4%** frozen); `RIFE` judder **-44.2% to -64.8%**, jerk **-83.7% to -93.1%**; **Human blind: `10/10` (100%, `p = 0.00098`: `8/8` RIFE vs dup, `2/2` RIFE vs `vidstab`)** | H2 & Blind ok (10/10), H1/H4 rej, H3 partial |
| 024 | `024-quatre-generations-codecs` | 4-gen codec showdown at 6000k & 3000k on IRL | 6 IRL clips x 7 encoders x 2 bitrates | 84 runs (+2 wit) | `x264-nova` v5.1 (`96.3 MiB` 12-run med, **4.2x to 8.9x less RAM**) wins 3000k CPU `S2`/`S2p5` (`75.53/70.16`); 10b crushes night `CAMBI` (64x w/ FG); `hevc_nvenc_10b` wins 6000k | H3 ok, H2 partial, H4 measured, H1 rej |

---

## 3. Memory Anatomy, Language Bounds, and Why Generic Lossless Codecs Fail

![x264 720p lookahead RAM anatomy, generic codec overhead, and Study 011 ASM share](figures/fig7_x264_ram_anatomy_and_asm.png)
*Figure 7: (a) Per-frame 720p lookahead memory footprint predicted directly from x264 source code (3.25 MiB/frame: 1.58 MiB full-res YUV, 1.24 MiB half-res `lowres[0..3]`, 0.43 MiB lookahead arrays) versus `x264-nova` `SLIM` compression. (b) Generic lossless FFmpeg codecs (Study 014) versus in-encoder pure-SIMD `SLIM5` (Study 021), with inset showing Study 011 x264 runtime share (`63.4%` to `65.9%` hand-written assembly).*

### 3.1 The Source-Derived Memory Formula (Study 003: 21/21 Verified)

Reading `encoder/encoder.c`, `common/frame.c`, and `common/macroblock.c` yields an exact analytical formula for retained frames inside x264 with zero fitted parameters:

```text
retained_frames = max(bframes, rc_lookahead) + threads - 1 + sync_lookahead
```

At 1280x720 (`8-bit`, `yuv420p`), each lookahead frame consumes **3.25 MiB** broken down as:

- **1.58 MiB**: full-resolution luma + padded chroma (`fenc->plane[0..1]`).
- **1.24 MiB**: four quarter-resolution half-pel planes (`lowres[0..3]`, used by slicetype/MB-tree motion estimation).
- **0.43 MiB**: lookahead cost/MV/SATD arrays (`lowres_costs`, `lowres_mvs`, `i_propagate_cost`, etc.).

In Study 003, predictions were committed before running a single encode (commit `bae6a92`). Every single one of the **21 cases** across three resolutions landed within the preregistered criterion (`+/-10%` or `+/-2 MiB`):

| Resolution | Case | Predicted (MiB) | Measured Median (MiB) | Min ; Max (MiB) | Error |
|---|---|---|---|---|---|
| 640x360 | `T2` | -7.9 | -8.3 | -8.4 ; -8.2 | +5.3% ok |
| 640x360 | `T8` | +15.7 | +15.7 | +15.6 ; +15.8 | +0.2% ok |
| 640x360 | `T16` | +47.1 | +49.3 | +49.2 ; +49.4 | +4.5% ok |
| 640x360 | `T22` | +70.7 | +74.1 | +73.8 ; +74.2 | +4.8% ok |
| 640x360 | `S0` | -4.5 | -4.6 | -4.6 ; -4.5 | +3.2% ok |
| 640x360 | `L20` | +10.1 | +10.5 | +10.4 ; +10.5 | +3.6% ok |
| 640x360 | `L40` | +30.3 | +31.1 | +31.0 ; +31.2 | +2.7% ok |
| 1280x720 | `T2` | -24.0 | -24.4 | -24.4 ; -24.3 | +1.8% ok |
| 1280x720 | `T8` | +47.9 | +45.8 | +45.7 ; +45.9 | -4.4% ok |
| 1280x720 | `T16` | +143.8 | +144.0 | +143.8 ; +144.5 | +0.1% ok |
| 1280x720 | `T22` | +215.7 | +217.5 | +217.3 ; +217.5 | +0.8% ok |
| 1280x720 | `S0` | -14.5 | -14.8 | -14.8 ; -14.7 | +2.3% ok |
| 1280x720 | `L20` | +32.5 | +32.9 | +32.9 ; +33.0 | +1.2% ok |
| 1280x720 | `L40` | +97.6 | +98.5 | +98.5 ; +98.6 | +0.9% ok |
| 1920x1080 | `T2` | -52.7 | -53.3 | -53.4 ; -53.2 | +1.0% ok |
| 1920x1080 | `T8` | +105.5 | +99.7 | +99.6 ; +99.8 | -5.5% ok |
| 1920x1080 | `T16` | +316.4 | +313.6 | +313.4 ; +313.7 | -0.9% ok |
| 1920x1080 | `T22` | +474.7 | +473.5 | +473.2 ; +473.6 | -0.2% ok |
| 1920x1080 | `S0` | -31.1 | -31.5 | -31.6 ; -31.4 | +1.1% ok |
| 1920x1080 | `L20` | +69.9 | +70.3 | +70.2 ; +70.5 | +0.7% ok |
| 1920x1080 | `L40` | +209.6 | +210.8 | +210.7 ; +210.8 | +0.6% ok |

At 720p, going from 4 to 22 threads adds **217.5 MiB**; doubling lookahead from 10 to 20 frames adds **32.9 MiB**; setting `sync-lookahead=0` removes **14.8 MiB**. In Study 001 (80 runs), combining `-threads 1` on the decoder with `sync-lookahead=0` gave bit-exact identical output (5/5 runs each) with committed RAM drops of **-12%** (`h264x1`: 199.4 -> 176.4 MiB), **-11%** (`h264x3`: 596.4 -> 528.8 MiB), **-17%** (`vp9x1`: 203.3 -> 168.4 MiB), and **-21%** (`av1x1`: 231.9 -> 182.1 MiB), at +11% to +33% wall duration. (By contrast, default 24-thread auto-selection balloons committed RAM to 529.6 MiB for `h264x1`, 509.6 MiB for `av1x1`, and 605.2 MiB for `vp9x1`.)

### 3.2 Full-Pipeline Decomposition, Multi-Process Sharing, and the AV1 Decoder Anomaly (Study 012)

Study 012 (108 runs, 0 errors, max spread 3 MiB) decomposed a full FFmpeg encode at setting `D` into decoder, fixed FFmpeg overhead, and x264:

| Source Codec | `dec1` | `dec2` | `dec4` | `dec8` | Full Pipeline (`D`) | `P1` `dec8` Pred (err) | `P2` Full Pred (err) | `P3` 4-in-1 Saving | `P4` MiB / Added Encode (at 2 ; 4) |
|---|---|---|---|---|---|---|---|---|---|
| `av1` | 55 MiB | 87 MiB | 88 MiB | 110 MiB | 176 MiB | 89 MiB (**+23.9% rej**) | 180 MiB (-2.2%) | 8.1% (704 -> 647 MiB) | 19.2 ; 19.0 |
| `h264` | 46 MiB | 54 MiB | 68 MiB | 90 MiB | 167 MiB | 96 MiB (-6.2%) | 175 MiB (-4.7%) | 8.6% (666 -> 608 MiB) | 19.2 ; 19.2 |
| `vp9` | 39 MiB | 59 MiB | 83 MiB | 131 MiB | 160 MiB | 131 MiB (-0.1%) | 168 MiB (-4.9%) | 9.1% (641 -> 582 MiB) | 19.3 ; 19.5 |

- **P2 confirmed (3/3)**: parts sum within 5% (always slightly overestimating by 2.2% to 4.9%). x264 accounts for roughly **120 MiB** out of 160 to 176 MiB at setting `D`.
- **P3 & P4 confirmed (3/3)**: packing 4 encodes into one FFmpeg process saves **8.1% to 9.1%** (**19.0 to 19.5 MiB** per extra encode), but was **not deployed** because one bad input can crash the whole batch and FFmpeg receives all inputs at launch. Simply setting decoder `-threads 1` instead of 2 already saves **8 MiB** (H.264), **20 MiB** (VP9), and **32 MiB** (AV1) with zero blast radius.
- **P1 rejected (AV1 anomaly)**: linear per-thread scaling predicts H.264 (`-6.2%`) and VP9 (`-0.1%`), but fails on AV1 (`+23.9%`: RAM barely moves between 2 threads at 87 MiB and 4 threads at 88 MiB, then jumps to 110 MiB at 8 threads). Root cause remains open.

*(Side study 002, 40 runs, investigated Playwright MCP memory in the same lab context: at 3 sessions, `npx`-launched servers consumed 774.9 MiB private RAM vs 268.3 MiB direct launch (-65%), 174.8 MiB trimmed direct (-77%), and **129.1 MiB** on one shared HTTP server (**-83%**), proving memory was duplicated runtime rather than browser pages.)*

### 3.3 Why Rewriting x264 in Rust or Assembly Cannot Solve RAM (Study 011: 2/2 Games)

To test the recurring claim that rewriting x264 in assembly or Rust would unlock big RAM or CPU savings, Study 011 profiled x264 on AMD EPYC (`ibx-w5`) across both `CSGO` and `WITCHER3`, then recompiled with `--disable-asm`:

| Hypothesis | `CSGO` (AMD EPYC 9V45) | `WITCHER3` (AMD EPYC) | Verdict (2/2) |
|---|---|---|---|
| H1: >= 50% runtime in hand-written ASM | `63.4%` (`prod`) / `64.0%` (`D`) | `64.2%` (`prod`) / `65.9%` (`D`) | **Confirmed** |
| H2a: No-ASM multiplies CPU by >= 3x | **4.68x** | **4.63x** | **Confirmed** |
| H2b: No-ASM produces bit-exact bitstream | different | different (cause open) | **Rejected** |
| H2c: No-ASM RAM within +/-2% | `-2.5%` | `-2.9%` | **Rejected** (barely) |
| H3: No single C function > 15% | `7.9%` to `8.2%` (`x264_8_me_search_ref`) | `7.4%` to `9.0%` (`x264_8_me_search_ref`) | **Confirmed** |
| C1: Chroma fidelity (`D` vs `prod`) | Cb `+0.69 dB`, Cr `+0.49 dB` (Y `+0.65`) | Cb `+0.43 dB`, Cr `+0.33 dB` (Y `+0.22`) | **Confirmed** |

Top C functions under setting `D` (`CSGO` / `WITCHER3`): `x264_8_me_search_ref` (7.9% / 7.4%), `refine_subpel` (6.8% / 6.0%), `slicetype_mb_cost` (1.7% / 1.4%), `x264_8_macroblock_cache_load_progressive` (1.5% / 1.2%), `macroblock_size_cabac` (1.3% / 1.2%), `x264_8_macroblock_analyse` (1.0% / n/a), `mb_analyse_intra` (n/a / 1.1%). Note that `_asm` CABAC symbols initially misclassified as C (0.9 to 1.0 pt) were reclassified by `show.py`.

Takeaway: **63.4% to 65.9% of x264 is already hand-written assembly.** Making the single heaviest C function literally free would cap CPU gains at ~8% to 9%, and disabling ASM altogether moves RAM by less than 3%. (As an external reference point, Prossimo's Rust port `rav1d` of `dav1d` is roughly 5% slower than the C/ASM original.) Memory is governed by **buffer lifetime and representation**, not implementation language.

### 3.4 Why Generic Lossless FFmpeg Codecs Fail for Waiting Frames (Study 014)

If buffer lifetime dominates RAM, the natural next idea is compressing waiting lookahead frames using off-the-shelf lossless FFmpeg codecs (`utvideo`, `ffvhuff`, `magicyuv`, `ffv1`, 1 thread, 3 real 5 s / 300-frame 720p60 clips, 3 reps on `ibx-w5`; reference x264 `D` CPU time: `cx_ZVFS` 6.76 s, `ka_DVcc` 6.37 s, `na_Ns5v` 7.67 s):

| Codec | Clip | Compression Ratio | Computed Pipeline RAM Saved | Extra CPU (% of x264) |
|---|---|---|---|---|
| `utvideo` | `cx_ZVFS` / `ka_DVcc` / `na_Ns5v` | 3.43 / 3.06 / 3.55 | 14.2% / 13.7% / 14.4% | **+16.8% / +18.7% / +14.4%** |
| `ffvhuff` | `cx_ZVFS` / `ka_DVcc` / `na_Ns5v` | 2.93 / 2.70 / 3.00 | 13.5% / 13.0% / 13.6% | **+18.6% / +21.0% / +15.9%** |
| `magicyuv` | `cx_ZVFS` / `ka_DVcc` / `na_Ns5v` | 3.36 / 3.04 / 3.46 | 14.1% / 13.6% / 14.3% | **+19.9% / +21.2% / +17.4%** |
| `ffv1` | `cx_ZVFS` / `ka_DVcc` / `na_Ns5v` | 6.29 / 5.13 / 6.64 | 16.3% / 15.8% / 16.4% | **+106.5% / +124.3% / +88.4%** |

- **H1 confirmed** (>= 10% pipeline RAM saved): 13.0% to 16.4%.
- **H2 rejected** (<= +5% x264 CPU): even the fastest codec (`utvideo`) costs **+14.4% to +18.7%** CPU (nearly 3x the budget), and `ffv1` explodes to **+88.4% to +124.3%**.

Two root causes explain the failure: (1) generic codecs spend most of their CPU in **entropy coding** (Huffman or range coding), and (2) external compression leaves x264's four half-pel **`lowres[0..3]` planes (1.24 MiB/frame)** completely untouched. Study 016 solves both simultaneously inside x264 itself.

---

## 4. `x264-nova` v5.1 Architecture: `SLIM1..5`, Zen 5 AVX-512 `BP16-FOR`, LRU Cache, and the FMA Root Cause

![x264-nova SLIM5 Zen 5 AVX-512 vs SLIM4 vs stock x264 RAM and CPU scaling](figures/fig1_slim_ram_cpu_scaling.png)
*Figure 1: Study 021 (180 encodes on 6 real IRL streams): (a) Peak memory (MaxRSS) vs `rc-lookahead` depth (20, 40, 60, 100), showing `SLIM5` at `la=40` (`93.1 MiB`) sitting well below stock `la=20` (`108.0 MiB`), and cutting RAM by 55.9% at `la=100` (`359.9 -> 158.6 MiB`). (b) Median CPU overhead vs stock x264, where Zen 5 AVX-512 `BP16-FOR` (`SLIM5`) cuts `SLIM4`'s overhead almost in half (`+6.4% -> +3.9%` at `la=20`, `+6.1% -> +3.4%` at `la=40`).*

`x264-nova` ([nova/nova.h](nova/nova.h), [nova/build_nova.py](nova/build_nova.py), [nova/README.md](nova/README.md)) is a set of surgical C/SIMD patches applied cleanly on top of vanilla `x264`. **Every extension defaults to off** (bit-exact stock x264 behavior) and is toggled via environment variables without modifying H.264 SPS/PPS headers by a single byte.

### 4.1 Complete Environment Variable Reference

| Variable | Values | Mechanism | Bitstream / Header Identity |
|---|---|---|---|
| `X264_NOVA_SLIM` | `1` (`P2_32` AVX2), `2` (`P2_16` SSE4.1), `3` (`P2_16` + LRU), `4` (`BP16` 9-width + LRU), `5` (`BP16-FOR` AVX-512 hybrid + LRU) | Lossless pure-SIMD packing of waiting `fenc` frames + LRU cache of `lowres[1..3]` + VBV-bounded `out.i_bitstream`/`nal_buffer` + upper-triangle `lowres_costs` + `cap`-reused pack buffers (zero `mmap/munmap`) | **100% bit-exact** (`md5 == stock`, v5.1) |
| `X264_NOVA_LR_SLOTS` | `4..32` | LRU cache slot count for `lowres[1..3]` (defaults: `8` for `la <= 24`, `10` for `la <= 64`, `12` otherwise) | **100% bit-exact** |
| `X264_NOVA_DUP` | `1` | 128-bit AVX2 content hash (~0.04 ms for 720p) exact-duplicate fast-path (30 -> 60 fps), gated on coding-order L0 check `fref[0][ri]->i_frame == fenc->i_frame - 1` | SPS/PPS identical |
| `X264_NOVA_QPADAPT` | `1` | Per-slice `deblock=-1:-1` and `psy-rd=0.5:0.0` (explicitly updating and restoring cached `h->mb.i_psy_rd`) when `i_global_qp >= 25` | SPS/PPS identical |
| `X264_NOVA_ADAPTME` | `1` (`hex/24`), `2` (`umh/24`) | Per-slice adaptive motion search driven by `lowres_mvs` and `i_cost_est` on high-motion IRL frames | SPS/PPS identical |
| `X264_NOVA_VBVGUARD` | `1` | Per-slice VBV-starvation and QP-spike guard (slice deblock + ref RD boost + softened `psy-rd`) | SPS/PPS identical |
| `X264_NOVA_STATS` | `1` | Prints `lr_hits`, `lr_misses`, `slots`, `adaptme_hits`, `vbvguard_hits` to `stderr` | No effect |

### 4.2 Lossless Pure-SIMD Frame Packing (`P2_32`, `P2_16`, `BP16`, `BP16-FOR`)

All four codecs eliminate entropy coding entirely and operate on vertical row-to-row differences mapped through zigzag encoding (`vz = (vd << 1) ^ (vd >> 7)` in 8-bit lanes), because neighboring video rows exhibit strong vertical correlation with near-zero residuals in flat or smooth regions:

- **`SLIM=1` (`P2_32`, AVX2)**: 32-pixel blocks, 2-bit header code per block (`0` = zero bytes, `1` = 2-bit packed / 8 B, `2` = 4-bit packed / 16 B, `3` = raw 32 B).
- **`SLIM=2` / `SLIM=3` (`P2_16`, SSE4.1)**: 16-pixel blocks with the same 4 widths (`0, 4, 8, 16 B`), giving finer granularity and ~2.5 to 2.9x compression ratio.
- **`SLIM=4` (`BP16`, SSE4.1)**: 16-pixel blocks with 4-bit header codes covering **9 bit-widths (`0..8` bits)** using bitplane decomposition (`0, 2, 4, 6, 8, 10, 12, 14, 16 B`). Gains ~20% better ratio on noisy or high-texture footage (`DOTA2`, `WITCHER3`).
- **`SLIM=5` (`BP16-FOR`, Zen 5 AVX-512 `F+BW+VL`)**: processes **4x16 pixels (64 B)** per iteration in a single 512-bit ZMM register, choosing per 16-pixel sub-block between vertical-delta zigzag bitplanes **and** Frame-of-Reference (FOR) unsigned offsets from the block minimum `min_k` (`vfor = vp - vmin`), with a **4-bit header code (`0..15`)**:

| 4-Bit Header Code | Encoding Mode (per 16-pixel sub-block) | Payload Size (Bytes) | Selection Rule in `nova/nova.h` |
|---|---|---|---|
| `0` | Vertical delta, all zero | `0` | Fast-path skips entire 64-byte group if `hdr16 == 0` |
| `1..7` | Vertical delta zigzag, `b = code` bitplanes | `2 * b` (`2..14`) | Selected when `!(bf < bv && bf <= 6)` and `bv <= 7` |
| `8` | Raw verbatim row bytes (`row + x + k*16`) | `16` | Selected when `bv == 8` and `!(bf < 8 && bf <= 6)` |
| `9..15` | **Frame-of-Reference (FOR)**: 1-byte `base = min` + `(code - 9)` unsigned bitplanes | `1 + 2 * (code - 9)` (`1..13`) | Selected when `bf < bv && bf <= 6` (`bf` = bitlen of `max - min`) |

Bitplane transposition uses 7 parallel `_mm512_movepi8_mask` calls packed via `unpacklo/hi` into 4x `__m128i` outputs; decompression reverses the transpose and reconstructs `vd` via masked adds (`c1, c2, c4, c8, c16, c32`) plus a single branchless base-vs-top-row blend (`_mm512_mask_mov_epi8(vt, for_mask, vb)`).

Per-slot buffer reuse (`nova_packed_frame_t` tracking `cap`) eliminated ~300 `mmap/munmap` syscalls per clip and cut `SLIM3` CPU overhead from `+8.8%` down to `+1.6%` to `+4.3%`.

### 4.3 Half-Pel `lowres[1..3]` LRU Cache Mechanics

Only `lowres[0]` is kept permanently allocated per waiting frame (`~0.31 MiB`). The three interpolated half-pel planes `lowres[1..3]` (`~0.93 MiB/frame`) live inside a tiny fixed pool of `8` (`la <= 24`), `10` (`la <= 64`), or `12` (`la > 64`) LRU slots:

- On frame init (`x264_nova_lr_acquire_init`), the frame claims a slot and updates its monotonic tick.
- Before slicetype cost routines inspect a reference (`x264_nova_lr_ensure`), a cache hit simply bumps the tick (`lr_hits++`).
- On a rare miss (`lr_misses++`), it evicts the oldest slot (never evicting `fenc` itself via the `exclude` parameter), decompresses luma plane 0 into `h->nova_stage_plane[0]`, mirrors the 1-px edge border, and runs `h->mc.frame_init_lowres_core` to regenerate `lowres[1..3]` bit-exactly.
- When `i_reference_count == 0`, the frame releases its LRU slot immediately.

Measured LRU hit rates are **96.9%** at `la=20`, **94.8% to 95.1%** at `la=40`, **93.3% to 94.1%** at `la=60`, and **90.5% to 92.1%** at `la=100`.

### 4.4 Study 016 Full Results: `SLIM2`, `SLIM3`, `SLIM4` (192 Encodes, 132/132 Bit-Exact)

Run on 3 real production clips (`cx_ZVFS`, `na_Ns5v`, `ka_DVcc`) and 3 demanding games (`WITCHER3`, `CSGO`, `DOTA2`), 3 randomized blocks for `la = 20, 40, 60`, plus 1 run each for `SLIM2` ablation and `la = 100` scaling.

| `rc-lookahead` | Mode | MaxRSS (MiB) | RAM vs `stock` [95% CI] | CPU vs `stock` [95% CI] | LRU Hit Rate | Bit-Exact MD5 |
|---|---|---|---|---|---|---|
| 20 | `stock` | 107.7 | 0.0% | 0.0% | n/a | ref |
| 20 | `SLIM2` (pack only) | 83.2 | -22.8% [-26.5 ; -17.1] | +4.8% [+3.5 ; +9.0] | n/a | 6/6 |
| 20 | **`SLIM3` (`P2_16` + LRU)** | **70.3** | **-34.7%** [-38.2 ; -28.9] | **+4.3%** [+3.5 ; +5.0] | 96.9% | **18/18** |
| 20 | `SLIM4` (`BP16` + LRU) | 68.3 | **-36.6%** [-39.2 ; -32.3] | +6.7% [+6.5 ; +8.6] | 96.9% | 18/18 |
| 40 | `stock` | 171.3 | 0.0% | 0.0% | n/a | ref |
| 40 | `SLIM3` | 96.4 | -43.7% [-48.0 ; -37.4] | +4.8% [+1.3 ; +5.3] | 95.1% | 18/18 |
| 40 | **`SLIM4`** | **92.6** | **-45.9%** [-49.2 ; -41.0] | +7.0% [+6.3 ; +9.9] | 95.1% | **18/18** |
| 60 | `stock` | 234.8 | 0.0% | 0.0% | n/a | ref |
| 60 | `SLIM2` (pack only) | 168.2 | -28.5% [-33.1 ; -21.6] | +4.2% [+3.3 ; +7.1] | n/a | 6/6 |
| 60 | `SLIM3` | 120.0 | -49.0% [-53.4 ; -42.0] | +5.2% [+4.2 ; +7.4] | 94.1% | 18/18 |
| 60 | **`SLIM4`** | **114.9** | **-51.1%** [-54.7 ; -45.9] | +7.7% [+6.9 ; +10.2] | 94.1% | **18/18** |
| 100 | `stock` | 360.8 | 0.0% | 0.0% | n/a | ref |
| 100 | `SLIM3` | 168.4 | -53.3% [-58.4 ; -46.0] | +3.9% [+2.8 ; +5.4] | 92.1% | 6/6 |
| 100 | **`SLIM4`** | **160.2** | **-55.6%** [-59.7 ; -50.2] | +8.6% [+7.0 ; +9.4] | 92.1% | **6/6** |

Per-clip breakdown (Study 016):

| Clip | `stock la=20` | `SLIM3 la=20` (RAM / CPU) | `SLIM4 la=20` (RAM / CPU) | `SLIM4 la=40` (vs `stock la=20`) | `SLIM4 la=60` (vs `stock la=60`) |
|---|---|---|---|---|---|
| `CSGO` | 107.8 MiB | 63.5 (-41.1% / +5.2%) | 62.9 (-41.6% / +10.2%) | 82.0 (-23.9%) | 99.4 (-57.6%) |
| `DOTA2` | 107.7 MiB | 77.4 (-28.1% / +3.3%) | 73.7 (-31.5% / +6.7%) | 102.1 (-5.1%) | 128.6 (-45.3%) |
| `WITCHER3` | 107.9 MiB | 75.7 (-29.8% / +4.6%) | 72.3 (-33.0% / +7.0%) | 100.1 (-7.2%) | 126.0 (-46.5%) |
| `cx_ZVFS` | 107.8 MiB | 70.0 (-35.1% / +3.7%) | 68.2 (-36.7% / +6.5%) | 92.3 (-14.4%) | 114.2 (-51.3%) |
| `ka_DVcc` | 107.2 MiB | 69.4 (-35.3% / +4.0%) | 67.8 (-36.8% / +6.6%) | 91.2 (-15.0%) | 112.3 (-51.8%) |
| `na_Ns5v` | 107.6 MiB | 70.6 (-34.4% / +4.8%) | 68.4 (-36.5% / +6.6%) | 92.8 (-13.8%) | 115.6 (-51.0%) |

Ablation at `la=60` cleanly separates the two mechanisms: SIMD full-res packing alone (`SLIM2`) saves **-28.5%** (`234.8 -> 168.2 MiB`, `+4.2%` CPU); adding the 10-slot `lowres[1..3]` LRU cache (`SLIM3`) saves an additional **-20.5%** (`168.2 -> 120.0 MiB`) for just **+1.0%** extra CPU; expanding from 4 widths to 9 widths (`SLIM4`) cuts another 5 to 10 MiB on high-entropy scenes (`DOTA2`, `WITCHER3`). All **4/4** preregistered hypotheses confirmed.

### 4.5 Study 021 Full Results: Zen 5 AVX-512 `SLIM5` (`BP16-FOR`) and the GCC FMA Discovery (180 Encodes)

Executed across the 6 real IRL clips from Study 020 (`la = 20, 40, 60` x 3 randomized reps + `la = 100` scaling):

| `la` | Mode | MaxRSS (MiB) | RAM vs `stock` [95% CI] | CPU vs `stock` [95% CI] | LRU Hit Rate |
|---|---|---|---|---|---|
| 20 | `stock` | 108.0 | 0.0% | 0.0% | n/a |
| 20 | `SLIM4` (SSE4.1/AVX2) | 69.2 | -35.8% [-39.6 ; -34.0] | +6.4% [+4.7 ; +9.5] | 96.2% |
| 20 | **`SLIM5` (AVX-512 FOR)** | **68.9** | **-36.2%** [-39.9 ; -34.3] | **+3.9%** [+3.5 ; +5.7] | 96.2% |
| 40 | `stock` | 171.4 | 0.0% | 0.0% | n/a |
| 40 | `SLIM4` | 93.8 | -45.4% [-49.8 ; -42.9] | +6.1% [+5.3 ; +9.0] | 94.8% |
| 40 | **`SLIM5`** | **93.1** | **-45.8%** [-49.8 ; -43.5] | **+3.4%** [+2.2 ; +4.5] | 94.8% |
| 60 | `stock` | 234.6 | 0.0% | 0.0% | n/a |
| 60 | `SLIM4` | 115.2 | -50.9% [-55.2 ; -48.1] | +7.1% [+5.8 ; +8.3] | 93.3% |
| 60 | **`SLIM5`** | **114.5** | **-51.2%** [-55.4 ; -48.5] | **+4.0%** [+2.7 ; +5.3] | 93.3% |
| 100 | `stock` | 359.9 | 0.0% | 0.0% | n/a |
| 100 | `SLIM4` | 160.1 | -55.5% [-60.1 ; -52.2] | +7.5% [+4.7 ; +9.1] | 90.5% |
| 100 | **`SLIM5`** | **158.6** | **-55.9%** [-60.4 ; -52.8] | **+4.1%** [+2.2 ; +5.1] | 90.5% |

Per-clip IRL breakdown (Study 021):

| Clip | `stock la=20` | `SLIM4 la=20` (RAM / CPU) | `SLIM5 la=20` (RAM / CPU) | `SLIM5 la=40` (vs `stock la=20`) | `SLIM4 -> SLIM5 la=60` |
|---|---|---|---|---|---|
| `irl_01_motion60` | 107.8 MiB | 65.8 (-39.0% / +3.7%) | **65.5 (-39.3% / +3.2%)** | **87.1 (-19.3%)** | 106.7 -> 106.3 MiB (-54.6%) |
| `irl_02_walk60` | 108.2 MiB | 71.4 (-34.0% / +7.7%) | **71.1 (-34.3% / +4.1%)** | **96.0 (-11.3%)** | 119.2 -> 118.5 MiB (-49.5%) |
| `irl_03_night60` | 108.2 MiB | 64.7 (-40.2% / +6.4%) | **64.5 (-40.4% / +3.8%)** | **84.6 (-21.9%)** | 103.4 -> 102.8 MiB (-56.3%) |
| `irl_04_detail60` | 107.5 MiB | 71.1 (-33.9% / +11.3%) | **70.6 (-34.3% / +5.8%)** | **97.2 (-9.7%)** | 122.1 -> 121.2 MiB (-48.3%) |
| `irl_05_walk30` | 108.5 MiB | 71.5 (-34.1% / +6.5%) | **70.8 (-34.8% / +5.6%)** | **96.8 (-10.8%)** | 121.9 -> 120.5 MiB (-48.8%) |
| `irl_06_street30` | 107.7 MiB | 67.4 (-37.4% / +5.8%) | **67.1 (-37.7% / +3.8%)** | **90.3 (-16.2%)** | 111.3 -> 110.4 MiB (-52.9%) |

Notice `irl_03_night60` holds `la=60` inside **`102.8 MiB`**, less than stock x264 uses at `la=20` (`108.2 MiB`).

**Preregistered verdicts (v5.0 raw session)**: H3 confirmed (6/6, median `-51.2%` at `la=60`); H4 confirmed (`SLIM5 la=40` < `stock la=20` on 6/6, `-9.7%` to `-21.9%`); H2 missed its `+3.5%` threshold by 0.4 pt at `la=20` (`+3.9%`, though `SLIM5` beats `SLIM4` on **6/6** clips and hits `+3.4%` at `la=40`); **H1 rejected on v5.0 (`46/60` bit-exact)**, which uncovered a subtle compiler bug:

> **Root cause caught by the `SLIM=0` control.** All 14/60 mismatches (`irl_01_motion60` at every `la`, and `irl_05_walk30` at `la >= 60`) produced identical MD5s between `SLIM4` and `SLIM5` (`60/60`), **and even with `X264_NOVA_SLIM=0`** (all nova code disabled: `f9a01ae2f3` vs `stock` `358a8f12ba`, a `0.01 QP` divergence starting at frame 221 of `irl_01_motion60`). Passing `-mavx512f` globally in `--extra-cflags` silently enabled FMA instructions (`vfmadd213sd`) under GCC `-O3 -ffast-math`, contracting scalar `a * b + c` operations inside `encoder/ratecontrol.c` and shifting rounding by 1 ULP relative to stock x264.

**Fix in `x264-nova` v5.1**:
1. Scope AVX-512 strictly to the integer `SLIM5` functions in [nova/nova.h](nova/nova.h) using `__attribute__((target("avx512f,avx512bw,avx512vl")))`.
2. Compile the rest of x264 with `--extra-cflags=-O3 -mavx2 -ffp-contract=off` (which also keeps the binary portable on AVX2-only CPUs when `SLIM <= 4`).

Post-fix v5.1 MD5 verification on every single previously diverging case:

| Case | `x264-nova` v5.1 `SLIM5` MD5 | Stock `x264` MD5 | Match |
|---|---|---|---|
| `irl_01_motion60 la=20` | `358a8f12ba443eaeeea09923b084de54` | `358a8f12ba443eaeeea09923b084de54` | Exact |
| `irl_01_motion60 la=40` | `008475e0aab5a412ac28cf72da4fa7a6` | `008475e0aab5a412ac28cf72da4fa7a6` | Exact |
| `irl_01_motion60 la=60` | `d6173ccb5788a8ac20e1a0048272f35a` | `d6173ccb5788a8ac20e1a0048272f35a` | Exact |
| `irl_01_motion60 la=100` | `db02a569f81260688837a1d9e6ef1ada` | `db02a569f81260688837a1d9e6ef1ada` | Exact |
| `irl_05_walk30 la=60` | `2e7cf8d5b2d154be196ea9398bfdffbc` | `2e7cf8d5b2d154be196ea9398bfdffbc` | Exact |

The original v5.0 H1 rejection stays intact in `studies/021-avx512-slim/raw.jsonl` per [PROTOCOLE.md](PROTOCOLE.md).

### 4.6 Per-Slice Adaptation Without Header Changes (`QPADAPT`, `ADAPTME`, `VBVGUARD`)

All three extensions mutate slice-local state inside `x264`, execute `slices_write`, and restore `h->param`, `h->mb.i_psy_rd`, `h->mb.i_me_method`, `h->mb.i_subpel_refine`, and `mbcmp_init(h)` immediately afterward, keeping SPS/PPS 100% byte-identical:

- **`QPADAPT`**: on VBV-stressed frames (`i_global_qp >= 25`), switches to `deblock=-1:-1` and `psy-rd=0.5:0.0` (updating cached `h->mb.i_psy_rd`, which vanilla x264 only populates once in `x264_encoder_open`).
- **`ADAPTME`**: reads `lowres_mvs` and `i_cost_est` from lookahead to switch high-motion IRL frames from `me=dia` (1-pixel radius) to `hex/24` (`=1`) or `umh/24` (`=2`), avoiding blind motion search on walking/driving camera pans.
- **`VBVGUARD`**: guards against VBV starvation and QP spikes via slice-level deblock adjustment, reference RD boost, and softened `psy-rd`.

*(Note: `psy-trellis > 0` is intentionally never touched because it alters `i_chroma_qp_offset` inside the PPS and breaks stream-splicing header identity.)*

---

## 5. The Hypervisor Steal Amplification Law on Shared VMs (Study 015)

![Hypervisor steal amplification law on shared 4-vCPU VM](figures/fig2_hypervisor_steal_law.png)
*Figure 2: Study 015 (88 runs on `ibx-w5`, 4-vCPU rented VM): (a) Hypervisor CPU `steal` drops from `59.1%` (`auto/auto`) down to `7.5%` (`1/1`). (b) Relative changes vs `auto/auto`: forcing `1/1` beats `auto/auto` on wall duration (`-4.2%`, flipping preregistered H4), CPU (`-13.3%`), and MaxRSS (`-27.5%`) simultaneously on 4/4 clips.*

Standard advice says single-threaded encoding is always slower in wall-clock time (e.g., `+146.6%` slower on an idle 24-thread desktop in Study 006). Study 015 tested that assumption on a rented 4-vCPU shared VM (`ibx-w5`, 8 GiB RAM, commit `103e948`), running **72 randomized single encodes** (4 real clips x 6 conditions x 3 reps) and **16 machine-throughput runs**.

### Part 1: Single Encode (Medians Across 4 Clips vs `auto/auto`)

| Condition (decoder / x264) | Wall Duration | CPU Time | MaxRSS | Hypervisor `steal` | `dVMAF NEG` (min..max) |
|---|---|---|---|---|---|
| `auto/auto` (current VM prod) | +0.0% | +0.0% | +0.0% | **59.1%** | +0.000..+0.000 |
| `1/auto` | -1.8% | -1.5% | -9.2% | 59.1% | +0.000..+0.000 |
| `1/4` | -0.8% | -3.4% | -15.9% | 40.2% | -0.004..+0.000 |
| `1/3` | +0.9% | -3.6% | -19.6% | 35.0% | -0.003..+0.000 |
| `1/2` | -1.1% | -7.4% | -23.7% | 25.9% | -0.003..-0.001 |
| **`1/1`** | **-4.2%** | **-13.3%** | **-27.5%** | **7.5%** | **-0.004..-0.001** |

Per-clip detail (`1/1` vs `auto/auto`):

| Clip | `auto/auto` (wall / CPU / RAM / `steal`) | `1/1` (wall / CPU / RAM / `steal`) | `dVMAF NEG` |
|---|---|---|---|
| `cx_ZVFS` | 34.10 s / 36.45 s / 315.6 MiB / 60.2% | 32.63 s (**-4.3%**) / 32.29 s (**-11.4%**) / 222.8 MiB (**-29.4%**) / **9.8%** | -0.003 |
| `ka_DVcc` | 29.70 s / 32.68 s / 269.4 MiB / 58.1% | 28.57 s (**-3.8%**) / 27.97 s (**-14.4%**) / 198.3 MiB (**-26.4%**) / **3.7%** | -0.004 |
| `na_Ns5v` | 36.17 s / 39.68 s / 301.8 MiB / 59.7% | 34.72 s (**-4.0%**) / 34.18 s (**-13.9%**) / 215.8 MiB (**-28.5%**) / **5.2%** | -0.001 |
| `na_xquf` | 29.22 s / 31.16 s / 304.1 MiB / 58.5% | 27.69 s (**-5.2%**) / 27.19 s (**-12.7%**) / 223.4 MiB (**-26.6%**) / **10.6%** | -0.001 |

### Part 2: Machine Throughput (Video Seconds Produced per Wall Second)

| Mode | Video Throughput (s/s) | vs `1 x auto/auto` | Total RAM (MiB) | `steal` |
|---|---|---|---|---|
| `1 x auto/auto` | 0.576 | +0.0% | 309 | 58.8% |
| `2 x auto/auto` | 0.570 | +0.1% | 614 | 72.5% |
| `2 x 1/2` | 0.570 | -0.2% | 462 | 58.4% |
| `4 x 1/1` | 0.591 | +3.2% | 875 | 74.6% |

### Why It Happens

The host throttles the VM to roughly **1 sustained physical core equivalent**. With `auto/auto` (6 x264 threads + multi-threaded decoder), all 4 vCPUs demand execution time simultaneously; the hypervisor preempts them relentlessly (**59.1% steal**), while x264 pays +13.3% synchronization overhead and +27.5% RAM for thread buffers and `sync-lookahead`. With `1/1`, only one vCPU stays runnable: steal collapses to **7.5%**, overhead vanishes, and **4/4 clips finish faster in wall time**. Stacking `4 x 1/1` hits the same physical host cap (`steal = 74.6%`), yielding only +3.2% throughput for 2.83x the RAM (`875 MiB`).

Verdicts: **H1** (RAM <= -20%, 4/4) confirmed; **H2** (CPU <= -5%, 4/4) confirmed; **H3** (`dNEG >= -0.05`, 4/4) confirmed; **H4** (wall >= +100%) **rejected / flipped** (-3.8% to -5.2% faster); **H5** (`4 x 1/1` >= +5% throughput) **rejected** (+3.2%). Recommended VM rule: `-threads 1`, `threads=1`, **1 encode at a time**.

---

## 6. Preprocessing (`zscale`), Coding-Order `DUP` v2, and Parallel Scaling (`N = 1, 2, 4`)

![Preprocessing CPU savings in Study 017 and parallel scaling in Study 018](figures/fig9_parallel_scaling_and_zscale.png)
*Figure 9: (a) Study 017 preprocessing and fast-path CPU savings: `zscale=filter=lanczos` cuts total pipeline CPU by `-11.0%` on 5/5 real 1080p streams, while coding-order `NOVA_DUP` v2 (v4.2) cuts `-15.2%` to `-21.3%` CPU on 4/4 30->60 fps streams without v1's regression. (b) Study 018 parallel throughput (`N = 1, 4`), hitting `+16.5%` on `na_Ns5v`. (c) Study 018 total peak RAM at `N = 1, 4`, showing `4 x NOVA-20` at `282.8 MiB` (`-34.5%`) and `4 x NOVA-40` at `385.5 MiB` (`-10.7%`).*

### 6.1 Study 017 Part A: `zscale=filter=lanczos` (`libzimg`) vs `scale=flags=lanczos` (`swscale`)

Evaluated non-circularly across 5 real 1080p streams (3 reps each) against the lossless 1080p master using an identical neutral `zscale=1920:1080:filter=spline36` upscale on both 720p outputs:

| Clip | CPU % | RAM % | Bitrate % | `dNEG` | `dS2` | `dXPSNR` | SPS/PPS |
|---|---|---|---|---|---|---|---|
| `cx_ZVFS` | -9.2% | -0.9% | +0.2% | +0.046 | -0.001 | +0.016 | OK |
| `na_IpEW` | -14.5% | -1.0% | -0.1% | -0.014 | +0.103 | +0.005 | OK |
| `na_KbhS` | -13.0% | -0.9% | -0.2% | -0.000 | +0.068 | +0.003 | OK |
| `na_Ns5v` (*) | -10.7% | -1.2% | +0.3% | -0.007 | +0.056 | -0.002 | OK |
| `na_xquf` | -11.0% | -1.0% | -0.1% | +0.015 | +0.073 | +0.007 | OK |
| **Median** | **-11.0% [-14.5 ; -9.2]** | **-1.0%** | **-0.1%** | **0.000** | **+0.068** | **+0.005** | **5/5** |

*(*) Transparent note: on `na_Ns5v`, an initial MKV container PTS offset shifted alignment by 1 frame identically for both conditions (`scale` `10.075` vs `zscale` `10.068`). Across the 4 cleanly aligned clips, quality medians are virtually identical (`dNEG = +0.007`, `dS2 = +0.070`, `dXPSNR = +0.006`).* **H1 & H2 confirmed; `zscale` retained.**

### 6.2 Study 017 Part B: Why `NOVA_DUP` v1 Failed and How the 3-Line Coding-Order Fix Saved It

#### B1: Rejected `NOVA_DUP` v1 (Display-Order Check Only) on 30 -> 60 fps Streams

| Clip | CPU % | RAM % | Bitrate % | `dNEG` | `dNEG p5` | `dS2` | `dS2 p5` | `dXPSNR` | `dCAMBI` | SPS/PPS |
|---|---|---|---|---|---|---|---|---|---|---|
| `cx_XAV9` | -24.0% | -0.3% | +2.6% | **-0.470** | -1.547 | -0.828 | -2.911 | -0.550 | -0.139 | OK |
| `ka_c564` | -27.3% | +0.3% | **+28.5%** | **-1.300** | -2.270 | -2.508 | -2.961 | -1.080 | -0.077 | OK |
| `na_KbhS` | -22.5% | -0.1% | +1.9% | **-0.320** | -1.245 | -0.472 | -2.843 | -0.216 | -0.015 | OK |
| `na_Ns5v` | -18.4% | -0.1% | -2.8% | -0.032 | -0.026 | -0.001 | +0.000 | -0.084 | -0.021 | OK |
| **Median** | **-23.2% [-27.3 ; -18.4]** | -0.1% | +2.3% | **-0.395** | -1.396 | -0.650 | -2.877 | -0.383 | -0.049 | 4/4 |

#### B2: Native 60 fps Safety Controls (H4 Confirmed: Zero Quality Damage)

| Clip | CPU % | RAM % | Bitrate % | `dNEG` | `dS2` | `dXPSNR` | SPS/PPS |
|---|---|---|---|---|---|---|---|
| `CSGO` / `WITCHER3` / `cx_ZVFS` / `ka_DVcc` | +6.0% / +1.8% / +1.0% / +0.3% | 0.0% / +0.2% / 0.0% / -0.2% | 0.0% (4/4) | +0.000 (4/4) | +0.000 (4/4) | +0.000 (4/4) | 4/4 OK |
| **Median** | **+1.4% [+0.3 ; +6.0]** | **0.0%** | **0.0%** | **+0.000** | **+0.000** | **+0.000** | **4/4** |

**Root cause (display order vs coding order)**: the AVX2 content hash compares frame `t` against `t-1` in **display order**. With `bframes=3`, when a duplicated frame `t` is coded as a **reference P-frame**, its L0 reference (`fref[0][0]`) in **coding order** is not `t-1` (an uncoded B-frame), it is `t-3` or `t-4` (the previous P-frame from a different instant). Skipping inter/trellis search on that P-frame poisons the motion compensation of the entire B-frame mini-GOP referencing it (`ka_c564`: `-1.300 NEG`, `+28.5%` bitrate!).

#### Addendum: v4.2 Coding-Order Fix (1 Rep, Outside H3 Tally, Later Confirmed in Study 018)

Restricting the fast-path to frames whose exact predecessor `t-1` actually exists in `h->fref[0]` (`fref[0][i]->i_frame == fenc->i_frame - 1`) completely eliminates the regression:

| Clip | CPU % | Bitrate % | `dNEG` | `dS2` |
|---|---|---|---|---|
| `ka_c564` | **-15.9%** | -0.8% (was +28.5%) | **-0.002** (was -1.300) | -0.029 |
| `cx_XAV9` | **-15.2%** | -4.0% (was +2.6%) | **-0.027** (was -0.470) | +0.003 |
| `na_KbhS` | **-21.3%** | -1.4% | **-0.007** | +0.004 |
| `na_Ns5v` | **-20.9%** | -2.9% | **-0.017** | +0.000 |

### 6.3 Parallel Scaling: Study 009 (Stock `D`) and Study 018 (`x264-nova`)

In **Study 009** (10 games across 4 CPU models, homogeneous load):

| Encodes / CPU | Config | Total Throughput vs `prod_old` | Total RAM vs `prod_old` | CPU vs `prod_old` |
|---|---|---|---|---|
| `0.5` | `D_t1_la20_aq08` | **-4.30%** [-5.78 ; -2.85] | -11.55% [-12.34 ; -10.77] | -10.18% |
| `0.5` | `B_t2_la20_aq08` | +1.43% [+0.08 ; +2.21] | -5.97% | -4.12% |
| `1.0` | `D_t1_la20_aq08` | **+3.96%** [+2.67 ; +5.09] | -11.13% | -4.17% |
| `2.0` | `D_t1_la20_aq08` | **+3.61%** [+2.51 ; +4.61] | **-10.68%** [-11.87 ; -10.06] | -3.48% |
| `2.0` | `B_t2_la20_aq08` | +2.04% [+1.13 ; +2.82] | -5.30% | -1.93% |

*(Note: on a saturated machine, `D`'s CPU saving drops from -12.0% isolated to -3.5% saturated; root cause remains open.)*

In **Study 018 Part 2** (`N = 1, 4` concurrent encodes, 2 reps each; note `N = 2` was also part of the 36-run matrix):

| Clip | `N` | Config | Throughput (s/s) | vs `D_stock` | Total RAM (MiB) | vs `D_stock` |
|---|---|---|---|---|---|---|
| `WITCHER3` | 1 | `D_stock` / `NOVA-20` / `NOVA-40` | 0.451 / 0.485 / 0.478 | 0.0% / +7.6% / +5.9% | 108.2 / 78.2 / 109.6 | 0.0% / -27.7% / +1.3% |
| `WITCHER3` | 4 | `D_stock` / `NOVA-20` / `NOVA-40` | 2.112 / 2.058 / 2.022 | 0.0% / -2.6% / -4.3% | 433.9 / 313.4 / 438.9 | 0.0% / -27.8% / +1.1% |
| `na_Ns5v` | 1 | `D_stock` / `NOVA-20` / `NOVA-40` | 0.571 / 0.591 / 0.648 | 0.0% / +3.5% / +13.6% | 107.9 / 70.5 / 96.2 | 0.0% / -34.6% / -10.8% |
| `na_Ns5v` | 4 | `D_stock` | 2.360 | 0.0% | 431.8 | 0.0% |
| `na_Ns5v` | 4 | **`NOVA-20`** | **2.746** | **+16.4%** | **282.8** | **-34.5%** |
| `na_Ns5v` | 4 | **`NOVA-40`** | **2.750** | **+16.5%** | **385.5** | **-10.7%** |

On `na_Ns5v`, `NOVA-20` and `NOVA-40` deliver **+16.4% to +16.5%** higher multi-encode throughput while cutting total RAM by **-34.5%** and **-10.7%**. On `WITCHER3` alone, `SLIM3` missed H5's RAM threshold by 2 percentage points (`-27.8%` vs `-30%`, `+1.1%` vs `< 0%`); switching to `SLIM4` (Study 016: `72.3 MiB` / `-33.0%` at `la=20`, `100.1 MiB` / `-7.2%` at `la=40` on `WITCHER3`) closes that gap.

---

## 7. Gaming and Production Frontier: Study 018, Rate-Distortion Proof, and Study 019 Visual Proof

![Study 018 rate-distortion proof and worst-5% SSIMULACRA2 p5 across all 8 clips](figures/fig8_rd_curves_and_p5_games.png)
*Figure 8: Study 018 (172 encodes, 8 clips): (a) Equal-bitrate rate-distortion curves against `D_stock` CRF 17/16/15 without extrapolation, demonstrating `NOVA-40` sits strictly above the `D_stock` frontier on 7/8 clips (median `+0.126 VMAF NEG`). (b) Worst-5% (`p5`) `SSIMULACRA2` across all 8 clips, highlighting the massive VBV-constrained spikes on `WITCHER3` (`NOVA-60` `+5.66` vs `D_stock`, `+16.16` vs `prod_old`) and `CSGO` (`+4.42` vs `D_stock`, `+7.69` vs `prod_old`).*

![Study 018 per-clip gain heatmap](figures/fig10_per_clip_heatmap_018.png)
*Figure 10: Per-clip normalized desirability matrix for Study 018 comparing `NOVA-40` vs `D_stock` and `NOVA-60` vs `prod_old` across all 6 metrics, CPU, RAM, and bitrate.*

### 7.1 Background: Setting `D` Baseline (Studies 006, 009, 010, and 013)

| Metric (median [95% CI], `D` vs `prod_old`) | Study 006 (8 real clips, Windows PC) | Study 009 (10 Xiph games, rented Linux) |
|---|---|---|
| `VMAF NEG` | **+1.54** [+1.35 ; +1.60], 8/8 | **+1.90** [+1.49 ; +2.83], 10/10 |
| Equal-bitrate `VMAF NEG` (RD) | **+1.01** (+0.77 to +1.48), 8/8 | **+1.86** [+0.84 ; +2.88], 8/10 in curve |
| Worst-5% `VMAF NEG p5` | **+1.71** [+1.29 ; +1.79] | **+4.53** [+2.11 ; +5.32] |
| CPU | **-20%** [-23 ; -15] (`-21.4%` excl. `ka_DVcc`) | **-12%** [-16 ; -10] |
| Memory (committed Win / RSS Linux) | **-13%** [-22 ; -11] (`-13.2%` excl. `ka_DVcc`) | **-12%** [-13 ; -11] |
| Output bitrate | +9% [+2 ; +12] | +0.8% [0 ; +7] |
| Single-encode wall duration | +147% [+125 ; +169] | +5.7% [+3 ; +8] |
| `SPS/PPS` identical | **8/8** | **10/10** |

In Study 010 (6 fresh games), combinations of Study 008's tuned tweaks failed to replicate: `F` saved 6.3% CPU but lost `-0.06` NEG (past the `-0.05` tolerance), `G` gained only `+0.05` instead of `+0.15` and lost `-0.28` SSIM, and `H` gained an invisible `+0.10` (mostly `psy-rd`). In Study 013 (1 viewer, 16 A/B trials + 2 valid controls, median 15 s and 4 switches/trial), setting `D` was picked **9/16** times (chance probability >= 9/16 is 40%): **a +1.5 VMAF NEG average gain is not reliably visible on general footage.**

### 7.2 Study 018 Summary (172 Encodes, 8 Clips x 8 s / 480 Frames / 4 Full GOPs)

Witnesses passed: lossless copy (`VMAF NEG = 97.68`, `SSIMULACRA2 = 100.00`, `XPSNR Y = inf`) and 1-frame shift (`VMAF NEG = 75.94`, `SSIMULACRA2 = -32.00`, `XPSNR Y = 32.36`).

| Configuration (median vs `D_stock`) | `dNEG` | `dNEG p5` | `dS2` | `dS2 p5` | `dXPSNR Y` | CPU % [95% CI] | MaxRSS % [95% CI] | Bitrate % | Worst 2 s Peak | SPS/PPS |
|---|---|---|---|---|---|---|---|---|---|---|
| `prod_old` (`t=4`, `la=10`, `hex`) | -1.54 | -1.65 | -2.30 | -2.56 | -0.53 dB | +6.6% [+4.2 ; +8.0] | +9.3% [+5.7 ; +10.0] | -5.6% | 8977k | 8/8 |
| `D_stock` (baseline) | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 dB | 0.0% | 0.0% | 0.0% | 8932k | 8/8 |
| **`NOVA-20`** (`SLIM3`, `la=20`) | **+0.03** | **+0.07** | **+0.01** | **+0.23** | **+0.03 dB** | +3.6% [+2.7 ; +5.1] | **-32.2%** [-34.8 ; -28.1] | -0.3% | 8924k | **8/8** |
| **`NOVA-40`** (`SLIM3`, `la=40`) | **+0.16** | **+0.13** | **+0.25** | **+0.35** | **+0.16 dB** | +5.1% [+3.3 ; +7.7] | **-9.7%** [-11.3 ; +0.8] | +0.6% | 8604k | **8/8** |
| **`NOVA-60`** (`SLIM4`, `la=60`) | **+0.20** | **+0.15** | **+0.28** | **+0.34** | **+0.17 dB** | +9.3% [+6.8 ; +10.2] | +8.3% [+5.3 ; +18.4] | +0.7% | 8555k | **8/8** |

*(CPU note: adding `zscale` from Study 017 returns `-11.0%` total pipeline CPU on 1080p inputs, more than offsetting the `+3.6%` to `+5.1%` overhead of `SLIM3`; on 30->60 fps `na_Ns5v`, `DUP` v2 already cuts x264 CPU alone by `-15.7%` and `-13.8%`.)*

### 7.3 Complete Per-Clip Matrix (Study 018, All 24 Rows)

| Clip | Config | `dNEG` vs D | `dp5` vs D | `dS2` vs D | `dS2 p5` vs D | `dS2 p5` vs `prod_old` | `dXP` vs D | CPU % | MaxRSS (MiB / %) | Bitrate % |
|---|---|---|---|---|---|---|---|---|---|---|
| `WITCHER3` | `NOVA-20` | +0.19 | +0.17 | +1.07 | +1.30 | +11.80 | +0.19 | +3.0% | 78.4 (-27.6%) | -0.1% |
| `WITCHER3` | **`NOVA-40`** | **+0.49** | **+1.61** | **+1.30** | **+3.63** | **+14.13** | +0.22 | +3.4% | 109.8 (+1.5%) | -0.1% |
| `WITCHER3` | **`NOVA-60`** | **+0.50** | **+1.64** | **+1.40** | **+5.66** | **+16.16** | +0.24 | +6.8% | 129.2 (+19.4%) | -0.2% |
| `CSGO` | `NOVA-20` | +0.07 | +0.19 | +0.17 | +1.10 | +4.38 | +0.10 | +2.7% | 78.0 (-28.1%) | -0.3% |
| `CSGO` | **`NOVA-40`** | **+0.36** | **+0.83** | **+0.72** | **+2.53** | **+5.80** | +0.29 | +5.4% | 108.7 (+0.2%) | +0.6% |
| `CSGO` | **`NOVA-60`** | **+0.45** | **+1.27** | **+0.93** | **+4.42** | **+7.69** | +0.37 | +9.7% | 127.4 (+17.4%) | +0.8% |
| `DOTA2` | `NOVA-20` | +0.04 | -0.03 | +0.05 | +0.39 | +2.17 | +0.11 | +3.0% | 77.3 (-28.3%) | 0.0% |
| `DOTA2` | `NOVA-40` | +0.14 | +0.05 | +0.03 | -1.37 | +0.41 | +0.19 | +3.3% | 109.4 (+1.5%) | 0.0% |
| `DOTA2` | `NOVA-60` | +0.19 | -0.07 | -0.05 | -1.57 | +0.21 | +0.19 | +6.9% | 129.9 (+20.5%) | +0.1% |
| `RUST` | `NOVA-20` | -0.05 | +0.20 | +0.11 | +0.29 | +1.43 | +0.07 | +6.3% | 73.5 (-30.8%) | -0.8% |
| `RUST` | `NOVA-40` | +0.02 | +0.13 | +0.29 | +0.44 | +1.57 | +0.12 | +6.3% | 94.3 (-11.3%) | +0.7% |
| `RUST` | `NOVA-60` | +0.02 | +0.13 | +0.29 | +0.44 | +1.57 | +0.12 | +8.9% | 88.2 (-17.0%) | +0.7% |
| `cx_ZVFS` | `NOVA-20` | +0.03 | +0.05 | -0.03 | +0.05 | +2.73 | -0.01 | +4.2% | 70.3 (-34.8%) | -0.3% |
| `cx_ZVFS` | `NOVA-40` | +0.19 | +0.05 | +0.21 | +0.25 | +2.93 | +0.13 | +7.9% | 96.0 (-11.0%) | +2.7% |
| `cx_ZVFS` | `NOVA-60` | +0.20 | +0.04 | +0.26 | +0.25 | +2.93 | +0.15 | +10.0% | 115.3 (+6.8%) | +3.2% |
| `ka_DVcc` | `NOVA-20` | +0.05 | +0.10 | -0.20 | -0.08 | +2.29 | -0.11 | +4.3% | 69.8 (-35.1%) | -0.4% |
| `ka_DVcc` | `NOVA-40` | +0.12 | +0.13 | -0.11 | -0.05 | +2.32 | -0.06 | +4.7% | 95.0 (-11.7%) | +0.6% |
| `ka_DVcc` | `NOVA-60` | +0.14 | +0.16 | -0.08 | -0.04 | +2.34 | -0.05 | +10.2% | 113.3 (+5.3%) | +0.8% |
| `na_IpEW` | `NOVA-20` | +0.01 | +0.02 | -0.16 | -0.14 | +2.69 | -0.01 | +5.1% | 71.3 (-33.7%) | -0.3% |
| `na_IpEW` | `NOVA-40` | +0.31 | +0.30 | +0.78 | +0.50 | +3.33 | +0.55 | +7.7% | 98.4 (-8.6%) | +10.8% |
| `na_IpEW` | `NOVA-60` | +0.41 | +0.38 | +1.08 | +0.48 | +3.30 | +0.76 | +15.9% | 117.9 (+9.6%) | +15.7% |
| `na_Ns5v` | `NOVA-20` | +0.02 | -0.02 | -0.04 | +0.16 | +2.60 | -0.08 | **-15.7%** | 70.5 (-34.6%) | -3.3% |
| `na_Ns5v` | `NOVA-40` | +0.14 | +0.04 | +0.17 | +0.26 | +2.70 | +0.01 | **-13.8%** | 96.2 (-10.9%) | -1.1% |
| `na_Ns5v` | `NOVA-60` | +0.15 | -0.01 | +0.18 | +0.23 | +2.67 | +0.03 | **-11.6%** | 115.6 (+7.1%) | -0.7% |

*(Data integrity note discovered during Study 019 reconstruction: `RUST.mkv` in the local clip folder contains only **37 frames / 0.6 s**, which explains why `RUST` sits unconstrained at `682k` and `NOVA-40` equals `NOVA-60`. `WITCHER3`, `CSGO`, and `DOTA2` all have the full 480 frames / 8.0 s.)*

**Equal-bitrate RD curve (`NOVA-40` vs `D_stock` CRF 17/16/15, no extrapolation)**: positive on **7/8 clips**, median **`+0.126 VMAF NEG`**: `WITCHER3` **`>= +0.492`** (`6596k <= 6605k`), `CSGO` **`+0.333`**, `DOTA2` **`+0.143`**, `na_Ns5v` **`>= +0.139`** (`5326k <= 5385k`), `na_IpEW` `+0.113`, `ka_DVcc` `+0.098`, `cx_ZVFS` `+0.089`, `RUST` `-0.004`.

**Study 018 Verdicts (3/5 confirmed)**: **H2** (`NOVA-20`), **H3** (`NOVA-40`), and **H4** (`NOVA-60`, max `129.9 MiB <= 135 MiB`) confirmed. **H1** rejected strictly on the `< 8000 kbps` 2 s clause (SPS/PPS is **8/8 identical**; the cold-start `vbv-init=0.9` burst hits `prod_old` at `8977k` and `D_stock` at `8932k`, and `NOVA-40`/`NOVA-60` actually *lower* it to `8604k`/`8555k`, and `7890k < 8000k` on `WITCHER3`). **H5** missed by 2 pts on `WITCHER3` in `SLIM3` (resolved by `SLIM4`).

### 7.4 Study 019: 2x Nearest-Neighbor Visual Proof Crops (`p5`) and Blind Server (`:8843`)

| `WITCHER3` frame #235, crop `(80, 280, 240, 240)` (`prod_old` 71.535 -> `D_stock` 82.524 -> `NOVA-60` **85.670** VMAF NEG, **+3.15 vs D / +14.14 vs prod**) | `CSGO` frame #469, crop `(120, 160, 240, 240)` (`prod_old` 84.848 -> `D_stock` 89.864 -> `NOVA-60` **95.100** VMAF NEG, **+5.24 vs D / +10.25 vs prod**) |
|---|---|
| ![WITCHER3 p5 zoom 2x](studies/019-preuve-visuelle-p5/crops/WITCHER3_p5_zoom2x.png) | ![CSGO p5 zoom 2x](studies/019-preuve-visuelle-p5/crops/CSGO_p5_zoom2x.png) |
| `prod_old` blurs reeds and dark roots into muddy blotches with halos around "Game Saved"; `D_stock` recovers text but leaves stalks soft; `NOVA-60` preserves vertical reed edges and dark root grain at `-0.2%` lower bitrate. | `prod_old` smears stone masonry and grass at bottom right; `D_stock` softens stone joints and cloth folds; `NOVA-60` closely tracks the lossless reference on mortar lines, grass blades, and foliage. |

**Container stutter bug caught and fixed in Study 019**: remuxing raw Annex-B `.264` with `ffmpeg -fflags +genpts -r 60` generated `N/A` timestamps and `PTS == DTS` with no `ctts` box, causing visible B-frame stutter. All 12 MP4s in Study 019 (and every MP4 in Study 023) are now encoded straight through x264's native `.mkv` muxer and stream-copied with `-c:v copy -movflags +faststart`, verified by `ffprobe` (`bad_deltas = 0`, `na_count = 0`, exact `60.000 fps`). Blind kit (18 randomized trials: 8 `NOVA-60` vs `prod_old`, 8 `NOVA-60` vs `D_stock`, 2 `CRF 34` controls) runs on `http://127.0.0.1:8843`.

---

## 8. The Real IRL Branch: Corpus Characterization (Study 020) and `x264-nova` v5.1 Frontier (Study 022)

Synthetic game captures have exact 60.000 fps pacing, zero cellular jitter, and moderate global panning. Real IRL rebroadcasts break all three assumptions.

![Real anonymized IRL corpus profile: motion, SI/TI, and VFR jitter](figures/fig4_irl_corpus_profile.png)
*Figure 4: Study 020 anonymized IRL corpus (6 real streams): (a) Optical flow magnitude p90 at 720p (`7.1` to `15.4 px/frame` on moving streams, 7x to 15x beyond `me=dia`'s 1-pixel neighborhood). (b) Spatial vs Temporal Information (`SI`/`TI`), with bubble area proportional to VFR timestamp jitter `J_rms` (up to `4.40 ms`).*

### 8.1 Study 020: Anonymized Real IRL Corpus (`probe_corpus.py`)

| Clip | Resolution | Effective FPS | Jitter `J_rms` | Source Duplicates | Luma `Y` | `SI` | `TI` | Optical Flow Median (720p) | Optical Flow p90 (720p) | Source Bitrate |
|---|---|---|---|---|---|---|---|---|---|---|
| `irl_01_motion60` | 1920x1080 | 58.8 fps | 0.99 ms | 3.1% | 86.7 | 50.2 | 5.04 | 4.1 px/f | **7.9 px/f** | 5040 kbps |
| `irl_02_walk60` | 1920x1080 | 58.8 fps | 1.69 ms | 3.5% | 119.5 | 79.2 | 7.08 | 3.2 px/f | **7.6 px/f** | 6302 kbps |
| `irl_03_night60` | 1920x1080 | 58.8 fps | **2.50 ms** | **10.5%** | **32.9** | 32.9 | 3.25 | 1.7 px/f | **7.1 px/f** | 3453 kbps |
| `irl_04_detail60` | 1920x1080 | 58.8 fps | 0.58 ms | 10.6% | 120.5 | **95.7** | 1.57 | 0.4 px/f | 0.6 px/f | 3422 kbps |
| `irl_05_walk30` | 1280x720 | 30.3 fps | **2.67 ms** | 0.0% | 131.5 | **93.4** | **10.85** | **6.6 px/f** | **13.2 px/f** | 2134 kbps |
| `irl_06_street30` | 1280x720 | 30.3 fps | **4.40 ms** | 0.0% | 115.3 | 73.3 | **11.10** | **6.8 px/f** | **15.4 px/f** | 2172 kbps |

Three defining properties: (1) **true VFR and 4G/5G jitter** (none of the 6 streams is constant 60.000 or 30.000 fps); (2) **massive camera panning** (`7.1` to `15.4 px/f` p90); and (3) **mixed night noise and static overlays** (`irl_03_night60` at `Y = 32.9`, while `irl_02`, `irl_04`, `irl_05`, `irl_06` contain chat/HUD overlays acting as natural failure traps for interpolation and stabilization).

### 8.2 Study 022: `x264-nova` v5.1 (`SLIM5` + `ADAPTME` + `VBVGUARD`) on Real IRL

![x264-nova v5.1 Pareto frontier on 6 real IRL streams](figures/fig3_nova5_irl_pareto.png)
*Figure 3: Study 022 (102 encodes + 2 witnesses on 6 real IRL streams): `NOVA5-40` strictly expands the Pareto frontier over both `D_stock` and `prod_old` on quality and peak RAM (`< 100 MiB` on 6/6 clips, `-13.1%` median).*

102 encodes (90 randomized + 12 RD curve points) + 2 witnesses on `irl_01_motion60`:
- Lossless witness: `VMAF NEG = 97.6339`, `SSIMULACRA2 = 100.0000`, `XPSNR Y = inf` (`999.0`).
- **IRL `shift-1` witness calibration**: because `irl_01_motion60` has 3.1% source duplicates, shifting by 1 frame gives `VMAF NEG = 49.1868` (`-48.45 pts`), **`SSIMULACRA2 = +1.2098`** (`-98.79 pts`, **`p5 = -121.912`**) instead of `-32.00` on 0%-dup games, and `XPSNR Y = 28.7477 dB`. Witness gate updated to `s2 < 20.0 AND s2_p5 < 0.0`.

#### Medians Across 6 Real IRL Clips vs `D_stock` [95% CI]

| Config | `dNEG` | `dNEG p5` | `dsigma_t` | `dSSIMULACRA2` | `dS2 p5` | `dXPSNR Y` | CPU % [95% CI] | MaxRSS % [95% CI] | Bitrate % | SPS/PPS |
|---|---|---|---|---|---|---|---|---|---|---|
| `prod_old` | -1.59 | -1.48 | -0.074 | -2.29 | -2.45 | -0.55 dB | +7.2% [+3.7 ; +11.5] | +9.9% [+7.8 ; +11.8] | -4.4% | 6/6 |
| `D_stock` | +0.00 | +0.00 | +0.000 | +0.00 | +0.00 | +0.00 dB | +0.0% | +0.0% | +0.0% | 6/6 |
| `NOVA5-20` | +0.03 | +0.03 | +0.004 | -0.05 | +0.11 | +0.01 dB | +4.4% [-9.3 ; +5.7] | **-35.7%** [-38.4 ; -34.2] | -0.8% | **6/6** |
| **`NOVA5-40`** | **+0.19** | **+0.16** | +0.029 | **+0.27** | **+0.43** | **+0.07 dB** | +7.5% [-7.0 ; +24.1] | **-13.1%** [-18.4 ; -10.0] | +0.0% | **6/6** |
| **`NOVA5-60`** | **+0.21** | **+0.18** | +0.024 | **+0.31** | **+0.48** | **+0.10 dB** | +20.1% [+4.9 ; +47.2] | +6.9% [-0.3 ; +12.3] | +0.0% | **6/6** |

#### Complete Per-Clip IRL Breakdown (All 18 Rows)

| Clip | Config | `dNEG` | `dNEG p5` | `dS2` | `dS2 p5` | `dXPSNR` | CPU % | MaxRSS (MiB / %) | `adaptme` / `vbvguard` hits |
|---|---|---|---|---|---|---|---|---|---|
| `irl_01_motion60` | `NOVA5-20` | +0.19 | +0.58 | +0.35 | +0.81 | +0.08 | +5.5% | 66.6 (-38.2%) | 234 / 0 |
| `irl_01_motion60` | `NOVA5-40` | +0.21 | +0.73 | +0.36 | +0.73 | +0.08 | +6.8% | 89.7 (-16.8%) | 234 / 2 |
| `irl_01_motion60` | `NOVA5-60` | +0.21 | +0.79 | +0.36 | +0.75 | +0.09 | +31.8% | 109.7 (+1.8%) | 234 / 2 |
| `irl_02_walk60` | `NOVA5-20` | +0.12 | +0.19 | +0.12 | +0.20 | +0.04 | +3.6% | 71.5 (-34.3%) | 254 / 0 |
| **`irl_02_walk60`** | **`NOVA5-40`** | **+0.59** | **+1.61** | **+0.54** | **+2.28** | **+0.22** | +38.7% | **97.2 (-10.6%)** | **254 / 333** |
| **`irl_02_walk60`** | **`NOVA5-60`** | **+0.62** | **+1.86** | **+0.60** | **+3.25** | **+0.24** | +62.6% | 120.1 (+10.4%) | **254 / 320** |
| `irl_03_night60` | `NOVA5-20` | +0.04 | +0.02 | -0.01 | +0.09 | +0.01 | +5.2% | 65.4 (-39.9%) | 122 / 0 |
| `irl_03_night60` | `NOVA5-40` | +0.08 | +0.08 | +0.06 | -0.08 | +0.05 | +8.1% | 85.4 (-21.4%) | 122 / 0 |
| `irl_03_night60` | `NOVA5-60` | +0.08 | +0.06 | +0.07 | -0.08 | +0.07 | +20.3% | 104.2 (-4.2%) | 122 / 0 |
| `irl_04_detail60` | `NOVA5-20` | -0.00 | +0.01 | -0.08 | -0.00 | -0.00 | +6.0% | 70.9 (-34.1%) | **0 / 0** |
| `irl_04_detail60` | `NOVA5-40` | +0.26 | +0.17 | +0.64 | +0.62 | +0.43 | +9.5% | 97.5 (-9.4%) | **0 / 0** |
| `irl_04_detail60` | `NOVA5-60` | +0.32 | +0.22 | +0.86 | +0.67 | +0.54 | +14.9% | 122.1 (+13.4%) | **0 / 0** |
| `irl_05_walk30` | `NOVA5-20` | +0.01 | -0.00 | -0.15 | +0.14 | -0.11 | **-14.7%** | 71.2 (-34.5%) | 94 / 0 |
| `irl_05_walk30` | `NOVA5-40` | +0.17 | +0.16 | +0.18 | +0.24 | +0.06 | **-12.7%** | 96.9 (-10.9%) | 94 / 0 |
| `irl_05_walk30` | `NOVA5-60` | +0.21 | +0.14 | +0.25 | +0.29 | +0.11 | -5.1% | 120.8 (+11.1%) | 94 / 0 |
| `irl_06_street30` | `NOVA5-20` | +0.03 | +0.05 | -0.16 | -0.15 | -0.13 | -3.9% | 68.5 (-36.9%) | 267 / 0 |
| `irl_06_street30` | `NOVA5-40` | +0.10 | +0.07 | -0.04 | -0.14 | -0.05 | -1.2% | 91.8 (-15.4%) | 267 / 0 |
| `irl_06_street30` | `NOVA5-60` | +0.12 | +0.12 | -0.01 | -0.18 | -0.02 | +19.9% | 112.3 (+3.5%) | 267 / 0 |

**Zero false positives on static scenes**: `irl_04_detail60` (high spatial texture `SI = 95.7`, tiny optical flow `0.6 px/f` p90) records **`0 / 0`** `ADAPTME` / `VBVGUARD` triggers across all three configs, proving the lowres detector is selective rather than noisy.

**Equal-bitrate RD curve (`NOVA5-40` vs `D_stock` CRF 17/16/15)**: median **`+0.114 VMAF NEG`** (5/6 positive): `irl_01_motion60` `>= +0.301` (`6579k <= 6579k`), `irl_02_walk60` **`+0.608`**, `irl_03_night60` `>= +0.075` (`3648k <= 3652k`), `irl_04_detail60` `-0.015` (unconstrained static, `ah=0, vh=0`), `irl_05_walk30` `+0.127`, `irl_06_street30` `>= +0.101` (`4672k <= 4712k`).

**Verdicts (3/4 confirmed)**: **H1** (SPS/PPS 6/6) confirmed; **H3** (`NOVA5-40`: `+0.19` NEG, `+0.27` S2, `-13.1%` RAM under 100 MiB on 6/6, RD `+0.114`, `dsigma_t = +0.029 <= +0.05`, and `-0.082` calmer on `irl_02_walk60`) confirmed; **H4** (`NOVA5-60` vs `prod_old`: `+1.76` NEG, `+2.58` S2 p5, up to `+5.38` NEG p5 / `+8.26` S2 p5 on `irl_02_walk60`, MaxRSS `<= 122.1 MiB <= 125 MiB`) confirmed. **H2** (`NOVA5-20` CPU `<= -12%` on `irl_06_street30`) **rejected** at `-3.9%` (`irl_05_walk30` hit `-14.7%`), because `irl_06_street30` has the corpus-max `15.4 px/f` flow and fired `ADAPTME` (`hex/24`) on **267 unique frames**.

---

## 9. Solving IRL Frame Stutter: The 30-in-60 Discovery, RIFE v4.6 GPU, and Overlay Preservation (Study 023)

![IRL frame fluidity: 30-in-60 discovery and RIFE v4.6 judder collapse](figures/fig5_fluidity_rife_groundtruth.png)
*Figure 5: Study 023 across 5 real IRL streams encoded by `x264-nova` v5.1 `NOVA5-40`: (a) `RIFE v4.6` GPU collapses judder (`flow_step_cv`) by `-44.2%` to `-64.8%` on **5/5** streams. (b) On native 30 fps mobile IRL, `RIFE v4.6` slashes high-frequency jerk (`shake_hf_rms`) by `-83.7%` to `-93.1%` while preserving static chat overlays (`L1 = 1.53..1.81`), whereas full-frame `vidstab` wrecks the overlay (`L1 = 32.90..33.76`).*

### 9.1 The Major Discovery: "1080p60" IRL Streams Are Actually 30-in-60

Inspecting the raw `gt60` reference frames of the three nominal 1080p60 IRL clips exposed why live IRL broadcasts look choppy even before re-encoding:

- `irl_01_motion60` (1080p, container `58.8 fps`): **`49.9%` frozen duplicate frames**, `flow_step_cv = 1.221`.
- `irl_02_walk60` (1080p, container `58.8 fps`): **`50.1%` frozen duplicate frames**, `flow_step_cv = 1.496`.
- `irl_03_night60` (1080p, container `58.8 fps`): **`72.4%` frozen duplicate frames**, `flow_step_cv = 1.784` (low-light phone camera dropped to ~16 to 20 true fps).

Because the odd frames of `gt60` are themselves duplicates rather than true `t + 16.67 ms` samples, naive PSNR/VMAF against `gt60` mechanically rewards duplication (`dup_fps60`) and penalizes genuine temporal interpolators (`blend_50`, `minterpolate`, `rife_v46`). That forces an honest rejection of **H1** while pinpointing the real bottleneck.

### 9.2 Part A: 60 -> 30 -> 60 fps Reconstruction (Encoded with `NOVA5-40`, 12 Rows)

| Clip | Method | Odd PSNR (dB) | Full VMAF NEG | `SSIMULACRA2` | `sigma_t` | `flow_step_cv` | Frozen % | Interp FPS | Bitrate | SPS/PPS | `bad_deltas` |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `irl_01_motion60` | `dup_fps60` | 31.62 | 61.37 | 28.74 | 39.376 | 1.245 | 50.3% | 102.0 | 6090k | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_01_motion60` | `blend_50` | 31.54 | 55.88 | 26.77 | 13.890 | 0.457 | 0.6% | 174.4 | 5738k | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_01_motion60` | `minterpolate` | 30.19 | 55.45 | 20.94 | 15.485 | 0.531 | 1.0% | 11.8 | 6559k | `fb6247a28071:b0bb218bdaca` | 0 (479 f) |
| `irl_01_motion60` | **`rife_v46`** | 30.00 | 55.39 | 19.73 | **13.859** | **0.534 (-57.1%)** | **0.6%** | **27.7** | 6585k | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_02_walk60` | `dup_fps60` | 31.97 | 74.72 | 33.46 | 32.508 | 1.511 | 50.3% | 2580.6 | 6546k | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_02_walk60` | `blend_50` | 28.20 | 65.13 | 19.02 | 17.364 | 0.591 | 0.6% | 74.6 | 6585k | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_02_walk60` | `minterpolate` | 26.13 | 63.78 | 8.49 | 17.893 | 0.803 | 1.9% | 13.1 | 6555k | `fb6247a28071:b0bb218bdaca` | 0 (479 f) |
| `irl_02_walk60` | **`rife_v46`** | 25.11 | 61.73 | 5.31 | 18.284 | **0.805 (-46.7%)** | **0.6%** | **21.4** | 6582k | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_03_night60` | `dup_fps60` | 47.30 | 92.72 | 83.72 | 1.431 | 1.860 | 73.7% | 1179.4 | 3352k | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_03_night60` | `blend_50` | 33.53 | 65.63 | 46.78 | 16.200 | 1.048 | 57.2% | 79.6 | 3404k | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_03_night60` | `minterpolate` | 32.00 | 65.55 | 42.06 | 16.869 | 1.051 | 55.3% | 10.5 | 3773k | `fb6247a28071:b0bb218bdaca` | 0 (479 f) |
| `irl_03_night60` | **`rife_v46`** | 31.62 | 65.28 | 40.79 | 15.571 | **1.037 (-44.2%)** | **55.1%** | **63.2** | 3759k | `fb6247a28071:b0bb218bdaca` | 0 |

*Speed note: `rife_v46` (`21.4` to `63.2 fps`) includes lossless PNG disk round-trips through `rife-ncnn-vulkan` CLI, yet still runs **2.3x faster** in median (up to **6.0x** on `irl_03_night60`) than CPU `minterpolate`.*

### 9.3 Part B: Native 30 fps Mobile IRL (`dup_60` vs `rife_60` vs `stab_rife_60`, 6 Rows)

| Clip | Chain | `flow_step_cv` | Frozen % | Jerk `shake_hf_rms` | Chat Band L1 Diff | `NOVA5-40` Bitrate | Avg QP | SPS/PPS | `bad_deltas` |
|---|---|---|---|---|---|---|---|---|---|
| `irl_05_walk30` | `dup_60` | 1.163 | 50.3% | 2.046 px | 0.00 | 5981k | 19.45 | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_05_walk30` | **`rife_60`** | **0.410 (-64.8%)** | **1.5%** | **0.333 px (-83.7%)** | **1.81** (crisp) | 6386k | 21.29 | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_05_walk30` | `stab_rife_60` | 0.408 | 1.0% | 0.357 px | **32.90 (cropped)** | 6492k | 21.58 | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_06_street30` | `dup_60` | 1.427 | 50.5% | 8.347 px | 0.00 | 4656k | 18.76 | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_06_street30` | **`rife_60`** | **0.701 (-50.9%)** | **1.0%** | **0.580 px (-93.1%)** | **1.53** (crisp) | 5776k | 19.70 | `fb6247a28071:b0bb218bdaca` | 0 |
| `irl_06_street30` | `stab_rife_60` | 0.706 | 1.0% | 0.699 px | **33.76 (cropped)** | 6516k | 19.89 | `fb6247a28071:b0bb218bdaca` | 0 |

### 9.4 Visual Proof Crops: Clean Motion, Static Chat Safety, Scrolling Chat Failure, and `vidstab` Rejection

| Part A: `irl_01_motion60` odd frame `#201` (clean midpoint synthesis) | Part A: `irl_02_walk60` odd frame `#191` (scrolling chat failure mode) |
|---|---|
| ![Part A irl_01_motion60 odd f201](studies/023-fluidite-rife-stabilisation/crops/partA_irl_01_motion60_odd_f201.png) | ![Part A irl_02_walk60 odd f191](studies/023-fluidite-rife-stabilisation/crops/partA_irl_02_walk60_odd_f191.png) |
| `blend_50` produces double-exposed ghosts (two overlapping shoes); `minterpolate` blurs edges; `RIFE v4.6` synthesizes one coherent midpoint object. | Real failure mode caught by inspection: when a chat message suddenly jumps a line during camera motion, `RIFE v4.6` transiently warps the scrolling text. Production pipelines need HUD masking or copy fallback on sharp overlay jumps. |

| Part B: `irl_05_walk30` frame `#121` (`rife_60` vs `stab_rife_60`) | Part B: `irl_06_street30` frame `#121` (`rife_60` vs `stab_rife_60`) |
|---|---|
| ![Part B irl_05_walk30 f121](studies/023-fluidite-rife-stabilisation/crops/partB_irl_05_walk30_f121.png) | ![Part B irl_06_street30 f121](studies/023-fluidite-rife-stabilisation/crops/partB_irl_06_street30_f121.png) |
| `rife_60` keeps static chat sharp (`L1 = 1.81 / 255`) while dropping jerk by `-83.7%`. `vidstabtransform` zooms/shifts chat off-grid (`L1 = 32.90`) and worsens `shake_hf_rms` (`0.357` vs `0.333`). | `rife_60` preserves static chat (`L1 = 1.53 / 255`) while cutting jerk by `-93.1%`. `vidstab` wastes `+740 kbps` forcing the encoder to re-encode shifting text and raises jerk (`0.699` vs `0.580`). |

*(An additional Part A crop for `irl_03_night60` odd frame `#131` is also stored in `studies/023-fluidite-rife-stabilisation/crops/partA_irl_03_night60_odd_f131.png`.)*

**Verdicts**: **H1** (odd-frame fidelity vs 30-in-60 `gt60`) rejected; **H2** (`flow_step_cv <= -35%` on 5/5) **confirmed** (`-57.1%`, `-46.7%`, `-44.2%`, `-64.8%`, `-50.9%`); **H3** (exact `60.000 fps` + single SPS/PPS) partial (18/18 identical SPS/PPS `fb6247a28071:b0bb218bdaca` and 18/18 `bad_deltas = 0`, but `minterpolate` emitted 479/480 frames on 3/18); **H4** (full-frame `vidstab` + RIFE) **rejected**.

**Human blind A/B session (completed 2026-12-21, `answers.jsonl` + `key.json` archived)**: **`10 / 10` (100%, `p = 0.00098`)** in favor of `RIFE v4.6` alone (1 viewer, median `5.75 s`/trial, median `1` switch, zero side bias with Trial 6 left-side `RIFE` picked correctly): **`8 / 8` (`p = 0.39%`)** for `RIFE v4.6` over `dup` across both native 30 fps (`4/4`) and 30-in-60 IRL (`4/4`), plus **`2 / 2`** for `RIFE v4.6` alone over `vidstab + RIFE` (rejected blind in `4.2-4.3 s`). Contrast with Study 019 (`15/18` incomplete after 4 truncated 0.6s `RUST` trials; `3/6` vs `prod_old` and `1/4` vs `D_stock` on intact 8s clips, `4/8` and `2/6` total, control `1/1`): fixing temporal fluidity is immediately visible to the human eye in motion, whereas intra-H.264 sharpness gains remain near chance in real-time playback.

---

## 10. Four-Generation Codec Showdown on Real IRL Streams: H.264 vs HEVC vs AV1 vs VVC vs NVENC (Study 024)

![Four-generation codec showdown at 3000 kbps on 6 real IRL streams](figures/fig6_four_generations_codecs.png)
*Figure 6: Study 024 (84 single-pass ABR encodes on 6 real IRL streams at 3000 kbps): (a) Median `VMAF NEG` at 3000 kbps vs wall encoding speed (`fps`, log scale; vertical dashed line marks `60 fps` real-time). (b) Worst-5% `SSIMULACRA2 p5` vs peak RAM footprint, showing `x264-nova` v5.1 at `95.7 MiB` (`96.3 MiB` 12-run median vs `406.7` x265, `453.6` NVENC, `599.1` VVenC, `709.6` SVT-AV1 p8, `857.0` SVT-AV1 p6+FG) leading every next-gen CPU codec while consuming 4.2x to 8.9x less RAM.*

Study 024 pits H.264 (`prod_old` 4t, `x264-nova` v5.1 1t) against 10-bit HEVC (`libx265 faster` 4t), 10-bit AV1 (`libsvtav1` preset 8 and preset 6 + `film-grain=8`, 4t), 10-bit VVC (`libvvenc faster` 4t), and GPU 10-bit HEVC (`hevc_nvenc p7 tune hq`), single-pass ABR at **6000 kbps** and **3000 kbps** (2 s fixed GOP, 84 encodes + 2 witnesses: lossless `NEG = 97.72`, `S2 = 100.00`, `XPSNR Y = inf`; 1-frame shift `NEG = 49.24`, `S2 = -22.49`).

*Methodological caveat: H.264 encodes ran via WSL2 native `x264`/`x264-nova` binaries under `/usr/bin/time -v`, while `libx265`, `libsvtav1`, `libvvenc`, and `hevc_nvenc` ran via Windows FFmpeg (`GetProcessMemoryInfo` `PeakWorkingSetSize`). Quality metrics are 100% comparable; `wall_fps` and `Peak RAM` carry minor OS/muxer measurement differences noted transparently here.*

### 10.1 Medians Across 6 Real IRL Clips at 6000 kbps (Current Broadcast Cap)

| Encoder | Delivered Bitrate | `VMAF NEG` | `NEG p5` | `sigma_t` | `SSIMULACRA2` | `S2 p5` | `XPSNR Y` | `CAMBI` | Speed (`wall_fps`) | RT `>= 60` | Peak RAM |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `h264_prod_old` (4t) | 6114k | 93.05 | 91.70 | 0.702 | 83.23 | 81.22 | 40.91 | 2.108 | 40.3 fps | 0/6 | 120.4 MiB |
| **`h264_nova5` (1t)** | 6032k | **93.92** | **92.56** | 0.762 | **83.84** | **81.23** | 41.05 | 2.099 | 36.9 fps | 0/6 (1t) | **96.7 MiB** |
| `hevc_x265_10b` (4t) | 6146k | 93.48 | 91.55 | 0.866 | 80.68 | 75.02 | 41.65 | 0.359 | 70.8 fps | 5/6 | 407.1 MiB |
| `av1_svt_p8` (4t) | 6060k | 93.09 | 91.50 | 0.770 | 76.61 | 69.68 | 40.13 | 0.329 | **257.3 fps** | **6/6** | 708.6 MiB |
| `av1_svt_p6_fg` (4t) | 5907k | 93.42 | 92.23 | **0.509** | 77.89 | 73.84 | 40.91 | **0.000** | 67.3 fps | 4/6 | 858.6 MiB |
| `vvc_vvenc_faster` (4t) | 5076k | 93.49 | 91.40 | 1.087 | 79.78 | 73.74 | **42.23** | 0.324 | 16.8 fps | 0/6 | 606.6 MiB |
| **`hevc_nvenc_10b` (GPU)** | 6036k | **94.02** | 92.46 | 0.719 | **84.99** | **82.90** | 41.92 | 0.396 | **260.5 fps** | **6/6** | 453.7 MiB |

### 10.2 Medians Across 6 Real IRL Clips at 3000 kbps (Half-Bitrate Stress Test)

| Encoder | Delivered Bitrate | `VMAF NEG` | `NEG p5` | `sigma_t` | `SSIMULACRA2` | `S2 p5` | `XPSNR Y` | `CAMBI` | Speed (`wall_fps`) | RT `>= 60` | Peak RAM |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `h264_prod_old` (4t) | 3061k | 87.78 | 85.58 | 0.959 | 72.21 | 68.35 | 37.57 | 2.427 | 30.9 fps | 0/6 | 119.7 MiB |
| **`h264_nova5` (1t)** | 3017k | **90.44** | **88.04** | 1.153 | **75.53** | **70.16** | 38.08 | 2.359 | 35.1 fps | 0/6 (1t) | **95.7 MiB** |
| `hevc_x265_10b` (4t) | 3085k | 89.38 | 85.28 | 1.726 | 68.93 | 60.09 | 38.84 | 0.344 | 93.7 fps | 5/6 | 405.8 MiB |
| `av1_svt_p8` (4t) | 3060k | 89.60 | 86.24 | 1.472 | 67.65 | 59.93 | 38.13 | 0.392 | **252.0 fps** | **6/6** | 713.8 MiB |
| `av1_svt_p6_fg` (4t) | 3028k | **90.50** | **87.94** | **0.891** | 70.09 | 64.21 | 39.10 | **0.000** | 64.9 fps | 4/6 | 856.4 MiB |
| `vvc_vvenc_faster` (4t) | 2717k | 89.50 | 85.54 | 2.325 | 69.01 | 61.70 | **39.55** | 0.333 | 29.4 fps | 0/6 | 580.8 MiB |
| **`hevc_nvenc_10b` (GPU)** | 3007k | 90.04 | 86.51 | 1.572 | **74.99** | **71.38** | 39.02 | 0.412 | **248.1 fps** | **6/6** | 452.3 MiB |

### 10.3 Low-Light Night Focus: `irl_03_night60` at 3000 kbps (10-Bit and `film-grain=8` Effect)

| Encoder | Bitrate | `VMAF NEG` | `NEG p5` | `SSIMULACRA2` | `S2 p5` | `CAMBI` (banding) | Speed |
|---|---|---|---|---|---|---|---|
| `h264_prod_old` | 3078k | 90.82 | 88.32 | 82.60 | 78.45 | 11.890 | 31.8 fps |
| `h264_nova5` | 3012k | 92.22 | 89.78 | 84.69 | 80.42 | 11.609 | 43.7 fps |
| `hevc_x265_10b` | 3098k | 93.19 | 91.01 | 83.83 | 78.42 | 3.945 | 103.2 fps |
| `av1_svt_p8` | 3060k | 92.93 | 91.11 | 81.68 | 74.64 | 3.974 | 284.5 fps |
| **`av1_svt_p6_fg`** | 2868k | 93.08 | **91.79** | 81.92 | 77.20 | **0.182 (64x lower)** | 37.2 fps |
| `vvc_vvenc_faster` | 2518k | 93.07 | 90.75 | 82.50 | 76.18 | 3.884 | 20.8 fps |
| `hevc_nvenc_10b` | 3008k | 92.55 | 89.68 | **86.47** | **82.52** | 4.418 | 262.9 fps |

### 10.4 4-Generation Visual Proof Crops at 3000 kbps (2x Nearest-Neighbor)

| `irl_01_motion60` frame `#361` (high motion) | `irl_03_night60` frame `#11` (low-light banding) | `irl_05_walk30` frame `#11` (mobile street detail) |
|---|---|---|
| ![4-gen 3000k irl_01_motion60 f361](studies/024-quatre-generations-codecs/crops/4gen_3000k_irl_01_motion60_f361.png) | ![4-gen 3000k irl_03_night60 f11](studies/024-quatre-generations-codecs/crops/4gen_3000k_irl_03_night60_f11.png) | ![4-gen 3000k irl_05_walk30 f11](studies/024-quatre-generations-codecs/crops/4gen_3000k_irl_05_walk30_f11.png) |
| VVenC 10-bit shines on sustained high motion at 3000k (`NEG 87.6 / S2 69.8` vs `85.0 / 67.3` for `h264_nova5`). | 10-bit cuts night banding 3x (`11.61 -> 3.88..3.97`), and AV1 `film-grain=8` virtually erases it (`0.182`, **64x lower**). | `x264-nova` v5.1 preserves crisp textures and edges in 1-pass ABR thanks to tuned VBV and `DUP` bit savings. |

### 10.5 Engineering Analysis: Why Each Codec Wins on Its Specific Axis

1. **Why `x264-nova` v5.1 beats next-gen CPU codecs in 1-pass ABR `SSIMULACRA2` (`75.53 / 70.16` vs `67.65..70.09 / 59.93..64.21` at 3000k)**: two concrete mechanisms drive this unexpected result. First, x264's mature 1-pass VBV ratecontrol enhanced with `VBVGUARD` and `ADAPTME` produces far lower temporal quality variance (`sigma_t = 1.153` vs `1.472` SVT-AV1 p8, `1.726` x265, `2.325` VVenC). Second, `DUP` avoids wasting bits on frozen 30-in-60 frames. It does all of this in **`95.7` to `96.7 MiB` RAM** (**4.2x to 8.9x lower** than `406..859 MiB` for next-gen encoders).
2. **Where 10-bit next-gen genuinely dominates**:
   - **Night banding (`CAMBI`)**: moving from 8-bit to 10-bit slashes night banding 3x immediately; SVT-AV1 `film-grain=8` cuts it **64x** (`11.609 -> 0.182`, raising `NEG p5` from `89.78` to `91.79` with a small pixel-level `S2` trade-off `84.69 -> 81.92`).
   - **Luma fidelity (`XPSNR Y`) and bandwidth saving**: `vvc_vvenc_faster` hits **`42.23 dB`** at 6000k and **`39.55 dB`** at 3000k while **undershooting bitrate by -10% to -27%** on calmer scenes (`5076k` / `2717k` median).
   - **Speed and GPU throughput**: `hevc_nvenc_10b` (RTX 3070 Ti, `p7 tune hq`) wins the overall 6000k crown (`NEG 94.02`, `S2 84.99`, `S2 p5 82.90`) at **`260.5 fps`**; `av1_svt_p8` hits **`257.3 fps`** purely on Zen 5 AVX-512 CPU (costing `708.6 MiB` RAM).

**Study 024 Verdicts**: **H1** (generational win `>= +2 NEG` and `>= +3 S2 p5` median at 3000k) **rejected** in 1-pass ABR (`av1_svt_p8`: `+0.69 NEG`, `-7.67 S2 p5` vs `h264_nova5`; `vvc_vvenc_faster`: `+1.17 NEG`, `-2.71 S2 p5`); **H2** (RT `>= 60 fps` on 6/6) partial (`av1_svt_p8` 6/6, `hevc_nvenc_10b` 6/6, `vvc_vvenc_faster` 0/6, 1-thread `h264_nova5` 35 to 37 fps by design); **H3** (`x264-nova` RAM dominance) **confirmed** (`96.3 MiB` vs `406.7..857.0 MiB`); **H4** (AV1 `film-grain=8` night synthesis) confirmed on `CAMBI` (`11.61 -> 0.182`) and `NEG p5` with expected pixel-level `S2` trade-off.

---

## 11. Complete Catalog of Rejected Hypotheses, Dead Ends, and Bench Bugs Caught by Witnesses

Transparency is the point of this repository. Every closed path and self-caught bug stays documented so nobody wastes time re-treading it:

### Closed Technical Dead Ends

- **Lower CRF (`CRF 16`, `CRF 15`)**: boosts quality (+0.60 to +1.09 NEG in Study 006) but inflates bitrate (+12% to +24%), breaches the 2 s 8000k ceiling (`8433k` at CRF 15), and **breaks SPS/PPS identity (0/8)**.
- **`medium`, `slow`, `slower` presets**: higher quality at strictly worse CPU and RAM.
- **Hardware NVENC under H.264 RTMP constraints**: negligible CPU, > 3x to 4.7x RAM, different headers (cannot splice with x264).
- **GPU video decoding**: 496 MB private RAM instead of 175 MB in pilot testing.
- **`aq-strength` 0.5 or 0.6** (Study 008): lifts VMAF NEG (+0.51 to +0.73) by starving flat/dark areas, hurting SSIM (-0.54 to -0.86) and CAMBI (+0.029 to +0.039).
- **`chroma-me=0`** (Studies 008, 011): saves 1.3% (`CSGO`) to 2.1% (`WITCHER3`) CPU at the cost of `-0.03` to `-0.04 dB` Cb/Cr chroma.
- **Options `F`, `G`, `H`** (Study 010): `F` saves 6.3% CPU but misses the `-0.05` NEG tolerance (`-0.06`); `G` loses SSIM (`-0.28`); `H` gains an invisible `+0.10` NEG.
- **Non-existent / inert FFmpeg flags**: `thread_queue_size` does not exist on input; `filter_buffered_frames` had zero visible effect.
- **Generic lossless FFmpeg codecs (`utvideo`, `ffvhuff`, `magicyuv`, `ffv1`, Study 014)**: +14.4% to +124.3% CPU penalty due to entropy coding and untouched `lowres[0..3]`.
- **Denoisers (`hqdn3d`, `atadenoise`, `--nr 100..500`, exploratory)**: degrade `SSIMULACRA2` and `XPSNR` on both constrained (`WITCHER3`: `hqdn3d` `-1.28 S2`) and unconstrained games (`RUST`: `nr 100` `-1.24 S2`, `-0.72 dB XPSNR`).
- **Static `qcomp` (`0.50` or `0.75`, exploratory)**: content-flipping trap (`0.50` gains `+0.54 S2` on `WITCHER3` but loses `-2.90 S2` on `RUST`; `0.75` flips sign).
- **Octile-variance `AQ4_norm` & static `TMASK` in `mbtree_finish` (exploratory)**: vanish once normalized for bitrate (`-0.06` to `+0.06 S2`).
- **`HIER` P-frame boost (exploratory)**: +24% to +59% CPU cost.
- **`psy-trellis > 0` (`psy-rd=1.0,0.15`, exploratory)**: modifies `i_chroma_qp_offset` in the PPS, violating byte-identical headers.
- **`NOVA_DUP` v1 without coding-order guard (Study 017)**: `-0.32` to `-1.30` NEG regression on reference P-frames whose L0 reference is `t-3`/`t-4` instead of `t-1` (fixed in v4.2).
- **Full-frame `vidstab` on IRL with static overlays (Study 023)**: zooms/crops chat (`L1 = 32.90..33.76`), wastes `+106` to `+740 kbps`, and fails to beat `rife_60` alone on `shake_hf_rms`.
- **`RIFE v4.6` on abruptly scrolling chat text (Study 023)**: warps text during jump-scrolls during camera pans (`partA_irl_02_walk60_odd_f191.png`); requires HUD masking or jump fallback in production.
- **Blindly trusting nominal "60 fps" IRL streams (Study 023)**: all three contained **49.9% to 72.4%** frozen source frames.
- **4-in-1 FFmpeg single process (Study 012)**: saves 19 MiB per added encode but creates a single blast radius across unrelated streams.
- **Pilot claim of "36 default x264 threads / 701 MB"**: false baseline; x264 caps 720p at `height / 16 / 2 = 22` threads.

### Bench & Compiler Bugs Caught by Witnesses and Controls

1. **Timebase mismatch (Study 004, seed `20261223`)**: 120 runs refused automatically instead of publishing garbage after FFmpeg inserted 1 extra frame.
2. **Hidden bt709 color conversion (Study 004)**: one tagged and one untagged stream scored 39 dB on a lossless copy instead of 60 dB; locked inside `check_score.py`.
3. **FFmpeg dual-output `-vf` bug (pre-017, commit `a1f25d1`)**: `-vf ... out.y4m out.yuv` only applied `-vf` to the first output. Fixed with `-filter_complex "...split[o1][o2]"`.
4. **Study 024 `*_ref.yuv` 30 fps mismatch**: caught immediately by `S2 = -842` on `irl_05`/`irl_06`; `SSIMULACRA2` was recomputed exactly across the 28 affected encodes from the 480-frame `*_ref.y4m` and the input filter fixed in `experiment.py`.
5. **Real metric ceilings (`0492c78`)**: `vmaf_v0.6.1neg` lossless ceiling is `~97.68` (not `100.0`), and `XPSNR = inf` was previously dropped by `[\d.]+` regex.
6. **Study 019 raw `.264` alignment (`23..40` VMAF)**: caught immediately by inspecting scores; switched to `.y4m` plus `assert scores["D_stock"] > 75.0`.
7. **Study 019 B-frame `PTS == DTS` stutter**: fixed permanently via native `.mkv` muxer + `-c:v copy -movflags +faststart` + `ffprobe` `bad_deltas = 0` gate.
8. **GCC `-mavx512f` implicit FMA in `ratecontrol.c` (Study 021 v5.0)**: caught by `SLIM=0` witness showing `46/60` bit-exact mismatch (`0.01 QP` drift at frame 221 of `irl_01_motion60`); fixed cleanly in v5.1 with target-scoped attributes and `-ffp-contract=off`.
9. **Cached `h->mb.i_psy_rd` in `QPADAPT`**: vanilla x264 caches `i_psy_rd` once in `x264_encoder_open`; fixed to update and restore it per slice.
10. **SVT-AV1 v4.3.0 CLI refusal (Study 024 dry-run)**: `:mbr=` fails under `rc=1` ("Max Bitrate only supported with CRF mode"); switched to `rc=1:tbr=...` and dry-run verified before full launch.
11. **Source truncation (`RUST.mkv`)**: discovered during Study 019 that the local `RUST.mkv` clip only held 37 frames (`0.6 s`).
12. **Process affinity confounding & deleted prod sources (Study 006)**: CPU affinity changed auto-thread counts (giving 250 vs 449 MB on identical flags), and 2 of 11 planned videos were deleted mid-run by production.
13. **Quota exhaustion mistake (Study 011)**: consumed 1,159 GitHub Actions minutes on a private repo run; cost budgeting added before launching large matrices.

---

## 12. Complete Reproduction Guide, Repository Map, Citation, and License

### Build `x264-nova` v5.1 (Linux / WSL2)

Requires `gcc`, `nasm >= 2.13` (tested with `2.16.03`), and a vanilla `x264` source checkout. `build_nova.py` copies the clean tree, injects [nova/nova.h](nova/nova.h), patches `common/frame.h`, `common/frame.c`, `common/mc.c`, `encoder/slicetype.c`, and `encoder/encoder.c`, and builds statically with `--extra-cflags=-O3 -mavx2 -ffp-contract=off`:

```bash
python3 nova/build_nova.py /path/to/x264 /path/to/x264-nova
```

Verify bit-exact `SLIM5` identity against stock `x264`:

```bash
md5_stock=$(/path/to/x264/x264 --preset veryfast --ref 3 --subme 6 --crf 17 \
  --vbv-maxrate 6000 --vbv-bufsize 12000 --keyint 120 --min-keyint 120 --no-scenecut \
  --sync-lookahead 0 --me dia --trellis 1 --rc-lookahead 40 --aq-strength 0.8 --threads 1 \
  -o /tmp/stock.264 clip.y4m && md5sum /tmp/stock.264 | cut -d' ' -f1)
md5_nova=$(X264_NOVA_SLIM=5 X264_NOVA_STATS=1 /path/to/x264-nova/x264 --preset veryfast --ref 3 --subme 6 --crf 17 \
  --vbv-maxrate 6000 --vbv-bufsize 12000 --keyint 120 --min-keyint 120 --no-scenecut \
  --sync-lookahead 0 --me dia --trellis 1 --rc-lookahead 40 --aq-strength 0.8 --threads 1 \
  -o /tmp/nova.264 clip.y4m && md5sum /tmp/nova.264 | cut -d' ' -f1)
test "$md5_stock" = "$md5_nova" && echo "BIT-EXACT OK: $md5_stock"
```

### Regenerate All 10 Data-Driven Figures

Both scripts read directly from versioned `studies/*/raw.jsonl` and `studies/017-zscale-et-doublons/RESULTATS.md` (requires Python 3, `matplotlib`, `numpy`):

```bash
python tools/make_figures.py       # fig1 to fig6 (or pass --only fig1 fig3 ...)
python tools/make_figures_ext.py   # fig7 to fig10 (or pass --only fig7 fig8 ...)
```

### Run Study Analyses From Versioned Raw Data

```bash
python studies/003-modele-x264/test_model.py
python studies/006-confirmation/analyse.py
python studies/009-replication/analyse.py
python studies/011-langage/show.py
python studies/012-chaine-et-processus/analyse.py
python studies/014-images-en-attente/analyse.py
python studies/015-threads-instabox/analyse.py
python studies/016-slim-lookahead/analyse.py
python studies/017-zscale-et-doublons/analyse.py
python studies/018-nova-frontiere/analyse.py
python studies/021-avx512-slim/analyse.py
python studies/022-irl-adaptme-nova5/analyse.py
python studies/023-fluidite-rife-stabilisation/analyse.py
python studies/024-quatre-generations-codecs/analyse.py
```

### Launch Both Ready-to-Run Blind A/B Test Servers

Study 019 (`p5` targeted games, 18 randomized trials, exact `60.000 fps`, `bad_deltas = 0`):

```bash
python studies/019-preuve-visuelle-p5/serve.py
# Open http://127.0.0.1:8843, complete 18 trials, then:
python studies/019-preuve-visuelle-p5/analyse.py
```

Study 023 (IRL fluidity: `dup_60` vs `rife_60` vs `stab_rife_60`, 10 randomized trials, exact `60.000 fps`, `bad_deltas = 0`):

```bash
python studies/023-fluidite-rife-stabilisation/serve.py
# Open http://127.0.0.1:8844, complete 10 trials, then:
python studies/023-fluidite-rife-stabilisation/analyse.py
```

*(Override clip directory locations via `BLIND19_WORK` and `BLIND23_WORK` environment variables if your prepared MP4 kits live outside `D:/resource-lab-tmp/019` and `D:/resource-lab-tmp/023`.)*

### Repository Map

- [THESE.md](THESE.md): central thesis statement, literature notes, chapters 1 to 18, threats to validity.
- [DOSSIER.md](DOSSIER.md): French executive synthesis covering all 24 studies, closed paths, and open questions.
- [PROTOCOLE.md](PROTOCOLE.md): the 10-rule experimental protocol.
- [JOURNAL.md](JOURNAL.md): chronological log of critiques, container bugs, FMA findings, and discarded runs.
- [nova/](nova/README.md): `x264-nova` v5.1 C/SIMD header ([nova/nova.h](nova/nova.h)) and patch/build script ([nova/build_nova.py](nova/build_nova.py)).
- [tools/](tools/): publication figure generators (`make_figures.py`, `make_figures_ext.py`).
- [lab/](lab/): shared experiment runner (`run.py`), analyser (`analyse.py`), and VM helper (`vm.py`).
- `figures/`: all 10 rendered PNG figures (`fig1` to `fig10`).
- `studies/001-*` to `studies/024-*`: preregistrations, scripts, raw JSONL logs, crops, and `RESULTATS.md` reports.
- [CITATION.cff](CITATION.cff) and [LICENSE](LICENSE).

### Remaining Open Questions

1. **Human perceptual threshold on `p5` and IRL fluidity**: do multiple blind observers reliably detect `NOVA-60`'s `+3.15` to `+5.24` VMAF NEG / `+16.16` `SSIMULACRA2 p5` wins (Study 019, `:8843`) and `RIFE v4.6`'s `-44%` to `-65%` judder drop (Study 023, `:8844`)?
2. **Production `x264-nova` integration**: bundling `x264-nova` v5.1 inside a dedicated FFmpeg build once validated operationally.
3. **Overlay-safe IRL interpolation**: detecting sharp chat/HUD jumps to fall back from `RIFE v4.6` to copy inside the overlay bounding box.
4. **Why AV1 decoder RAM plateaus between 2 and 4 threads** (Study 012, `+23.9%` error on linear prediction).
5. **Why `D`'s CPU advantage narrows from `-12%` isolated to `-3.5%` saturated** (Study 009).
6. **Multi-encode single-process fault isolation**: recovering Study 012's `19 MiB/encode` saving without shared crash blast radius.
7. **Unmeasured axes**: energy (watts/frame), memory bandwidth, cache misses, end-to-end latency, and visual quality after downstream platform transcoding.

### Peer Review and License

- Peer review, critiques, and replication reports: [Discussions](https://github.com/kilworks/resource-lab/discussions) or [Peer Review Issue Template](https://github.com/kilworks/resource-lab/issues/new?template=peer-review.md).
- License: **MIT + NO CLAUDE License (`MITNC-1.0`)**, source available (`SPDX-License-Identifier: LicenseRef-MITNC-1.0`, see [LICENSE](LICENSE)).
