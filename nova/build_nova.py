#!/usr/bin/env python3
"""Build x264-nova from vanilla x264 source (/home/kil/x264-lab/x264 -> /home/kil/x264-lab/x264-nova).

Architectural extensions (toggled via environment variables; all 0 = bit-exact stock x264):
  X264_NOVA_SLIM     : 1 = AVX2 32-px packed fenc + trimmed VBV bitstream + upper-triangle lowres_costs + mallopt (BIT-EXACT)
                       2 = SSE4.1 16-px P2 packed fenc + above (BIT-EXACT)
                       3 = SLIM2 + LRU-cached lowres[1..3] half-pel planes (BIT-EXACT)
                       4 = 9-width SIMD_BP16 packed fenc + LRU-cached lowres[1..3] (BIT-EXACT)
                       5 = Zen 5 AVX-512 9-width bitplane packed fenc + LRU-cached lowres[1..3] (BIT-EXACT)
  X264_NOVA_LR_SLOTS : LRU slot count for SLIM >= 3 (default: 8 for la<=24, 10 for la<=64, 12 otherwise)
  X264_NOVA_DUP      : 1 = 128-bit AVX2 exact-duplicate frame fast-path (coding-order L0 verified)
  X264_NOVA_QPADAPT  : 1 = QP-adaptive per-slice deblock (-1,-1) + psy-rd (0.5:0.0) when i_global_qp >= 25 (SPS/PPS identical)
  X264_NOVA_ADAPTME  : 1 = lookahead-driven adaptive ME (dia -> hex/24 on high-motion IRL frames), 2 = umh/24 (SPS/PPS identical)
  X264_NOVA_VBVGUARD : 1 = VBV-starvation & QP-spike guard (slice deblock + ref RD boost + softened psy-rd, SPS/PPS identical)
"""
import os, pathlib, platform, shutil, subprocess, sys

SRC = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path("/home/kil/x264-lab/x264")
DST = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else pathlib.Path("/home/kil/x264-lab/x264-nova")
NOVA_H = pathlib.Path(__file__).resolve().with_name("nova.h")

if DST.exists():
    shutil.rmtree(DST)
shutil.copytree(SRC, DST)
shutil.copy2(NOVA_H, DST / "common" / "nova.h")


def patch(rel, old, new):
    p = DST / rel
    txt = p.read_text(encoding="utf-8")
    assert old in txt, f"Target not found in {rel}:\n{old[:140]}"
    assert txt.count(old) == 1, f"Target appeared {txt.count(old)} times in {rel}"
    p.write_text(txt.replace(old, new, 1), encoding="utf-8", newline="\n")


# 1. common/frame.h
patch("common/frame.h",
      "#define PADH2 (PADH_ALIGN + PADH)\n",
      "#define PADH2 (PADH_ALIGN + PADH)\n#include \"common/nova.h\"\n#define NOVA_LR_MAX_SLOTS 32\n")
patch("common/frame.h",
      "    int b_duplicate;\n    struct x264_frame *orig;\n",
      "    int b_duplicate;\n    struct x264_frame *orig;\n"
      "    nova_packed_frame_t nova_packed;\n"
      "    uint8_t nova_is_slim;\n"
      "    uint8_t nova_is_dup;\n"
      "    int8_t  nova_lr_slot;\n")
patch("common/frame.h",
      "#define x264_frame_expand_border_lowres x264_template(frame_expand_border_lowres)\nvoid          x264_frame_expand_border_lowres( x264_frame_t *frame );\n",
      "#define x264_frame_expand_border_lowres x264_template(frame_expand_border_lowres)\nvoid          x264_frame_expand_border_lowres( x264_frame_t *frame );\n"
      "#define x264_nova_lr_ensure x264_template(nova_lr_ensure)\nvoid          x264_nova_lr_ensure( x264_t *h, x264_frame_t *f, x264_frame_t *exclude );\n"
      "#define x264_nova_lr_evict x264_template(nova_lr_evict)\nvoid          x264_nova_lr_evict( x264_t *h, x264_frame_t *f );\n"
      "#define x264_nova_lr_acquire_init x264_template(nova_lr_acquire_init)\nvoid          x264_nova_lr_acquire_init( x264_t *h, x264_frame_t *f );\n")

# 2. common/common.h
patch("common/common.h",
      "    x264_lookahead_t *lookahead;\n",
      "    x264_lookahead_t *lookahead;\n"
      "    int      nova_slim_mode;\n"
      "    int      nova_dup_mode;\n"
      "    int      nova_qpadapt_mode;\n"
      "    int      nova_adaptme_mode;\n"
      "    int      nova_vbvguard_mode;\n"
      "    int      nova_prev_qp_type[3];\n"
      "    uint64_t nova_adaptme_hits;\n"
      "    uint64_t nova_vbvguard_hits;\n"
      "    pixel   *nova_stage_buf[2];\n"
      "    pixel   *nova_stage_plane[2];\n"
      "    uint8_t *nova_pack_tmp;\n"
      "    size_t   nova_pack_tmp_sz;\n"
      "    uint64_t nova_prev_h0;\n"
      "    uint64_t nova_prev_h1;\n"
      "    int      nova_have_prev_hash;\n"
      "    int      nova_lr_num_slots;\n"
      "    uint64_t nova_lr_clock;\n"
      "    uint64_t nova_lr_hits;\n"
      "    uint64_t nova_lr_misses;\n"
      "    pixel   *nova_lr_dummy0_buf;\n"
      "    pixel   *nova_lr_dummy0;\n"
      "    struct {\n"
      "        pixel        *buf;\n"
      "        pixel        *p[3];\n"
      "        x264_frame_t *owner;\n"
      "        uint64_t      tick;\n"
      "    } nova_lr_cache[NOVA_LR_MAX_SLOTS];\n")

# 3. common/frame.c
patch("common/frame.c",
      """    if( i_csp == X264_CSP_NV12 || i_csp == X264_CSP_NV16 )
    {
        int chroma_padv = i_padv >> (i_csp == X264_CSP_NV12);
        int chroma_plane_size = (frame->i_stride[1] * (frame->i_lines[1] + 2*chroma_padv));
        PREALLOC( frame->buffer[1], chroma_plane_size * SIZEOF_PIXEL );
        if( PARAM_INTERLACED )
            PREALLOC( frame->buffer_fld[1], chroma_plane_size * SIZEOF_PIXEL );
    }

    /* all 4 luma planes allocated together, since the cacheline split code
     * requires them to be in-phase wrt cacheline alignment. */

    for( int p = 0; p < luma_plane_count; p++ )
    {
        int64_t luma_plane_size = align_plane_size( frame->i_stride[p] * (frame->i_lines[p] + 2*i_padv), disalign );
        if( h->param.analyse.i_subpel_refine && b_fdec )
            luma_plane_size *= 4;

        /* FIXME: Don't allocate both buffers in non-adaptive MBAFF. */
        PREALLOC( frame->buffer[p], luma_plane_size * SIZEOF_PIXEL );
        if( PARAM_INTERLACED )
            PREALLOC( frame->buffer_fld[p], luma_plane_size * SIZEOF_PIXEL );
    }""",
      """    int nova_slim_fenc = (!b_fdec && h->nova_slim_mode > 0 && BIT_DEPTH == 8 && i_csp == X264_CSP_NV12 && !PARAM_INTERLACED) ? h->nova_slim_mode : 0;
    frame->nova_is_slim = (uint8_t)nova_slim_fenc;
    frame->nova_lr_slot = -1;
    if( !nova_slim_fenc )
    {
        if( i_csp == X264_CSP_NV12 || i_csp == X264_CSP_NV16 )
        {
            int chroma_padv = i_padv >> (i_csp == X264_CSP_NV12);
            int chroma_plane_size = (frame->i_stride[1] * (frame->i_lines[1] + 2*chroma_padv));
            PREALLOC( frame->buffer[1], chroma_plane_size * SIZEOF_PIXEL );
            if( PARAM_INTERLACED )
                PREALLOC( frame->buffer_fld[1], chroma_plane_size * SIZEOF_PIXEL );
        }

        for( int p = 0; p < luma_plane_count; p++ )
        {
            int64_t luma_plane_size = align_plane_size( frame->i_stride[p] * (frame->i_lines[p] + 2*i_padv), disalign );
            if( h->param.analyse.i_subpel_refine && b_fdec )
                luma_plane_size *= 4;

            PREALLOC( frame->buffer[p], luma_plane_size * SIZEOF_PIXEL );
            if( PARAM_INTERLACED )
                PREALLOC( frame->buffer_fld[p], luma_plane_size * SIZEOF_PIXEL );
        }
    }""")

patch("common/frame.c",
      """            PREALLOC( frame->buffer_lowres, 4 * luma_plane_size * SIZEOF_PIXEL );

            for( int j = 0; j <= !!h->param.i_bframe; j++ )
                for( int i = 0; i <= h->param.i_bframe; i++ )
                {
                    PREALLOC( frame->lowres_mvs[j][i], 2*i_mb_count*sizeof(int16_t) );
                    PREALLOC( frame->lowres_mv_costs[j][i], i_mb_count*sizeof(int) );
                }
            PREALLOC( frame->i_propagate_cost, i_mb_count * sizeof(uint16_t) );
            for( int j = 0; j <= h->param.i_bframe+1; j++ )
                for( int i = 0; i <= h->param.i_bframe+1; i++ )
                    PREALLOC( frame->lowres_costs[j][i], i_mb_count * sizeof(uint16_t) );""",
      """            PREALLOC( frame->buffer_lowres, (nova_slim_fenc >= 3 ? 1 : 4) * luma_plane_size * SIZEOF_PIXEL );

            for( int j = 0; j <= !!h->param.i_bframe; j++ )
                for( int i = 0; i <= h->param.i_bframe; i++ )
                {
                    PREALLOC( frame->lowres_mvs[j][i], 2*i_mb_count*sizeof(int16_t) );
                    PREALLOC( frame->lowres_mv_costs[j][i], i_mb_count*sizeof(int) );
                }
            PREALLOC( frame->i_propagate_cost, i_mb_count * sizeof(uint16_t) );
            for( int j = 0; j <= h->param.i_bframe+1; j++ )
                for( int i = 0; i <= h->param.i_bframe+1; i++ )
                    if( !nova_slim_fenc || (j + i <= h->param.i_bframe + 1) )
                        PREALLOC( frame->lowres_costs[j][i], i_mb_count * sizeof(uint16_t) );""")

patch("common/frame.c",
      """    if( i_csp == X264_CSP_NV12 || i_csp == X264_CSP_NV16 )
    {
        int chroma_padv = i_padv >> (i_csp == X264_CSP_NV12);
        frame->plane[1] = frame->buffer[1] + frame->i_stride[1] * chroma_padv + PADH_ALIGN;
        if( PARAM_INTERLACED )
            frame->plane_fld[1] = frame->buffer_fld[1] + frame->i_stride[1] * chroma_padv + PADH_ALIGN;
    }

    for( int p = 0; p < luma_plane_count; p++ )
    {
        int64_t luma_plane_size = align_plane_size( frame->i_stride[p] * (frame->i_lines[p] + 2*i_padv), disalign );
        if( h->param.analyse.i_subpel_refine && b_fdec )
        {
            for( int i = 0; i < 4; i++ )
            {
                frame->filtered[p][i] = frame->buffer[p] + i*luma_plane_size + frame->i_stride[p] * i_padv + PADH_ALIGN;
                if( PARAM_INTERLACED )
                    frame->filtered_fld[p][i] = frame->buffer_fld[p] + i*luma_plane_size + frame->i_stride[p] * i_padv + PADH_ALIGN;
            }
            frame->plane[p] = frame->filtered[p][0];
            frame->plane_fld[p] = frame->filtered_fld[p][0];
        }
        else
        {
            frame->filtered[p][0] = frame->plane[p] = frame->buffer[p] + frame->i_stride[p] * i_padv + PADH_ALIGN;
            if( PARAM_INTERLACED )
                frame->filtered_fld[p][0] = frame->plane_fld[p] = frame->buffer_fld[p] + frame->i_stride[p] * i_padv + PADH_ALIGN;
        }
    }""",
      """    if( nova_slim_fenc )
    {
        frame->buffer[0] = frame->buffer[1] = NULL;
        frame->plane[0] = frame->filtered[0][0] = h->nova_stage_plane[0];
        frame->plane[1] = h->nova_stage_plane[1];
    }
    else
    {
        if( i_csp == X264_CSP_NV12 || i_csp == X264_CSP_NV16 )
        {
            int chroma_padv = i_padv >> (i_csp == X264_CSP_NV12);
            frame->plane[1] = frame->buffer[1] + frame->i_stride[1] * chroma_padv + PADH_ALIGN;
            if( PARAM_INTERLACED )
                frame->plane_fld[1] = frame->buffer_fld[1] + frame->i_stride[1] * chroma_padv + PADH_ALIGN;
        }

        for( int p = 0; p < luma_plane_count; p++ )
        {
            int64_t luma_plane_size = align_plane_size( frame->i_stride[p] * (frame->i_lines[p] + 2*i_padv), disalign );
            if( h->param.analyse.i_subpel_refine && b_fdec )
            {
                for( int i = 0; i < 4; i++ )
                {
                    frame->filtered[p][i] = frame->buffer[p] + i*luma_plane_size + frame->i_stride[p] * i_padv + PADH_ALIGN;
                    if( PARAM_INTERLACED )
                        frame->filtered_fld[p][i] = frame->buffer_fld[p] + i*luma_plane_size + frame->i_stride[p] * i_padv + PADH_ALIGN;
                }
                frame->plane[p] = frame->filtered[p][0];
                frame->plane_fld[p] = frame->filtered_fld[p][0];
            }
            else
            {
                frame->filtered[p][0] = frame->plane[p] = frame->buffer[p] + frame->i_stride[p] * i_padv + PADH_ALIGN;
                if( PARAM_INTERLACED )
                    frame->filtered_fld[p][0] = frame->plane_fld[p] = frame->buffer_fld[p] + frame->i_stride[p] * i_padv + PADH_ALIGN;
            }
        }
    }""")

patch("common/frame.c",
      """        if( h->frames.b_have_lowres )
        {
            int64_t luma_plane_size = align_plane_size( frame->i_stride_lowres * (frame->i_lines[0]/2 + 2*PADV), disalign );
            for( int i = 0; i < 4; i++ )
                frame->lowres[i] = frame->buffer_lowres + frame->i_stride_lowres * PADV + PADH_ALIGN + i * luma_plane_size;""",
      """        if( h->frames.b_have_lowres )
        {
            int64_t luma_plane_size = align_plane_size( frame->i_stride_lowres * (frame->i_lines[0]/2 + 2*PADV), disalign );
            if( nova_slim_fenc >= 3 )
            {
                frame->lowres[0] = frame->buffer_lowres + frame->i_stride_lowres * PADV + PADH_ALIGN;
                frame->lowres[1] = frame->lowres[2] = frame->lowres[3] = NULL;
            }
            else
            {
                for( int i = 0; i < 4; i++ )
                    frame->lowres[i] = frame->buffer_lowres + frame->i_stride_lowres * PADV + PADH_ALIGN + i * luma_plane_size;
            }""")

patch("common/frame.c",
      "    if( !frame->b_duplicate )\n    {\n        x264_free( frame->base );\n",
      "    if( !frame->b_duplicate )\n    {\n        free( frame->nova_packed.data );\n        frame->nova_packed.data = NULL;\n        x264_free( frame->base );\n")

patch("common/frame.c",
      """void x264_frame_expand_border_lowres( x264_frame_t *frame )
{
    for( int i = 0; i < 4; i++ )
        plane_expand_border( frame->lowres[i], frame->i_stride_lowres, frame->i_width_lowres, frame->i_lines_lowres, PADH, PADV, 1, 1, 0 );
}""",
      """void x264_frame_expand_border_lowres( x264_frame_t *frame )
{
    for( int i = 0; i < 4; i++ )
        if( frame->lowres[i] )
            plane_expand_border( frame->lowres[i], frame->i_stride_lowres, frame->i_width_lowres, frame->i_lines_lowres, PADH, PADV, 1, 1, 0 );
}

void x264_nova_lr_evict( x264_t *h, x264_frame_t *f )
{
    int s = f->nova_lr_slot;
    if( s >= 0 && s < h->nova_lr_num_slots && h->nova_lr_cache[s].owner == f )
    {
        h->nova_lr_cache[s].owner = NULL;
        h->nova_lr_cache[s].tick = 0;
        f->nova_lr_slot = -1;
        f->lowres[1] = f->lowres[2] = f->lowres[3] = NULL;
    }
}

static int nova_lr_pick_slot( x264_t *h, x264_frame_t *f, x264_frame_t *exclude )
{
    int best = -1;
    uint64_t best_tick = UINT64_MAX;
    for( int i = 0; i < h->nova_lr_num_slots; i++ )
    {
        if( h->nova_lr_cache[i].owner == NULL ) { best = i; break; }
        if( h->nova_lr_cache[i].owner == exclude ) continue;
        if( h->nova_lr_cache[i].tick < best_tick ) { best_tick = h->nova_lr_cache[i].tick; best = i; }
    }
    x264_frame_t *old = h->nova_lr_cache[best].owner;
    if( old )
    {
        old->nova_lr_slot = -1;
        old->lowres[1] = old->lowres[2] = old->lowres[3] = NULL;
    }
    h->nova_lr_cache[best].owner = f;
    h->nova_lr_cache[best].tick = ++h->nova_lr_clock;
    f->nova_lr_slot = (int8_t)best;
    for( int k = 0; k < 3; k++ )
        f->lowres[k + 1] = h->nova_lr_cache[best].p[k];
    return best;
}

void x264_nova_lr_acquire_init( x264_t *h, x264_frame_t *f )
{
    if( f->nova_is_slim < 3 ) return;
    if( f->nova_lr_slot >= 0 && h->nova_lr_cache[f->nova_lr_slot].owner == f )
        h->nova_lr_cache[f->nova_lr_slot].tick = ++h->nova_lr_clock;
    else
        nova_lr_pick_slot( h, f, NULL );
}

void x264_nova_lr_ensure( x264_t *h, x264_frame_t *f, x264_frame_t *exclude )
{
#if BIT_DEPTH == 8 && defined(NOVA_HAS_SIMD)
    if( !f || f->nova_is_slim < 3 ) return;
    int s = f->nova_lr_slot;
    if( s >= 0 && s < h->nova_lr_num_slots && h->nova_lr_cache[s].owner == f )
    {
        h->nova_lr_cache[s].tick = ++h->nova_lr_clock;
        h->nova_lr_hits++;
        return;
    }
    h->nova_lr_misses++;
    nova_lr_pick_slot( h, f, exclude );
    pixel *src = h->nova_stage_plane[0];
    int i_stride = f->i_stride[0], i_width = f->i_width[0], i_height = f->i_lines[0];
    if( h->nova_slim_mode == 5 )
        nova_decompress_plane_bp16_avx512( f->nova_packed.data, i_width, i_height, (uint8_t*)src, i_stride );
    else if( h->nova_slim_mode == 4 )
        nova_decompress_plane_bp16( f->nova_packed.data, i_width, i_height, (uint8_t*)src, i_stride );
    else
        nova_decompress_plane_p2_16( f->nova_packed.data, i_width, i_height, (uint8_t*)src, i_stride );
    for( int y = 0; y < i_height; y++ )
        src[i_width + y*i_stride] = src[i_width - 1 + y*i_stride];
    memcpy( src + i_stride*i_height, src + i_stride*(i_height - 1), (i_width + 1) * SIZEOF_PIXEL );
    h->mc.frame_init_lowres_core( src, h->nova_lr_dummy0, f->lowres[1], f->lowres[2], f->lowres[3],
                                  i_stride, f->i_stride_lowres, f->i_width_lowres, f->i_lines_lowres );
    for( int k = 1; k < 4; k++ )
        plane_expand_border( f->lowres[k], f->i_stride_lowres, f->i_width_lowres, f->i_lines_lowres, PADH, PADV, 1, 1, 0 );
#endif
}""")

patch("common/frame.c",
      """    frame->i_reference_count--;
    if( frame->i_reference_count == 0 )
        x264_frame_push( h->frames.unused[frame->b_fdec], frame );""",
      """    frame->i_reference_count--;
    if( frame->i_reference_count == 0 )
    {
        if( frame->nova_is_slim >= 3 )
            x264_nova_lr_evict( h, frame );
        x264_frame_push( h->frames.unused[frame->b_fdec], frame );
    }""")

# 4. common/mc.c
patch("common/mc.c",
      """    h->mc.frame_init_lowres_core( src, frame->lowres[0], frame->lowres[1], frame->lowres[2], frame->lowres[3],
                                  i_stride, frame->i_stride_lowres, frame->i_width_lowres, frame->i_lines_lowres );""",
      """    if( frame->nova_is_slim >= 3 )
        x264_nova_lr_acquire_init( h, frame );
    h->mc.frame_init_lowres_core( src, frame->lowres[0], frame->lowres[1], frame->lowres[2], frame->lowres[3],
                                  i_stride, frame->i_stride_lowres, frame->i_width_lowres, frame->i_lines_lowres );""")

# 5. encoder/slicetype.c
patch("encoder/slicetype.c",
      """static NOINLINE pixel *weight_cost_init_luma( x264_t *h, x264_frame_t *fenc, x264_frame_t *ref, pixel *dest )
{
    int ref0_distance = fenc->i_frame - ref->i_frame - 1;""",
      """static NOINLINE pixel *weight_cost_init_luma( x264_t *h, x264_frame_t *fenc, x264_frame_t *ref, pixel *dest )
{
    int ref0_distance = fenc->i_frame - ref->i_frame - 1;
    if( ref->nova_is_slim >= 3 )
        x264_nova_lr_ensure( h, ref, fenc );""")

patch("encoder/slicetype.c",
      """static NOINLINE void weight_cost_init_chroma( x264_t *h, x264_frame_t *fenc, x264_frame_t *ref, pixel *dstu, pixel *dstv )
{
    int ref0_distance = fenc->i_frame - ref->i_frame - 1;
    int i_stride = fenc->i_stride[1];
    int i_lines = fenc->i_lines[1];
    int i_width = fenc->i_width[1];
    int v_shift = CHROMA_V_SHIFT;
    int cw = 8*h->mb.i_mb_width;
    int ch = 16*h->mb.i_mb_height >> v_shift;
    int height = 16 >> v_shift;""",
      """static NOINLINE void weight_cost_init_chroma( x264_t *h, x264_frame_t *fenc, x264_frame_t *ref, pixel *dstu, pixel *dstv )
{
    int ref0_distance = fenc->i_frame - ref->i_frame - 1;
    int i_stride = fenc->i_stride[1];
    int i_lines = fenc->i_lines[1];
    int i_width = fenc->i_width[1];
    int v_shift = CHROMA_V_SHIFT;
    int cw = 8*h->mb.i_mb_width;
    int ch = 16*h->mb.i_mb_height >> v_shift;
    int height = 16 >> v_shift;
    pixel *tmp_fenc_uv = NULL, *tmp_ref_uv = NULL;
    pixel *orig_fenc_p1 = fenc->plane[1], *orig_ref_p1 = ref->plane[1];
#if BIT_DEPTH == 8 && defined(NOVA_HAS_SIMD)
    if( fenc->nova_is_slim && fenc->nova_packed.data )
    {
        int cpad = PADV >> 1;
        tmp_fenc_uv = calloc( 1, (size_t)i_stride * (i_lines + 2*cpad) );
        fenc->plane[1] = tmp_fenc_uv + i_stride * cpad + PADH_ALIGN;
        if( h->nova_slim_mode == 5 )
            nova_decompress_plane_bp16_avx512( fenc->nova_packed.data + fenc->nova_packed.y_bytes, i_width*2, i_lines, (uint8_t*)fenc->plane[1], i_stride );
        else if( h->nova_slim_mode == 4 )
            nova_decompress_plane_bp16( fenc->nova_packed.data + fenc->nova_packed.y_bytes, i_width*2, i_lines, (uint8_t*)fenc->plane[1], i_stride );
        else if( h->nova_slim_mode >= 2 )
            nova_decompress_plane_p2_16( fenc->nova_packed.data + fenc->nova_packed.y_bytes, i_width*2, i_lines, (uint8_t*)fenc->plane[1], i_stride );
        else
            nova_decompress_plane_p2_32( fenc->nova_packed.data + fenc->nova_packed.y_bytes, i_width*2, i_lines, (uint8_t*)fenc->plane[1], i_stride );
    }
    if( ref->nova_is_slim && ref->nova_packed.data )
    {
        int cpad = PADV >> 1;
        tmp_ref_uv = calloc( 1, (size_t)i_stride * (i_lines + 2*cpad) );
        ref->plane[1] = tmp_ref_uv + i_stride * cpad + PADH_ALIGN;
        if( h->nova_slim_mode == 5 )
            nova_decompress_plane_bp16_avx512( ref->nova_packed.data + ref->nova_packed.y_bytes, i_width*2, i_lines, (uint8_t*)ref->plane[1], i_stride );
        else if( h->nova_slim_mode == 4 )
            nova_decompress_plane_bp16( ref->nova_packed.data + ref->nova_packed.y_bytes, i_width*2, i_lines, (uint8_t*)ref->plane[1], i_stride );
        else if( h->nova_slim_mode >= 2 )
            nova_decompress_plane_p2_16( ref->nova_packed.data + ref->nova_packed.y_bytes, i_width*2, i_lines, (uint8_t*)ref->plane[1], i_stride );
        else
            nova_decompress_plane_p2_32( ref->nova_packed.data + ref->nova_packed.y_bytes, i_width*2, i_lines, (uint8_t*)ref->plane[1], i_stride );
    }
#endif""")

patch("encoder/slicetype.c",
      """    h->mc.plane_copy_deinterleave( dstu+i_width, i_stride, dstv+i_width, i_stride, fenc->plane[1], i_stride, cw, ch );
    x264_emms();
}""",
      """    h->mc.plane_copy_deinterleave( dstu+i_width, i_stride, dstv+i_width, i_stride, fenc->plane[1], i_stride, cw, ch );
    if( tmp_fenc_uv ) { fenc->plane[1] = orig_fenc_p1; free( tmp_fenc_uv ); }
    if( tmp_ref_uv )  { ref->plane[1]  = orig_ref_p1;  free( tmp_ref_uv ); }
    x264_emms();
}""")

patch("encoder/slicetype.c",
      """        if( p1 != p0 )
            dist_scale_factor = ( ((b-p0) << 8) + ((p1-p0) >> 1) ) / (p1-p0);""",
      """        if( p1 != p0 )
        {
            dist_scale_factor = ( ((b-p0) << 8) + ((p1-p0) >> 1) ) / (p1-p0);
            if( h->nova_slim_mode >= 3 )
            {
                x264_nova_lr_ensure( h, frames[p0], frames[p1] );
                x264_nova_lr_ensure( h, frames[p1], frames[p0] );
            }
        }""")

# 6. encoder/encoder.c
patch("encoder/encoder.c",
      "#include \"common/common.h\"\n",
      "#include \"common/common.h\"\n#ifdef __GLIBC__\n#include <malloc.h>\n#endif\n")

patch("encoder/encoder.c",
      """    h->out.i_nal = 0;
    h->out.i_bitstream = x264_clip3f(
        h->param.i_width * h->param.i_height * 4
        * ( h->param.rc.i_rc_method == X264_RC_ABR
            ? pow( 0.95, h->param.rc.i_qp_min )
            : pow( 0.95, h->param.rc.i_qp_constant ) * X264_MAX( 1, h->param.rc.f_ip_factor ) ),
        1000000, INT_MAX/3
    );

    h->nal_buffer_size = h->out.i_bitstream * 3/2 + 4 + 64; /* +4 for startcode, +64 for nal_escape assembly padding */
    CHECKED_MALLOC( h->nal_buffer, h->nal_buffer_size );""",
      """    h->nova_slim_mode    = nova_env_int( "X264_NOVA_SLIM" );
    h->nova_dup_mode     = nova_env_int( "X264_NOVA_DUP" );
    h->nova_qpadapt_mode = nova_env_int( "X264_NOVA_QPADAPT" );
    h->nova_adaptme_mode = nova_env_int( "X264_NOVA_ADAPTME" );
    h->nova_vbvguard_mode = nova_env_int( "X264_NOVA_VBVGUARD" );
    h->nova_prev_qp_type[0] = h->nova_prev_qp_type[1] = h->nova_prev_qp_type[2] = -1;
    if( h->nova_slim_mode > 0 )
    {
        int i_w = h->mb.i_mb_width * 16;
        int i_h = h->mb.i_mb_height * 16;
        if( BIT_DEPTH == 8 && h->param.i_threads == 1 && !h->param.i_sync_lookahead &&
            !PARAM_INTERLACED && (i_w % 128 == 0) &&
            (h->param.i_csp >= X264_CSP_I420 && h->param.i_csp < X264_CSP_I422) )
        {
#ifdef __GLIBC__
            mallopt( M_MMAP_THRESHOLD, 65536 );
            mallopt( M_TRIM_THRESHOLD, 65536 );
#endif
            int align = 64, disalign = 1024;
            int i_stride = ((i_w + PADH2 + align - 1) / align) * align;
            if( !(i_stride & (disalign - 1)) ) i_stride += 64;
            int cpad = PADV >> 1;
            int64_t y_sz = (int64_t)i_stride * (i_h + 2*PADV);
            if( !(y_sz & (disalign - 1)) ) y_sz += 128;
            int64_t uv_sz = (int64_t)i_stride * (i_h/2 + 2*cpad);
            CHECKED_MALLOCZERO( h->nova_stage_buf[0], y_sz * SIZEOF_PIXEL );
            CHECKED_MALLOCZERO( h->nova_stage_buf[1], uv_sz * SIZEOF_PIXEL );
            h->nova_stage_plane[0] = h->nova_stage_buf[0] + i_stride * PADV + PADH_ALIGN;
            h->nova_stage_plane[1] = h->nova_stage_buf[1] + i_stride * cpad + PADH_ALIGN;
            h->nova_pack_tmp_sz = (size_t)i_w * i_h * 3 / 2 + (size_t)i_w * i_h * 3 / 64 + 65536;
            CHECKED_MALLOC( h->nova_pack_tmp, h->nova_pack_tmp_sz );
            if( h->nova_slim_mode >= 3 )
            {
                int req = nova_env_int( "X264_NOVA_LR_SLOTS" );
                int nslots = req > 0 ? req : (h->param.rc.i_lookahead <= 24 ? 8 : (h->param.rc.i_lookahead <= 64 ? 10 : 12));
                if( nslots < 4 ) nslots = 4;
                if( nslots > NOVA_LR_MAX_SLOTS ) nslots = NOVA_LR_MAX_SLOTS;
                h->nova_lr_num_slots = nslots;
                int lr_stride = ((i_w/2 + PADH2 + align - 1) / align) * align;
                if( !(lr_stride & ((disalign<<1) - 1)) ) lr_stride += 64;
                int64_t lr_plane = (int64_t)lr_stride * (i_h/2 + 2*PADV);
                if( !(lr_plane & (disalign - 1)) ) lr_plane += 128;
                CHECKED_MALLOCZERO( h->nova_lr_dummy0_buf, lr_plane * SIZEOF_PIXEL );
                h->nova_lr_dummy0 = h->nova_lr_dummy0_buf + lr_stride * PADV + PADH_ALIGN;
                for( int s = 0; s < nslots; s++ )
                {
                    CHECKED_MALLOCZERO( h->nova_lr_cache[s].buf, 3 * lr_plane * SIZEOF_PIXEL );
                    for( int k = 0; k < 3; k++ )
                        h->nova_lr_cache[s].p[k] = h->nova_lr_cache[s].buf + lr_stride * PADV + PADH_ALIGN + k * lr_plane;
                    h->nova_lr_cache[s].owner = NULL;
                    h->nova_lr_cache[s].tick = 0;
                }
            }
        }
        else
            h->nova_slim_mode = 0;
    }

    h->out.i_nal = 0;
    h->out.i_bitstream = x264_clip3f(
        h->param.i_width * h->param.i_height * 4
        * ( h->param.rc.i_rc_method == X264_RC_ABR
            ? pow( 0.95, h->param.rc.i_qp_min )
            : pow( 0.95, h->param.rc.i_qp_constant ) * X264_MAX( 1, h->param.rc.f_ip_factor ) ),
        1000000, INT_MAX/3
    );
    if( h->nova_slim_mode > 0 && h->param.rc.i_vbv_buffer_size > 0 )
    {
        int vbv_cap = X264_MAX( 524288, h->param.rc.i_vbv_buffer_size * 48 );
        if( h->out.i_bitstream > vbv_cap )
            h->out.i_bitstream = vbv_cap;
    }

    h->nal_buffer_size = h->out.i_bitstream * 3/2 + 4 + 64;
    CHECKED_MALLOC( h->nal_buffer, h->nal_buffer_size );""")

patch("encoder/encoder.c",
      "    x264_free( h->nal_buffer );\n",
      "    if( nova_env_int( \"X264_NOVA_STATS\" ) )\n"
      "        fprintf( stderr, \"[nova] lr_hits=%llu lr_misses=%llu slots=%d adaptme_hits=%llu vbvguard_hits=%llu\\n\", (unsigned long long)h->nova_lr_hits, (unsigned long long)h->nova_lr_misses, h->nova_lr_num_slots, (unsigned long long)h->nova_adaptme_hits, (unsigned long long)h->nova_vbvguard_hits );\n"
      "    x264_free( h->nova_stage_buf[0] );\n"
      "    x264_free( h->nova_stage_buf[1] );\n"
      "    x264_free( h->nova_pack_tmp );\n"
      "    x264_free( h->nova_lr_dummy0_buf );\n"
      "    for( int s = 0; s < h->nova_lr_num_slots; s++ ) x264_free( h->nova_lr_cache[s].buf );\n"
      "    x264_free( h->nal_buffer );\n")

patch("encoder/encoder.c",
      """        if( h->frames.b_have_lowres )
            x264_frame_init_lowres( h, fenc );

        /* 2: Place the frame into the queue for its slice type decision */
        x264_lookahead_put_frame( h, fenc );""",
      """        if( h->frames.b_have_lowres )
            x264_frame_init_lowres( h, fenc );

        fenc->nova_is_dup = 0;
#if BIT_DEPTH == 8 && defined(NOVA_HAS_SIMD)
        if( h->nova_dup_mode > 0 )
        {
            uint64_t hh0 = 0x243F6A8885A308D3ULL, hh1 = 0x13198A2E03707344ULL;
            nova_hash_plane( (const uint8_t*)fenc->plane[0], fenc->i_stride[0], fenc->i_width[0], fenc->i_lines[0], &hh0, &hh1 );
            nova_hash_plane( (const uint8_t*)fenc->plane[1], fenc->i_stride[1], fenc->i_width[1]*2, fenc->i_lines[1], &hh0, &hh1 );
            if( h->nova_have_prev_hash && hh0 == h->nova_prev_h0 && hh1 == h->nova_prev_h1 )
                fenc->nova_is_dup = 1;
            h->nova_prev_h0 = hh0;
            h->nova_prev_h1 = hh1;
            h->nova_have_prev_hash = 1;
        }
        if( fenc->nova_is_slim )
        {
            size_t cy, cuv;
            if( h->nova_slim_mode == 5 )
            {
                cy  = nova_compress_plane_bp16_avx512( (const uint8_t*)fenc->plane[0], fenc->i_stride[0], fenc->i_width[0], fenc->i_lines[0], h->nova_pack_tmp );
                cuv = nova_compress_plane_bp16_avx512( (const uint8_t*)fenc->plane[1], fenc->i_stride[1], fenc->i_width[1]*2, fenc->i_lines[1], h->nova_pack_tmp + cy );
            }
            else if( h->nova_slim_mode == 4 )
            {
                cy  = nova_compress_plane_bp16( (const uint8_t*)fenc->plane[0], fenc->i_stride[0], fenc->i_width[0], fenc->i_lines[0], h->nova_pack_tmp );
                cuv = nova_compress_plane_bp16( (const uint8_t*)fenc->plane[1], fenc->i_stride[1], fenc->i_width[1]*2, fenc->i_lines[1], h->nova_pack_tmp + cy );
            }
            else if( h->nova_slim_mode >= 2 )
            {
                cy  = nova_compress_plane_p2_16( (const uint8_t*)fenc->plane[0], fenc->i_stride[0], fenc->i_width[0], fenc->i_lines[0], h->nova_pack_tmp );
                cuv = nova_compress_plane_p2_16( (const uint8_t*)fenc->plane[1], fenc->i_stride[1], fenc->i_width[1]*2, fenc->i_lines[1], h->nova_pack_tmp + cy );
            }
            else
            {
                cy  = nova_compress_plane_p2_32( (const uint8_t*)fenc->plane[0], fenc->i_stride[0], fenc->i_width[0], fenc->i_lines[0], h->nova_pack_tmp );
                cuv = nova_compress_plane_p2_32( (const uint8_t*)fenc->plane[1], fenc->i_stride[1], fenc->i_width[1]*2, fenc->i_lines[1], h->nova_pack_tmp + cy );
            }
            size_t tot = cy + cuv;
            if( tot + 16 > fenc->nova_packed.cap || fenc->nova_packed.cap > tot + 131072 )
            {
                free( fenc->nova_packed.data );
                fenc->nova_packed.data = malloc( tot + 16 );
                fenc->nova_packed.cap = fenc->nova_packed.data ? (tot + 16) : 0;
            }
            memcpy( fenc->nova_packed.data, h->nova_pack_tmp, tot );
            memset( fenc->nova_packed.data + tot, 0, 16 );
            fenc->nova_packed.y_bytes = cy;
            fenc->nova_packed.uv_bytes = cuv;
        }
#endif

        /* 2: Place the frame into the queue for its slice type decision */
        x264_lookahead_put_frame( h, fenc );""")

# Hook right before slice_init for QP-adaptive deblock + psy-rd + DUP, restore right after slices_write!
patch("encoder/encoder.c",
      """    /* ------------------------ Create slice header  ----------------------- */
    slice_init( h, i_nal_type, i_global_qp );

    /*------------------------- Weights -------------------------------------*/
    if( h->sh.i_type == SLICE_TYPE_B )
        x264_macroblock_bipred_init( h );

    weighted_pred_init( h );

    if( i_nal_ref_idc != NAL_PRIORITY_DISPOSABLE )
        h->i_frame_num++;

    /* Write frame */
    h->i_threadslice_start = 0;
    h->i_threadslice_end = h->mb.i_mb_height;
    if( h->i_thread_frames > 1 )
    {
        x264_threadpool_run( h->threadpool, (void*)slices_write, h );
        h->b_thread_active = 1;
    }
    else if( h->param.b_sliced_threads )
    {
        if( threaded_slices_write( h ) )
            return -1;
    }
    else
        if( (intptr_t)slices_write( h ) )
            return -1;""",
      """    int nova_mutated = 0;
    x264_param_t nova_saved_param;
    int nova_saved_psy_rd = h->mb.i_psy_rd;
    int nova_saved_me_method = h->mb.i_me_method;
    int nova_saved_subpel = h->mb.i_subpel_refine;
    int nova_dup_ok = 0;
    if( h->nova_dup_mode && h->fenc->nova_is_dup && h->sh.i_type != SLICE_TYPE_I && !h->fenc->b_keyframe )
    {
        /* Coding-order safety: only fast-path when reconstructed frame (t-1) is actually in L0 ref list! */
        for( int ri = 0; ri < h->i_ref[0]; ri++ )
            if( h->fref[0][ri] && h->fref[0][ri]->i_frame == h->fenc->i_frame - 1 )
                { nova_dup_ok = 1; break; }
    }

    int nova_adaptme_trig = 0;
    if( !nova_dup_ok && h->nova_adaptme_mode > 0 && h->i_thread_frames == 1 &&
        h->sh.i_type != SLICE_TYPE_I && h->frames.b_have_lowres &&
        h->param.analyse.i_me_method < X264_ME_ESA )
    {
        int d0 = -1, d1 = -1;
        if( h->sh.i_type == SLICE_TYPE_P )
        {
            d0 = h->fenc->i_bframes + 1;
            d1 = 0;
        }
        else if( h->sh.i_type == SLICE_TYPE_B && h->fref_nearest[0] && h->fref_nearest[1] )
        {
            d0 = (h->fenc->i_poc - h->fref_nearest[0]->i_poc) / 2;
            d1 = (h->fref_nearest[1]->i_poc - h->fenc->i_poc) / 2;
        }
        if( d0 >= 1 && d0 <= X264_BFRAME_MAX + 1 && d1 >= 0 && d1 <= X264_BFRAME_MAX + 1 )
        {
            int mb_w = h->mb.i_mb_width, mb_h = h->mb.i_mb_height, mb_stride = h->mb.i_mb_stride;
            int n_int = (mb_w > 2 && mb_h > 2) ? (mb_w - 2) * (mb_h - 2) : h->mb.i_mb_count;
            int coh_l1 = 0, mean_l1 = 0, big_pct = 0, lowres_struggle = 0;

            if( d0 - 1 <= h->param.i_bframe && h->fenc->lowres_mvs[0][d0 - 1] &&
                h->fenc->lowres_mvs[0][d0 - 1][0][0] != 0x7FFF )
            {
                int16_t (*lmv)[2] = h->fenc->lowres_mvs[0][d0 - 1];
                int64_t sum_x = 0, sum_y = 0, sum_l1 = 0;
                int big_cnt = 0, n = 0;
                int y0 = mb_h > 2 ? 1 : 0, y1 = mb_h > 2 ? mb_h - 1 : mb_h;
                int x0 = mb_w > 2 ? 1 : 0, x1 = mb_w > 2 ? mb_w - 1 : mb_w;
                for( int y = y0; y < y1; y += 2 )
                {
                    int row = y * mb_stride;
                    for( int x = x0; x < x1; x += 2 )
                    {
                        int mx = lmv[row + x][0];
                        int my = lmv[row + x][1];
                        int l1 = abs( mx ) + abs( my );
                        sum_x += mx;
                        sum_y += my;
                        sum_l1 += l1;
                        if( l1 >= 24 ) big_cnt++;
                        n++;
                    }
                }
                if( n > 0 )
                {
                    mean_l1 = (int)(sum_l1 / n);
                    coh_l1  = (int)((llabs( sum_x ) + llabs( sum_y )) / n);
                    big_pct = (big_cnt * 100) / n;
                }
            }

            int icost = h->fenc->i_cost_est[0][0];
            int inter_cost = h->fenc->i_cost_est[d0][d1];
            if( icost > n_int * 16 && inter_cost >= 0 )
            {
                if( d1 == 0 )
                    lowres_struggle = (h->fenc->i_intra_mbs[d0] * 100 >= n_int * 15) ||
                                      ((int64_t)inter_cost * 100 >= (int64_t)icost * 55);
                else
                    lowres_struggle = ((int64_t)inter_cost * 100 >= (int64_t)icost * 50);
            }

            if( h->fdec->b_kept_as_ref )
                nova_adaptme_trig = (coh_l1 >= 10 || mean_l1 >= 14 || big_pct >= 20 || lowres_struggle);
            else
                nova_adaptme_trig = (coh_l1 >= 14 || mean_l1 >= 20 || big_pct >= 30 || lowres_struggle);
        }
    }

    int nova_vbv_stress = 0, nova_vbv_severe = 0;
    if( !nova_dup_ok && h->nova_vbvguard_mode > 0 && h->i_thread_frames == 1 )
    {
        int st = h->sh.i_type;
        int prev_qp = (st >= 0 && st < 3) ? h->nova_prev_qp_type[st] : -1;
        int qp_jump = (prev_qp >= 0) ? (i_global_qp - prev_qp) : 0;
        nova_vbv_severe = (i_global_qp >= 32) || (i_global_qp >= 28 && qp_jump >= 4);
        nova_vbv_stress = (i_global_qp >= 28) || (i_global_qp >= 24 && qp_jump >= 4);
    }
    if( h->sh.i_type >= 0 && h->sh.i_type < 3 )
        h->nova_prev_qp_type[h->sh.i_type] = i_global_qp;

    if( nova_dup_ok || (h->nova_qpadapt_mode && i_global_qp >= 25) || nova_adaptme_trig || nova_vbv_stress )
    {
        nova_saved_param = h->param;
        nova_mutated = 1;
        if( nova_dup_ok )
        {
            h->param.analyse.i_subpel_refine = 1;
            h->param.analyse.i_trellis = 0;
            h->param.analyse.i_me_method = X264_ME_DIA;
            h->param.analyse.b_fast_pskip = 1;
            h->param.analyse.b_chroma_me = 0;
            h->param.analyse.inter = 0;
            h->mb.i_psy_rd = 0;
        }
        else
        {
            if( h->nova_qpadapt_mode && i_global_qp >= 25 )
            {
                h->param.i_deblocking_filter_alphac0 = -1;
                h->param.i_deblocking_filter_beta = -1;
                h->param.analyse.f_psy_rd = 0.5f;
                h->mb.i_psy_rd = h->param.analyse.i_subpel_refine >= 6 ? FIX8( 0.5f ) : 0;
            }
            if( nova_adaptme_trig )
            {
                h->nova_adaptme_hits++;
                h->param.analyse.i_me_method = (h->nova_adaptme_mode >= 2) ? X264_ME_UMH : X264_ME_HEX;
                h->param.analyse.i_me_range = 24;
            }
            if( nova_vbv_stress )
            {
                h->nova_vbvguard_hits++;
                if( nova_vbv_severe )
                {
                    h->param.i_deblocking_filter_alphac0 = 1;
                    h->param.i_deblocking_filter_beta = 0;
                }
                else
                {
                    h->param.i_deblocking_filter_alphac0 = 0;
                    h->param.i_deblocking_filter_beta = -1;
                }
                if( h->sh.i_type == SLICE_TYPE_P && h->fdec->b_kept_as_ref )
                {
                    if( h->param.analyse.i_subpel_refine > 0 && h->param.analyse.i_subpel_refine < 8 )
                        h->param.analyse.i_subpel_refine = 8;
                    if( h->param.analyse.i_trellis < 2 )
                        h->param.analyse.i_trellis = 2;
                    if( h->param.i_frame_reference > 1 )
                        h->param.analyse.b_mixed_references = 1;
                    h->param.analyse.b_fast_pskip = 0;
                }
                else if( h->sh.i_type == SLICE_TYPE_I )
                {
                    if( h->param.analyse.i_subpel_refine > 0 && h->param.analyse.i_subpel_refine < 8 )
                        h->param.analyse.i_subpel_refine = 8;
                    if( h->param.analyse.i_trellis < 2 )
                        h->param.analyse.i_trellis = 2;
                }
                else if( h->sh.i_type == SLICE_TYPE_B && h->fdec->b_kept_as_ref )
                {
                    if( h->param.analyse.i_subpel_refine > 0 && h->param.analyse.i_subpel_refine < 7 )
                        h->param.analyse.i_subpel_refine = 7;
                }
                if( h->param.analyse.b_psy )
                {
                    float psy = nova_vbv_severe ? 0.25f : 0.50f;
                    h->param.analyse.f_psy_rd = psy;
                    h->mb.i_psy_rd = h->param.analyse.i_subpel_refine >= 6 ? FIX8( psy ) : 0;
                }
            }
        }
        mbcmp_init( h );
    }

    /* ------------------------ Create slice header  ----------------------- */
    slice_init( h, i_nal_type, i_global_qp );

    /*------------------------- Weights -------------------------------------*/
    if( h->sh.i_type == SLICE_TYPE_B )
        x264_macroblock_bipred_init( h );

    weighted_pred_init( h );

    if( i_nal_ref_idc != NAL_PRIORITY_DISPOSABLE )
        h->i_frame_num++;

#if BIT_DEPTH == 8 && defined(NOVA_HAS_SIMD)
    if( h->fenc->nova_is_slim && h->fenc->nova_packed.data )
    {
        h->fenc->plane[0] = h->fenc->filtered[0][0] = h->nova_stage_plane[0];
        h->fenc->plane[1] = h->nova_stage_plane[1];
        if( h->nova_slim_mode == 5 )
        {
            nova_decompress_plane_bp16_avx512( h->fenc->nova_packed.data, h->fenc->i_width[0], h->fenc->i_lines[0], (uint8_t*)h->fenc->plane[0], h->fenc->i_stride[0] );
            nova_decompress_plane_bp16_avx512( h->fenc->nova_packed.data + h->fenc->nova_packed.y_bytes, h->fenc->i_width[1]*2, h->fenc->i_lines[1], (uint8_t*)h->fenc->plane[1], h->fenc->i_stride[1] );
        }
        else if( h->nova_slim_mode == 4 )
        {
            nova_decompress_plane_bp16( h->fenc->nova_packed.data, h->fenc->i_width[0], h->fenc->i_lines[0], (uint8_t*)h->fenc->plane[0], h->fenc->i_stride[0] );
            nova_decompress_plane_bp16( h->fenc->nova_packed.data + h->fenc->nova_packed.y_bytes, h->fenc->i_width[1]*2, h->fenc->i_lines[1], (uint8_t*)h->fenc->plane[1], h->fenc->i_stride[1] );
        }
        else if( h->nova_slim_mode >= 2 )
        {
            nova_decompress_plane_p2_16( h->fenc->nova_packed.data, h->fenc->i_width[0], h->fenc->i_lines[0], (uint8_t*)h->fenc->plane[0], h->fenc->i_stride[0] );
            nova_decompress_plane_p2_16( h->fenc->nova_packed.data + h->fenc->nova_packed.y_bytes, h->fenc->i_width[1]*2, h->fenc->i_lines[1], (uint8_t*)h->fenc->plane[1], h->fenc->i_stride[1] );
        }
        else
        {
            nova_decompress_plane_p2_32( h->fenc->nova_packed.data, h->fenc->i_width[0], h->fenc->i_lines[0], (uint8_t*)h->fenc->plane[0], h->fenc->i_stride[0] );
            nova_decompress_plane_p2_32( h->fenc->nova_packed.data + h->fenc->nova_packed.y_bytes, h->fenc->i_width[1]*2, h->fenc->i_lines[1], (uint8_t*)h->fenc->plane[1], h->fenc->i_stride[1] );
        }
    }
#endif

    /* Write frame */
    h->i_threadslice_start = 0;
    h->i_threadslice_end = h->mb.i_mb_height;
    if( h->i_thread_frames > 1 )
    {
        x264_threadpool_run( h->threadpool, (void*)slices_write, h );
        h->b_thread_active = 1;
    }
    else if( h->param.b_sliced_threads )
    {
        if( threaded_slices_write( h ) )
            return -1;
    }
    else
        if( (intptr_t)slices_write( h ) )
            return -1;

    if( nova_mutated )
    {
        h->param = nova_saved_param;
        h->mb.i_psy_rd = nova_saved_psy_rd;
        h->mb.i_me_method = nova_saved_me_method;
        h->mb.i_subpel_refine = nova_saved_subpel;
        mbcmp_init( h );
    }""")

print("Patched x264-nova v5.2 cleanly! Building...", flush=True)
arch = platform.machine().lower()
env = dict(os.environ)
env["PATH"] = "/mnt/d/projects/astra/work/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
if arch in ("aarch64", "arm64"):
    cflags = "-O3 -ffp-contract=off"
    jobs = "1"
else:
    cflags = "-O3 -mavx2 -ffp-contract=off"
    jobs = "8"
subprocess.run(["./configure", "--disable-opencl", "--enable-static", "--disable-shared", f"--extra-cflags={cflags}"], cwd=DST, env=env, check=True)
subprocess.run(["make", f"-j{jobs}"], cwd=DST, env=env, check=True)
print(f"BUILD V5.2 ({arch}) SUCCESS!", flush=True)
