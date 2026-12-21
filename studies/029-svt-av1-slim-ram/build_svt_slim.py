#!/usr/bin/env python3
"""Patch and build SVT-AV1 v4.3.0 with SVT_SLIM_MODE (0=stock, 1=bit-exact min pools, 2=ultra-dense mg<=16 + min pools).

Usage (WSL2):
  python3 studies/029-svt-av1-slim-ram/build_svt_slim.py
Produces:
  /home/kil/svt-av1-lab/build-slim/Bin/Release/SvtAv1EncApp
"""
import os
import pathlib
import shutil
import subprocess
import sys

SRC = pathlib.Path("/home/kil/svt-av1-lab/SVT-AV1")
DST = pathlib.Path("/home/kil/svt-av1-lab/SVT-AV1-slim")
BUILD = pathlib.Path("/home/kil/svt-av1-lab/build-slim")
ENV = dict(os.environ)
ENV["PATH"] = f"/home/kil/opt-venv/bin:/mnt/d/projects/astra/work/bin:{ENV.get('PATH', '/usr/bin:/bin')}"


def patch(rel, old, new):
    p = DST / rel
    txt = p.read_text(encoding="utf-8")
    assert old in txt, f"Target not found in {rel}:\n{old[:160]}"
    assert txt.count(old) == 1, f"Target appeared {txt.count(old)} times in {rel}"
    p.write_text(txt.replace(old, new, 1), encoding="utf-8", newline="\n")


def main():
    if DST.exists():
        shutil.rmtree(DST)
    shutil.copytree(SRC, DST)

    # Patch 1: Add env helper + SVT_SLIM_MODE pool slimming and SVT_SLIM_STATS logging in enc_handle.c
    patch(
        "Source/Lib/Globals/enc_handle.c",
        "static EbErrorType load_default_buffer_configuration_settings(SequenceControlSet* scs) {",
        """static int svt_slim_env_int(const char* name) {
    const char* v = getenv(name);
    return (v && v[0]) ? atoi(v) : 0;
}

static EbErrorType load_default_buffer_configuration_settings(SequenceControlSet* scs) {""",
    )

    patch(
        "Source/Lib/Globals/enc_handle.c",
        """    //#====================== Inter process Fifos ======================
    const uint32_t tot_tf_segs  = scs->tf_segment_column_count * scs->tf_segment_row_count;""",
        """    const int svt_slim_mode = svt_slim_env_int("SVT_SLIM_MODE");
    if (svt_slim_mode >= 1) {
        /* Tier 1 bit-exact pool slimming: eliminate n_extra_mg over-provisioning and cap child/enc_dec pools */
        scs->input_buffer_fifo_init_count              = min_input;
        scs->picture_control_set_pool_init_count       = min_parent;
        scs->pa_reference_picture_buffer_init_count    = min_paref;
        scs->tpl_reference_picture_buffer_init_count   = min_tpl_ref;
        scs->reference_picture_buffer_init_count       = min_ref;
        scs->output_recon_buffer_fifo_init_count       = MAX(min_ref, min_recon);
        scs->me_pool_init_count                        = min_me;
        scs->overlay_input_picture_buffer_init_count   = min_overlay;
        uint32_t slim_child = (svt_slim_mode >= 2) ? min_child : clamp(2, min_child, max_child);
        scs->picture_control_set_pool_init_count_child = slim_child + superres_count;
        scs->enc_dec_pool_init_count                   = slim_child + superres_count;
    }
    if (svt_slim_env_int("SVT_SLIM_STATS")) {
        fprintf(stderr,
                "SVT_SLIM_POOLS slim=%d lp=%u mg=%u lad_mg=%u tpl_lad=%u input=%u parent=%u paref=%u ref=%u tpl_ref=%u me=%u child=%u enc_dec=%u\\n",
                svt_slim_mode, scs->lp, mg_size, scs->lad_mg, scs->tpl_lad_mg,
                scs->input_buffer_fifo_init_count, scs->picture_control_set_pool_init_count,
                scs->pa_reference_picture_buffer_init_count, scs->reference_picture_buffer_init_count,
                scs->tpl_reference_picture_buffer_init_count, scs->me_pool_init_count,
                scs->picture_control_set_pool_init_count_child, scs->enc_dec_pool_init_count);
    }

    //#====================== Inter process Fifos ======================
    const uint32_t tot_tf_segs  = scs->tf_segment_column_count * scs->tf_segment_row_count;""",
    )

    if BUILD.exists():
        shutil.rmtree(BUILD)
    BUILD.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        "cmake", "-G", "Ninja", "-S", str(DST), "-B", str(BUILD),
        "-DCMAKE_BUILD_TYPE=Release", "-DBUILD_SHARED_LIBS=OFF", "-DBUILD_TESTING=OFF",
        "-DBUILD_DEC=OFF",
    ], env=ENV, check=True)
    subprocess.run(["ninja", "-C", str(BUILD), "-j12", "SvtAv1EncApp"], env=ENV, check=True)
    bin_p = BUILD / "Bin" / "Release" / "SvtAv1EncApp"
    if not bin_p.exists():
        # Some SVT-AV1 builds put binaries inside SRC/Bin/Release
        alt = DST / "Bin" / "Release" / "SvtAv1EncApp"
        assert alt.exists(), f"SvtAv1EncApp not found in {bin_p} or {alt}"
        print(f"BUILT SVT-AV1 SLIM AT {alt}", flush=True)
    else:
        print(f"BUILT SVT-AV1 SLIM AT {bin_p}", flush=True)


if __name__ == "__main__":
    main()
