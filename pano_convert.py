#!/usr/bin/env python3
"""
正距円筒図法（equirectangular）パノラマ画像を透視投影に変換するスクリプト。
単体実行およびimportして使用できる。
"""

import argparse
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def equirectangular_to_perspective(
    pano_path: Path,
    out_path: Path,
    fov_deg: float = 90,
    yaw_deg: float = 0,
    pitch_deg: float = 0,
    out_w: int = 1024,
    out_h: int = 768,
) -> None:
    """
    equirectangularパノラマ画像を透視投影に変換して保存する。

    座標系:
      - yaw=0, pitch=0 のとき画像中央（正面）を切り出す
      - yaw: 右方向が正（度）
      - pitch: 上方向が正（度）
      - equirectangularの水平方向: 左端=西(-180°), 中央=正面(0°), 右端=東(+180°)
    """
    pano = np.array(Image.open(pano_path).convert("RGB"))
    h_src, w_src = pano.shape[:2]

    fov_rad = math.radians(fov_deg)
    # 焦点距離(ピクセル単位)
    f = (out_w / 2) / math.tan(fov_rad / 2)

    # 出力画像の各ピクセルに対応するカメラ座標系のレイを生成
    # x: 右, y: 下, z: 奥（カメラ正面方向）
    xs = np.linspace(-(out_w - 1) / 2, (out_w - 1) / 2, out_w)
    ys = np.linspace(-(out_h - 1) / 2, (out_h - 1) / 2, out_h)
    xv, yv = np.meshgrid(xs, ys)
    zv = np.full_like(xv, f)

    # 正規化
    norm = np.sqrt(xv**2 + yv**2 + zv**2)
    xv, yv, zv = xv / norm, yv / norm, zv / norm

    # pitch回転（X軸周り、上方向が正なのでyv符号に注意）
    pitch = math.radians(pitch_deg)
    yv2 = yv * math.cos(pitch) + zv * math.sin(pitch)
    zv2 = -yv * math.sin(pitch) + zv * math.cos(pitch)
    yv, zv = yv2, zv2

    # yaw回転（Y軸周り、右方向が正）
    yaw = math.radians(yaw_deg)
    xv2 = xv * math.cos(yaw) + zv * math.sin(yaw)
    zv2 = -xv * math.sin(yaw) + zv * math.cos(yaw)
    xv, zv = xv2, zv2

    # 球面座標へ変換
    # lon: x-z平面上の角度（右方向が正）
    # lat: 仰角（上方向が正、yは下方向正なので符号反転）
    lon = np.arctan2(xv, zv)          # [-π, π]
    lat = np.arcsin(np.clip(-yv, -1, 1))  # [-π/2, π/2]

    # equirectangularのピクセル座標へ変換
    # 水平: lon=0が画像中央、右が正
    # 垂直: lat=π/2(真上)が上端、lat=-π/2(真下)が下端
    px = ((lon / (2 * math.pi) + 0.5) * w_src).astype(int) % w_src
    py = ((0.5 - lat / math.pi) * h_src).astype(int)
    py = np.clip(py, 0, h_src - 1)

    result = pano[py, px]
    Image.fromarray(result).save(out_path)
    print(f"保存: {out_path}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(
        description="equirectangularパノラマ画像を透視投影に変換する"
    )
    parser.add_argument("input", type=Path, help="入力パノラマ画像パス")
    parser.add_argument("output", type=Path, help="出力画像パス")
    parser.add_argument("--fov", type=float, default=90, help="水平視野角(度) (デフォルト: 90)")
    parser.add_argument("--yaw", type=float, default=0, help="水平回転: 右が正(度) (デフォルト: 0)")
    parser.add_argument("--pitch", type=float, default=0, help="仰俯角: 上が正(度) (デフォルト: 0)")
    parser.add_argument("--width", type=int, default=1024, help="出力幅(px) (デフォルト: 1024)")
    parser.add_argument("--height", type=int, default=768, help="出力高さ(px) (デフォルト: 768)")
    args = parser.parse_args()

    if not args.input.exists():
        print(f"エラー: 入力ファイルが見つかりません: {args.input}", file=sys.stderr)
        sys.exit(1)

    args.output.parent.mkdir(parents=True, exist_ok=True)

    print(f"変換中: {args.input} -> {args.output}", file=sys.stderr)
    print(f"  fov={args.fov}° yaw={args.yaw}° pitch={args.pitch}° size={args.width}x{args.height}", file=sys.stderr)

    equirectangular_to_perspective(
        args.input,
        args.output,
        fov_deg=args.fov,
        yaw_deg=args.yaw,
        pitch_deg=args.pitch,
        out_w=args.width,
        out_h=args.height,
    )


if __name__ == "__main__":
    main()
