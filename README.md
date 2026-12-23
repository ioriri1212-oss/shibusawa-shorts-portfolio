# shibusawa-shorts-portfolio

渋沢栄一の言葉を題材にした YouTube Shorts（縦型 1080×1920・約25秒）を、台本 JSON から自動生成するパイプラインのポートフォリオ用公開版です。

> 本リポジトリは公開用に切り出したもので、運用データ（分析・戦略ドキュメント・未公開バッチ）は含みません。

## 概要

- 台本（JSON）を入力すると、音声合成・字幕・背景描画・動画エンコードまでを自動化
- GitHub Actions 上でレンダリングし、成果物を Releases に公開
- 投稿メタデータ（タイトル・説明文・タグ）を自動生成し、YouTube Studio での予約投稿を支援

## パイプライン

```text
台本JSON ──▶ 音声合成 (VOICEVOX) ──▶ フレーム描画 (Pillow) ──▶ 動画合成 (ffmpeg)
                                                              │
                              GitHub Actions (render.yml) ────┘
                                                              │
                                              Releases に MP4 + 投稿メモを公開
```

## 技術スタック

| 領域 | 使用技術 |
| --- | --- |
| 言語 | Python 3 |
| 画像・描画 | Pillow / NumPy |
| 音声合成 | VOICEVOX（差し替え可能な設計） |
| 動画合成 | ffmpeg |
| CI / 自動化 | GitHub Actions |
| 配信 | GitHub Releases → YouTube Shorts |

## 構成

```text
.
├── .github/workflows/render.yml   # レンダリング用ワークフロー
├── make_notes.py                  # Release 説明文（投稿メモ）生成
├── examples/quotes.sample.json    # 台本JSONのサンプル
└── .gitignore
```

## 使い方（概要）

1. `examples/quotes.sample.json` を参考に台本 JSON を用意する
2. GitHub Actions の `render-shorts` ワークフローを手動実行し、台本ファイルを指定する
3. 生成された MP4 と投稿メモが Releases に公開される
4. 投稿メモをもとに YouTube Studio で予約投稿を設定する

## 工夫した点

- **TTS の差し替え容易性**: 音声合成は関数単位で分離し、VOICEVOX 以外にも置き換え可能にした
- **再現性**: フォントやレンダリング環境を CI 上で固定し、ローカルと同一の成果物を生成
- **運用分離**: 台本・分析・運用ドキュメントは非公開リポジトリで管理し、公開版にはコードと設計のみを掲載

## ライセンス

本リポジトリのコードはポートフォリオ閲覧目的で公開しています。
