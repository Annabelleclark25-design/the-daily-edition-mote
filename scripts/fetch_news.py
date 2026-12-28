#!/usr/bin/env python3
"""Collect an attributed daily news digest from public RSS feeds."""
import json, re, sys
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import feedparser

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "news.json"
TZ = ZoneInfo("America/Chicago")
NOW = datetime.now(timezone.utc)

FEEDS = [
    ("World", "BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("World", "NPR", "https://feeds.npr.org/1004/rss.xml"),
    ("World", "The Guardian", "https://www.theguardian.com/world/rss"),
    ("Science", "Nature", "https://www.nature.com/subjects/science.rss"),
    ("Science", "NPR", "https://feeds.npr.org/1007/rss.xml"),
    ("Medicine", "NPR", "https://feeds.npr.org/1128/rss.xml"),
    ("Medicine", "NIH", "https://www.nih.gov/news-events/news-releases/rss.xml"),
    ("Space", "NASA", "https://www.nasa.gov/rss/dyn/breaking_news.rss"),
    ("Space", "NASA JPL", "https://www.jpl.nasa.gov/feeds/news/"),
    ("Texas", "The Texas Tribune", "https://www.texastribune.org/feeds/articles/"),
    ("Streaming", "Variety", "https://variety.com/feed/"),
]

def clean(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", value).strip()

def published(entry):
    for key in ("published", "updated"):
        raw = entry.get(key)
        if raw:
            try:
                dt = parsedate_to_datetime(raw)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.astimezone(timezone.utc)
            except Exception:
                pass
    return NOW

def main():
    local = datetime.now(TZ)
    if "--force" not in sys.argv and local.hour != 6:
        print(f"Not the 6 AM Central run ({local:%H:%M}); skipping.")
        return

    items, seen = [], set()
    for category, source, url in FEEDS:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries:
                link = entry.get("link", "").strip()
                title = clean(entry.get("title", ""))
                if not link or not title or link in seen:
                    continue
                dt = published(entry)
                if NOW - dt > timedelta(hours=48) or dt > NOW + timedelta(hours=2):
                    continue
                summary = clean(entry.get("summary", "") or entry.get("description", ""))
                if len(summary) > 420:
                    summary = summary[:417].rsplit(" ", 1)[0] + "…"
                seen.add(link)
                items.append({
                    "category": category, "title": title,
                    "summary": summary or "Open the original report for details.",
                    "source": source, "url": link, "published": dt.isoformat()
                })
        except Exception as exc:
            print(f"Could not read {source} ({url}): {exc}")

    items.sort(key=lambda x: x["published"], reverse=True)
    limits = {"World": 4, "Science": 3, "Medicine": 3, "Space": 2, "Texas": 2, "Streaming": 2}
    selected, counts = [], {key: 0 for key in limits}
    for item in items:
        cat = item["category"]
        if counts[cat] < limits[cat]:
            selected.append(item)
            counts[cat] += 1
    if len(selected) < 12:
        selected_urls = {x["url"] for x in selected}
        for item in items:
            if item["url"] not in selected_urls:
                selected.append(item)
                selected_urls.add(item["url"])
                if len(selected) >= 18:
                    break

    payload = {
        "updated": datetime.now(TZ).isoformat(),
        "timezone": "America/Chicago",
        "count": min(len(selected), 18),
        "stories": selected[:18],
        "note": "Headlines and excerpts are supplied by publishers' public RSS feeds. Read the original reporting at each source."
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(payload['stories'])} stories to {OUT}")

if __name__ == "__main__":
    main()
