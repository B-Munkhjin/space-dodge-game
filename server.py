import hashlib
import hmac
import json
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
        if name == "" or not 4 <= len(password) <= 30:
            raise ValueError
        score = int(payload["score"]) if path.endswith("/scores") else 0
        if score < 0 or score > 100000:
            raise ValueError
    except (KeyError, ValueError, TypeError):
        return 400, {"error": "bad request"}

    key = name.lower()
    record = get_player(key)

    if path.endswith("/login"):
        if record is None:
            # Шинэ nickname -> шинэ хэрэглэгч үүсгэнэ
            salt = secrets.token_hex(16)
            save_player(key, {"name": name, "salt": salt, "hash": make_hash(password, salt), "score": 0})
            return 200, {"best": 0, "new": True}
        if password_ok(record, password):
            return 200, {"best": record["score"], "new": False}
        return 401, {"error": "wrong password"}

    if path.endswith("/scores"):
        if record is None or not password_ok(record, password):
            return 401, {"error": "wrong password"}
        if score > record["score"]:
            record["score"] = score
            save_player(key, record)
        ranked = ranking()
        rank = next((i for i, p in enumerate(ranked, 1) if p["name"].lower() == key), None)
        return 200, {"scores": ranked[:TOP_N], "rank": rank, "best": record["score"]}

    return 404, {"error": "not found"}


# Vercel болон өөрийн компьютер хоёул энэ `app`-г ашиглана (WSGI)
def app(environ, start_response):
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