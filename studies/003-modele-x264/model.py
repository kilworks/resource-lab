"""Memory x264 allocates per frame and per thread, added up from its source (mirror/x264 master, read 2026-12-20), no fitted value.

frame.c frame_new(), macroblock.c x264_macroblock_cache_allocate(), encoder.c x264_encoder_open(). 8-bit 4:2:0 progressive,
CABAC, AQ on, weightp 1, pyramid on, 64-byte alignment, CRF. Not counted: sizeof(x264_t), scratch buffers, heap overhead."""


def align(x, a):
    return (x + a - 1) // a * a


def stride(x, dis):
    x = align(x, 64)
    return x if x & (dis - 1) else x + 64


def plane(x, dis=1024):
    return x if x & (dis - 1) else x + 128


def parts(w, h, bf=3, refs=3, crf=17):
    W, H = align(w, 16), align(h, 16)
    mb, s, sl = W * H // 256, stride(W + 96, 1024), stride(W // 2 + 96, 2048)
    chroma, luma, low = s * (H // 2 + 32), plane(s * (H + 64)), 4 * plane(sl * (H // 2 + 64))
    fenc = chroma + luma + low + 2 * (bf + 1) * 8 * mb + (bf + 2) ** 2 * 2 * mb + 2 * mb + 10 * mb
    fdec = chroma + 4 * luma + 2 * mb + 2 * 64 * mb + 4 * (mb + 1) + 2 * 4 * mb
    cache = 98 * mb + (refs + 1) * 4 * (mb + 1) + s * (H + 64)
    bits = max(1_000_000, w * h * 4 * 0.95 ** crf * 1.4)
    return fenc, fdec, cache, bits


def extra(w, h, threads=4, sync=4, lookahead=10, base=(4, 4, 10)):
    """MiB above the base configuration."""
    fenc, fdec, cache, bits = parts(w, h)
    dt, ds, dl = threads - base[0], sync - base[1], lookahead - base[2]
    return (dt * (fenc + fdec + cache + bits) + (ds + dl) * fenc + ((sync > 0) - (base[1] > 0)) * cache) / 2**20


if __name__ == "__main__":
    for size in ((640, 360), (1280, 720), (1920, 1080)):
        print(size, "fenc fdec cache bits MiB:", *(round(x / 2**20, 2) for x in parts(*size)), "| par thread", round(sum(parts(*size)) / 2**20, 2))
        print("   ", {n: round(extra(*size, **k), 1) for n, k in {"T2": dict(threads=2), "T8": dict(threads=8), "T16": dict(threads=16), "T22": dict(threads=22), "S0": dict(sync=0), "L20": dict(lookahead=20), "L40": dict(lookahead=40)}.items()})
