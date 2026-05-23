#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BilibiliDownloader — NiceGUI 介面"""

import sys
import json
import importlib
import re
from nicegui import ui, run

def extract_bilibili_id(text: str) -> str:
    """從 B 站網址或任意文字中解析影片 ID（BV/AV/MD/SS/EP）。"""
    text = text.strip()
    # 已是合法 ID，直接回傳
    if re.match(r'^(BV|AV|MD|SS|EP)\w+$', text, re.IGNORECASE):
        return text
    # 依序嘗試各種 URL 格式
    patterns = [
        (r'/video/(BV\w{10,})',     lambda m: m.group(1)),
        (r'/video/av(\d+)',         lambda m: f'av{m.group(1)}'),
        (r'/bangumi/media/md(\d+)', lambda m: f'md{m.group(1)}'),
        (r'/bangumi/play/ss(\d+)',  lambda m: f'ss{m.group(1)}'),
        (r'/bangumi/play/ep(\d+)',  lambda m: f'ep{m.group(1)}'),
        (r'(BV[a-zA-Z0-9]{10,})',  lambda m: m.group(1)),   # BV 在任意位置
    ]
    for pattern, extractor in patterns:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            return extractor(m)
    return text  # 無法識別，原樣回傳


def extract_sessdata(cookie_str: str) -> str:
    """從瀏覽器 Cookie 字串中提取 SESSDATA 的值。"""
    m = re.search(r'SESSDATA=([^;,\s]+)', cookie_str, re.IGNORECASE)
    return m.group(1).strip() if m else ''


# ── Bilibili 掃碼登入 helpers ──────────────────────────────────────────────────

def _get_qrcode() -> dict:
    """向 Bilibili 請求掃碼登入的 QR Code，回傳 {'key': str, 'url': str}。"""
    import requests
    r = requests.get(
        "https://passport.bilibili.com/x/passport-login/web/qrcode/generate",
        headers=bili_sign.make_headers(),
        timeout=10,
    )
    r.raise_for_status()
    data = r.json()
    if data["code"] != 0:
        raise RuntimeError(f"取得 QR Code 失敗：{data.get('message', data['code'])}")
    return {"key": data["data"]["qrcode_key"], "url": data["data"]["url"]}


def _poll_qrcode(key: str) -> tuple:
    """輪詢 QR Code 登入狀態。回傳 (status_code, sessdata)。

    status: 0=成功  86038=已過期  86090=已掃描待確認  86101=等待掃描
    """
    import requests
    from urllib.parse import urlparse, parse_qs

    session = requests.Session()
    r = session.get(
        "https://passport.bilibili.com/x/passport-login/web/qrcode/poll",
        params={"qrcode_key": key},
        headers=bili_sign.make_headers(),
        timeout=10,
    )
    r.raise_for_status()
    data = r.json()
    status = data["data"]["code"]

    if status == 0:
        sessdata = session.cookies.get("SESSDATA", "")
        if not sessdata:
            url = data["data"].get("url", "")
            parsed = parse_qs(urlparse(url).query)
            sessdata = parsed.get("SESSDATA", [""])[0]
        return 0, sessdata

    return status, ""


def _make_qr_b64(url: str) -> str:
    """將 URL 轉成 QR Code PNG 圖片的 base64 data URL。"""
    import qrcode
    from io import BytesIO
    import base64

    img = qrcode.make(url)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


QUALITY_OPTIONS = {
    "自動（最高畫質）": -1,
    "4K 超清 (120)": 120,
    "4K 超清 (116)": 116,
    "1080P 高碼率 (112)": 112,
    "1080P 高清 (80)": 80,
    "720P 高清 (64)": 64,
    "480P 清晰 (32)": 32,
    "360P 流暢 (16)": 16,
}


def _blocking_download(vid: str, sessdata: str, quality: int, range_str: str, push) -> bool:
    """在 thread pool 中執行下載。push() 即 ui.log.push，NiceGUI 保證 thread-safe。"""
    import settings as s
    import download as d
    importlib.reload(s)
    importlib.reload(d)

    class _Writer:
        def write(self, text: str) -> None:
            line = text.rstrip("\n")
            if line:
                push(line)

        def flush(self) -> None:
            pass

    orig = sys.stdout
    sys.stdout = _Writer()
    try:
        low = vid.lower()
        rs = range_str.strip()
        if low.startswith("av"):
            result = d.download_by_aid(aid=vid[2:], sessdata=sessdata, quality=quality, range_str=rs)
        elif low.startswith("bv"):
            result = d.download_by_bvid(bvid=vid, sessdata=sessdata, quality=quality, range_str=rs)
        elif low.startswith("md"):
            result = d.download_by_mdid(mdid=vid[2:], sessdata=sessdata, quality=quality, range_str=rs)
        elif low.startswith("ss"):
            result = d.download_by_ssid(ssid=vid[2:], sessdata=sessdata, quality=quality, range_str=rs)
        elif low.startswith("ep"):
            result = d.download_by_epid(epid=vid[2:], sessdata=sessdata, quality=quality, range_str=rs)
        else:
            push("無法識別的 ID 格式！請使用 BV / AV / MD / SS / EP 開頭的 ID。")
            return False
        return result.get("code", 1) == 0
    except Exception as exc:
        push(f"發生例外錯誤: {exc}")
        return False
    finally:
        sys.stdout = orig


@ui.page("/")
def main_page():
    import settings as s

    # ── Header ────────────────────────────────────────────────────────────────
    with ui.header(elevated=True).classes("bg-indigo-600 text-white items-center gap-3 px-6"):
        ui.icon("download_for_offline").classes("text-2xl")
        ui.label("BilibiliDownloader").classes("text-xl font-bold tracking-wide")

    # ── Page body ─────────────────────────────────────────────────────────────
    with ui.column().classes("w-full max-w-3xl mx-auto px-4 py-4 gap-0"):

        with ui.tabs().classes("w-full") as tabs:
            tab_dl  = ui.tab("下載",  icon="cloud_download")
            tab_cfg = ui.tab("設定",  icon="settings")

        with ui.tab_panels(tabs, value=tab_dl).classes("w-full"):

            # ── 下載頁 ────────────────────────────────────────────────────────
            with ui.tab_panel(tab_dl).classes("p-0 pt-4 flex flex-col gap-4"):

                with ui.card().classes("w-full"):
                    ui.label("下載參數").classes("text-base font-semibold mb-3")

                    # _on_vid_change 在 vid_in 建立前定義；Python 閉包在呼叫時才查找 vid_in，
                    # 而呼叫只會在頁面載入完成後發生，屆時 vid_in 已被賦值，所以是安全的。
                    def _on_vid_change():
                        raw = vid_in.value.strip()
                        if raw.startswith("http") or "bilibili.com" in raw.lower():
                            extracted = extract_bilibili_id(raw)
                            if extracted != raw:
                                vid_in.set_value(extracted)
                                ui.notify(
                                    f"已從網址解析影片 ID：{extracted}",
                                    type="positive", position="top", timeout=2000,
                                )

                    vid_in = ui.input(
                        label="影片 ID",
                        placeholder="直接貼上 B 站網址，或輸入 BV / AV / MD / SS / EP ID",
                        on_change=_on_vid_change,
                    ).classes("w-full")

                    sess_in = ui.input(
                        label="SESSDATA（登入後的 Cookie，下載公開影片可留空）",
                        password=True,
                        password_toggle_button=True,
                    ).classes("w-full")

                    # ── Cookie 字串解析區（展開式） ────────────────────────────
                    with ui.expansion(
                        "從瀏覽器 Cookie 字串解析 SESSDATA", icon="cookie"
                    ).classes("w-full mt-1 text-sm"):
                        with ui.column().classes("w-full gap-2 pt-1"):
                            ui.label(
                                "取得方式：登入 B 站 → 按 F12 → 應用程式 → Cookies → "
                                "bilibili.com → 複製 SESSDATA 的值；"
                                "或在 Network 頁籤找到任意請求，複製 Cookie 請求標頭全文貼入下方。"
                            ).classes("text-xs text-gray-500 leading-relaxed")

                            cookie_ta = ui.textarea(
                                label="Cookie 字串",
                                placeholder="SESSDATA=xxxx; DedeUserID=yyyy; bili_jct=zzzz; ...",
                            ).classes("w-full font-mono text-xs").props("rows=3 outlined")

                            def _parse_cookie():
                                result = extract_sessdata(cookie_ta.value)
                                if result:
                                    sess_in.set_value(result)
                                    ui.notify(
                                        "SESSDATA 已填入！",
                                        type="positive", position="top",
                                    )
                                else:
                                    ui.notify(
                                        "未找到 SESSDATA，請確認字串包含 SESSDATA=… 欄位",
                                        type="warning", position="top",
                                    )

                            ui.button(
                                "解析並填入 SESSDATA",
                                icon="vpn_key",
                                on_click=_parse_cookie,
                            ).props("flat no-caps dense color=indigo")

                    # ── 掃碼登入按鈕 ──────────────────────────────────────────
                    with ui.row().classes("items-center gap-2 mt-2"):
                        ui.separator().classes("flex-1")
                        ui.label("或").classes("text-xs text-gray-400 px-1")
                        ui.separator().classes("flex-1")

                    # qr_login_btn 的 on_click 在 main_page() 底部再綁定（需等 dialog 建立後）
                    qr_login_btn = ui.button(
                        "掃碼登入 B 站",
                        icon="qr_code_scanner",
                    ).props("flat no-caps dense color=indigo").classes("w-full")

                    with ui.row().classes("w-full gap-4"):
                        quality_sel = ui.select(
                            options=list(QUALITY_OPTIONS.keys()),
                            value="自動（最高畫質）",
                            label="畫質",
                        ).classes("flex-1")

                        range_in = ui.input(
                            label="下載範圍",
                            placeholder="留空=全部  /  單集: 3  /  範圍: 1-5",
                        ).classes("flex-1")

                with ui.row().classes("items-center gap-4"):
                    dl_btn = ui.button(
                        "開始下載", icon="file_download", color="indigo"
                    ).props("unelevated no-caps")
                    status_lbl = ui.label("● 就緒").classes("font-semibold text-green-600 text-sm")

                with ui.card().classes("w-full"):
                    with ui.row().classes("w-full items-center justify-between mb-1"):
                        ui.label("下載日誌").classes("text-base font-semibold")
                        ui.button(
                            icon="delete_sweep",
                            on_click=lambda: log_el.clear(),
                        ).props("flat dense round").tooltip("清除日誌")

                    log_el = ui.log(max_lines=2000).classes("w-full h-72 font-mono text-xs").style(
                        "background: #1e1e1e; color: #6fcf97; "
                        "border-radius: 6px; padding: 10px;"
                    )

            # ── 設定頁 ────────────────────────────────────────────────────────
            with ui.tab_panel(tab_cfg).classes("p-0 pt-4"):

                with ui.card().classes("w-full"):
                    ui.label("下載器設定").classes("text-base font-semibold mb-3")

                    dir_in = ui.input(label="下載目錄",      value=s.dir).classes("w-full")
                    rpc_in = ui.input(label="Aria2 RPC 位址", value=s.rpcserver).classes("w-full")
                    ua_in  = ui.input(label="User-Agent",    value=s.ua).classes("w-full")

                    ui.separator().classes("my-3")

                    sync_cb   = ui.checkbox("同步下載（關閉後自動合併功能停用）",      value=s.syncdownload)
                    merge_cb  = ui.checkbox("下載完成後自動合併影片與音訊為 MKV",     value=s.automerge)
                    delete_cb = ui.checkbox("合併完成後刪除原始 .m4s 暫存檔",        value=s.autodelete)
                    backup_cb = ui.checkbox("使用備用下載位址（若下載異常可停用）",    value=s.backupurl)

                    ui.separator().classes("my-3")

                    ui.label(
                        "注意：請確認 Aria2 已啟動並開啟 RPC（預設 http://localhost:6800/rpc），"
                        "且 FFmpeg 已加入系統 PATH 或放在本專案目錄下。"
                    ).classes("text-sm text-gray-500")

                def on_save():
                    data = {
                        "dir":          dir_in.value,
                        "sessdata":     sess_in.value,
                        "rpcserver":    rpc_in.value,
                        "syncdownload": sync_cb.value,
                        "automerge":    merge_cb.value,
                        "autodelete":   delete_cb.value,
                        "ua":           ua_in.value,
                        "quality":      -1,
                        "backupurl":    backup_cb.value,
                    }
                    with open("settings.json", "w", encoding="utf-8") as f:
                        json.dump(data, f, indent=2, ensure_ascii=False)
                    import settings as st
                    importlib.reload(st)
                    ui.notify("設定已儲存！", type="positive", position="top")

                ui.button("儲存設定", icon="save", on_click=on_save, color="indigo").props(
                    "unelevated no-caps"
                ).classes("mt-4")

    # ── 掃碼登入 Dialog ────────────────────────────────────────────────────────
    with ui.dialog().props("persistent") as login_dialog, \
         ui.card().classes("items-center gap-4 p-6 w-72"):

        ui.label("B 站掃碼登入").classes("text-lg font-bold")

        qr_image = (
            ui.image()
            .classes("w-52 h-52")
            .props("fit=contain")
        )

        login_status = ui.label("準備中…").classes("text-sm text-gray-500 text-center")

        with ui.row().classes("gap-2"):
            refresh_btn = ui.button(
                "重新取得", icon="refresh"
            ).props("flat no-caps dense")
            ui.button(
                "關閉", icon="close",
                on_click=login_dialog.close,
            ).props("flat no-caps dense color=red")

    # ── 掃碼登入事件邏輯 ────────────────────────────────────────────────────────
    _login_state: dict = {"key": None, "timer": None}

    async def _refresh_qr():
        """取得新 QR Code 並重啟輪詢計時器。"""
        login_status.set_text("正在取得 QR Code…")
        qr_image.set_source("")
        if _login_state["timer"]:
            _login_state["timer"].active = False

        try:
            qr_data = await run.io_bound(_get_qrcode)
            _login_state["key"] = qr_data["key"]
            b64 = await run.io_bound(_make_qr_b64, qr_data["url"])
            qr_image.set_source(b64)
            login_status.set_text("請用 B 站 App 掃描 QR Code")
            _login_state["timer"] = ui.timer(2.0, _poll_login)
        except Exception as exc:
            login_status.set_text(f"取得失敗：{exc}")

    async def _poll_login():
        """定時輪詢登入狀態（由 ui.timer 每 2 秒呼叫）。"""
        key = _login_state["key"]
        if not key:
            return
        try:
            code, sessdata = await run.io_bound(_poll_qrcode, key)
            if code == 0:                              # 登入成功
                _login_state["timer"].active = False
                _login_state["key"] = None
                sess_in.set_value(sessdata)
                login_dialog.close()
                ui.notify(
                    "登入成功！SESSDATA 已自動填入",
                    type="positive", position="top",
                )
            elif code == 86038:                        # QR Code 過期
                _login_state["timer"].active = False
                login_status.set_text("QR Code 已過期，請點「重新取得」")
            elif code == 86090:                        # 已掃描、待確認
                login_status.set_text("已掃描，請在 App 內確認登入…")
            # 86101: 等待掃描，無需更新畫面
        except Exception as exc:
            if _login_state["timer"]:
                _login_state["timer"].active = False
            login_status.set_text(f"輪詢錯誤：{exc}")

    async def _open_login():
        """開啟 Dialog 並立即取得 QR Code。"""
        login_dialog.open()
        await _refresh_qr()

    qr_login_btn.on("click", _open_login)
    refresh_btn.on("click", _refresh_qr)

    # ── 下載按鈕事件（在所有 UI 元件建立後再綁定）────────────────────────────
    async def on_download():
        vid = vid_in.value.strip()
        if not vid:
            ui.notify("請輸入影片 ID！", type="warning", position="top")
            return

        sessdata  = sess_in.value.strip()
        quality   = QUALITY_OPTIONS.get(quality_sel.value, -1)
        range_str = range_in.value.strip()

        # 下載前先儲存目前設定
        data = {
            "dir":          dir_in.value,
            "sessdata":     sessdata,
            "rpcserver":    rpc_in.value,
            "syncdownload": sync_cb.value,
            "automerge":    merge_cb.value,
            "autodelete":   delete_cb.value,
            "ua":           ua_in.value,
            "quality":      -1,
            "backupurl":    backup_cb.value,
        }
        with open("settings.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        dl_btn.disable()
        status_lbl.set_text("● 下載中...")
        status_lbl.classes(replace="font-semibold text-blue-600 text-sm")
        log_el.push(f">>> 開始下載：{vid}")

        success = await run.io_bound(
            _blocking_download, vid, sessdata, quality, range_str, log_el.push
        )

        dl_btn.enable()
        if success:
            status_lbl.set_text("● 完成")
            status_lbl.classes(replace="font-semibold text-green-600 text-sm")
            log_el.push(">>> 下載任務完成！")
            ui.notify("下載完成！", type="positive", position="top")
        else:
            status_lbl.set_text("● 失敗")
            status_lbl.classes(replace="font-semibold text-red-600 text-sm")
            log_el.push(">>> 下載失敗，請查看上方日誌。")
            ui.notify("下載失敗，請查看日誌。", type="negative", position="top")

    dl_btn.on("click", on_download)


def _find_free_port(start: int = 7860) -> int:
    import socket
    for port in range(start, start + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("localhost", port)) != 0:
                return port
    return start


ui.run(
    title="BilibiliDownloader",
    port=_find_free_port(),
    reload=False,
    show=True,
    favicon="🎬",
)
