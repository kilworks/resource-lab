#!/usr/bin/env python3
"""Build a standalone ffmpeg-nova binary linked against static libx264.a (x264-nova v5.2) + libzimg (zscale).

Usage (WSL2 / Linux):
  python3 nova/build_ffmpeg_nova.py [/home/kil/ffmpeg-nova-lab]
Produces:
  /home/kil/ffmpeg-nova-lab/bin/ffmpeg-nova
  /home/kil/ffmpeg-nova-lab/bin/ffmpeg-stock  (linked against vanilla x264 for A/B testing)
"""
import os
import pathlib
import subprocess
import sys

BASE = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path("/home/kil/ffmpeg-nova-lab")
X264_NOVA = pathlib.Path("/home/kil/x264-lab/x264-nova")
X264_STOCK = pathlib.Path("/home/kil/x264-lab/x264")
PREFIX_ZIMG = BASE / "zimg-prefix"
PREFIX_NOVA = BASE / "x264-nova-prefix"
PREFIX_STOCK = BASE / "x264-stock-prefix"
BIN_DIR = BASE / "bin"
BASE.mkdir(parents=True, exist_ok=True)
BIN_DIR.mkdir(parents=True, exist_ok=True)

ENV = dict(os.environ)
ENV["PATH"] = f"/mnt/d/projects/astra/work/bin:/home/kil/opt-venv/bin:{ENV.get('PATH', '/usr/bin:/bin')}"


def run(cmd, cwd=None, env=None):
    print("+", cmd if isinstance(cmd, str) else " ".join(map(str, cmd)), flush=True)
    subprocess.run(cmd, cwd=cwd, env=env or ENV, check=True)


def install_x264_prefix(src_dir, prefix):
    """Install static libx264.a + headers + x264.pc into prefix."""
    if (prefix / "lib" / "libx264.a").exists():
        return
    (prefix / "lib" / "pkgconfig").mkdir(parents=True, exist_ok=True)
    (prefix / "include").mkdir(parents=True, exist_ok=True)
    for hdr in ("x264.h", "x264_config.h"):
        subprocess.run(["cp", "-f", str(src_dir / hdr), str(prefix / "include" / hdr)], check=True)
    subprocess.run(["cp", "-f", str(src_dir / "libx264.a"), str(prefix / "lib" / "libx264.a")], check=True)
    pc = f"""prefix={prefix}
exec_prefix=${{prefix}}
libdir=${{exec_prefix}}/lib
includedir=${{prefix}}/include

Name: x264
Description: H.264 encoder library (resource-lab)
Version: 0.165.0
Libs: -L${{libdir}} -lx264 -lpthread -lm -ldl
Cflags: -I${{includedir}}
"""
    (prefix / "lib" / "pkgconfig" / "x264.pc").write_text(pc, encoding="utf-8", newline="\n")


def build_zimg():
    """Build static libzimg (for zscale filter) if not yet installed."""
    if (PREFIX_ZIMG / "lib" / "libzimg.a").exists():
        return
    zsrc = BASE / "zimg"
    if not zsrc.exists():
        run(["git", "clone", "--depth", "1", "--branch", "release-3.0.5", "https://github.com/sekrit-twc/zimg.git", str(zsrc)])
    if not (zsrc / "configure").exists():
        # Fallback if autotools absent: use preinstalled system libzimg.so.2 + upstream zimg.h header!
        if pathlib.Path("/usr/lib/x86_64-linux-gnu/libzimg.so.2").exists():
            (PREFIX_ZIMG / "include").mkdir(parents=True, exist_ok=True)
            (PREFIX_ZIMG / "lib" / "pkgconfig").mkdir(parents=True, exist_ok=True)
            subprocess.run(["cp", "-f", str(zsrc / "src" / "zimg" / "api" / "zimg.h"), str(PREFIX_ZIMG / "include" / "zimg.h")], check=True)
            subprocess.run(["ln", "-sf", "/usr/lib/x86_64-linux-gnu/libzimg.so.2", str(PREFIX_ZIMG / "lib" / "libzimg.so")], check=True)
            pc = f"""prefix={PREFIX_ZIMG}
libdir={PREFIX_ZIMG}/lib
includedir={PREFIX_ZIMG}/include

Name: zimg
Description: Scaling library
Version: 3.0.5
Libs: -L${{libdir}} -Wl,-rpath,/usr/lib/x86_64-linux-gnu -lzimg -lstdc++ -lm
Cflags: -I${{includedir}}
"""
            (PREFIX_ZIMG / "lib" / "pkgconfig" / "zimg.pc").write_text(pc, encoding="utf-8", newline="\n")
            return
    run(["./autogen.sh"], cwd=zsrc)
    run(["./configure", f"--prefix={PREFIX_ZIMG}", "--enable-static", "--disable-shared"], cwd=zsrc)
    run(["make", "-j8"], cwd=zsrc)
    run(["make", "install"], cwd=zsrc)


def build_ffmpeg(variant, x264_prefix):
    out_bin = BIN_DIR / f"ffmpeg-{variant}"
    if out_bin.exists():
        print(f"Already built: {out_bin}", flush=True)
        return
    fsrc = BASE / "ffmpeg-src"
    if not fsrc.exists():
        run(["git", "clone", "--depth", "1", "--branch", "n7.1", "https://github.com/FFmpeg/FFmpeg.git", str(fsrc)])
    bdir = BASE / f"build-{variant}"
    bdir.mkdir(parents=True, exist_ok=True)
    env = dict(ENV)
    env["PKG_CONFIG_PATH"] = f"{x264_prefix}/lib/pkgconfig:{PREFIX_ZIMG}/lib/pkgconfig"
    run([
        str(fsrc / "configure"),
        f"--prefix={BASE}/inst-{variant}",
        "--enable-gpl",
        "--enable-libx264",
        "--enable-libzimg",
        "--disable-doc", "--disable-debug", "--disable-ffplay", "--disable-ffprobe",
        "--disable-autodetect",
        "--enable-pthreads",
        "--pkg-config-flags=--static",
    ], cwd=bdir, env=env)
    run(["make", "-j12"], cwd=bdir, env=env)
    subprocess.run(["cp", "-f", str(bdir / "ffmpeg"), str(out_bin)], check=True)
    print(f"BUILT {out_bin} SUCCESS!", flush=True)


def main():
    install_x264_prefix(X264_NOVA, PREFIX_NOVA)
    install_x264_prefix(X264_STOCK, PREFIX_STOCK)
    build_zimg()
    build_ffmpeg("nova", PREFIX_NOVA)
    build_ffmpeg("stock", PREFIX_STOCK)


if __name__ == "__main__":
    main()
