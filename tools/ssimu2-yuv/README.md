# ssimu2-yuv

Multi-threaded Rust CLI computing SSIMULACRA2 (mean, 5th percentile `p5`, minimum) over raw 8-bit 4:2:0 YUV (`BT.709`, `BT.1886` transfer, limited range) for Studies 017 and 018.

## Build

```bash
cargo build --release
```

## Usage

```bash
./target/release/ssimu2-yuv <ref.yuv> <dist.yuv> <width> <height> [frame_step]
```

Output is JSON: `{"n":120,"ssimu2":82.9001,"ssimu2_p5":57.1012,"ssimu2_min":51.4021}`.
Witness checks: identical frames score `100.0000`; a 1-frame shift scores negative (`-32.0` on `cx_ZVFS`).
