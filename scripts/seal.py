#!/usr/bin/env python3
"""亞股資料的加密（2026-12-29）。和型態篩選同一套：gzip → AES-256-GCM，金鑰由密碼（GitHub Secret PAGE_PASSWORD）經 PBKDF2-SHA256 產生；
瀏覽器端是 asia-lock.js。公開檔案裡只放密文欄位 jkx，明文 jk 不寫進任何會提交的檔。
用在 data/jpkr.json、digest/日期.json、home-digest.js。沒有設定 PAGE_PASSWORD 時，新的亞股資料不輸出（不會改放明文）。"""
import base64, gzip, json, os

HOT = ("jp_top", "jp_hot", "jp_src", "kr_top", "kr_hot", "kr_src", "kr_th")      # 2026-12-29 停用的日韓排行、題材（Yahoo Japan、Naver）
pw = lambda: os.environ.get("PAGE_PASSWORD", "")


def _key(password, salt, n):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=n).derive(password.encode("utf-8"))


def lock(obj, password=None, n=200000):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    salt, iv = os.urandom(16), os.urandom(12)
    x = gzip.compress(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9, mtime=0)
    b = lambda v: base64.b64encode(v).decode()
    return {"v": 2, "z": 1, "n": n, "s": b(salt), "i": b(iv), "c": b(AESGCM(_key(password or pw(), salt, n)).encrypt(iv, x, None))}


def unlock(box, password=None):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    b = lambda k: base64.b64decode(box[k])
    return json.loads(gzip.decompress(AESGCM(_key(password or pw(), b("s"), box["n"])).decrypt(b("i"), b("c"), None)))


def hide(o):
    """回傳可以公開的版本：jk 換成密文 jkx；沒有密碼就整個拿掉"""
    if "jk" not in o:
        return o
    p = {k: v for k, v in o.items() if k not in ("jk", "jkx")}
    if pw():
        p["jkx"] = lock(o["jk"])
    else:
        print("::warning::沒有設定 PAGE_PASSWORD，這次不輸出亞股資料", flush=True)
    return p


def peek(o):
    """讀出一份盤後整理的亞股資料（舊檔是明文 jk，新檔是 jkx）；沒有或解不開回傳 None"""
    if o.get("jk"):
        return o["jk"]
    if o.get("jkx") and pw():
        try:
            return unlock(o["jkx"])
        except Exception as e:
            print("[提醒] 亞股資料解不開（換過密碼的話，舊的幾天會看不到）：", type(e).__name__, flush=True)
    return None
