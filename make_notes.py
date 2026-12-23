#!/usr/bin/env python3
"""Release の説明文を作る：投稿日・タイトル・説明文・タグを一覧化する。"""
import json, os, sys

items = json.load(open(sys.argv[1]))
print("## このバッチの投稿予定\n")
print("YouTube Studio で各動画を「予約投稿」に設定してください。\n")
print("| 公開日 | ファイル | タイトル |\n|---|---|---|")
for it in items:
    print(f"| {it.get('publish_date', '')} | {it['id']}.mp4 | {it['title']} |")
for it in items:
    meta_path = os.path.join("out", f"{it['id']}.json")
    meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {}
    print(f"\n---\n\n### {it.get('publish_date', '')} {it['id']}")
    print("**タイトル**\n```\n" + it["title"] + "\n```")
    print("**説明文**\n```\n" + meta.get("description", "") + "\n```")
    print("**タグ**\n```\n" + ", ".join(it["tags"]) + "\n```")
