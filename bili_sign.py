"""Bilibili WBI 簽名工具（繞過 412 Precondition Failed 反爬蟲）"""
import hashlib
import time
import requests as _req

# Bilibili WBI 金鑰混淆用的字元排列索引表（官方固定算法）
_KEY_TABLE = [
    46, 47, 18,  2, 53,  8, 23, 32, 15, 50, 10, 31, 58,  3, 45, 35,
    27, 43,  5, 49, 33,  9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13,
]

_cached_key: str = ""
_cached_at: float = 0.0
_KEY_TTL: float = 3600.0  # 金鑰快取 1 小時


def _fetch_mixin_key() -> str:
    """從 Bilibili /web-interface/nav 動態取得 WBI 混淆金鑰。"""
    try:
        r = _req.get(
            "https://api.bilibili.com/x/web-interface/nav",
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
                "Referer": "https://www.bilibili.com",
            },
            timeout=10,
        )
        wbi = r.json()["data"]["wbi_img"]
        img = wbi["img_url"].rsplit("/", 1)[-1].rsplit(".", 1)[0]
        sub = wbi["sub_url"].rsplit("/", 1)[-1].rsplit(".", 1)[0]
        raw = img + sub
        key = "".join(raw[i] for i in _KEY_TABLE)[:32]
        print(f"bili_sign: WBI 金鑰更新成功（{key[:8]}…）")
        return key
    except Exception as e:
        print(f"bili_sign: 取得 WBI 金鑰失敗（{e}），使用備用金鑰")
        return "ea1db124af3c7062474693fa704f4ff8"


def get_mixin_key() -> str:
    """回傳有效的 WBI 混淆金鑰（TTL 內使用快取）。"""
    global _cached_key, _cached_at
    if not _cached_key or time.time() - _cached_at > _KEY_TTL:
        _cached_key = _fetch_mixin_key()
        _cached_at = time.time()
    return _cached_key


def make_headers(ua: str = "") -> dict:
    """回傳模擬瀏覽器的 HTTP 標頭（含 User-Agent 與 Referer）。"""
    if not ua:
        try:
            import settings
            ua = settings.ua
        except Exception:
            pass
    if not ua:
        ua = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        )
    return {
        "User-Agent": ua,
        "Referer": "https://www.bilibili.com",
        "Origin": "https://www.bilibili.com",
    }


def sign(params: dict) -> dict:
    """在 params 中加入 wts + w_rid WBI 簽名，回傳新的 dict。"""
    mixin = get_mixin_key()
    # 過濾 Bilibili 不允許的特殊字元
    p = {k: "".join(c for c in str(v) if c not in "!'()*") for k, v in params.items()}
    p["wts"] = int(time.time())
    query = "&".join(f"{k}={p[k]}" for k in sorted(p))
    p["w_rid"] = hashlib.md5((query + mixin).encode()).hexdigest()
    return p
