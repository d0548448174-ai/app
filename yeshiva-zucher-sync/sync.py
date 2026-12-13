import hashlib
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

SITE_URL = "https://yeshiva-zucher.chatfree.app/"
PACKAGE = "com.bluejelly.yeshivazucher"
APK_URL = "https://github.com/d0548448174-ai/app/releases/latest/download/Yeshiva-Zucher.apk"
ADB_URL = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"
DATE_RE = re.compile(r"\b20\d{2}-\d{2}-\d{2}\b")
IMAGE_HOST = "your-objectstorage.com"
POLL_SECONDS = 15
REFRESH_SECONDS = 10 * 60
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
            # use the largest advertised image
            candidates.append(srcset.split(",")[-1].strip().split(" ")[0])
        for candidate in candidates:
            url = absolute_url(candidate, base)
            if url and url not in found and not url.startswith("data:"):
                found.append(url)
    for tag in container.find_all("a", href=True):
        url = absolute_url(tag.get("href"), base)
        low = url.lower()
        if IMAGE_HOST in low and "video" not in low and url not in found:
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
            text = clean_text(current.get_text("\n", strip=True))
            dates = DATE_RE.findall(current.get_text(" ", strip=True))
            if len(dates) == 1 and len(text) >= 12:
                imgs = image_urls(current, page_url)
                options.append((0 if imgs else 1, len(text), current, text, imgs))
            current = current.parent
        if not options:
            continue
        # Choose the smallest element that still contains the complete dated post.
        options.sort(key=lambda item: (item[0], item[1]))
        _, _, element, raw_text, imgs = options[0]
        cleaned_lines = []
        for line in raw_text.splitlines():
            line = line.strip()
            if not line or DATE_RE.fullmatch(line):
                continue
            cleaned_lines.append(line)
        post_text = "\n".join(cleaned_lines).strip()
        if not post_text and not imgs:
            continue
        cards.append({
            "date": date_value,
            "text": post_text,
            "image_urls": imgs,
        })

    unique = {}
    for post in cards:
        key = (post["date"], post["text"], tuple(post["image_urls"]))
        unique[key] = post
    return list(unique.values())

def next_page_url(soup, current_url):
    for a in soup.find_all("a", href=True):
        rel = a.get("rel") or []
        label = " ".join([str(a.get("aria-label") or ""), str(a.get_text(" ", strip=True))]).lower()
        classes = " ".join(a.get("class") or []).lower()
        if "next" in rel or "next" in classes or any(word in label for word in ["הבא", "ישן יותר", "older posts", "next page"]):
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
        page_posts = discover_cards(soup, page_url)
        collected.extend(page_posts)
        next_url = next_page_url(soup, page_url)
        page_url = next_url
        if not page_url:
            break

    # De-duplicate by date and text; keep image links from either copy.
    merged = {}
    for item in collected:
        key = (item["date"], item["text"])
        if key not in merged:
            merged[key] = item
        else:
            merged[key]["image_urls"] = list(dict.fromkeys(merged[key]["image_urls"] + item["image_urls"]))
    result = list(merged.values())
    if not result:
        raise RuntimeError(
            "לא הצלחתי לזהות את הפרסומים באתר. לא שיניתי את המידע שכבר שמור במחשב. "
            "ייתכן שמבנה האתר השתנה או שהתוכן נטען בדרך אחרת."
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
        ext = mimetypes.guess_extension(content_type) or ".jpg"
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
    print("\nבודק פרסומים באתר...")
    raw_posts = fetch_site_posts()
    existing = load_existing()
    new_count = 0
    for raw in raw_posts:
        post_id = make_post_id(raw)
        if post_id in existing:
            continue
        saved_images = []
        for url in raw["image_urls"]:
            name = download_image(url)
            if name and name not in saved_images:
                saved_images.append(name)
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
    return new_count

def find_adb():
    on_path = shutil.which("adb")
    if on_path:
        return on_path
    tools_dir = HOME / "platform-tools"
    adb = tools_dir / "adb.exe"
    if adb.exists():
        return str(adb)
    print("מוריד כלי USB רשמי של Android (פעם אחת בלבד)...")
    archive = HOME / "platform-tools.zip"
    response = SESSION.get(ADB_URL, timeout=120)
    response.raise_for_status()
    archive.write_bytes(response.content)
    with zipfile.ZipFile(archive, "r") as zf:
        zf.extractall(HOME)
    try:
        archive.unlink()
    except OSError:
        pass
    if not adb.exists():
        raise RuntimeError("לא נמצא adb.exe לאחר חילוץ כלי Android.")
    return str(adb)

def adb_run(adb, serial, *args, check=True):
    command = [adb]
    if serial:
        command += ["-s", serial]
    command += list(args)
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or "פקודת ADB נכשלה").strip())
    return result

def connected_devices(adb):
    result = subprocess.run([adb, "devices"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    devices, unauthorized = [], []
    for line in result.stdout.splitlines()[1:]:
        parts = line.strip().split()
        if len(parts) >= 2:
            if parts[1] == "device":
                devices.append(parts[0])
            elif parts[1] == "unauthorized":
                unauthorized.append(parts[0])
    return devices, unauthorized

def ensure_app_installed(adb, serial):
    check = adb_run(adb, serial, "shell", "pm", "path", PACKAGE, check=False)
    if "package:" in (check.stdout or ""):
        return
    print("האפליקציה עדיין לא מותקנת. מוריד ומתקין אותה כעת...")
    apk = HOME / "Yeshiva-Zucher.apk"
    response = SESSION.get(APK_URL, timeout=120)
    response.raise_for_status()
    if len(response.content) < 100000:
        raise RuntimeError("קובץ ההתקנה שהתקבל קטן מדי. בדוק שהבנייה ב-GitHub הסתיימה.")
    apk.write_bytes(response.content)
    adb_run(adb, serial, "install", "-r", str(apk))
    print("האפליקציה הותקנה בהצלחה.")

def send_to_phone(adb, serial):
    ensure_app_installed(adb, serial)
    target = "/sdcard/Android/data/" + PACKAGE + "/files"
    adb_run(adb, serial, "shell", "mkdir", "-p", target + "/images")
    adb_run(adb, serial, "push", str(POSTS_FILE), target + "/posts.json")
    adb_run(adb, serial, "push", str(SYNC_FILE), target + "/sync-info.txt")
    if IMAGES.exists():
        adb_run(adb, serial, "push", str(IMAGES), target + "/images")
    adb_run(adb, serial, "shell", "monkey", "-p", PACKAGE, "1", check=False)
    print("העדכונים הועברו לטלפון.")

def main():
    print("=" * 54)
    print("       ישיבע זוכר — סנכרון אוטומטי דרך USB")
    print("=" * 54)
    print("השאר את החלון פתוח. התוכנה תזהה טלפון שיחובר בכבל USB.")
    print("בפעם הראשונה יש לאשר בטלפון את הודעת 'ניפוי שגיאות USB'.")
    print("כדי לצאת, סגור את החלון.\n")
    adb = find_adb()
    last_sync = 0
    last_serials = set()
    while True:
        try:
            devices, unauthorized = connected_devices(adb)
            if unauthorized:
                print("הטלפון זוהה, אך ממתין לאישור ניפוי USB במסך הטלפון.")
            current = set(devices)
            newly_connected = current - last_serials
            due = bool(current) and (time.time() - last_sync >= REFRESH_SECONDS)
            if current and (newly_connected or due):
                update_archive()
                for serial in devices:
                    print("מסנכרן למכשיר:", serial)
                    send_to_phone(adb, serial)
                last_sync = time.time()
            last_serials = current
            time.sleep(POLL_SECONDS)
        except KeyboardInterrupt:
            print("\nהסנכרון הופסק.")
            break
        except Exception as exc:
            print("\nשגיאה:", exc)
            print("אנסה שוב בבדיקת החיבור הבאה.\n")
            time.sleep(POLL_SECONDS)

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("\nלא ניתן להפעיל את תוכנת הסנכרון:", exc)
    input("\nלחץ Enter לסגירה...")
