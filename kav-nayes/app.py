import asyncio
import html
import ipaddress
import os
import re
import secrets
import socket
import tempfile
import threading
import webbrowser
from pathlib import Path
from urllib.parse import urlparse

import edge_tts
import feedparser
import requests
from flask import Flask, jsonify, render_template_string, request, session

BASE_URL = "https://www.call2all.co.il/ym/api/"
SYSTEM_NUMBER = "073-358-4431"
MAX_AUDIO_BYTES = 45 * 1024 * 1024

app = Flask(__name__)
app.secret_key = secrets.token_bytes(32)
app.config["MAX_CONTENT_LENGTH"] = MAX_AUDIO_BYTES
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Strict"

# API keys are kept only in this process's memory. They are never written to
# a file, cookie, log, or GitHub.
SESSIONS = {}
LOCK = threading.Lock()


def state():
    sid = session.get("sid")
    if not sid:
        sid = secrets.token_urlsafe(32)
        session["sid"] = sid
    with LOCK:
        return SESSIONS.setdefault(sid, {"api_key": None})


def safe_yemot_path(value):
    path = (value or "").strip().replace("\\", "/")
    if not path.startswith("ivr2:") or ".." in path or "\x00" in path:
        raise ValueError("יש להזין נתיב שמתחיל ב־ivr2: וללא רצף ..")
    return path


def api_request(command, api_key, params=None, files=None, timeout=60):
    headers = {"Authorization": api_key}
    url = BASE_URL + command
    if files is None:
        response = requests.get(url, params=params or {}, headers=headers, timeout=timeout)
    else:
        response = requests.post(url, data=params or {}, files=files, headers=headers, timeout=timeout)
    response.raise_for_status()
    try:
        payload = response.json()
    except ValueError:
        raise RuntimeError("ימות המשיח החזירה תשובה שאינה בפורמט JSON.")
    if payload.get("responseStatus") == "ERROR" or payload.get("success") is False:
        raise RuntimeError(payload.get("message") or "ימות המשיח דיווחה שהפעולה נכשלה.")
    return payload


def require_key():
    key = state().get("api_key")
    if not key:
        raise RuntimeError("תחילה יש להתחבר עם מפתח ה־API של ימות המשיח.")
    return key


def clean_html(value):
    value = re.sub(r"<[^>]*>", " ", value or "")
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()


def public_feed_url(url):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("יש להזין קישור RSS מלא שמתחיל ב־http:// או https://")
    host = parsed.hostname.lower()
    if host in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("לא ניתן לקרוא כתובת מקומית.")
    try:
        addresses = socket.getaddrinfo(host, None)
        for item in addresses:
            ip = ipaddress.ip_address(item[4][0])
            if not ip.is_global:
                raise ValueError("הקישור אינו מפנה לכתובת אינטרנט ציבורית.")
    except socket.gaierror:
        raise ValueError("לא ניתן למצוא את כתובת האתר.")
    return url


PAGE = r"""<!doctype html>
<html lang="he" dir="rtl">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>קו נייעס | מערכת ניהול</title>
<style>
:root{--bg:#f4f6fb;--card:#fff;--ink:#162033;--muted:#69758a;--line:#e5eaf2;--blue:#2457c5;--blue2:#eaf0ff;--green:#16764b;--red:#b42318}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font-family:Arial,"Segoe UI",sans-serif}
header{background:linear-gradient(120deg,#101d39,#1c3c70);color:white;padding:26px max(18px,calc((100% - 1100px)/2))}
header h1{margin:0 0 7px;font-size:28px}header p{margin:0;color:#d6e1f4}
main{max-width:1100px;margin:22px auto;padding:0 16px}
.top{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:18px}
.pill{background:white;border:1px solid var(--line);border-radius:14px;padding:12px 16px;flex:1;min-width:190px}
.pill small{display:block;color:var(--muted);margin-bottom:5px}.pill strong{font-size:18px}
.tabs{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px}
.tab{border:1px solid var(--line);background:white;border-radius:10px;padding:11px 15px;cursor:pointer;font-weight:700;color:#31415d}
.tab.active{background:var(--blue);border-color:var(--blue);color:white}
.panel{display:none}.panel.active{display:block}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px;margin-bottom:14px;box-shadow:0 4px 18px #1b2d4d08}
h2{font-size:20px;margin:0 0 8px}h3{font-size:16px;margin:0 0 10px}
p.help{color:var(--muted);line-height:1.55;margin:7px 0 14px}
label{font-weight:700;display:block;margin:13px 0 6px}
input,textarea,select{width:100%;border:1px solid #ccd5e3;border-radius:10px;padding:12px;font:inherit;background:white;color:var(--ink)}
textarea{min-height:150px;resize:vertical;line-height:1.55}
button{border:0;border-radius:10px;padding:11px 16px;background:var(--blue);color:white;font-weight:700;font:inherit;cursor:pointer}
button.secondary{background:var(--blue2);color:var(--blue)}button:disabled{opacity:.5;cursor:wait}
.row{display:flex;gap:10px;align-items:end;flex-wrap:wrap}.row>div{flex:1;min-width:210px}
.status{padding:12px 14px;border-radius:10px;background:#eef2f8;color:#33415c;margin:12px 0;white-space:pre-wrap}
.status.good{background:#e8f7ef;color:var(--green)}.status.bad{background:#fff0ee;color:var(--red)}
.item{border:1px solid var(--line);border-radius:12px;padding:13px;margin:9px 0;background:white}
.item strong{display:block;margin-bottom:6px}.item p{margin:5px 0;color:var(--muted);line-height:1.45}
.tree{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}.tree button{background:#edf2fb;color:#24416f}
.tree .file{background:#f6f7fa;color:#596274}
footer{text-align:center;color:var(--muted);padding:20px;font-size:13px}
.note{font-size:13px;color:var(--muted);line-height:1.5}
@media(max-width:600px){header h1{font-size:23px}.card{padding:15px}.tab{flex:1}}
</style></head>
<body>
<header><h1>📰 קו נייעס</h1><p>מערכת ניהול מקומית לקו הטלפוני 073-358-4431</p></header>
<main>
<div class="top">
 <div class="pill"><small>הקו שלך</small><strong>073-358-4431</strong></div>
 <div class="pill"><small>חיבור לימות המשיח</small><strong id="connText">לא מחובר</strong></div>
 <div class="pill"><small>אופן עבודה</small><strong>ניהול מהמחשב שלך</strong></div>
</div>
<div class="tabs">
 <button class="tab active" data-tab="connect">חיבור ושלוחות</button>
 <button class="tab" data-tab="rss">מבזקי RSS</button>
 <button class="tab" data-tab="voice">קריין והעלאה</button>
 <button class="tab" data-tab="manual">הקלטה מוכנה</button>
</div>
<section class="panel active" id="connect">
 <div class="card">
  <h2>חיבור מאובטח לימות המשיח</h2>
  <p class="help">הדבק כאן את מפתח ה־API הקבוע שיצרת בחשבון ימות המשיח. המפתח נשאר בזיכרון המחשב בלבד ונמחק כשסוגרים את התוכנה.</p>
  <label>מפתח API</label><input id="apiKey" type="password" autocomplete="off" placeholder="הדבק כאן את המפתח שקיבלת">
  <div class="row" style="margin-top:12px"><button onclick="connectYemot()">בדיקת חיבור</button><button class="secondary" onclick="disconnectYemot()">ניתוק ומחיקת המפתח מהזיכרון</button></div>
  <div id="connectStatus" class="status">עדיין לא בוצעה בדיקה.</div>
 </div>
 <div class="card">
  <h2>עיון בשלוחות הקיימות</h2>
  <p class="help">העיון אינו משנה דבר בקו. בחר תיקייה כדי לראות את תוכנה ולבחור יעד להעלאת קובץ.</p>
  <div class="row"><div><label>נתיב תיקייה</label><input id="folderPath" value="ivr2:/"></div><button onclick="loadTree()">הצג תיקייה</button></div>
  <div id="treeStatus" class="status">יש להתחבר תחילה.</div><div id="treeItems" class="tree"></div>
 </div>
</section>
<section class="panel" id="rss">
 <div class="card">
  <h2>קבלת מבזקים ממקורות RSS</h2>
  <p class="help">הזן קישור RSS של מקור חדשות שבחרת. המערכת תציג כותרות ותמצית, ואתה תוכל לבדוק ולערוך לפני פרסום. אין פרסום אוטומטי ללא אישור שלך.</p>
  <label>קישור RSS</label><input id="feedUrl" dir="ltr" placeholder="https://example.com/feed">
  <button style="margin-top:10px" onclick="loadFeed()">טען כותרות</button>
  <div id="feedStatus" class="status">טרם נטען מקור.</div><div id="feedItems"></div>
 </div>
</section>
<section class="panel" id="voice">
 <div class="card">
  <h2>יצירת מבזק בקול ממוחשב</h2>
  <p class="help">בחר ידיעה מהרשימה או כתוב טקסט משלך. בדוק את הנוסח, בחר קול, וקבע נתיב מדויק לשלוחה. הקובץ יעלה כ־WAV לאחר המרה בימות המשיח.</p>
  <label>כותרת המהדורה</label><input id="bulletinTitle" placeholder="מבזק חדשות">
  <label>הטקסט להקראה</label><textarea id="bulletinText" placeholder="כתוב כאן את הידיעה לאחר בדיקה ועריכה..."></textarea>
  <div class="row">
   <div><label>קול הקריין</label><select id="voiceSelect"><option value="he-IL-AvriNeural">עברי – קול גברי</option><option value="he-IL-HilaNeural">הילה – קול נשי</option></select></div>
   <div><label>נתיב קובץ מלא בימות המשיח</label><input id="ttsPath" dir="ltr" placeholder="ivr2:5/001.wav"></div>
  </div>
  <button style="margin-top:14px" onclick="publishTTS()">צור הקלטה והעלה לקו</button>
  <div id="voiceStatus" class="status">נדרש חיבור ומפתח API.</div>
 </div>
</section>
<section class="panel" id="manual">
 <div class="card">
  <h2>העלאת הקלטה מוכנה</h2>
  <p class="help">העלה קובץ MP3 או WAV שהקלטת בעצמך. אפשר לבקש מימות המשיח להמיר אותו ל־WAV המתאים להשמעה טלפונית.</p>
  <label>קובץ שמע</label><input id="audioFile" type="file" accept=".mp3,.wav,.ogg,.m4a">
  <div class="row"><div><label>נתיב קובץ מלא בימות המשיח</label><input id="audioPath" dir="ltr" placeholder="ivr2:5/002.wav"></div>
   <div><label>המרה ל־WAV</label><select id="convertAudio"><option value="1">כן, מומלץ</option><option value="0">לא</option></select></div></div>
  <button style="margin-top:14px" onclick="uploadAudio()">העלה הקלטה</button>
  <div id="uploadStatus" class="status">נדרש חיבור ומפתח API.</div>
 </div>
</section>
</main>
<footer>המפתח אינו נשלח ל־GitHub ואינו נשמר בקובץ. התוכנה פועלת מקומית במחשב זה.</footer>
<script>
const $ = id => document.getElementById(id);
document.querySelectorAll(".tab").forEach(b=>b.addEventListener("click",()=>{
 document.querySelectorAll(".tab").forEach(x=>x.classList.toggle("active",x===b));
 document.querySelectorAll(".panel").forEach(x=>x.classList.toggle("active",x.id===b.dataset.tab));
}));
function status(id,msg,kind){const e=$(id);e.textContent=msg;e.className="status "+(kind||"");}
async function postJson(url,data){
 const r=await fetch(url,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
 const d=await r.json();if(!r.ok||!d.ok)throw new Error(d.error||"הפעולה נכשלה");return d;
}
async function connectYemot(){
 const key=$("apiKey").value.trim();if(!key){status("connectStatus","יש להדביק מפתח API.","bad");return;}
 status("connectStatus","בודק חיבור...","");
 try{const d=await postJson("/api/connect",{api_key:key});$("apiKey").value="";
 $("connText").textContent="מחובר";status("connectStatus","החיבור הצליח. נמצאו נתוני תיקיית השורש.","good");
 renderTree(d.tree);}catch(e){status("connectStatus",e.message,"bad");}
}
async function disconnectYemot(){
 try{await postJson("/api/disconnect",{});}catch(e){}
 $("connText").textContent="לא מחובר";status("connectStatus","המפתח נמחק מהזיכרון.","good");
 status("treeStatus","יש להתחבר מחדש.","");$("treeItems").innerHTML="";
}
async function loadTree(){
 status("treeStatus","טוען תיקייה...","");
 try{const r=await fetch("/api/tree?path="+encodeURIComponent($("folderPath").value.trim()));
 const d=await r.json();if(!r.ok||!d.ok)throw new Error(d.error||"לא ניתן לקרוא את התיקייה");
 renderTree(d.tree);status("treeStatus","התיקייה נטענה. לחץ על תיקייה כדי להיכנס אליה, או על ״בחר יעד״ כדי להשתמש בה.","good");
 }catch(e){status("treeStatus",e.message,"bad");}
}
function renderTree(tree){
 const root=$("treeItems");root.innerHTML="";
 const dirs=tree.dirs||[];const files=tree.files||[];
 dirs.forEach(item=>{const name=item.name||item;const b=document.createElement("button");b.textContent="📁 "+name;
 b.onclick=()=>{$("folderPath").value=tree.path.replace(/\/$/,"")+"/"+name;loadTree();};root.appendChild(b);});
 files.forEach(item=>{const name=item.name||item;const b=document.createElement("button");b.className="file";b.textContent="📄 "+name;b.disabled=true;root.appendChild(b);});
 const choose=document.createElement("button");choose.textContent="✓ בחר יעד לתיקייה זו";
 choose.onclick=()=>{const p=$("folderPath").value.replace(/\/$/,"");$("ttsPath").value=p+"/001.wav";$("audioPath").value=p+"/002.wav";status("treeStatus","נבחרה תיקיית יעד. בדוק שאין כבר קובץ בשם הזה לפני העלאה.","good");};
 root.appendChild(choose);
}
let currentItems=[];
async function loadFeed(){
 const url=$("feedUrl").value.trim();if(!url){status("feedStatus","יש להזין קישור RSS.","bad");return;}
 status("feedStatus","טוען כותרות מהמקור...","");
 try{const d=await postJson("/api/rss",{url});currentItems=d.items||[];const box=$("feedItems");box.innerHTML="";
 if(!currentItems.length){status("feedStatus","לא נמצאו ידיעות במקור הזה.","");return;}
 currentItems.forEach((it,i)=>{
  const card=document.createElement("div");card.className="item";
  const title=document.createElement("strong");title.textContent=it.title||"ללא כותרת";card.appendChild(title);
  const desc=document.createElement("p");desc.textContent=it.summary||"";card.appendChild(desc);
  const btn=document.createElement("button");btn.className="secondary";btn.textContent="העבר לעריכה";btn.onclick=()=>{
   $("bulletinTitle").value=it.title||"מבזק חדשות";$("bulletinText").value=(it.title||"")+". "+(it.summary||"");
   document.querySelector('[data-tab="voice"]').click();};
  card.appendChild(btn);box.appendChild(card);
 });
 status("feedStatus","נטענו "+currentItems.length+" כותרות. בחר ידיעה להעברה לעריכה.","good");
 }catch(e){status("feedStatus",e.message,"bad");}
}
async function publishTTS(){
 const text=$("bulletinText").value.trim();const path=$("ttsPath").value.trim();
 if(!text||!path){status("voiceStatus","יש למלא טקסט ונתיב יעד מלא.","bad");return;}
 status("voiceStatus","יוצר הקלטה ומעלה לימות המשיח...","");
 try{const d=await postJson("/api/publish",{text,path,voice:$("voiceSelect").value,title:$("bulletinTitle").value});
 status("voiceStatus","ההעלאה הצליחה: "+(d.path||path),"good");}catch(e){status("voiceStatus",e.message,"bad");}
}
async function uploadAudio(){
 const file=$("audioFile").files[0];const path=$("audioPath").value.trim();
 if(!file||!path){status("uploadStatus","בחר קובץ ומלא נתיב יעד.","bad");return;}
 const form=new FormData();form.append("audio",file);form.append("path",path);form.append("convertAudio",$("convertAudio").value);
 status("uploadStatus","מעלה קובץ...","");
 try{const r=await fetch("/api/upload",{method:"POST",body:form});const d=await r.json();if(!r.ok||!d.ok)throw new Error(d.error||"ההעלאה נכשלה");
 status("uploadStatus","ההעלאה הצליחה: "+(d.path||path),"good");}catch(e){status("uploadStatus",e.message,"bad");}
}
</script></body></html>"""


@app.before_request
def ensure_session():
    state()


@app.get("/")
def home():
    return render_template_string(PAGE)


@app.post("/api/connect")
def connect():
    try:
        body = request.get_json(silent=True) or {}
        key = (body.get("api_key") or "").strip()
        if len(key) < 10:
            return jsonify(ok=False, error="המפתח נראה קצר מדי. בדוק שהעתקת את המפתח המלא."), 400
        # Validate the key with a read-only directory request.
        result = api_request("GetIVR2Dir", key, {"path": "ivr2:/"})
        state()["api_key"] = key
        return jsonify(ok=True, tree=normalise_tree(result, "ivr2:/"))
    except Exception as exc:
        return jsonify(ok=False, error=f"בדיקת החיבור נכשלה: {exc}"), 400


@app.post("/api/disconnect")
def disconnect():
    state()["api_key"] = None
    return jsonify(ok=True)


def normalise_tree(data, path):
    dirs = data.get("dirs") or []
    files = data.get("files") or []
    items = data.get("items") or []
    if not dirs and not files and isinstance(items, list):
        for item in items:
            kind = str(item.get("fileType", "")).upper() if isinstance(item, dict) else ""
            if kind in ("DIR", "DIRECTORY", "FOLDER"):
                dirs.append(item)
            else:
                files.append(item)
    return {"path": path, "dirs": dirs, "files": files}


@app.get("/api/tree")
def tree():
    try:
        key = require_key()
        path = safe_yemot_path(request.args.get("path", "ivr2:/"))
        result = api_request("GetIVR2Dir", key, {"path": path})
        return jsonify(ok=True, tree=normalise_tree(result, path))
    except Exception as exc:
        return jsonify(ok=False, error=str(exc)), 400


@app.post("/api/rss")
def rss():
    try:
        body = request.get_json(silent=True) or {}
        url = public_feed_url((body.get("url") or "").strip())
        response = requests.get(url, timeout=25, headers={"User-Agent": "KavNayes/1.0 RSS reader"})
        response.raise_for_status()
        parsed = feedparser.parse(response.content)
        if parsed.bozo and not parsed.entries:
            raise RuntimeError("הקישור לא החזיר RSS תקין.")
        items = []
        for entry in parsed.entries[:25]:
            summary = clean_html(entry.get("summary") or entry.get("description") or "")
            items.append({
                "title": clean_html(entry.get("title", ""))[:300],
                "summary": summary[:1800],
                "link": entry.get("link", ""),
                "published": entry.get("published", "")
            })
        return jsonify(ok=True, items=items, feed_title=clean_html(parsed.feed.get("title", "")))
    except Exception as exc:
        return jsonify(ok=False, error=f"טעינת RSS נכשלה: {exc}"), 400


@app.post("/api/publish")
def publish():
    temp_path = None
    try:
        key = require_key()
        body = request.get_json(silent=True) or {}
        text = (body.get("text") or "").strip()
        path = safe_yemot_path(body.get("path"))
        voice = body.get("voice") or "he-IL-AvriNeural"
        if not text:
            raise ValueError("אין טקסט להקראה.")
        if len(text) > 5000:
            raise ValueError("הטקסט ארוך מדי. יש לקצר ל־5,000 תווים לכל היותר.")
        if not path.lower().endswith(".wav"):
            raise ValueError("כשמבקשים המרה ל־WAV, נתיב היעד חייב להסתיים ב־.wav.")
        if voice not in ("he-IL-AvriNeural", "he-IL-HilaNeural"):
            raise ValueError("נבחר קול שאינו נתמך.")
        fd, temp_path = tempfile.mkstemp(suffix=".mp3")
        os.close(fd)
        async def make_audio():
            communicate = edge_tts.Communicate(text, voice)
            await communicate.save(temp_path)
        asyncio.run(make_audio())
        with open(temp_path, "rb") as f:
            audio_bytes = f.read()
        result = api_request(
            "UploadFile", key,
            {"path": path, "convertAudio": "1", "autoNumbering": "false", "tts": "0"},
            {"fileUpload": ("bulletin.mp3", audio_bytes, "audio/mpeg")}
        )
        return jsonify(ok=True, path=result.get("path", path), duration=result.get("duration"))
    except Exception as exc:
        return jsonify(ok=False, error=f"יצירת המבזק או העלאתו נכשלה: {exc}"), 400
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass


@app.post("/api/upload")
def upload():
    try:
        key = require_key()
        uploaded = request.files.get("audio")
        if not uploaded or not uploaded.filename:
            raise ValueError("לא נבחר קובץ שמע.")
        filename = Path(uploaded.filename).name
        ext = Path(filename).suffix.lower()
        if ext not in (".mp3", ".wav", ".ogg", ".m4a"):
            raise ValueError("אפשר להעלות רק MP3, WAV, OGG או M4A.")
        path = safe_yemot_path(request.form.get("path"))
        convert_audio = request.form.get("convertAudio", "1") == "1"
        if convert_audio and not path.lower().endswith(".wav"):
            raise ValueError("בהמרה ל־WAV יש לסיים את נתיב היעד בסיומת .wav.")
        if not convert_audio and Path(path).suffix.lower() not in (".mp3", ".wav", ".ogg", ".m4a"):
            raise ValueError("יש לציין סיומת קובץ מתאימה בנתיב היעד.")
        content = uploaded.read()
        if not content:
            raise ValueError("הקובץ ריק.")
        result = api_request(
            "UploadFile", key,
            {"path": path, "convertAudio": "1" if convert_audio else "0", "autoNumbering": "false", "tts": "0"},
            {"fileUpload": (filename, content, uploaded.mimetype or "application/octet-stream")}
        )
        return jsonify(ok=True, path=result.get("path", path), size=result.get("size"))
    except Exception as exc:
        return jsonify(ok=False, error=f"העלאת הקובץ נכשלה: {exc}"), 400


@app.errorhandler(413)
def too_large(_error):
    return jsonify(ok=False, error="הקובץ גדול מדי. מגבלת התוכנה היא 45MB לקובץ."), 413


def open_browser():
    webbrowser.open("http://127.0.0.1:8765")


if __name__ == "__main__":
    threading.Timer(1.2, open_browser).start()
    app.run(host="127.0.0.1", port=8765, debug=False, threaded=True)
