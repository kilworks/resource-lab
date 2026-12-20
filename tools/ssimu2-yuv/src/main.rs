use std::env;
use std::fs::File;
use std::io::{BufReader, Read};
use rayon::prelude::*;
use ssimulacra2::{compute_frame_ssimulacra2, ColorPrimaries, MatrixCoefficients, TransferCharacteristic, Yuv, YuvConfig};

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 5 {
        eprintln!("usage: ssimu2-yuv <ref.yuv> <dist.yuv> <w> <h> [step]");
        std::process::exit(1);
    }
    let w: usize = args[3].parse().unwrap();
    let h: usize = args[4].parse().unwrap();
    let step: usize = args.get(5).and_then(|s| s.parse().ok()).unwrap_or(1);
    let ysz = w * h;
    let uvsz = ysz / 4;
    let fsz = ysz + 2 * uvsz;

    let mut fref = BufReader::new(File::open(&args[1]).expect("open ref"));
    let mut fdst = BufReader::new(File::open(&args[2]).expect("open dist"));

    let mut pairs: Vec<(Vec<u8>, Vec<u8>)> = Vec::new();
    let mut idx = 0usize;
    loop {
        let mut rbuf = vec![0u8; fsz];
        let mut dbuf = vec![0u8; fsz];
        if fref.read_exact(&mut rbuf).is_err() || fdst.read_exact(&mut dbuf).is_err() {
            break;
        }
        if idx % step == 0 {
            pairs.push((rbuf, dbuf));
        }
        idx += 1;
    }

    let cfg = YuvConfig {
        bit_depth: 8,
        subsampling_x: 1,
        subsampling_y: 1,
        full_range: false,
        matrix_coefficients: MatrixCoefficients::BT709,
        transfer_characteristics: TransferCharacteristic::BT1886,
        color_primaries: ColorPrimaries::BT709,
    };

    let make_yuv = |buf: &[u8]| {
        let mut p0: yuvxyb::Plane<u8> = yuvxyb::Plane::new(w, h, 0, 0, 0, 0);
        p0.copy_from_raw_u8(&buf[..ysz], w, 1);
        let mut p1: yuvxyb::Plane<u8> = yuvxyb::Plane::new(w / 2, h / 2, 1, 1, 0, 0);
        p1.copy_from_raw_u8(&buf[ysz..ysz + uvsz], w / 2, 1);
        let mut p2: yuvxyb::Plane<u8> = yuvxyb::Plane::new(w / 2, h / 2, 1, 1, 0, 0);
        p2.copy_from_raw_u8(&buf[ysz + uvsz..], w / 2, 1);
        Yuv::new(yuvxyb::Frame { planes: [p0, p1, p2] }, cfg).unwrap()
    };

    let mut scores: Vec<f64> = pairs
        .par_iter()
        .map(|(r, d)| compute_frame_ssimulacra2(make_yuv(r), make_yuv(d)).unwrap())
        .collect();

    let n = scores.len();
    let mean = scores.iter().sum::<f64>() / n as f64;
    scores.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let p5 = scores[n / 20];
    let min_v = scores[0];
    println!("{{\"n\":{},\"ssimu2\":{:.4},\"ssimu2_p5\":{:.4},\"ssimu2_min\":{:.4}}}", n, mean, p5, min_v);
}
