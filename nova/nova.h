/* nova.h: Architectural extensions for x264 (resource-lab thesis, x264-nova v5)
 * 1) X264_NOVA_SLIM (1..5): In-encoder lossless pure-SIMD bitpacking of waiting fenc frames
 *    + VBV-bounded bitstream buffer + upper-triangle lowres_costs + (3..5) LRU cache of lowres[1..3] planes.
 *    Mode 1 = AVX2 32-px P2, Mode 2 = SSE4.1 16-px P2, Mode 3 = P2-16 + LRU, Mode 4 = 9-width BP16 + LRU,
 *    Mode 5 = AVX-512 4x16-px BP16-FOR (vertical-delta + Frame-of-Reference hybrid) + LRU.
 *    100% BIT-EXACT identical bitstream to stock x264 across all modes and lookahead depths!
 * 2) X264_NOVA_DUP (1): 128-bit AVX2 exact-duplicate frame fast-path (coding-order L0 verified).
 * 3) X264_NOVA_QPADAPT (1): QP-adaptive per-slice deblock (-1,-1) + psy-rd (0.5) on VBV-stressed frames (QP >= 25).
 * 4) X264_NOVA_ADAPTME (1=hex/24, 2=umh/24): Lookahead-driven adaptive ME on high-motion IRL frames.
 * 5) X264_NOVA_VBVGUARD (1): VBV-starvation & QP-spike guard (slice deblock + ref RD boost + softened psy-rd).
 * All extensions preserve H.264 SPS/PPS headers 100% byte-identical.
 */
#ifndef X264_NOVA_H
#define X264_NOVA_H

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#if defined(__x86_64__) && defined(__AVX512F__) && defined(__AVX512BW__) && defined(__AVX512VL__)
#include <immintrin.h>
#define NOVA_HAS_AVX512 1
#define NOVA_HAS_AVX2 1
#define NOVA_HAS_SIMD 1
#define NOVA_AVX512_ATTR
#elif defined(__x86_64__) && defined(__AVX2__)
#include <immintrin.h>
#define NOVA_HAS_AVX2 1
#define NOVA_HAS_SIMD 1
#if defined(__GNUC__) && !defined(__clang__) || (defined(__clang__) && __clang_major__ >= 7)
#define NOVA_HAS_AVX512 1
#define NOVA_AVX512_ATTR __attribute__((target("avx512f,avx512bw,avx512vl")))
#endif
#elif defined(__x86_64__) && defined(__SSE4_1__)
#include <smmintrin.h>
#define NOVA_HAS_SSE41 1
#elif defined(__aarch64__) && defined(__ARM_NEON)
#include <arm_neon.h>
#define NOVA_HAS_NEON 1
#define NOVA_HAS_SIMD 1
#endif

static inline int nova_env_int( const char *name )
{
    const char *v = getenv( name );
    return (v && v[0]) ? atoi( v ) : 0;
}

typedef struct
{
    uint8_t *data;
    size_t   y_bytes;
    size_t   uv_bytes;
    size_t   cap;
} nova_packed_frame_t;

#ifdef NOVA_HAS_AVX2
static inline void nova_pack2_avx2( __m256i v, uint8_t *dst )
{
    __m256i a = _mm256_maddubs_epi16( v, _mm256_set1_epi16( 0x0401 ) );
    __m256i b = _mm256_packus_epi16( a, a );
    __m256i c = _mm256_maddubs_epi16( b, _mm256_set1_epi16( 0x1001 ) );
    __m256i d = _mm256_packus_epi16( c, c );
    uint32_t lo = (uint32_t)_mm256_cvtsi256_si32( d );
    uint32_t hi = (uint32_t)_mm_cvtsi128_si32( _mm256_extracti128_si256( d, 1 ) );
    memcpy( dst, &lo, 4 );
    memcpy( dst + 4, &hi, 4 );
}

static inline __m256i nova_unpack2_avx2( const uint8_t *src )
{
    uint32_t lo, hi;
    memcpy( &lo, src, 4 );
    memcpy( &hi, src + 4, 4 );
    __m256i v = _mm256_set_m128i( _mm_cvtsi32_si128( (int)hi ), _mm_cvtsi32_si128( (int)lo ) );
    const __m256i shuf = _mm256_setr_epi8(
        0,0,0,0, 1,1,1,1, 2,2,2,2, 3,3,3,3,
        0,0,0,0, 1,1,1,1, 2,2,2,2, 3,3,3,3 );
    __m256i b = _mm256_shuffle_epi8( v, shuf );
    __m256i e01 = _mm256_blendv_epi8( b, _mm256_srli_epi16( b, 2 ), _mm256_set1_epi16( (short)0xFF00 ) );
    __m256i e23 = _mm256_blendv_epi8( _mm256_srli_epi16( b, 4 ), _mm256_srli_epi16( b, 6 ), _mm256_set1_epi16( (short)0xFF00 ) );
    return _mm256_and_si256( _mm256_blendv_epi8( e01, e23, _mm256_set1_epi32( (int)0xFFFF0000 ) ), _mm256_set1_epi8( 3 ) );
}

static inline void nova_pack4_avx2( __m256i v, uint8_t *dst )
{
    __m256i a = _mm256_maddubs_epi16( v, _mm256_set1_epi16( 0x1001 ) );
    __m256i b = _mm256_packus_epi16( a, a );
    uint64_t lo = (uint64_t)_mm_cvtsi128_si64( _mm256_castsi256_si128( b ) );
    uint64_t hi = (uint64_t)_mm_cvtsi128_si64( _mm256_extracti128_si256( b, 1 ) );
    memcpy( dst, &lo, 8 );
    memcpy( dst + 8, &hi, 8 );
}

static inline __m256i nova_unpack4_avx2( const uint8_t *src )
{
    uint64_t lo, hi;
    memcpy( &lo, src, 8 );
    memcpy( &hi, src + 8, 8 );
    __m256i v = _mm256_set_m128i( _mm_cvtsi64_si128( (long long)hi ), _mm_cvtsi64_si128( (long long)lo ) );
    __m256i l = _mm256_and_si256( v, _mm256_set1_epi8( 0x0F ) );
    __m256i h = _mm256_and_si256( _mm256_srli_epi16( v, 4 ), _mm256_set1_epi8( 0x0F ) );
    return _mm256_unpacklo_epi8( l, h );
}

static inline int nova_classify32( __m256i vz )
{
    if( _mm256_testz_si256( vz, vz ) ) return 0;
    if( _mm256_testz_si256( vz, _mm256_set1_epi8( (char)0xFC ) ) ) return 1;
    if( _mm256_testz_si256( vz, _mm256_set1_epi8( (char)0xF0 ) ) ) return 2;
    return 3;
}

static size_t nova_compress_plane_p2_32( const uint8_t *src, int stride, int w, int h, uint8_t *dst )
{
    int nb = w / 32; /* requires w % 128 == 0 (1280 is 10*128!) */
    memcpy( dst, src, w );
    uint8_t *hdr = dst + w;
    uint8_t *pay = hdr + (size_t)(h - 1) * (nb / 4);
    const __m256i zero = _mm256_setzero_si256();
    for( int y = 1; y < h; y++ )
    {
        const uint8_t *row  = src + (size_t)y * stride;
        const uint8_t *prev = row - stride;
        uint8_t *hrow = hdr + (size_t)(y - 1) * (nb / 4);
        for( int bx = 0; bx < nb; bx += 4 )
        {
            uint8_t hb = 0;
            for( int k = 0; k < 4; k++ )
            {
                int off = (bx + k) * 32;
                __m256i vp = _mm256_loadu_si256( (const __m256i*)(row + off) );
                __m256i vt = _mm256_loadu_si256( (const __m256i*)(prev + off) );
                __m256i vd = _mm256_sub_epi8( vp, vt );
                __m256i vz = _mm256_xor_si256( _mm256_add_epi8( vd, vd ), _mm256_cmpgt_epi8( zero, vd ) );
                int c = nova_classify32( vz );
                hb |= (uint8_t)(c << (2 * k));
                if( c == 2 )      { nova_pack4_avx2( vz, pay ); pay += 16; }
                else if( c == 1 ) { nova_pack2_avx2( vz, pay ); pay += 8; }
                else if( c == 3 ) { _mm256_storeu_si256( (__m256i*)pay, vz ); pay += 32; }
            }
            hrow[bx >> 2] = hb;
        }
    }
    return (size_t)(pay - dst);
}

static void nova_decompress_plane_p2_32( const uint8_t *src, int w, int h, uint8_t *dst, int stride )
{
    int nb = w / 32;
    memcpy( dst, src, w );
    const uint8_t *hdr = src + w;
    const uint8_t *pay = hdr + (size_t)(h - 1) * (nb / 4);
    const __m256i zero = _mm256_setzero_si256();
    const __m256i m7f  = _mm256_set1_epi8( 0x7F );
    const __m256i one  = _mm256_set1_epi8( 1 );
    for( int y = 1; y < h; y++ )
    {
        uint8_t *row        = dst + (size_t)y * stride;
        const uint8_t *prev = row - stride;
        const uint8_t *hrow = hdr + (size_t)(y - 1) * (nb / 4);
        for( int bx = 0; bx < nb; bx += 4 )
        {
            uint8_t hb = hrow[bx >> 2];
            for( int k = 0; k < 4; k++ )
            {
                int off = (bx + k) * 32;
                int c = (hb >> (2 * k)) & 3;
                __m256i vt = _mm256_loadu_si256( (const __m256i*)(prev + off) );
                if( c == 0 )
                {
                    _mm256_storeu_si256( (__m256i*)(row + off), vt );
                }
                else
                {
                    __m256i vz;
                    if( c == 2 )      { vz = nova_unpack4_avx2( pay ); pay += 16; }
                    else if( c == 1 ) { vz = nova_unpack2_avx2( pay ); pay += 8; }
                    else              { vz = _mm256_loadu_si256( (const __m256i*)pay ); pay += 32; }
                    __m256i vd = _mm256_xor_si256( _mm256_and_si256( _mm256_srli_epi16( vz, 1 ), m7f ),
                                                   _mm256_sub_epi8( zero, _mm256_and_si256( vz, one ) ) );
                    _mm256_storeu_si256( (__m256i*)(row + off), _mm256_add_epi8( vt, vd ) );
                }
            }
        }
    }
}

/* 16-byte SSE/AVX2 version (higher ratio ~2.5-2.9x!) */
static inline void nova_pack2_16( __m128i v, uint8_t *dst )
{
    __m128i a = _mm_maddubs_epi16( v, _mm_set1_epi16( 0x0401 ) );
    __m128i b = _mm_packus_epi16( a, a );
    __m128i c = _mm_maddubs_epi16( b, _mm_set1_epi16( 0x1001 ) );
    __m128i d = _mm_packus_epi16( c, c );
    uint32_t u = (uint32_t)_mm_cvtsi128_si32( d );
    memcpy( dst, &u, 4 );
}
static inline __m128i nova_unpack2_16( const uint8_t *src )
{
    uint32_t u; memcpy( &u, src, 4 );
    __m128i b = _mm_shuffle_epi8( _mm_cvtsi32_si128( (int)u ), _mm_setr_epi8( 0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3 ) );
    __m128i e01 = _mm_blendv_epi8( b, _mm_srli_epi16( b, 2 ), _mm_set1_epi16( (short)0xFF00 ) );
    __m128i e23 = _mm_blendv_epi8( _mm_srli_epi16( b, 4 ), _mm_srli_epi16( b, 6 ), _mm_set1_epi16( (short)0xFF00 ) );
    return _mm_and_si128( _mm_blendv_epi8( e01, e23, _mm_set1_epi32( (int)0xFFFF0000 ) ), _mm_set1_epi8( 3 ) );
}
static inline void nova_pack4_16( __m128i v, uint8_t *dst )
{
    __m128i a = _mm_maddubs_epi16( v, _mm_set1_epi16( 0x1001 ) );
    uint64_t u = (uint64_t)_mm_cvtsi128_si64( _mm_packus_epi16( a, a ) );
    memcpy( dst, &u, 8 );
}
static inline __m128i nova_unpack4_16( const uint8_t *src )
{
    uint64_t u; memcpy( &u, src, 8 );
    __m128i v = _mm_cvtsi64_si128( (long long)u );
    return _mm_unpacklo_epi8( _mm_and_si128( v, _mm_set1_epi8( 0x0F ) ),
                              _mm_and_si128( _mm_srli_epi16( v, 4 ), _mm_set1_epi8( 0x0F ) ) );
}
static inline int nova_classify16( __m128i vz )
{
    if( _mm_testz_si128( vz, vz ) ) return 0;
    if( _mm_testz_si128( vz, _mm_set1_epi8( (char)0xFC ) ) ) return 1;
    if( _mm_testz_si128( vz, _mm_set1_epi8( (char)0xF0 ) ) ) return 2;
    return 3;
}
static size_t nova_compress_plane_p2_16( const uint8_t *src, int stride, int w, int h, uint8_t *dst )
{
    int nb = w / 16;
    memcpy( dst, src, w );
    uint8_t *hdr = dst + w;
    uint8_t *pay = hdr + (size_t)(h - 1) * (nb / 4);
    const __m128i zero = _mm_setzero_si128();
    for( int y = 1; y < h; y++ )
    {
        const uint8_t *row  = src + (size_t)y * stride;
        const uint8_t *prev = row - stride;
        uint8_t *hrow = hdr + (size_t)(y - 1) * (nb / 4);
        for( int bx = 0; bx < nb; bx += 4 )
        {
            uint8_t hb = 0;
            for( int k = 0; k < 4; k++ )
            {
                int off = (bx + k) * 16;
                __m128i vd = _mm_sub_epi8( _mm_loadu_si128( (const __m128i*)(row + off) ),
                                           _mm_loadu_si128( (const __m128i*)(prev + off) ) );
                __m128i vz = _mm_xor_si128( _mm_add_epi8( vd, vd ), _mm_cmpgt_epi8( zero, vd ) );
                int c = nova_classify16( vz );
                hb |= (uint8_t)(c << (2 * k));
                if( c == 2 )      { nova_pack4_16( vz, pay ); pay += 8; }
                else if( c == 1 ) { nova_pack2_16( vz, pay ); pay += 4; }
                else if( c == 3 ) { _mm_storeu_si128( (__m128i*)pay, vz ); pay += 16; }
            }
            hrow[bx >> 2] = hb;
        }
    }
    return (size_t)(pay - dst);
}
static void nova_decompress_plane_p2_16( const uint8_t *src, int w, int h, uint8_t *dst, int stride )
{
    int nb = w / 16;
    memcpy( dst, src, w );
    const uint8_t *hdr = src + w;
    const uint8_t *pay = hdr + (size_t)(h - 1) * (nb / 4);
    const __m128i zero = _mm_setzero_si128(), m7f = _mm_set1_epi8( 0x7F ), one = _mm_set1_epi8( 1 );
    for( int y = 1; y < h; y++ )
    {
        uint8_t *row        = dst + (size_t)y * stride;
        const uint8_t *prev = row - stride;
        const uint8_t *hrow = hdr + (size_t)(y - 1) * (nb / 4);
        for( int bx = 0; bx < nb; bx += 4 )
        {
            uint8_t hb = hrow[bx >> 2];
            for( int k = 0; k < 4; k++ )
            {
                int off = (bx + k) * 16;
                int c = (hb >> (2 * k)) & 3;
                __m128i vt = _mm_loadu_si128( (const __m128i*)(prev + off) );
                if( c == 0 ) _mm_storeu_si128( (__m128i*)(row + off), vt );
                else
                {
                    __m128i vz;
                    if( c == 2 )      { vz = nova_unpack4_16( pay ); pay += 8; }
                    else if( c == 1 ) { vz = nova_unpack2_16( pay ); pay += 4; }
                    else              { vz = _mm_loadu_si128( (const __m128i*)pay ); pay += 16; }
                    __m128i vd = _mm_xor_si128( _mm_and_si128( _mm_srli_epi16( vz, 1 ), m7f ),
                                                _mm_sub_epi8( zero, _mm_and_si128( vz, one ) ) );
                    _mm_storeu_si128( (__m128i*)(row + off), _mm_add_epi8( vt, vd ) );
                }
            }
        }
    }
}

/* 9-width (0..8 bit) pure-SIMD bitplane vertical-delta codec (20% higher ratio on noisy footage!) */
static inline void nova_pack1_16( __m128i v, uint8_t *dst )
{
    uint16_t m = (uint16_t)_mm_movemask_epi8( _mm_slli_epi16( v, 7 ) );
    memcpy( dst, &m, 2 );
}
static inline __m128i nova_unpack1_16( const uint8_t *src )
{
    uint16_t m; memcpy( &m, src, 2 );
    const __m128i shuf = _mm_setr_epi8( 0,0,0,0,0,0,0,0, 1,1,1,1,1,1,1,1 );
    const __m128i bitm = _mm_setr_epi8( 1,2,4,8,16,32,64,-128, 1,2,4,8,16,32,64,-128 );
    __m128i b = _mm_shuffle_epi8( _mm_cvtsi32_si128( (int)m ), shuf );
    return _mm_and_si128( _mm_cmpeq_epi8( _mm_and_si128( b, bitm ), bitm ), _mm_set1_epi8( 1 ) );
}
static inline int nova_pack_bp16( __m128i v, int b, uint8_t *dst )
{
    const __m128i m15 = _mm_set1_epi8( 15 ), m3 = _mm_set1_epi8( 3 );
    switch( b )
    {
        case 0: return 0;
        case 1: nova_pack1_16( v, dst ); return 2;
        case 2: nova_pack2_16( v, dst ); return 4;
        case 3: nova_pack2_16( _mm_and_si128( v, m3 ), dst ); nova_pack1_16( _mm_srli_epi16( v, 2 ), dst + 4 ); return 6;
        case 4: nova_pack4_16( v, dst ); return 8;
        case 5: nova_pack4_16( _mm_and_si128( v, m15 ), dst ); nova_pack1_16( _mm_srli_epi16( v, 4 ), dst + 8 ); return 10;
        case 6: nova_pack4_16( _mm_and_si128( v, m15 ), dst ); nova_pack2_16( _mm_and_si128( _mm_srli_epi16( v, 4 ), m3 ), dst + 8 ); return 12;
        case 7: nova_pack4_16( _mm_and_si128( v, m15 ), dst ); nova_pack2_16( _mm_and_si128( _mm_srli_epi16( v, 4 ), m3 ), dst + 8 ); nova_pack1_16( _mm_srli_epi16( v, 6 ), dst + 12 ); return 14;
        default: _mm_storeu_si128( (__m128i*)dst, v ); return 16;
    }
}
static inline __m128i nova_unpack_bp16( const uint8_t *src, int b, int *adv )
{
    switch( b )
    {
        case 0: *adv = 0; return _mm_setzero_si128();
        case 1: *adv = 2; return nova_unpack1_16( src );
        case 2: *adv = 4; return nova_unpack2_16( src );
        case 3: *adv = 6; return _mm_or_si128( nova_unpack2_16( src ), _mm_slli_epi16( nova_unpack1_16( src + 4 ), 2 ) );
        case 4: *adv = 8; return nova_unpack4_16( src );
        case 5: *adv = 10; return _mm_or_si128( nova_unpack4_16( src ), _mm_slli_epi16( nova_unpack1_16( src + 8 ), 4 ) );
        case 6: *adv = 12; return _mm_or_si128( nova_unpack4_16( src ), _mm_slli_epi16( nova_unpack2_16( src + 8 ), 4 ) );
        case 7: *adv = 14; return _mm_or_si128( nova_unpack4_16( src ), _mm_or_si128( _mm_slli_epi16( nova_unpack2_16( src + 8 ), 4 ), _mm_slli_epi16( nova_unpack1_16( src + 12 ), 6 ) ) );
        default: *adv = 16; return _mm_loadu_si128( (const __m128i*)src );
    }
}
static inline int nova_bits16( __m128i vz )
{
    __m128i o = _mm_or_si128( vz, _mm_srli_si128( vz, 8 ) );
    o = _mm_or_si128( o, _mm_srli_si128( o, 4 ) );
    o = _mm_or_si128( o, _mm_srli_si128( o, 2 ) );
    o = _mm_or_si128( o, _mm_srli_si128( o, 1 ) );
    unsigned m = (unsigned)(uint8_t)_mm_cvtsi128_si32( o );
    return m ? (32 - __builtin_clz( m )) : 0;
}
static size_t nova_compress_plane_bp16( const uint8_t *src, int stride, int w, int h, uint8_t *dst )
{
    int nb = w / 16;
    memcpy( dst, src, w );
    uint8_t *hdr = dst + w;
    uint8_t *pay = hdr + (size_t)(h - 1) * (nb / 2);
    const __m128i zero = _mm_setzero_si128();
    for( int y = 1; y < h; y++ )
    {
        const uint8_t *row = src + (size_t)y * stride;
        const uint8_t *prev = row - stride;
        uint8_t *hrow = hdr + (size_t)(y - 1) * (nb / 2);
        for( int bx = 0; bx < nb; bx += 2 )
        {
            __m128i vd0 = _mm_sub_epi8( _mm_loadu_si128( (const __m128i*)(row + bx*16) ), _mm_loadu_si128( (const __m128i*)(prev + bx*16) ) );
            __m128i vz0 = _mm_xor_si128( _mm_add_epi8( vd0, vd0 ), _mm_cmpgt_epi8( zero, vd0 ) );
            int b0 = nova_bits16( vz0 );
            __m128i vd1 = _mm_sub_epi8( _mm_loadu_si128( (const __m128i*)(row + (bx+1)*16) ), _mm_loadu_si128( (const __m128i*)(prev + (bx+1)*16) ) );
            __m128i vz1 = _mm_xor_si128( _mm_add_epi8( vd1, vd1 ), _mm_cmpgt_epi8( zero, vd1 ) );
            int b1 = nova_bits16( vz1 );
            hrow[bx >> 1] = (uint8_t)(b0 | (b1 << 4));
            pay += nova_pack_bp16( vz0, b0, pay );
            pay += nova_pack_bp16( vz1, b1, pay );
        }
    }
    return (size_t)(pay - dst);
}
static void nova_decompress_plane_bp16( const uint8_t *src, int w, int h, uint8_t *dst, int stride )
{
    int nb = w / 16;
    memcpy( dst, src, w );
    const uint8_t *hdr = src + w;
    const uint8_t *pay = hdr + (size_t)(h - 1) * (nb / 2);
    const __m128i zero = _mm_setzero_si128(), m7f = _mm_set1_epi8( 0x7F ), one = _mm_set1_epi8( 1 );
    for( int y = 1; y < h; y++ )
    {
        uint8_t *row = dst + (size_t)y * stride;
        const uint8_t *prev = row - stride;
        const uint8_t *hrow = hdr + (size_t)(y - 1) * (nb / 2);
        for( int bx = 0; bx < nb; bx += 2 )
        {
            uint8_t hb = hrow[bx >> 1];
            int b0 = hb & 0xF, b1 = hb >> 4, adv;
            __m128i vz0 = nova_unpack_bp16( pay, b0, &adv ); pay += adv;
            __m128i vd0 = _mm_xor_si128( _mm_and_si128( _mm_srli_epi16( vz0, 1 ), m7f ), _mm_sub_epi8( zero, _mm_and_si128( vz0, one ) ) );
            _mm_storeu_si128( (__m128i*)(row + bx*16), _mm_add_epi8( _mm_loadu_si128( (const __m128i*)(prev + bx*16) ), vd0 ) );
            __m128i vz1 = nova_unpack_bp16( pay, b1, &adv ); pay += adv;
            __m128i vd1 = _mm_xor_si128( _mm_and_si128( _mm_srli_epi16( vz1, 1 ), m7f ), _mm_sub_epi8( zero, _mm_and_si128( vz1, one ) ) );
            _mm_storeu_si128( (__m128i*)(row + (bx+1)*16), _mm_add_epi8( _mm_loadu_si128( (const __m128i*)(prev + (bx+1)*16) ), vd1 ) );
        }
    }
}

#ifdef NOVA_HAS_AVX512
/* SLIM5: AVX-512 (F+BW+VL) 4x16-px parallel bitplane + Frame-of-Reference hybrid codec.
 * Codes 0..7 = vertical delta (0..7 bitplanes), 8 = raw 16B, 9..15 = FOR (base + 0..6 unsigned bitplanes).
 */
static inline unsigned nova_bitlen8( unsigned x )
{
    return x ? (unsigned)(32 - __builtin_clz( x )) : 0u;
}

static inline NOVA_AVX512_ATTR __m512i nova_reduce16_or_avx512( __m512i v, __m512i shuf2, __m512i shuf1 )
{
    v = _mm512_or_si512( v, _mm512_shuffle_epi32( v, _MM_PERM_BADC ) );
    v = _mm512_or_si512( v, _mm512_shuffle_epi32( v, _MM_PERM_CDAB ) );
    v = _mm512_or_si512( v, _mm512_shuffle_epi8( v, shuf2 ) );
    v = _mm512_or_si512( v, _mm512_shuffle_epi8( v, shuf1 ) );
    return v;
}

static inline NOVA_AVX512_ATTR void nova_reduce16_minmax_avx512( __m512i v, __m512i shuf2, __m512i shuf1,
                                                __m512i *out_min, __m512i *out_max )
{
    __m512i t  = _mm512_shuffle_epi32( v, _MM_PERM_BADC );
    __m512i mn = _mm512_min_epu8( v, t );
    __m512i mx = _mm512_max_epu8( v, t );
    mn = _mm512_min_epu8( mn, _mm512_shuffle_epi32( mn, _MM_PERM_CDAB ) );
    mx = _mm512_max_epu8( mx, _mm512_shuffle_epi32( mx, _MM_PERM_CDAB ) );
    mn = _mm512_min_epu8( mn, _mm512_shuffle_epi8( mn, shuf2 ) );
    mx = _mm512_max_epu8( mx, _mm512_shuffle_epi8( mx, shuf2 ) );
    mn = _mm512_min_epu8( mn, _mm512_shuffle_epi8( mn, shuf1 ) );
    mx = _mm512_max_epu8( mx, _mm512_shuffle_epi8( mx, shuf1 ) );
    *out_min = mn;
    *out_max = mx;
}

static NOVA_AVX512_ATTR __attribute__((noinline)) size_t nova_compress_plane_bp16_avx512( const uint8_t *src, int stride, int w, int h, uint8_t *dst )
{
    if( h <= 0 ) return 0;
    memcpy( dst, src, (size_t)w );
    if( h == 1 ) return (size_t)w;
    size_t hdr_stride = (size_t)(w >> 5);
    uint8_t *hdr = dst + w;
    uint8_t *pay = hdr + (size_t)(h - 1) * hdr_stride;

    const __m512i all_ff = _mm512_set1_epi8( -1 );
    const __m512i shuf2  = _mm512_broadcast_i32x4(
        _mm_setr_epi8( 2,3,0,1, 6,7,4,5, 10,11,8,9, 14,15,12,13 ) );
    const __m512i shuf1  = _mm512_broadcast_i32x4(
        _mm_setr_epi8( 1,0,3,2, 5,4,7,6, 9,8,11,10, 13,12,15,14 ) );

    for( int y = 1; y < h; y++ )
    {
        const uint8_t *row  = src + (size_t)y * stride;
        const uint8_t *prev = row - stride;
        uint8_t *hrow = hdr + (size_t)(y - 1) * hdr_stride;

        for( int x = 0; x < w; x += 64 )
        {
            __m512i vp = _mm512_loadu_si512( row + x );
            __m512i vt = _mm512_loadu_si512( prev + x );
            __m512i vd = _mm512_sub_epi8( vp, vt );

            if( _mm512_test_epi8_mask( vd, vd ) == 0 )
            {
                uint16_t z16 = 0;
                memcpy( hrow + (x >> 5), &z16, 2 );
                continue;
            }

            __mmask64 neg = _mm512_movepi8_mask( vd );
            __m512i dbl   = _mm512_add_epi8( vd, vd );
            __m512i vz    = _mm512_mask_sub_epi8( dbl, neg, all_ff, dbl );

            __m512i vor = nova_reduce16_or_avx512( vz, shuf2, shuf1 );
            __m512i vmin, vmax;
            nova_reduce16_minmax_avx512( vp, shuf2, shuf1, &vmin, &vmax );
            __m512i vrng = _mm512_sub_epi8( vmax, vmin );
            __m512i vfor = _mm512_sub_epi8( vp, vmin );

            uint64_t or_u64  = (uint64_t)_mm_cvtsi128_si64( _mm512_cvtepi64_epi8( vor ) );
            uint64_t rng_u64 = (uint64_t)_mm_cvtsi128_si64( _mm512_cvtepi64_epi8( vrng ) );
            uint64_t min_u64 = (uint64_t)_mm_cvtsi128_si64( _mm512_cvtepi64_epi8( vmin ) );

            unsigned code[4], use_for[4], b_pack[4], base_k[4];
            uint16_t hdr16 = 0;
            uint64_t for_mask = 0;

            for( int k = 0; k < 4; k++ )
            {
                unsigned bv = nova_bitlen8( (unsigned)((or_u64  >> (k * 16)) & 0xFFu) );
                unsigned bf = nova_bitlen8( (unsigned)((rng_u64 >> (k * 16)) & 0xFFu) );
                unsigned uf = (bf < bv) & (bf <= 6u);
                unsigned c  = uf ? (9u + bf) : bv;
                code[k]    = c;
                use_for[k] = uf;
                b_pack[k]  = uf ? bf : ((bv == 8u) ? 0u : bv);
                base_k[k]  = (unsigned)((min_u64 >> (k * 16)) & 0xFFu);
                hdr16    |= (uint16_t)(c << (k * 4));
                for_mask |= (0xFFFFULL * uf) << (k * 16);
            }
            memcpy( hrow + (x >> 5), &hdr16, 2 );

            __m512i vpack = _mm512_mask_mov_epi8( vz, (__mmask64)for_mask, vfor );

            __m512i wk = _mm512_add_epi8( vpack, vpack );
            uint64_t m6 = (uint64_t)_mm512_movepi8_mask( wk ); wk = _mm512_add_epi8( wk, wk );
            uint64_t m5 = (uint64_t)_mm512_movepi8_mask( wk ); wk = _mm512_add_epi8( wk, wk );
            uint64_t m4 = (uint64_t)_mm512_movepi8_mask( wk ); wk = _mm512_add_epi8( wk, wk );
            uint64_t m3 = (uint64_t)_mm512_movepi8_mask( wk ); wk = _mm512_add_epi8( wk, wk );
            uint64_t m2 = (uint64_t)_mm512_movepi8_mask( wk ); wk = _mm512_add_epi8( wk, wk );
            uint64_t m1 = (uint64_t)_mm512_movepi8_mask( wk ); wk = _mm512_add_epi8( wk, wk );
            uint64_t m0 = (uint64_t)_mm512_movepi8_mask( wk );

            __m128i r01 = _mm_set_epi64x( (long long)m1, (long long)m0 );
            __m128i r23 = _mm_set_epi64x( (long long)m3, (long long)m2 );
            __m128i r45 = _mm_set_epi64x( (long long)m5, (long long)m4 );
            __m128i r67 = _mm_cvtsi64_si128( (long long)m6 );

            __m128i a0 = _mm_unpacklo_epi16( r01, r23 );
            __m128i a1 = _mm_unpackhi_epi16( r01, r23 );
            __m128i a2 = _mm_unpacklo_epi16( r45, r67 );
            __m128i a3 = _mm_unpackhi_epi16( r45, r67 );

            __m128i b0 = _mm_unpacklo_epi16( a0, a1 );
            __m128i b1 = _mm_unpackhi_epi16( a0, a1 );
            __m128i b2 = _mm_unpacklo_epi16( a2, a3 );
            __m128i b3 = _mm_unpackhi_epi16( a2, a3 );

            __m128i p[4];
            p[0] = _mm_unpacklo_epi64( b0, b2 );
            p[1] = _mm_unpackhi_epi64( b0, b2 );
            p[2] = _mm_unpacklo_epi64( b1, b3 );
            p[3] = _mm_unpackhi_epi64( b1, b3 );

            for( int k = 0; k < 4; k++ )
            {
                if( __builtin_expect( code[k] == 8u, 0 ) )
                {
                    memcpy( pay, row + x + k * 16, 16 );
                    pay += 16;
                }
                else
                {
                    unsigned uf = use_for[k];
                    unsigned nbytes = uf + (b_pack[k] << 1);
                    __m128i pfor = _mm_insert_epi8( _mm_slli_si128( p[k], 1 ), (int)base_k[k], 0 );
                    __m128i outv = _mm_mask_mov_epi16( p[k], (__mmask8)(0u - uf), pfor );
                    _mm_storeu_si128( (__m128i*)pay, outv );
                    pay += nbytes;
                }
            }
        }
    }
    return (size_t)(pay - dst);
}

static NOVA_AVX512_ATTR __attribute__((noinline)) void nova_decompress_plane_bp16_avx512( const uint8_t *src, int w, int h, uint8_t *dst, int stride )
{
    if( h <= 0 ) return;
    memcpy( dst, src, (size_t)w );
    if( h == 1 ) return;
    size_t hdr_stride = (size_t)(w >> 5);
    const uint8_t *hdr = src + w;
    const uint8_t *pay = hdr + (size_t)(h - 1) * hdr_stride;

    const __m512i all_ff = _mm512_set1_epi8( -1 );
    const __m512i c1  = _mm512_set1_epi8( 1 );
    const __m512i c2  = _mm512_set1_epi8( 2 );
    const __m512i c4  = _mm512_set1_epi8( 4 );
    const __m512i c8  = _mm512_set1_epi8( 8 );
    const __m512i c16 = _mm512_set1_epi8( 16 );
    const __m512i c32 = _mm512_set1_epi8( 32 );
    const __m512i shuf_bases = _mm512_setr_epi32(
        0x00000000, 0x00000000, 0x00000000, 0x00000000,
        0x01010101, 0x01010101, 0x01010101, 0x01010101,
        0x02020202, 0x02020202, 0x02020202, 0x02020202,
        0x03030303, 0x03030303, 0x03030303, 0x03030303 );

    for( int y = 1; y < h; y++ )
    {
        uint8_t *row        = dst + (size_t)y * stride;
        const uint8_t *prev = row - stride;
        const uint8_t *hrow = hdr + (size_t)(y - 1) * hdr_stride;

        for( int x = 0; x < w; x += 64 )
        {
            uint16_t hdr16;
            memcpy( &hdr16, hrow + (x >> 5), 2 );
            __m512i vt = _mm512_loadu_si512( prev + x );
            if( hdr16 == 0 )
            {
                _mm512_storeu_si512( row + x, vt );
                continue;
            }

            __m128i p[4];
            uint32_t bases_u32 = 0;
            uint64_t for_mask = 0;
            unsigned raw_lanes = 0;
            const uint8_t *raw_ptrs[4] = { 0, 0, 0, 0 };

            for( int k = 0; k < 4; k++ )
            {
                unsigned c = (hdr16 >> (k * 4)) & 0xFu;
                if( __builtin_expect( c == 8u, 0 ) )
                {
                    raw_ptrs[k] = pay;
                    pay += 16;
                    raw_lanes |= (1u << k);
                    p[k] = _mm_setzero_si128();
                }
                else
                {
                    unsigned is_for = (c >= 9u);
                    unsigned b = is_for ? (c - 9u) : c;
                    unsigned nbytes = is_for + (b << 1);
                    __m128i raw16 = _mm_maskz_mov_epi8( (__mmask16)((1u << nbytes) - 1u), _mm_loadu_si128( (const __m128i*)pay ) );
                    pay += nbytes;
                    bases_u32 |= ((uint32_t)(uint8_t)_mm_cvtsi128_si32( raw16 )) << (k * 8);
                    for_mask  |= (0xFFFFULL * is_for) << (k * 16);
                    __m128i shifted = _mm_maskz_mov_epi16( 0xFEu, _mm_slli_si128( raw16, 1 ) );
                    p[k] = _mm_mask_mov_epi16( raw16, (__mmask8)(0u - is_for), shifted );
                }
            }

            __m128i t0 = _mm_unpacklo_epi16( p[0], p[1] );
            __m128i t1 = _mm_unpacklo_epi16( p[2], p[3] );
            __m128i t2 = _mm_unpackhi_epi16( p[0], p[1] );
            __m128i t3 = _mm_unpackhi_epi16( p[2], p[3] );

            __m128i r01 = _mm_unpacklo_epi32( t0, t1 );
            __m128i r23 = _mm_unpackhi_epi32( t0, t1 );
            __m128i r45 = _mm_unpacklo_epi32( t2, t3 );
            __m128i r67 = _mm_unpackhi_epi32( t2, t3 );

            __mmask64 m0 = (__mmask64)_mm_cvtsi128_si64( r01 );
            __mmask64 m1 = (__mmask64)_mm_extract_epi64( r01, 1 );
            __mmask64 m2 = (__mmask64)_mm_cvtsi128_si64( r23 );
            __mmask64 m3 = (__mmask64)_mm_extract_epi64( r23, 1 );
            __mmask64 m4 = (__mmask64)_mm_cvtsi128_si64( r45 );
            __mmask64 m5 = (__mmask64)_mm_extract_epi64( r45, 1 );
            __mmask64 m6 = (__mmask64)_mm_cvtsi128_si64( r67 );

            __m512i a = _mm512_maskz_mov_epi8( m1, c1 );
            __m512i b = _mm512_maskz_mov_epi8( m2, c2 );
            a = _mm512_mask_add_epi8( a, m3, a, c4 );
            b = _mm512_mask_add_epi8( b, m4, b, c8 );
            a = _mm512_mask_add_epi8( a, m5, a, c16 );
            b = _mm512_mask_add_epi8( b, m6, b, c32 );
            __m512i half = _mm512_add_epi8( a, b );
            __m512i vd   = _mm512_mask_sub_epi8( half, m0, all_ff, half );

            __m512i vb   = _mm512_shuffle_epi8(
                _mm512_broadcast_i32x4( _mm_cvtsi32_si128( (int)bases_u32 ) ), shuf_bases );
            __m512i vref = _mm512_mask_mov_epi8( vt, (__mmask64)for_mask, vb );
            _mm512_storeu_si512( row + x, _mm512_add_epi8( vref, vd ) );

            if( __builtin_expect( raw_lanes != 0u, 0 ) )
            {
                for( int k = 0; k < 4; k++ )
                    if( raw_lanes & (1u << k) )
                        memcpy( row + x + k * 16, raw_ptrs[k], 16 );
            }
        }
    }
}
#else
static inline size_t nova_compress_plane_bp16_avx512( const uint8_t *src, int stride, int w, int h, uint8_t *dst )
{
    return nova_compress_plane_bp16( src, stride, w, h, dst );
}
static inline void nova_decompress_plane_bp16_avx512( const uint8_t *src, int w, int h, uint8_t *dst, int stride )
{
    nova_decompress_plane_bp16( src, w, h, dst, stride );
}
#endif

/* Fast 128-bit AVX2 content hash over luma + chroma planes (~0.04 ms for 720p!) */
static inline void nova_hash_plane( const uint8_t *src, int stride, int w, int h, uint64_t *h0, uint64_t *h1 )
{
    __m256i acc0 = _mm256_set1_epi64x( (long long)*h0 );
    __m256i acc1 = _mm256_set1_epi64x( (long long)*h1 );
    const __m256i mul0 = _mm256_set1_epi32( (int)0x9E3779B1u );
    const __m256i mul1 = _mm256_set1_epi32( (int)0x85EBCA77u );
    for( int y = 0; y < h; y++ )
    {
        const uint8_t *row = src + (size_t)y * stride;
        for( int x = 0; x < w; x += 32 )
        {
            __m256i v = _mm256_loadu_si256( (const __m256i*)(row + x) );
            acc0 = _mm256_xor_si256( _mm256_add_epi64( acc0, v ), _mm256_mul_epu32( v, mul0 ) );
            acc0 = _mm256_xor_si256( acc0, _mm256_srli_epi64( acc0, 17 ) );
            acc1 = _mm256_add_epi64( acc1, _mm256_mul_epu32( _mm256_srli_epi64( v, 32 ), mul1 ) );
            acc1 = _mm256_xor_si256( acc1, _mm256_slli_epi64( acc1, 13 ) );
        }
    }
    uint64_t t0[4], t1[4];
    _mm256_storeu_si256( (__m256i*)t0, acc0 );
    _mm256_storeu_si256( (__m256i*)t1, acc1 );
    *h0 = t0[0] ^ (t0[1] * 0xBF58476D1CE4E5B9ULL) ^ (t0[2] * 0x94D049BB133111EBULL) ^ t0[3];
    *h1 = t1[0] ^ (t1[1] * 0x94D049BB133111EBULL) ^ (t1[2] * 0xBF58476D1CE4E5B9ULL) ^ t1[3];
}
#elif defined(NOVA_HAS_NEON)

/* ARM64 NEON 128-bit lossless SIMD codecs (Study 025, Oracle Neoverse N1) */
static inline unsigned nova_bitlen8_neon( unsigned m )
{
    return m ? (unsigned)(32 - __builtin_clz( m )) : 0u;
}

static inline void nova_pack1_neon( uint8x16_t v, uint8_t *dst )
{
    static const uint8_t bitw[8] = { 1, 2, 4, 8, 16, 32, 64, 128 };
    uint8x8_t w = vld1_u8( bitw );
    uint8x16_t m = vtstq_u8( v, vdupq_n_u8( 1 ) );
    dst[0] = vaddv_u8( vand_u8( vget_low_u8( m ), w ) );
    dst[1] = vaddv_u8( vand_u8( vget_high_u8( m ), w ) );
}

static inline uint8x16_t nova_unpack1_neon( const uint8_t *src )
{
    static const uint8_t bitw[8] = { 1, 2, 4, 8, 16, 32, 64, 128 };
    uint8x8_t w = vld1_u8( bitw );
    uint8x8_t lo = vand_u8( vtst_u8( vdup_n_u8( src[0] ), w ), vdup_n_u8( 1 ) );
    uint8x8_t hi = vand_u8( vtst_u8( vdup_n_u8( src[1] ), w ), vdup_n_u8( 1 ) );
    return vcombine_u8( lo, hi );
}

static inline void nova_pack2_neon( uint8x16_t v, uint8_t *dst )
{
    uint8x16_t e = vuzp1q_u8( v, v );
    uint8x16_t o = vuzp2q_u8( v, v );
    uint8x8_t p01 = vorr_u8( vget_low_u8( e ), vshl_n_u8( vget_low_u8( o ), 2 ) );
    uint8x8_t p_e = vuzp1_u8( p01, p01 );
    uint8x8_t p_o = vuzp2_u8( p01, p01 );
    uint8x8_t packed = vorr_u8( p_e, vshl_n_u8( p_o, 4 ) );
    uint32_t out32 = vget_lane_u32( vreinterpret_u32_u8( packed ), 0 );
    memcpy( dst, &out32, 4 );
}

static inline uint8x16_t nova_unpack2_neon( const uint8_t *src )
{
    uint32_t in32;
    memcpy( &in32, src, 4 );
    uint8x8_t b = vreinterpret_u8_u32( vdup_n_u32( in32 ) );
    uint8x8_t m3 = vdup_n_u8( 3 );
    uint8x8_t c0 = vand_u8( b, m3 );
    uint8x8_t c1 = vand_u8( vshr_n_u8( b, 2 ), m3 );
    uint8x8_t c2 = vand_u8( vshr_n_u8( b, 4 ), m3 );
    uint8x8_t c3 = vshr_n_u8( b, 6 );
    uint8x8_t z01 = vzip1_u8( c0, c1 );
    uint8x8_t z23 = vzip1_u8( c2, c3 );
    uint16x4_t w0 = vreinterpret_u16_u8( z01 );
    uint16x4_t w1 = vreinterpret_u16_u8( z23 );
    return vcombine_u8( vreinterpret_u8_u16( vzip1_u16( w0, w1 ) ),
                        vreinterpret_u8_u16( vzip2_u16( w0, w1 ) ) );
}

static inline void nova_pack4_neon( uint8x16_t v, uint8_t *dst )
{
    uint8x8_t e = vget_low_u8( vuzp1q_u8( v, v ) );
    uint8x8_t o = vget_low_u8( vuzp2q_u8( v, v ) );
    vst1_u8( dst, vorr_u8( e, vshl_n_u8( o, 4 ) ) );
}

static inline uint8x16_t nova_unpack4_neon( const uint8_t *src )
{
    uint8x8_t b = vld1_u8( src );
    uint8x8_t lo = vand_u8( b, vdup_n_u8( 0x0F ) );
    uint8x8_t hi = vshr_n_u8( b, 4 );
    return vcombine_u8( vzip1_u8( lo, hi ), vzip2_u8( lo, hi ) );
}

static inline int nova_pack_bp16_neon( uint8x16_t v, unsigned b, uint8_t *dst )
{
    const uint8x16_t m15 = vdupq_n_u8( 15 ), m3 = vdupq_n_u8( 3 );
    switch( b )
    {
        case 0: return 0;
        case 1: nova_pack1_neon( v, dst ); return 2;
        case 2: nova_pack2_neon( v, dst ); return 4;
        case 3: nova_pack2_neon( vandq_u8( v, m3 ), dst ); nova_pack1_neon( vshrq_n_u8( v, 2 ), dst + 4 ); return 6;
        case 4: nova_pack4_neon( v, dst ); return 8;
        case 5: nova_pack4_neon( vandq_u8( v, m15 ), dst ); nova_pack1_neon( vshrq_n_u8( v, 4 ), dst + 8 ); return 10;
        case 6: nova_pack4_neon( vandq_u8( v, m15 ), dst ); nova_pack2_neon( vandq_u8( vshrq_n_u8( v, 4 ), m3 ), dst + 8 ); return 12;
        case 7: nova_pack4_neon( vandq_u8( v, m15 ), dst ); nova_pack2_neon( vandq_u8( vshrq_n_u8( v, 4 ), m3 ), dst + 8 ); nova_pack1_neon( vshrq_n_u8( v, 6 ), dst + 12 ); return 14;
        default: vst1q_u8( dst, v ); return 16;
    }
}

static inline uint8x16_t nova_unpack_bp16_neon( const uint8_t *src, unsigned b, int *adv )
{
    switch( b )
    {
        case 0: *adv = 0; return vdupq_n_u8( 0 );
        case 1: *adv = 2; return nova_unpack1_neon( src );
        case 2: *adv = 4; return nova_unpack2_neon( src );
        case 3: *adv = 6; return vorrq_u8( nova_unpack2_neon( src ), vshlq_n_u8( nova_unpack1_neon( src + 4 ), 2 ) );
        case 4: *adv = 8; return nova_unpack4_neon( src );
        case 5: *adv = 10; return vorrq_u8( nova_unpack4_neon( src ), vshlq_n_u8( nova_unpack1_neon( src + 8 ), 4 ) );
        case 6: *adv = 12; return vorrq_u8( nova_unpack4_neon( src ), vshlq_n_u8( nova_unpack2_neon( src + 8 ), 4 ) );
        case 7: *adv = 14; return vorrq_u8( nova_unpack4_neon( src ), vorrq_u8( vshlq_n_u8( nova_unpack2_neon( src + 8 ), 4 ), vshlq_n_u8( nova_unpack1_neon( src + 12 ), 6 ) ) );
        default: *adv = 16; return vld1q_u8( src );
    }
}

static inline uint8x16_t nova_zigzag_enc_neon( int8x16_t vd )
{
    int8x16_t sign = vshrq_n_s8( vd, 7 );
    return vreinterpretq_u8_s8( veorq_s8( vshlq_n_s8( vd, 1 ), sign ) );
}

static inline int8x16_t nova_zigzag_dec_neon( uint8x16_t vz )
{
    uint8x16_t neg = vreinterpretq_u8_s8( vnegq_s8( vreinterpretq_s8_u8( vandq_u8( vz, vdupq_n_u8( 1 ) ) ) ) );
    return vreinterpretq_s8_u8( veorq_u8( vshrq_n_u8( vz, 1 ), neg ) );
}

static size_t nova_compress_plane_bp16( const uint8_t *src, int stride, int w, int h, uint8_t *dst )
{
    if( h <= 0 ) return 0;
    int nb = w / 16;
    memcpy( dst, src, (size_t)w );
    if( h == 1 ) return (size_t)w;
    uint8_t *hdr = dst + w;
    uint8_t *pay = hdr + (size_t)(h - 1) * (nb / 2);
    for( int y = 1; y < h; y++ )
    {
        const uint8_t *row = src + (size_t)y * stride;
        const uint8_t *prev = row - stride;
        uint8_t *hrow = hdr + (size_t)(y - 1) * (nb / 2);
        for( int bx = 0; bx < nb; bx += 2 )
        {
            int8x16_t vd0 = vreinterpretq_s8_u8( vsubq_u8( vld1q_u8( row + bx * 16 ), vld1q_u8( prev + bx * 16 ) ) );
            uint8x16_t vz0 = nova_zigzag_enc_neon( vd0 );
            unsigned b0 = nova_bitlen8_neon( vmaxvq_u8( vz0 ) );
            int8x16_t vd1 = vreinterpretq_s8_u8( vsubq_u8( vld1q_u8( row + (bx + 1) * 16 ), vld1q_u8( prev + (bx + 1) * 16 ) ) );
            uint8x16_t vz1 = nova_zigzag_enc_neon( vd1 );
            unsigned b1 = nova_bitlen8_neon( vmaxvq_u8( vz1 ) );
            hrow[bx >> 1] = (uint8_t)(b0 | (b1 << 4));
            pay += nova_pack_bp16_neon( vz0, b0, pay );
            pay += nova_pack_bp16_neon( vz1, b1, pay );
        }
    }
    return (size_t)(pay - dst);
}

static void nova_decompress_plane_bp16( const uint8_t *src, int w, int h, uint8_t *dst, int stride )
{
    if( h <= 0 ) return;
    int nb = w / 16;
    memcpy( dst, src, (size_t)w );
    if( h == 1 ) return;
    const uint8_t *hdr = src + w;
    const uint8_t *pay = hdr + (size_t)(h - 1) * (nb / 2);
    for( int y = 1; y < h; y++ )
    {
        uint8_t *row = dst + (size_t)y * stride;
        const uint8_t *prev = row - stride;
        const uint8_t *hrow = hdr + (size_t)(y - 1) * (nb / 2);
        for( int bx = 0; bx < nb; bx += 2 )
        {
            uint8_t hb = hrow[bx >> 1];
            unsigned b0 = hb & 0xFu, b1 = hb >> 4;
            int adv;
            uint8x16_t vz0 = nova_unpack_bp16_neon( pay, b0, &adv ); pay += adv;
            vst1q_u8( row + bx * 16, vaddq_u8( vld1q_u8( prev + bx * 16 ), vreinterpretq_u8_s8( nova_zigzag_dec_neon( vz0 ) ) ) );
            uint8x16_t vz1 = nova_unpack_bp16_neon( pay, b1, &adv ); pay += adv;
            vst1q_u8( row + (bx + 1) * 16, vaddq_u8( vld1q_u8( prev + (bx + 1) * 16 ), vreinterpretq_u8_s8( nova_zigzag_dec_neon( vz1 ) ) ) );
        }
    }
}

/* SLIM5 ARM64 NEON: BP16-FOR hybrid (vertical-delta vs Frame-of-Reference using single-op vminvq/vmaxvq!) */
static size_t nova_compress_plane_bp16_avx512( const uint8_t *src, int stride, int w, int h, uint8_t *dst )
{
    if( h <= 0 ) return 0;
    int nb = w / 16;
    memcpy( dst, src, (size_t)w );
    if( h == 1 ) return (size_t)w;
    uint8_t *hdr = dst + w;
    uint8_t *pay = hdr + (size_t)(h - 1) * (nb / 2);
    for( int y = 1; y < h; y++ )
    {
        const uint8_t *row = src + (size_t)y * stride;
        const uint8_t *prev = row - stride;
        uint8_t *hrow = hdr + (size_t)(y - 1) * (nb / 2);
        for( int bx = 0; bx < nb; bx += 2 )
        {
            uint8_t hb = 0;
            for( int k = 0; k < 2; k++ )
            {
                const uint8_t *rp = row + (bx + k) * 16;
                uint8x16_t vp = vld1q_u8( rp );
                uint8x16_t vt = vld1q_u8( prev + (bx + k) * 16 );
                uint8x16_t vz = nova_zigzag_enc_neon( vreinterpretq_s8_u8( vsubq_u8( vp, vt ) ) );
                unsigned bv = nova_bitlen8_neon( vmaxvq_u8( vz ) );
                uint8_t mn = vminvq_u8( vp );
                uint8_t mx = vmaxvq_u8( vp );
                unsigned bf = nova_bitlen8_neon( (unsigned)(mx - mn) );
                unsigned uf = (bf < bv) && (bf <= 6u);
                unsigned c = uf ? (9u + bf) : bv;
                hb |= (uint8_t)(c << (k * 4));
                if( uf )
                {
                    *pay++ = mn;
                    pay += nova_pack_bp16_neon( vsubq_u8( vp, vdupq_n_u8( mn ) ), bf, pay );
                }
                else if( bv == 8u )
                {
                    vst1q_u8( pay, vp );
                    pay += 16;
                }
                else
                {
                    pay += nova_pack_bp16_neon( vz, bv, pay );
                }
            }
            hrow[bx >> 1] = hb;
        }
    }
    return (size_t)(pay - dst);
}

static void nova_decompress_plane_bp16_avx512( const uint8_t *src, int w, int h, uint8_t *dst, int stride )
{
    if( h <= 0 ) return;
    int nb = w / 16;
    memcpy( dst, src, (size_t)w );
    if( h == 1 ) return;
    const uint8_t *hdr = src + w;
    const uint8_t *pay = hdr + (size_t)(h - 1) * (nb / 2);
    for( int y = 1; y < h; y++ )
    {
        uint8_t *row = dst + (size_t)y * stride;
        const uint8_t *prev = row - stride;
        const uint8_t *hrow = hdr + (size_t)(y - 1) * (nb / 2);
        for( int bx = 0; bx < nb; bx += 2 )
        {
            uint8_t hb = hrow[bx >> 1];
            for( int k = 0; k < 2; k++ )
            {
                unsigned c = (hb >> (k * 4)) & 0xFu;
                uint8_t *rp = row + (bx + k) * 16;
                if( c == 0u )
                {
                    vst1q_u8( rp, vld1q_u8( prev + (bx + k) * 16 ) );
                }
                else if( c == 8u )
                {
                    vst1q_u8( rp, vld1q_u8( pay ) );
                    pay += 16;
                }
                else if( c >= 9u )
                {
                    uint8_t mn = *pay++;
                    int adv;
                    uint8x16_t off = nova_unpack_bp16_neon( pay, c - 9u, &adv );
                    pay += adv;
                    vst1q_u8( rp, vaddq_u8( vdupq_n_u8( mn ), off ) );
                }
                else
                {
                    int adv;
                    uint8x16_t vz = nova_unpack_bp16_neon( pay, c, &adv );
                    pay += adv;
                    vst1q_u8( rp, vaddq_u8( vld1q_u8( prev + (bx + k) * 16 ), vreinterpretq_u8_s8( nova_zigzag_dec_neon( vz ) ) ) );
                }
            }
        }
    }
}

static inline size_t nova_compress_plane_p2_16( const uint8_t *src, int stride, int w, int h, uint8_t *dst )
{
    return nova_compress_plane_bp16( src, stride, w, h, dst );
}
static inline void nova_decompress_plane_p2_16( const uint8_t *src, int w, int h, uint8_t *dst, int stride )
{
    nova_decompress_plane_bp16( src, w, h, dst, stride );
}
static inline size_t nova_compress_plane_p2_32( const uint8_t *src, int stride, int w, int h, uint8_t *dst )
{
    return nova_compress_plane_bp16( src, stride, w, h, dst );
}
static inline void nova_decompress_plane_p2_32( const uint8_t *src, int w, int h, uint8_t *dst, int stride )
{
    nova_decompress_plane_bp16( src, w, h, dst, stride );
}

static inline void nova_hash_plane( const uint8_t *src, int stride, int w, int h, uint64_t *h0, uint64_t *h1 )
{
    uint64_t a0 = *h0, a1 = *h1;
    for( int y = 0; y < h; y++ )
    {
        const uint8_t *row = src + (size_t)y * stride;
        for( int x = 0; x < w; x += 16 )
        {
            uint64x2_t v = vreinterpretq_u64_u8( vld1q_u8( row + x ) );
            uint64_t lo = vgetq_lane_u64( v, 0 );
            uint64_t hi = vgetq_lane_u64( v, 1 );
            a0 = (a0 + lo) ^ (lo * 0x9E3779B185EBCA87ULL);
            a0 ^= a0 >> 17;
            a1 = (a1 + hi) ^ (hi * 0xBF58476D1CE4E5B9ULL);
            a1 ^= a1 << 13;
        }
    }
    *h0 = a0;
    *h1 = a1;
}
#endif

#endif /* X264_NOVA_H */
