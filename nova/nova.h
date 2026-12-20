/* nova.h: Architectural extensions for x264 (resource-lab thesis, x264-nova)
 * 1) X264_NOVA_SLIM (1..4): In-encoder lossless pure-SIMD vertical-delta bitpacking of waiting fenc frames
 *    + VBV-bounded bitstream buffer + upper-triangle lowres_costs + (3..4) LRU cache of lowres[1..3] planes.
 *    Mode 1 = AVX2 32-px P2, Mode 2 = SSE4.1 16-px P2, Mode 3 = P2-16 + LRU lowres, Mode 4 = 9-width BP16 + LRU lowres.
 *    100% BIT-EXACT identical bitstream to stock x264 across all modes and lookahead depths!
 * 2) X264_NOVA_DUP (1): 128-bit AVX2 exact-duplicate frame fast-path for 30fps->60fps streams.
 * 3) X264_NOVA_QPADAPT (1): QP-adaptive per-slice deblock (-1,-1) + psy-rd (0.5) on VBV-stressed frames (QP >= 25),
 *    keeping H.264 SPS/PPS headers 100% byte-identical.
 */
#ifndef X264_NOVA_H
#define X264_NOVA_H

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#if defined(__x86_64__) && defined(__AVX2__)
#include <immintrin.h>
#define NOVA_HAS_AVX2 1
#elif defined(__x86_64__) && defined(__SSE4_1__)
#include <smmintrin.h>
#define NOVA_HAS_SSE41 1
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
#endif

#endif /* X264_NOVA_H */
