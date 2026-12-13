import hashlib
import json
import mimetypes
import os
import re
import zipfile
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

SITE_URL = "https://yeshiva-zucher.chatfree.app/"
UPDATE_FILE_NAME = "ישיבע זוכר עדכון.zip"
DATE_RE = re.compile(r"\b20\d{2}-\d{2}-\d{2}\b")
MAX_POSTS = 1000
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

def app_home():
    root = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    path = Path(root) / "YeshivaZucher"
    path.mkdir(parents=True, exist_ok=True)
    (path / "images").mkdir(exist_ok=True)
    return path

HOME = app_home()
IMAGES = HOME / "images"
POSTS_FILE = HOME / "posts.json"
SYNC_FILE = HOME / "sync-info.txt"
SESSION = requests.Session()
SESSION.headers.update(HEADERS)

def clean_text(value):
    lines = []
    for line in str(value or "").replace("\xa0", " ").splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        if not line or DATE_RE.fullmatch(line):
            continue
        if line not in lines:
            lines.append(line)
    return "\n".join(lines).strip()

def absolute_url(value, base):
    if not value:
        return ""
    value = value.strip()
    if value.startswith("//"):
        value = "https:" + value
    return urljoin(base, value)

def image_urls(container, base):
    found = []
    for tag in container.find_all("img"):
        candidates = [
            tag.get("data-src"), tag.get("data-original"),
            tag.get("data-lazy-src"), tag.get("src")
        ]
        srcset = tag.get("srcset") or tag.get("data-srcset")
        if srcset:
            candidates.append(srcset.split(",")[-1].strip().split(" ")[0])
        for candidate in candidates:
            url = absolute_url(candidate, base)
            if url and url not in found and not url.startswith("data:"):
                found.append(url)

    for tag in container.find_all("a", href=True):
        url = absolute_url(tag.get("href"), base)
        if "your-objectstorage.com/chatfree-yeshiva-zucher/" in url.lower() and url not in found:
            found.append(url)

    for tag in container.find_all(style=True):
        match = re.search(r"background-image\s*:\s*url\(['\"]?(.*?)['\"]?\)", tag.get("style", ""), re.I)
        if match:
            url = absolute_url(match.group(1), base)
            if url and url not in found:
                found.append(url)
    return found[:8]

def discover_cards(soup, page_url):
    cards = []
    date_nodes = soup.find_all(string=DATE_RE)
    for date_node in date_nodes:
        date_match = DATE_RE.search(str(date_node))
        if not date_match:
            continue
        date_value = date_match.group(0)
        current = date_node.parent
        options = []
        for _ in range(9):
            if current is None:
                break
            raw = current.get_text("\n", strip=True)
            text_value = clean_text(raw)
            dates = DATE_RE.findall(current.get_text(" ", strip=True))
            if len(dates) == 1 and len(text_value) >= 12:
                imgs = image_urls(current, page_url)
                options.append((0 if imgs else 1, len(text_value), text_value, imgs))
            current = current.parent
        if not options:
            continue
        options.sort(key=lambda item: (item[0], item[1]))
        _, _, post_text, imgs = options[0]
        if not post_text and not imgs:
            continue
        cards.append({"date": date_value, "text": post_text, "image_urls": imgs})

    unique = {}
    for post in cards:
        key = (post["date"], post["text"])
        if key not in unique:
            unique[key] = post
        else:
            unique[key]["image_urls"] = list(dict.fromkeys(
                unique[key]["image_urls"] + post["image_urls"]
            ))
    return list(unique.values())

def next_page_url(soup, current_url):
    for a in soup.find_all("a", href=True):
        rel = a.get("rel") or []
        label = " ".join([
            str(a.get("aria-label") or ""), str(a.get_text(" ", strip=True))
        ]).lower()
        classes = " ".join(a.get("class") or []).lower()
        if "next" in rel or "next" in classes or any(
            word in label for word in ["הבא", "ישן יותר", "older posts", "next page"]
        ):
            return absolute_url(a["href"], current_url)
    return ""

def fetch_site_posts():
    collected = []
    visited = set()
    page_url = SITE_URL
    for _ in range(8):
        if not page_url or page_url in visited:
            break
        visited.add(page_url)
        response = SESSION.get(page_url, timeout=35)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        collected.extend(discover_cards(soup, page_url))
        page_url = next_page_url(soup, page_url)

    merged = {}
    for item in collected:
        key = (item["date"], item["text"])
        if key not in merged:
            merged[key] = item
        else:
            merged[key]["image_urls"] = list(dict.fromkeys(
                merged[key]["image_urls"] + item["image_urls"]
            ))
    result = list(merged.values())
    if not result:
        raise RuntimeError(
            "לא הצלחתי לזהות פרסומים באתר. לא יצרתי קובץ עדכון ריק. "
            "ייתכן שמבנה האתר השתנה ויש להתאים את תוכנת האיסוף."
        )
    return result

def download_image(url):
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
    try:
        response = SESSION.get(url, timeout=45)
        response.raise_for_status()
        content_type = response.headers.get("Content-Type", "").split(";")[0].lower()
        if not content_type.startswith("image/"):
            return ""
        ext = mimetypes.guess_extension(content_type)
        if ext == ".jpe":
            ext = ".jpg"
        if ext not in [".jpg", ".jpeg", ".png", ".webp", ".gif"]:
            ext = ".jpg"
        name = digest[:24] + ext
        destination = IMAGES / name
        if not destination.exists():
            destination.write_bytes(response.content)
        return name
    except Exception as exc:
        print("  לא הצלחתי להוריד תמונה:", exc)
        return ""

def make_post_id(post):
    raw = post["date"] + "\n" + post["text"] + "\n" + "|".join(post["image_urls"])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]

def load_existing():
    if not POSTS_FILE.exists():
        return {}
    try:
        data = json.loads(POSTS_FILE.read_text(encoding="utf-8"))
        return {p["id"]: p for p in data.get("posts", []) if p.get("id")}
    except Exception:
        return {}

def update_archive():
    print("בודק פרסומים באתר...")
    raw_posts = fetch_site_posts()
    existing = load_existing()
    new_count = 0
    for raw in raw_posts:
        post_id = make_post_id(raw)
        saved_images = []
        for url in raw["image_urls"]:
            name = download_image(url)
            if name and name not in saved_images:
                saved_images.append(name)

        if post_id in existing:
            # Refresh image names if a previous download had temporarily failed.
            existing[post_id]["images"] = list(dict.fromkeys(
                existing[post_id].get("images", []) + saved_images
            ))
            continue

        existing[post_id] = {
            "id": post_id,
            "date": raw["date"],
            "text": raw["text"],
            "images": saved_images
        }
        new_count += 1

    posts = list(existing.values())
    posts.sort(key=lambda p: (p.get("date", ""), p.get("id", "")), reverse=True)
    posts = posts[:MAX_POSTS]
    now = datetime.now().astimezone().strftime("%d/%m/%Y %H:%M")
    payload = {"title": "ישיבע זוכר", "updatedAt": now, "posts": posts}
    temp = POSTS_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temp.replace(POSTS_FILE)
    SYNC_FILE.write_text(now, encoding="utf-8")
    print(f"נשמרו {len(posts)} פרסומים; נוספו {new_count} חדשים.")
    return payload, now

def desktop_folder():
    home = Path.home()
    candidates = [
        home / "Desktop",
        home / "OneDrive" / "Desktop",
        home / "שולחן העבודה",
    ]
    for folder in candidates:
        if folder.is_dir():
            return folder
    folder = home / "Desktop"
    folder.mkdir(parents=True, exist_ok=True)
    return folder

def create_update_file(payload, updated_at):
    output = desktop_folder() / UPDATE_FILE_NAME
    staging = output.with_suffix(".zip.tmp")
    image_names = set()
    for post in payload.get("posts", []):
        for name in post.get("images", []):
            if isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9._-]{1,160}", name):
                image_names.add(name)

    readme = (
        "ישיבע זוכר — קובץ עדכון\r\n"
        f"עודכן במחשב: {updated_at}\r\n\r\n"
        "העתק את הקובץ הזה לטלפון באמצעות כבל USB רגיל.\r\n"
        "באפליקציית ישיבע זוכר לחץ על 'ייבוא עדכון' ובחר את הקובץ הזה.\r\n"
        "אין צורך להפעיל ניפוי שגיאות USB.\r\n"
    )
    with zipfile.ZipFile(staging, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        archive.write(POSTS_FILE, "posts.json")
        archive.write(SYNC_FILE, "sync-info.txt")
        archive.writestr("הוראות.txt", readme)
        added = 0
        for name in sorted(image_names):
            image = IMAGES / name
            if image.is_file():
                archive.write(image, "images/" + name)
                added += 1
    staging.replace(output)
    size_mb = output.stat().st_size / (1024 * 1024)
    print("")
    print("קובץ העדכון מוכן בהצלחה!")
    print("שם הקובץ:", UPDATE_FILE_NAME)
    print("מיקום:", output)
    print(f"פרסומים: {len(payload.get('posts', []))} | תמונות: {added} | גודל: {size_mb:.1f} MB")
    return output

def main():
    print("=" * 60)
    print("              ישיבע זוכר — יצירת קובץ עדכון")
    print("=" * 60)
    print("המחשב מוריד את הפרסומים והתמונות מהאתר ומכין קובץ ZIP מסודר.")
    print("הטלפון אינו צריך חיבור לאינטרנט או ניפוי שגיאות USB.\n")
    payload, updated_at = update_archive()
    output = create_update_file(payload, updated_at)
    print("")
    print("השלב הבא:")
    print("1. חבר את הטלפון למחשב בכבל USB ובחר בטלפון 'העברת קבצים'.")
    print("2. העתק את הקובץ משולחן העבודה לתיקיית Download בטלפון.")
    print("3. פתח את אפליקציית ישיבע זוכר ולחץ על 'ייבוא עדכון'.")
    print("4. בחר את הקובץ 'ישיבע זוכר עדכון.zip'.")
    print("")
    print("הקובץ נשאר שמור במחשב. אפשר למחוק קובץ קודם לאחר שהחדש נוצר.")
    return output

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("")
        print("לא הצלחתי ליצור את קובץ העדכון:")
        print(exc)
        print("")
    input("לחץ Enter לסגירה...")
