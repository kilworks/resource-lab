# resource-lab

[Version française](README.fr.md)

**Looking for feedback and further research:** I am actively looking for reviews, critiques, counter-examples, and new research directions on this thesis. Everything is welcome (methodology, C/SIMD code, perceptual evaluation, or completely different ideas). Open a [Discussion](https://github.com/kilworks/resource-lab/discussions) or an [Issue](https://github.com/kilworks/resource-lab/issues/new?template=peer-review.md).

Empirical systems and video-compression thesis asking one question: under fixed H.264 production constraints (byte-identical SPS/PPS headers across continuous RTMP rebroadcasts, 1280x720p60, 2 s fixed GOP, CRF 17 capped at 6000 kbps / 12000 kb VBV, unchanged AAC 160 kbps), can an encoder deliver higher perceptual quality while using less CPU and less RAM, and scale cleanly under parallel workloads?

Every study in `studies/` follows [PROTOCOLE.md](PROTOCOLE.md): preregistered hypotheses and falsification thresholds committed to git before measurement, lossless and 1-frame-shift instrument witnesses, randomized blocks, paired medians with 95% bootstrap confidence intervals, and full raw JSONL logs kept without dropping failed runs.

## Proven technologies and key results

### 1. `x264-nova SLIM`: bit-exact in-encoder SIMD lookahead compression + LRU `lowres[1..3]` cache (Study 016)

Study 003 modeled x264's 720p lookahead cost from source at 3.25 MiB/frame (1.58 MiB full-res YUV, 1.24 MiB half-res `lowres[0..3]`, 0.43 MiB lookahead arrays). Study 014 showed that generic lossless FFmpeg codecs (`utvideo`, `ffvhuff`, `magicyuv`, `ffv1`) cost +14.4% to +124.3% extra CPU and fail the efficiency threshold.

`x264-nova` ([nova/nova.h](nova/nova.h), [nova/build_nova.py](nova/build_nova.py)) resolves both bottlenecks inside x264 with zero entropy coding:

- Vertical-delta zigzag pure-SIMD bitpacking of waiting full-resolution `fenc` frames (`P2_16` 4-width in `SLIM=3`; `BP16` 9-width 0..8 bit in `SLIM=4`) with per-slot buffer reuse (zero `mmap/munmap` in steady state).
- An 8-to-12 slot LRU cache for half-pel `lowres[1..3]` planes (92% to 97% hit rate), allocating only `lowres[0]` per waiting frame and regenerating `lowres[1..3]` bit-exact on rare misses.
- Upper-triangle `lowres_costs` allocation and VBV-bounded `out.i_bitstream`/`nal_buffer`.

Confirmed across 192 encodes on 6 clips (3 production streams, 3 Xiph Twitch games), **132/132 bit-exact identical MD5** to stock x264 (4/4 hypotheses confirmed):

| `rc-lookahead` | Mode | x264 MaxRSS (MiB) | RAM vs stock | CPU vs stock | LRU hit rate | Bit-exact |
|---|---|---|---|---|---|---|
| 20 | `stock` | 107.7 | 0.0% | 0.0% | n/a | ref |
| 20 | `SLIM3` (`P2_16` + LRU) | 70.3 | **-34.7%** [-38.2 ; -28.9] | **+4.3%** [+3.5 ; +5.0] | 96.9% | 18/18 |
| 20 | `SLIM4` (`BP16` + LRU) | 68.3 | **-36.6%** [-39.2 ; -32.3] | +6.7% [+6.5 ; +8.6] | 96.9% | 18/18 |
| 40 | `SLIM4` | 92.6 | **-45.9%** (less than stock `la=20` on 6/6) | +7.0% [+6.3 ; +9.9] | 95.1% | 18/18 |
| 60 | `SLIM4` | 114.9 | **-51.1%** [-54.7 ; -45.9] | +7.7% [+6.9 ; +10.2] | 94.1% | 18/18 |
| 100 | `SLIM4` | 160.2 | **-55.6%** [-59.7 ; -50.2] | +8.6% [+7.0 ; +9.4] | 92.1% | 6/6 |

### 2. Hypervisor steal amplification law on shared VMs (Study 015)

Measured on a 4-vCPU rented VM (`ibx-w5`, 88 runs, 4 real clips). Against the preregistered prediction that 1 thread would double wall-clock duration, forcing `1/1` (decoder/x264) instead of `auto/auto` (6 x264 threads) makes single encodes **faster in wall-clock time on 4/4 clips**:

| Condition (dec/x264) | Wall duration | CPU | MaxRSS | Hypervisor `steal` | `dVMAF NEG` |
|---|---|---|---|---|---|
| `auto/auto` (6 x264 threads) | 0.0% | 0.0% | 0.0% | 59.1% | 0.000 |
| `1/2` | -1.1% | -7.4% | -23.7% | 25.9% | -0.003..-0.001 |
| **`1/1`** | **-4.2%** (-3.8% to -5.2%, 4/4) | **-13.3%** (4/4) | **-27.5%** (4/4) | **7.5%** | -0.004..-0.001 |

When the host throttles a VM near one physical core equivalent, multi-threaded encodes wake all vCPUs at once, triggering 59% hypervisor steal on top of multi-thread synchronization overhead. Running `1/1` collapses steal to 7.5% and wins on wall time, CPU, and RAM simultaneously.

### 3. `zscale` (`libzimg`) and coding-order duplicate fast-path (Study 017)

- **`zscale=1280:720:filter=lanczos` vs `scale=1280:720:flags=lanczos`** on 5 real 1080p streams (non-circular evaluation against the lossless 1080p master via neutral `spline36` upscale): **-11.0% total pipeline CPU** `[-14.5 ; -9.2]` (5/5), -1.0% RAM, `dNEG = 0.000`, `dSSIMULACRA2 = +0.068`, `dXPSNR = +0.005`, 5/5 byte-identical SPS/PPS. Confirmed and retained.
- **`X264_NOVA_DUP=1`**: Study 017 rejected v1 (display-order check) after catching a -0.32 to -1.30 VMAF NEG regression on P-frames whose L0 reference in coding order was `t-3`/`t-4` instead of `t-1`. Checking L0 coding-order presence (`fref[0][ri]->i_frame == fenc->i_frame - 1`) in `x264-nova` v4.2 removed the regression (`dNEG = -0.027..-0.002`, `dSSIMULACRA2 = -0.029..+0.004`) while keeping **-15.2% to -21.3% CPU** and **-0.8% to -4.0% bitrate** on 4/4 30fps-to-60fps streams.

### 4. Baseline setting `D` and language profiling (Studies 001 to 013)

- **Setting `D`** (`threads=1`, `sync-lookahead=0`, `rc-lookahead=20`, `trellis=1`, `me=dia`, `aq-strength=0.8`) vs legacy 4-thread production: VMAF NEG +1.54 (8/8 real clips, Study 006) and +1.90 / p5 +4.53 (10/10 games, Study 009), CPU -12% to -20%, RAM -12% to -13%, 100% identical SPS/PPS. Blind test on general clips (Study 013, 1 viewer, 16 trials): 9/16, no visible difference proven on average frames.
- **Assembly and Rust bounds (Study 011, 2/2 games `CSGO` and `WITCHER3`)**: 63.4% to 65.9% of runtime is already hand-written assembly; disabling ASM multiplies CPU by 4.63x to 4.68x while changing RAM by only 2.5% to 2.9%. The heaviest C function (`x264_8_me_search_ref`) is 7.4% to 9.0%.

### 5. `x264-nova` Pareto frontier and worst-5% (`p5`) visual proof (Studies 018 and 019)

**Study 018** (172 runs across 8 clips of 8 s / 4 full GOPs, 6 perceptual metrics, equal-bitrate RD curve, and `N = 1, 2, 4` parallel scaling) combines `SLIM3/4`, coding-order `DUP` v2, and per-slice `QPADAPT` (`deblock=-1:-1`, `psy-rd=0.5:0.0` with updated `h->mb.i_psy_rd` only on VBV-stressed frames `QP >= 25`):

| Config (median across 8 clips vs `D_stock`) | `dVMAF NEG` | `dNEG p5` | `dSSIMULACRA2` | `dS2 p5` | `dXPSNR Y` | MaxRSS % | SPS/PPS |
|---|---|---|---|---|---|---|---|
| `prod_old` (legacy 4 threads) | -1.54 | -1.65 | -2.30 | -2.56 | -0.53 dB | +9.3% | 8/8 |
| `D_stock` (baseline) | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 dB | 0.0% | 8/8 |
| **`NOVA-20`** (`SLIM3`, `la=20`) | **+0.03** | **+0.07** | **+0.01** | **+0.23** | **+0.03 dB** | **-32.2%** [-34.8 ; -28.1] | **8/8** |
| **`NOVA-40`** (`SLIM3`, `la=40`) | **+0.16** (+0.126 RD) | **+0.13** | **+0.25** | **+0.35** | **+0.16 dB** | **-9.7%** [-11.3 ; +0.8] | **8/8** |
| **`NOVA-60`** (`SLIM4`, `la=60`) | **+0.20** | **+0.15** | **+0.28** | **+0.34** | **+0.17 dB** | +8.3% (max 129.9 MiB) | **8/8** |

- **Equal-bitrate RD curve (`NOVA-40` vs `D_stock` CRF 17/16/15)**: positive on 7/8 clips, median **+0.126 VMAF NEG** (`WITCHER3 >= +0.492`, `CSGO +0.333`, `DOTA2 +0.143`, `na_Ns5v >= +0.139`).
- **VBV-constrained worst-5% (`p5`) games**: `NOVA-60` gains **+5.66 SSIMULACRA2 p5 vs `D_stock`** and **+16.16 vs `prod_old`** on `WITCHER3` (at -0.2% lower bitrate and lower 2 s peak: `7890k` vs `8182k`), and **+4.42 vs `D_stock`** (+7.69 vs `prod_old`) on `CSGO`.
- **Parallel scaling (`N = 4` concurrent encodes)**: on 30fps-to-60fps `na_Ns5v`, `4 x NOVA-20` reaches **+16.4% throughput at -34.5% total RAM** and `4 x NOVA-40` reaches **+16.5% throughput at -10.7% total RAM** vs `4 x D_stock`.
- **Preregistered verdicts**: H2, H3, H4 confirmed; H1 rejected on cold-start `vbv-init=0.9` initial 2 s burst (which also affects `prod_old` at `8977k` and `D_stock` at `8932k`, lowered to `8604k`/`8555k` by `NOVA-40`/`NOVA-60`); H5 missed by 2 percentage points on noisy `WITCHER3` alone with `SLIM3` (resolved by `SLIM4` in Study 016).

**Study 019** (2x nearest-neighbor zoomed crops on worst-5% frames + ready-to-run 18-trial blind A/B viewer at `studies/019-preuve-visuelle-p5/serve.py`):

| `WITCHER3` frame #235 (`prod_old` 71.53 -> `D` 82.52 -> `NOVA-60` 85.67 VMAF NEG) | `CSGO` frame #469 (`prod_old` 84.85 -> `D` 89.86 -> `NOVA-60` 95.10 VMAF NEG) |
|---|---|
| ![WITCHER3 p5 2x zoom](studies/019-preuve-visuelle-p5/crops/WITCHER3_p5_zoom2x.png) | ![CSGO p5 2x zoom](studies/019-preuve-visuelle-p5/crops/CSGO_p5_zoom2x.png) |

## Repository layout

- [THESE.md](THESE.md) : central thesis, literature notes, chapters 1 to 15, falsification criteria
- [DOSSIER.md](DOSSIER.md) : standalone executive synthesis of all results, closed dead ends, and open questions
- [PROTOCOLE.md](PROTOCOLE.md) : experimental protocol followed by every study
- [JOURNAL.md](JOURNAL.md) : chronological log of critiques, bench bugs caught by witnesses, and dead ends
- [nova/](nova/README.md) : `x264-nova` C/SIMD source (`nova.h`), reproducible patch/build script (`build_nova.py`)
- [tools/ssimu2-yuv/](tools/ssimu2-yuv/README.md) : multi-threaded Rust SSIMULACRA2 CLI used in Studies 017 and 018
- `studies/001-*` to `studies/019-*` : each study's `PREENREGISTREMENT.md`, scripts, `raw.jsonl` / `data/*.jsonl`, and `RESULTATS.md`
- `lab/` : shared runner (`run.py`), analyser (`analyse.py`), and remote VM orchestrator (`vm.py`)
- [CITATION.cff](CITATION.cff) and [LICENSE](LICENSE) (`MITNC-1.0`, source available)

## Reproduce

Build `x264-nova` on Linux / WSL2 (requires `gcc`, `nasm >= 2.13`, and a clone of `x264`):

```bash
python3 nova/build_nova.py /path/to/x264 /path/to/x264-nova
```

Run any study analysis locally from versioned raw data:

```bash
python studies/015-threads-instabox/analyse.py
python studies/016-slim-lookahead/analyse.py
python studies/017-zscale-et-doublons/analyse.py
python studies/018-nova-frontiere/analyse.py
python studies/011-langage/show.py
```

Public gaming sources come from the Xiph Twitch dataset; private production clips referenced in Studies 001, 004 to 006, 015, and 017 are not redistributed.

## Peer review and independent replication

Methodological critiques, falsification attempts, and independent replications on other CPUs or video corpora are welcome via GitHub Discussions or the [Peer Review issue template](.github/ISSUE_TEMPLATE/peer-review.md). Negative results and rejected hypotheses are kept in the repository alongside confirmed ones.
