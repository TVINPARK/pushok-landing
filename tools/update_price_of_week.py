#!/usr/bin/env python3
"""Обновляет блок «Цена недели» на сайте из публичных виджетов ВКонтакте.

Токен VK не нужен: скрипт читает публичный виджет сообщества (mode=2),
находит самый свежий пост «Цена недели», скачивает фотографии и сохраняет
данные в promo/price-of-week.js и WebP-файлы рядом с ним.

Если сообщество временно недоступно или свежий пост не найден, для города
сохраняются прежние данные из уже сгенерированного файла.
"""
from __future__ import annotations

import argparse
import html
import io
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    from PIL import Image, ImageOps
except ImportError:  # pragma: no cover
    print("Нужен Pillow: python -m pip install pillow", file=sys.stderr)
    raise

MSK = ZoneInfo("Europe/Moscow")
STORE_TZ = ZoneInfo("Asia/Yekaterinburg")
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

CITIES = [
    {
        "key": "yuryuzan",
        "name": "Юрюзань",
        "gid": 152582736,
        "community": "https://vk.com/zoopyshok",
        "communityLabel": "vk.com/zoopyshok",
    },
    {
        "key": "satka",
        "name": "Сатка",
        "gid": 220265950,
        "community": "https://vk.com/pyshoksatka",
        "communityLabel": "vk.com/pyshoksatka",
    },
    {
        "key": "ust-katav",
        "name": "Усть-Катав",
        "gid": 219172333,
        "community": "https://vk.com/zoopyshokuk",
        "communityLabel": "vk.com/zoopyshokuk",
    },
]

MONTHS_GEN = [
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
]
MONTHS_NUM = {
    "января": 1, "январь": 1, "янв": 1,
    "февраля": 2, "февраль": 2, "фев": 2,
    "марта": 3, "март": 3, "мар": 3,
    "апреля": 4, "апрель": 4, "апр": 4,
    "мая": 5, "май": 5,
    "июня": 6, "июнь": 6, "июн": 6,
    "июля": 7, "июль": 7, "июл": 7,
    "августа": 8, "август": 8, "авг": 8,
    "сентября": 9, "сентябрь": 9, "сен": 9, "сент": 9,
    "октября": 10, "октябрь": 10, "окт": 10,
    "ноября": 11, "ноябрь": 11, "ноя": 11,
    "декабря": 12, "декабрь": 12, "дек": 12,
}

EXCERPT_FALLBACK = "Выгодные предложения для ваших питомцев уже в магазине."
TSENA_RE = re.compile(r"цен\w*\s*недел", re.I)
BAD_LINE_RE = re.compile(
    r"(адрес|жд[её]м вас|работаем|открыт[ыа]|телефон|звоните|вопросы|"
    r"ежедневно|с\s*10(?::00)?\s*до\s*20|по адресу|карнавал|ольга|"
    r"пролетарск|зайцев|кирилычев|доб\.|бургер|торц|вход|здание|\d{3})",
    re.I,
)


def fetch(url: str, *, retries: int = 4, timeout: int = 30, headers: dict | None = None) -> bytes:
    last_error: Exception | None = None
    req_headers = {
        "User-Agent": UA,
        "Accept-Language": "ru-RU,ru;q=0.9",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    if headers:
        req_headers.update(headers)
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=req_headers)
            with urllib.request.urlopen(req, timeout=timeout) as response:
                return response.read()
        except Exception as exc:  # noqa: BLE001 - сеть бывает нестабильной
            last_error = exc
            if attempt < retries - 1:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"не удалось загрузить {url}: {last_error}")


def decode_vk(data: bytes) -> str:
    for encoding in ("cp1251", "utf-8"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("cp1251", "replace")


def strip_tags(fragment: str) -> str:
    fragment = re.sub(r"<button\b.*?</button>", " ", fragment, flags=re.S)
    fragment = re.sub(r'<img\b[^>]*class="emoji"[^>]*>', " ", fragment)
    fragment = re.sub(r"<br\s*/?>", "\n", fragment)
    fragment = re.sub(r"<[^>]+>", " ", fragment)
    return html.unescape(fragment)


def parse_posts(page: str) -> list[dict]:
    posts: list[dict] = []
    chunks = re.split(r'<div class="wcommunity_post">', page)[1:]
    for chunk in chunks:
        chunk = chunk.split('<div class="wcommunity_post">', 1)[0]
        id_match = re.search(r'href="/wall(-?\d+_\d+)"', chunk[:1200])
        if not id_match:
            id_match = re.search(r'id="wpt(-?\d+_\d+)"', chunk[:2000])
        if not id_match:
            continue
        post_id = id_match.group(1)
        date_match = re.search(r'class="wcommunity_post_date"[^>]*>([^<]+)<', chunk)
        date_text = html.unescape(date_match.group(1)).strip() if date_match else ""
        text_match = re.search(r'<div class="wall_post_text"[^>]*>(.*?)</div>', chunk, re.S)
        raw_text = text_match.group(1) if text_match else ""
        text = strip_tags(raw_text)
        photos: list[dict] = []
        seen: set[str] = set()
        for tag in re.findall(r"<a\b[^>]*>", chunk):
            if "showPhoto" not in tag or "background-image" not in tag:
                continue
            photo_id_match = re.search(r"showPhoto\('(-\d+_\d+)'", tag)
            url_match = re.search(r"background-image:\s*url\(([^)]+)\)", tag)
            if not photo_id_match or not url_match:
                continue
            photo_id = photo_id_match.group(1)
            if photo_id in seen:
                continue
            seen.add(photo_id)
            url = html.unescape(url_match.group(1)).strip("'\"")
            size_match = re.search(r"size=(\d+)x(\d+)", url)
            width, height = (
                (int(size_match.group(1)), int(size_match.group(2))) if size_match else (0, 0)
            )
            photos.append({"id": photo_id, "url": url, "width": width, "height": height})
        posts.append(
            {
                "id": post_id,
                "date_text": date_text,
                "text": text,
                "photos": photos,
                "pinned": "запись закреплена" in chunk[:1500],
            }
        )
    return posts


def parse_vk_date(text: str, now: datetime | None = None) -> datetime | None:
    now = now or datetime.now(MSK)
    normalized = " ".join(text.lower().replace("ё", "е").split())
    rel = re.match(r"(сегодня|вчера)\s+в\s+(\d{1,2}):(\d{2})", normalized)
    if rel:
        day = now.date() - timedelta(days=1 if rel.group(1) == "вчера" else 0)
        return datetime(day.year, day.month, day.day, int(rel.group(2)), int(rel.group(3)), tzinfo=MSK)
    absolute = re.match(
        r"(\d{1,2})\s+([а-я]+)\s*(\d{4})?\s*(?:в\s*)?(\d{1,2}):(\d{2})", normalized
    )
    if absolute:
        month = MONTHS_NUM.get(absolute.group(2))
        if not month:
            return None
        year = int(absolute.group(3)) if absolute.group(3) else now.year
        try:
            return datetime(
                year, month, int(absolute.group(1)),
                int(absolute.group(4)), int(absolute.group(5)), tzinfo=MSK,
            )
        except ValueError:
            return None
    return None


def format_date(moment: datetime) -> str:
    return f"{moment.day} {MONTHS_GEN[moment.month - 1]}"


def make_excerpt(text: str) -> str:
    cleaned = text.replace("\r", "")
    cleaned = re.sub(r"#\w+", " ", cleaned)
    cleaned = re.sub(r"[^\w\s.,!?;:()«»\"'—–\-%№/+]", " ", cleaned, flags=re.UNICODE)
    candidates: list[str] = []
    for line in cleaned.split("\n"):
        line = re.sub(r"\s+", " ", line).strip(" -–—•·")
        if len(line) < 12:
            continue
        if BAD_LINE_RE.search(line):
            continue
        if TSENA_RE.search(line) and len(line) < 45:
            continue
        candidates.append(line)
    excerpt = " ".join(candidates).strip()
    if not excerpt:
        return EXCERPT_FALLBACK
    if len(excerpt) > 120:
        cut = excerpt[:117].rsplit(" ", 1)[0].rstrip(" ,;:—-")
        excerpt = cut + "…"
    return excerpt


def save_webp(source: bytes, destination: Path) -> None:
    image = Image.open(io.BytesIO(source))
    image = ImageOps.exif_transpose(image).convert("RGB")
    if max(image.size) > 1000:
        image.thumbnail((1000, 1000), Image.Resampling.LANCZOS)
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination, "WEBP", quality=84, method=6)


def build_city(city: dict, out_dir: Path, web_path: str) -> dict:
    url = (
        "https://vk.com/widget_community.php"
        f"?app=0&width=700&_ver=1&gid={city['gid']}&mode=2&height=1200"
    )
    page = decode_vk(fetch(url))
    posts = parse_posts(page)
    if not posts:
        raise RuntimeError("виджет не содержит постов (изменилась разметка?)")

    matches: list[tuple[datetime, dict]] = []
    for post in posts:
        if not TSENA_RE.search(post["text"]):
            continue
        moment = parse_vk_date(post["date_text"])
        if moment is None:
            continue
        matches.append((moment, post))
    if not matches:
        raise RuntimeError("среди последних постов нет «Цены недели»")

    moment, post = max(matches, key=lambda pair: pair[0])
    numeric_id = post["id"].rsplit("_", 1)[-1]
    try:
        published_local = moment.astimezone(STORE_TZ)
    except Exception:  # noqa: BLE001
        published_local = moment

    large_photos = [p for p in post["photos"] if max(p["width"], p["height"]) >= 300][:3]
    if not large_photos:
        large_photos = post["photos"][:3]

    images: list[str] = []
    saved_sizes: list[tuple[int, int]] = []
    for index, photo in enumerate(large_photos, start=1):
        filename = f"{city['key']}-{numeric_id}-{index}.webp"
        destination = out_dir / filename
        try:
            if not (destination.exists() and destination.stat().st_size > 2000):
                data = fetch(photo["url"], headers={"Referer": "https://vk.com/"})
                save_webp(data, destination)
            with Image.open(destination) as preview:
                saved_sizes.append(preview.size)
            images.append(f"{web_path.strip('/')}/{filename}")
        except Exception as exc:  # noqa: BLE001
            print(f"  ! {city['key']}: фото {index} не загружено: {exc}", file=sys.stderr)

    count = len(images)
    if count >= 3:
        layout = "strip"
    elif count == 2:
        layout = "pair" if all(w > h for w, h in saved_sizes) else "pair-portrait"
    elif count == 1:
        layout = "single"
    else:
        layout = "none"

    return {
        "name": city["name"],
        "postId": post["id"],
        "url": f"https://vk.com/wall{post['id']}",
        "community": city["community"],
        "communityLabel": city["communityLabel"],
        "publishedAt": published_local.isoformat(timespec="seconds"),
        "dateLabel": format_date(published_local),
        "excerpt": make_excerpt(post["text"]),
        "images": images,
        "layout": layout,
    }


def read_existing(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        raw = path.read_text(encoding="utf-8")
        match = re.search(r"window\.PUSHOK_PROMO\s*=\s*(\{.*\})\s*;?\s*$", raw, re.S)
        if not match:
            return {}
        data = json.loads(match.group(1))
        return data.get("cities", {}) if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def write_if_changed(path: Path, content: str) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text(encoding="utf-8") == content:
        return False
    path.write_text(content, encoding="utf-8", newline="\n")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="dist/promo", help="папка для картинок и price-of-week.js")
    parser.add_argument("--web-path", default="promo", help="путь к папке на сайте")
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    js_path = out_dir / "price-of-week.js"
    previous = read_existing(js_path)
    cities_out: dict[str, dict] = {}

    for city in CITIES:
        print(f"· {city['name']} ({city['communityLabel']})")
        try:
            entry = build_city(city, out_dir, args.web_path)
            cities_out[city["key"]] = entry
            print(
                f"  обновлено: {entry['postId']} от {entry['dateLabel']}, "
                f"фото: {len(entry['images'])}, «{entry['excerpt'][:70]}»"
            )
        except Exception as exc:  # noqa: BLE001
            if city["key"] in previous:
                cities_out[city["key"]] = previous[city["key"]]
                print(f"  ! {exc}; оставляю прежние данные", file=sys.stderr)
            else:
                print(f"  ! {exc}; данных для города пока нет", file=sys.stderr)

    payload = {
        "cities": cities_out,
    }
    js = (
        "/* Автоматически обновляется из сообществ ВКонтакте. "
        "Не редактируйте вручную: tools/update_price_of_week.py */\n"
        "window.PUSHOK_PROMO = "
        + json.dumps(payload, ensure_ascii=False, indent=2)
        + ";\n"
    )
    changed = write_if_changed(js_path, js)

    keep = {
        Path(image).name
        for entry in cities_out.values()
        for image in entry.get("images", [])
    }
    removed = 0
    for old in out_dir.glob("*.webp"):
        if old.name not in keep:
            old.unlink()
            removed += 1

    print(
        f"Готово: {js_path} ({'обновлён' if changed else 'без изменений'}), "
        f"удалено старых фото: {removed}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
