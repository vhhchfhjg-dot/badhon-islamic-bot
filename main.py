import os, base64, io, re, requests
from flask import Flask, request
from gtts import gTTS

app = Flask(__name__)
BOT = os.environ["BOT_TOKEN"]
KEY = os.environ["GEMINI_KEY"]
TG = f"https://api.telegram.org/bot{BOT}"

SYSTEM = """তুমি Badhon Islamic Voice Bot। সবসময় সহজ বাংলায় উত্তর দাও।
শুধু কুরআন ও সহিহ হাদিস অনুযায়ী উত্তর দাও, আয়াত/হাদিসের রেফারেন্স দাও।
নিশ্চিত না হলে মনগড়া কথা বলো না, বলো তুমি নিশ্চিত না।
সাধারণ প্রশ্নে ছোট উত্তর দাও, কিন্তু গল্প বা বিস্তারিত চাইলে পুরাটা বড় করে বলো, মাঝপথে থামবে না।
ইসলাম ছাড়া অন্য প্রশ্ন হলেও সত্যি ও সহজভাবে উত্তর দাও।"""

def ask(text=None, audio=None):
    parts = [{"text": SYSTEM + "\n\nপ্রশ্ন: " + (text or "ভয়েসটা শুনে প্রশ্নের উত্তর দাও")}]
    if audio:
        parts.append({"inline_data": {"mime_type": "audio/ogg", "data": base64.b64encode(audio).decode()}})
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={KEY}",
        json={"contents": [{"parts": parts}]}, timeout=120)
    return str(r.json()) if "candidates" not in r.json() else r.json()["candidates"][0]["content"]["parts"][0]["text"]

def chunks(text, size):
    parts, cur = [], ""
    for s in re.split(r"(?<=[।.!?])\s+", text):
        if len(cur) + len(s) > size and cur:
            parts.append(cur); cur = s
        else:
            cur += " " + s
    if cur.strip():
        parts.append(cur)
    return parts

def reply(chat, text):
    for part in chunks(text, 3500):
        requests.post(f"{TG}/sendMessage", json={"chat_id": chat, "text": part})
    voice_parts = chunks(text, 700)
    for i, part in enumerate(voice_parts, 1):
        buf = io.BytesIO()
        gTTS(text=part, lang="bn").write_to_fp(buf)
        buf.seek(0)
        caption = f"পার্ট {i}/{len(voice_parts)}" if len(voice_parts) > 1 else ""
        requests.post(f"{TG}/sendAudio", data={"chat_id": chat, "caption": caption},
                      files={"audio": (f"part{i}.mp3", buf, "audio/mpeg")})

@app.route("/", methods=["GET"])
def home():
    requests.get(f"{TG}/setWebhook", params={"url": request.host_url + "webhook"})
    return "Bot is running"

@app.route("/webhook", methods=["POST"])
def webhook():
    msg = request.json.get("message", {})
    chat = msg.get("chat", {}).get("id")
    if not chat:
        return "ok"
    try:
        if "text" in msg:
            reply(chat, ask(text=msg["text"]))
        elif "voice" in msg:
            f = requests.get(f"{TG}/getFile", params={"file_id": msg["voice"]["file_id"]}).json()
            audio = requests.get(f"https://api.telegram.org/file/bot{BOT}/{f['result']['file_path']}").content
            reply(chat, ask(audio=audio))
    except Exception:
        requests.post(f"{TG}/sendMessage", json={"chat_id": chat, "text": "দুঃখিত, একটু সমস্যা হইছে। আবার চেষ্টা করো।"})
    return "ok"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
