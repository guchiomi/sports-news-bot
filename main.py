import json
import os
import re
from datetime import datetime, timedelta, timezone

import feedparser
import requests

JST = timezone(timedelta(hours=9))

# ノイズが気になるならここに追加（例：ゴシップ系ワード）
EXCLUDE_WORDS = [
    "彼女", "私服", "匂わせ", "炎上", "SNS", "オフショット", "熱愛", "不倫",
]

# 見出しを統一
SPORT_LABELS = {
    "mlb": "MLB",
    "pga": "PGA",
    "nba": "NBA",
    "soccer_europe": "欧州サッカー",
}

def load_json(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def normalize_title(s: str) -> str:
    s = s.lower()
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"[【】\[\]（）\(\)「」『』]", "", s)
    return s.strip()

def fetch_items(feed_urls: list[str]) -> list[dict]:
    items = []
    for url in feed_urls:
        feed = feedparser.parse(url)
        for e in feed.entries:
            title = e.get("title", "")
            link = e.get("link", "")
            summary = e.get("summary", "") or e.get("description", "")
            items.append({"title": title, "link": link, "summary": summary})
    return items

def is_excluded(text: str) -> bool:
    return any(w in text for w in EXCLUDE_WORDS)

def dedupe(items: list[dict]) -> list[dict]:
    seen_links = set()
    seen_titles = set()
    out = []
    for it in items:
        tnorm = normalize_title(it["title"])
        if it["link"] and it["link"] in seen_links:
            continue
        if tnorm in seen_titles:
            continue
        seen_links.add(it["link"])
        seen_titles.add(tnorm)
        out.append(it)
    return out

def pick_for_sport(all_items: list[dict], sport_players: list[str]) -> list[dict]:
    out = []
    for it in all_items:
        text = f'{it["title"]} {it["summary"]}'
        if is_excluded(text):
            continue
        if any(p in text for p in sport_players):
            out.append(it)
    return dedupe(out)

def format_message(label: str, items: list[dict], max_items: int = 8) -> str:
    today = datetime.now(JST).strftime("%Y-%m-%d")
    header = f""
    if not items:
        return header + "\n該当ニュースなし"
    lines = [header]
    for it in items[:max_items]:
        lines.append(f'• {it["title"]}\n  {it["link"]}')
    return "\n".join(lines)

def post_to_discord(content: str):
    url = os.environ["DISCORD_WEBHOOK_URL"]
    r = requests.post(url, json={"content": content}, timeout=20)
    r.raise_for_status()

def main():
    players_json = load_json("players.json")
    feeds_json = load_json("feeds.json")

    all_items = fetch_items(feeds_json["feeds"])

    # 競技ごとに抽出して4回投稿
    for sport_key in ["mlb", "pga", "nba", "soccer_europe"]:
        label = SPORT_LABELS.get(sport_key, sport_key)
        sport_players = players_json.get(sport_key, [])
        picked = pick_for_sport(all_items, sport_players)
        msg = format_message(label, picked, max_items=8)
        post_to_discord(msg)

if __name__ == "__main__":
    main()
