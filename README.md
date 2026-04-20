# Mapillary Image Fetcher

指定した緯度経度の周辺からMapillaryの画像をランダムにダウンロードするツールです。360度パノラマ画像は透視投影に自動変換します。

## ファイル構成

| ファイル | 説明 |
|---|---|
| `fetch_mapillary.py` | メインスクリプト。画像一覧の取得・ダウンロード・変換を行う |
| `pano_convert.py` | equirectangularパノラマ→透視投影の変換スクリプト。単体実行も可能 |

## 必要なもの

- Mapillary APIアクセストークン（[こちら](https://www.mapillary.com/dashboard/developers)で取得）

## セットアップ

### ローカル環境

```bash
pip install -r requirements.txt
export MAPILLARY_ACCESS_TOKEN="your_token_here"
```

### Docker

```bash
docker build -t mapillary-fetcher .
```

## 使い方

### 画像のダウンロード（fetch_mapillary.py）

```bash
python fetch_mapillary.py <緯度> <経度> [オプション]
```

**例: 東京駅周辺から5枚ダウンロード（デフォルト±250m）**

```bash
python fetch_mapillary.py 35.6812 139.7671 -n 5
```

**例: 半径100mに絞って10枚ダウンロード**

```bash
python fetch_mapillary.py 35.6812 139.7671 -n 10 -r 100
```

#### Docker

```bash
docker run --rm \
  --env-file .env \
  -v $(pwd)/images:/app/images \
  mapillary-fetcher 35.6812 139.7671 -n 5
```

#### オプション

| オプション | デフォルト | 説明 |
|---|---|---|
| `-n`, `--count` | `5` | ダウンロードする枚数 |
| `-r`, `--radius` | `250` | 中心からの検索半径（m、50の倍数推奨） |
| `-o`, `--output` | `images` | 出力ディレクトリ（存在しない場合は自動作成） |
| `--token` | 環境変数 `MAPILLARY_ACCESS_TOKEN` | APIアクセストークン |
| `--no-convert` | - | 360度画像の透視投影変換をスキップ |
| `--fov` | `90` | 透視投影の水平視野角（度） |
| `--yaw` | `0` | 水平回転角（度、右が正） |
| `--pitch` | `0` | 仰俯角（度、上が正） |

### パノラマ画像の変換単体実行（pano_convert.py）

ダウンロード済みのrawファイルに対してyaw/pitchを変えながら試行錯誤できます。

```bash
python pano_convert.py <入力画像> <出力画像> [オプション]
```

**例: 正面を切り出し**

```bash
python pano_convert.py images/koza/raw/XXX.jpg output.jpg
```

**例: 右90°・やや下向きで切り出し**

```bash
python pano_convert.py images/koza/raw/XXX.jpg output.jpg --yaw 90 --pitch -10 --fov 80
```

#### オプション

| オプション | デフォルト | 説明 |
|---|---|---|
| `--fov` | `90` | 水平視野角（度） |
| `--yaw` | `0` | 水平回転角（度、右が正） |
| `--pitch` | `0` | 仰俯角（度、上が正） |
| `--width` | `1024` | 出力幅（px） |
| `--height` | `768` | 出力高さ（px） |

## 出力ディレクトリ構造

```
images/
  {location}/
    {image_id}.jpg       通常画像、および360度パノラマの変換済み画像
    raw/
      {image_id}.jpg     360度パノラマの変換前原本
```

後処理ツールへは `{location}/` 直下を渡すことで、変換前のrawファイルを自動的に除外できます。
