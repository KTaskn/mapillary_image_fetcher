#!/usr/bin/env python3
"""
Mapillaryから指定した緯度経度周辺の画像をダウンロードするスクリプト
"""

import argparse
import math
import os
import random
import sys
from pathlib import Path


import requests

from pano_convert import equirectangular_to_perspective

MAPILLARY_API_BASE = "https://graph.mapillary.com"


def meters_to_degrees(meters: float, lat: float) -> tuple:
    """メートルを緯度・経度の差分に変換する"""
    delta_lat = meters / 111320
    delta_lon = meters / (111320 * math.cos(math.radians(lat)))
    return delta_lat, delta_lon


def split_bbox(lat: float, lon: float, half_size_m: float, tile_size_m: float = 50) -> list:
    """中心点から±half_size_mの範囲をtile_size_m四方のタイルに分割してbboxリストを返す"""
    delta_lat, delta_lon = meters_to_degrees(half_size_m, lat)
    tile_dlat, tile_dlon = meters_to_degrees(tile_size_m, lat)

    min_lat = lat - delta_lat
    min_lon = lon - delta_lon

    n_tiles = round(half_size_m * 2 / tile_size_m)

    bboxes = []
    for i in range(n_tiles):
        for j in range(n_tiles):
            s = min_lat + i * tile_dlat
            n = s + tile_dlat
            w = min_lon + j * tile_dlon
            e = w + tile_dlon
            bboxes.append((w, s, e, n))
    return bboxes


def fetch_image_list_bbox(bbox: tuple, access_token: str, limit: int = 50) -> list:
    """1つのbbox内の画像一覧を取得する"""
    bbox_str = ",".join(map(str, bbox))
    params = {
        "access_token": access_token,
        "fields": "id,thumb_2048_url,is_pano,captured_at",
        "bbox": bbox_str,
        "limit": limit,
    }
    url = f"{MAPILLARY_API_BASE}/images"
    resp = requests.get(url, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json().get("data", [])


def fetch_image_list(lat: float, lon: float, access_token: str, half_size_m: float) -> list:
    """指定範囲をタイル分割して全画像一覧を重複なしで取得する"""
    bboxes = split_bbox(lat, lon, half_size_m=half_size_m)
    total = len(bboxes)
    seen_ids = set()
    all_images = []
    for idx, bbox in enumerate(bboxes, 1):
        print(f"  タイル取得中 [{idx}/{total}] bbox={bbox}", file=sys.stderr)
        try:
            images = fetch_image_list_bbox(bbox, access_token)
        except requests.HTTPError as e:
            print(f"  エラー: タイル [{idx}/{total}] HTTPエラー {e.response.status_code}: {e}", file=sys.stderr)
            continue
        except requests.RequestException as e:
            print(f"  エラー: タイル [{idx}/{total}] リクエスト失敗: {e}", file=sys.stderr)
            continue
        new_count = 0
        for img in images:
            if img["id"] not in seen_ids:
                seen_ids.add(img["id"])
                all_images.append(img)
                new_count += 1
        print(f"    -> {new_count} 件取得 (累計: {len(all_images)} 件)", file=sys.stderr)
    return all_images


def download_image(url: str, out_path: Path, access_token: str) -> bool:
    """画像をダウンロードする"""
    headers = {"Authorization": f"OAuth {access_token}"}
    resp = requests.get(url, headers=headers, timeout=60, stream=True)
    resp.raise_for_status()
    with open(out_path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=8192):
            f.write(chunk)
    return True



def main():
    parser = argparse.ArgumentParser(
        description="Mapillaryから指定範囲の画像をダウンロードする"
    )
    parser.add_argument("lat", type=float, help="緯度")
    parser.add_argument("lon", type=float, help="経度")
    parser.add_argument("-n", "--count", type=int, default=5, help="ダウンロード枚数 (デフォルト: 5)")
    parser.add_argument("-r", "--radius", type=int, default=250, help="中心からの検索半径(m、50の倍数推奨) (デフォルト: 250)")
    parser.add_argument("-o", "--output", default="images", help="出力ディレクトリ (デフォルト: images)")
    parser.add_argument(
        "--token",
        default=os.environ.get("MAPILLARY_ACCESS_TOKEN"),
        help="Mapillary APIアクセストークン (環境変数 MAPILLARY_ACCESS_TOKEN でも可)",
    )
    parser.add_argument(
        "--no-convert",
        action="store_true",
        help="360度画像の透視投影変換をスキップする",
    )
    parser.add_argument(
        "--fov", type=float, default=90, help="透視投影の水平視野角(度) (デフォルト: 90)"
    )
    parser.add_argument(
        "--yaw", type=float, default=0, help="透視投影のyaw(水平回転)角(度) (デフォルト: 0)"
    )
    parser.add_argument(
        "--pitch", type=float, default=0, help="透視投影のpitch(仰俯)角(度、上が正) (デフォルト: 0)"
    )
    args = parser.parse_args()

    if not args.token:
        print("エラー: Mapillary APIトークンが必要です。", file=sys.stderr)
        print("  --token オプションか MAPILLARY_ACCESS_TOKEN 環境変数を設定してください。", file=sys.stderr)
        sys.exit(1)

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    n_tiles = round(args.radius * 2 / 50)
    print(f"緯度: {args.lat}, 経度: {args.lon}", file=sys.stderr)
    print(f"検索範囲: 中心から±{args.radius}m ({n_tiles}×{n_tiles}タイルに分割して取得)", file=sys.stderr)

    print("画像一覧を取得中...", file=sys.stderr)
    images = fetch_image_list(args.lat, args.lon, args.token, half_size_m=args.radius)
    print(f"合計 {len(images)} 件見つかりました", file=sys.stderr)

    if not images:
        print("該当する画像が見つかりませんでした。", file=sys.stderr)
        sys.exit(0)

    selected = random.sample(images, min(args.count, len(images)))
    print(f"{len(selected)} 件をランダム選択してダウンロードします", file=sys.stderr)

    for i, img in enumerate(selected, 1):
        img_id = img["id"]
        is_pano = img.get("is_pano", False)
        url = img.get("thumb_2048_url")

        if not url:
            print(f"  [{i}] {img_id}: URLが取得できませんでした。スキップします。", file=sys.stderr)
            continue

        ext = "jpg"
        raw_path = out_dir / f"{img_id}_raw.{ext}"
        print(f"  [{i}/{len(selected)}] {img_id} ({'360度' if is_pano else '通常'}) ダウンロード中...", file=sys.stderr)

        try:
            download_image(url, raw_path, args.token)
        except requests.HTTPError as e:
            print(f"  エラー: ダウンロード失敗 HTTPエラー {e.response.status_code}: {e}", file=sys.stderr)
            continue
        except requests.RequestException as e:
            print(f"  エラー: ダウンロード失敗: {e}", file=sys.stderr)
            continue

        if is_pano and not args.no_convert:
            out_path = out_dir / f"{img_id}_perspective.{ext}"
            print(f"    360度→透視投影に変換中... -> {out_path.name}", file=sys.stderr)
            try:
                equirectangular_to_perspective(
                    raw_path, out_path, fov_deg=args.fov, yaw_deg=args.yaw, pitch_deg=args.pitch
                )
            except Exception as e:
                print(f"  エラー: 変換失敗: {e}", file=sys.stderr)
        else:
            final_path = out_dir / f"{img_id}.{ext}"
            raw_path.rename(final_path)
            raw_path = final_path

        print(f"    保存: {raw_path}", file=sys.stderr)

    print("完了", file=sys.stderr)


if __name__ == "__main__":
    main()
