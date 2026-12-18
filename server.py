import base64
import hashlib
import hmac
import json
import mimetypes
import os
import secrets
import urllib.request
from http import HTTPStatus
from wsgiref.simple_server import make_server

TOP_N = 10
PORT = 8000

# ---------- Өгөгдөл хадгалах ----------
# Vercel дээр Upstash Redis (Storage таб) ашиглана: env хувьсагч өөрөө орно.
# Env байхгүй бол (өөрийн компьютер дээр) scores.json файлд хадгална.
REDIS_URL = os.environ.get("KV_REST_API_URL") or os.environ.get("UPSTASH_REDIS_REST_URL")
REDIS_TOKEN = os.environ.get("KV_REST_API_TOKEN") or os.environ.get("UPSTASH_REDIS_REST_TOKEN")
USE_REDIS = bool(REDIS_URL and REDIS_TOKEN)
FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scores.json")


def redis(*command):
    request = urllib.request.Request(
        REDIS_URL,
        json.dumps(list(command)).encode("utf-8"),
        {"Authorization": "Bearer " + REDIS_TOKEN, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.load(response)["result"]


def read_file():
    try:
        with open(FILE, "r", encoding="utf-8") as file:
            return json.load(file)
    except (FileNotFoundError, ValueError):
        return {}


def get_player(key):
    if USE_REDIS:
        text = redis("HGET", "players", key)
        return json.loads(text) if text else None
    return read_file().get(key)


def save_player(key, record):
    if USE_REDIS:
        redis("HSET", "players", key, json.dumps(record))
    else:
        data = read_file()
        data[key] = record
        with open(FILE, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)


def all_players():
    if USE_REDIS:
        flat = redis("HGETALL", "players") or []
        return [json.loads(flat[i + 1]) for i in range(0, len(flat), 2)]
    return list(read_file().values())


# ---------- Нууц үг ----------
def make_hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), 100000).hex()


def password_ok(record, password):
    return hmac.compare_digest(record["hash"], make_hash(password, record["salt"]))


def ranking():
    rows = [{"name": p["name"], "score": p["score"]} for p in all_players() if p["score"] > 0]
    return sorted(rows, key=lambda p: -p["score"])


# ---------- Хүсэлт боловсруулах ----------
def password_problem(password):
    # Дүрэм зөрчсөн бол юу дутууг бичиж буцаана, зөв бол "" буцаана.
    if len(password) < 5:
        return "Нууц үг хамгийн багадаа 5 тэмдэгттэй байх ёстой"
    if not any(c.islower() for c in password):
        return "Нууц үгэнд жижиг үсэг (a-z) орох ёстой"
    if not any(c.isupper() for c in password):
        return "Нууц үгэнд том үсэг (A-Z) орох ёстой"
    if not any(c.isdigit() for c in password):
        return "Нууц үгэнд тоо орох ёстой"
    if all(c.isalnum() for c in password):
        return "Нууц үгэнд тусгай тэмдэгт (!@#...) орох ёстой"
    return ""


def handle(method, path, body):
    # (статус, хариу) буцаана
    if method == "GET" and path.endswith("/scores"):
        return 200, {"scores": ranking()[:TOP_N]}
    if method != "POST":
        return 404, {"error": "not found"}

    # Ирсэн мэдээллийг шалгана
    try:
        if len(body) > 1024:
            raise ValueError
        payload = json.loads(body)
        name = str(payload["name"]).strip()[:12]
        password = str(payload["password"])
        if name == "" or not 1 <= len(password) <= 30:
            raise ValueError
        score = int(payload["score"]) if path.endswith("/scores") else 0
        if score < 0 or score > 100000:
            raise ValueError
    except (KeyError, ValueError, TypeError):
        return 400, {"error": "bad request"}

    key = name.lower()
    record = get_player(key)

    # Бүртгүүлэх: шинэ nickname + дүрэмд нийцсэн нууц үг
    if path.endswith("/register"):
        problem = password_problem(password)
        if problem:
            return 400, {"error": problem}
        if record is not None:
            return 409, {"error": "nickname taken"}
        salt = secrets.token_hex(16)
        save_player(key, {"name": name, "salt": salt, "hash": make_hash(password, salt), "score": 0})
        return 200, {"best": 0}

    # Бусад бүх хүсэлтэд nickname + нууц үг зөв байх ёстой
    if record is None:
        return 404, {"error": "no such nickname"}
    if not password_ok(record, password):
        return 401, {"error": "wrong password"}

    if path.endswith("/login"):
        return 200, {"best": record["score"]}

    if path.endswith("/scores"):
        if score > record["score"]:
            record["score"] = score
            save_player(key, record)
        ranked = ranking()
        rank = next((i for i, p in enumerate(ranked, 1) if p["name"].lower() == key), None)
        return 200, {"scores": ranked[:TOP_N], "rank": rank, "best": record["score"]}

    return 404, {"error": "not found"}


def serve_game_file(path, start_response):
    web_root = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "game", "build", "web"))
    relative_path = path.lstrip("/") or "index.html"
    file_path = os.path.realpath(os.path.join(web_root, relative_path))
    if os.path.commonpath((web_root, file_path)) != web_root or not os.path.isfile(file_path):
        return None

    with open(file_path, "rb") as file:
        content = file.read()
    content_type = mimetypes.guess_type(file_path)[0] or "application/octet-stream"
    start_response("200 OK", [("Content-Type", content_type), ("Content-Length", str(len(content)))])
    return [content]


# ---------- Вэб хуудас ба табын icon (favicon) ----------
# Хөтөчийн таб дээр харагдах жижиг зураг (64x64 PNG, base64-ээр бичсэн).
FAVICON = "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"

HOME_PAGE = """<!doctype html>
<html lang="mn">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Солирын бороо</title>
<link rel="icon" type="image/png" href="/favicon.png">
<style>
  body { margin: 0; min-height: 100vh; display: flex; align-items: center; justify-content: center;
         background: #080a1e; color: white; font-family: sans-serif; text-align: center; }
  img { width: 96px; height: 96px; }
  h1 { margin: 16px 0 8px; }
  p { color: #aab5d8; }
</style>
</head>
<body>
<div>
  <img src="/favicon.png" alt="">
  <h1>Солирын бороо</h1>
  <p>Тоглоомын сервер ажиллаж байна.</p>
</div>
</body>
</html>
"""


# Vercel болон өөрийн компьютер хоёул энэ `app`-г ашиглана (WSGI)
def app(environ, start_response):
    if environ["REQUEST_METHOD"] == "GET":
        page = serve_game_file(environ["PATH_INFO"], start_response)
        if page is not None:
            return page
        if environ["PATH_INFO"] in ("/", "/favicon.png", "/favicon.ico"):
            if environ["PATH_INFO"] == "/":
                page, kind = HOME_PAGE.encode("utf-8"), "text/html; charset=utf-8"
            else:
                page, kind = base64.b64decode(FAVICON), "image/png"
            start_response("200 OK", [("Content-Type", kind), ("Content-Length", str(len(page)))])
            return [page]
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
        body = environ["wsgi.input"].read(min(length, 2048))
        status, data = handle(environ["REQUEST_METHOD"], environ["PATH_INFO"], body)
    except Exception:
        status, data = 500, {"error": "server error"}
    text = json.dumps(data, ensure_ascii=False).encode("utf-8")
    start_response(str(status) + " " + HTTPStatus(status).phrase, [("Content-Type", "application/json; charset=utf-8"), ("Content-Length", str(len(text)))])
    return [text]


# Өөрийн компьютер дээр:  python server.py
if __name__ == "__main__":
    print("Server ажиллаж байна: http://localhost:%d   (зогсоох: Ctrl+C)" % PORT)
    make_server("127.0.0.1", PORT, app).serve_forever()