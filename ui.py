#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BilibiliDownloader - 圖形化使用者介面"""

import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import threading
import queue
import sys
import os
import json
import importlib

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


class _StdoutToQueue:
    def __init__(self, q):
        self._q = q

    def write(self, text):
        self._q.put(("log", text))

    def flush(self):
        pass


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("BilibiliDownloader")
        self.root.geometry("860x640")
        self.root.minsize(680, 500)

        self._log_q: queue.Queue = queue.Queue()
        self._is_downloading = False
        self._orig_stdout = sys.stdout

        self._build_ui()
        self._load_settings_to_ui()
        self._poll_queue()

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_ui(self):
        nb = ttk.Notebook(self.root)
        nb.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        tab_dl = ttk.Frame(nb)
        nb.add(tab_dl, text="  下載  ")
        self._build_download_tab(tab_dl)

        tab_cfg = ttk.Frame(nb)
        nb.add(tab_cfg, text="  設定  ")
        self._build_settings_tab(tab_cfg)

    def _build_download_tab(self, parent):
        # --- 輸入區 ---
        inp = ttk.LabelFrame(parent, text="下載參數", padding=(12, 8))
        inp.pack(fill=tk.X, padx=10, pady=(10, 4))
        inp.columnconfigure(1, weight=1)

        # 影片 ID
        ttk.Label(inp, text="影片 ID:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self._v_id = tk.StringVar()
        ttk.Entry(inp, textvariable=self._v_id, font=("", 10)).grid(
            row=0, column=1, sticky=tk.EW, padx=8, pady=5)
        ttk.Label(inp, text="支援 BV / AV / MD / SS / EP", foreground="#888888").grid(
            row=0, column=2, padx=4)

        # SESSDATA
        ttk.Label(inp, text="SESSDATA:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self._v_sess = tk.StringVar()
        self._sess_entry = ttk.Entry(inp, textvariable=self._v_sess, show="*", font=("", 10))
        self._sess_entry.grid(row=1, column=1, sticky=tk.EW, padx=8, pady=5)
        self._v_show_sess = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            inp, text="顯示", variable=self._v_show_sess,
            command=lambda: self._sess_entry.config(
                show="" if self._v_show_sess.get() else "*"
            ),
        ).grid(row=1, column=2, padx=4)

        # 畫質
        ttk.Label(inp, text="畫質:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self._v_quality = tk.StringVar(value="自動（最高畫質）")
        ttk.Combobox(
            inp, textvariable=self._v_quality,
            values=list(QUALITY_OPTIONS.keys()), state="readonly", font=("", 10),
        ).grid(row=2, column=1, sticky=tk.EW, padx=8, pady=5)

        # 集數範圍
        ttk.Label(inp, text="下載範圍:").grid(row=3, column=0, sticky=tk.W, pady=5)
        self._v_range = tk.StringVar()
        ttk.Entry(inp, textvariable=self._v_range, font=("", 10)).grid(
            row=3, column=1, sticky=tk.EW, padx=8, pady=5)
        ttk.Label(inp, text="留空 = 全部；單集如 3；範圍如 1-5", foreground="#888888").grid(
            row=3, column=2, padx=4)

        # --- 按鈕列 ---
        btn_row = ttk.Frame(parent)
        btn_row.pack(fill=tk.X, padx=10, pady=5)

        self._btn_dl = ttk.Button(
            btn_row, text="開始下載", command=self._start_download, width=12)
        self._btn_dl.pack(side=tk.LEFT, padx=(0, 6))

        ttk.Button(btn_row, text="清除日誌", command=self._clear_log, width=10).pack(side=tk.LEFT)

        self._lbl_status = ttk.Label(btn_row, text="就緒", foreground="#2a9d2a", font=("", 9, "bold"))
        self._lbl_status.pack(side=tk.RIGHT)

        # --- 日誌區 ---
        log_frame = ttk.LabelFrame(parent, text="下載日誌", padding=6)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(4, 10))

        self._log_widget = scrolledtext.ScrolledText(
            log_frame, state=tk.DISABLED, wrap=tk.WORD,
            font=("Consolas", 9), bg="#1e1e1e", fg="#d4d4d4",
        )
        self._log_widget.pack(fill=tk.BOTH, expand=True)

    def _build_settings_tab(self, parent):
        cfg = ttk.LabelFrame(parent, text="下載器設定", padding=(12, 8))
        cfg.pack(fill=tk.X, padx=10, pady=10)
        cfg.columnconfigure(1, weight=1)

        r = 0

        # 下載目錄
        ttk.Label(cfg, text="下載目錄:").grid(row=r, column=0, sticky=tk.W, pady=5)
        self._s_dir = tk.StringVar()
        ttk.Entry(cfg, textvariable=self._s_dir, font=("", 10)).grid(
            row=r, column=1, sticky=tk.EW, padx=8, pady=5)
        ttk.Button(cfg, text="瀏覽...", command=self._browse_dir, width=8).grid(
            row=r, column=2, pady=5)
        r += 1

        # Aria2 RPC
        ttk.Label(cfg, text="Aria2 RPC 位址:").grid(row=r, column=0, sticky=tk.W, pady=5)
        self._s_rpc = tk.StringVar()
        ttk.Entry(cfg, textvariable=self._s_rpc, font=("", 10)).grid(
            row=r, column=1, sticky=tk.EW, padx=8, pady=5)
        r += 1

        # User-Agent
        ttk.Label(cfg, text="User-Agent:").grid(row=r, column=0, sticky=tk.W, pady=5)
        self._s_ua = tk.StringVar()
        ttk.Entry(cfg, textvariable=self._s_ua, font=("", 10)).grid(
            row=r, column=1, columnspan=2, sticky=tk.EW, padx=8, pady=5)
        r += 1

        sep = ttk.Separator(cfg, orient=tk.HORIZONTAL)
        sep.grid(row=r, column=0, columnspan=3, sticky=tk.EW, pady=6)
        r += 1

        self._s_sync = tk.BooleanVar()
        ttk.Checkbutton(
            cfg, text="同步下載（關閉後自動合併功能停用）",
            variable=self._s_sync,
        ).grid(row=r, column=0, columnspan=3, sticky=tk.W, pady=3)
        r += 1

        self._s_merge = tk.BooleanVar()
        ttk.Checkbutton(
            cfg, text="下載完成後自動合併影片與音訊為 MKV",
            variable=self._s_merge,
        ).grid(row=r, column=0, columnspan=3, sticky=tk.W, pady=3)
        r += 1

        self._s_delete = tk.BooleanVar()
        ttk.Checkbutton(
            cfg, text="合併完成後刪除原始 .m4s 暫存檔",
            variable=self._s_delete,
        ).grid(row=r, column=0, columnspan=3, sticky=tk.W, pady=3)
        r += 1

        self._s_backup = tk.BooleanVar()
        ttk.Checkbutton(
            cfg, text="使用備用下載位址（若下載異常可停用）",
            variable=self._s_backup,
        ).grid(row=r, column=0, columnspan=3, sticky=tk.W, pady=3)

        # 儲存按鈕
        ttk.Button(parent, text="儲存設定", command=self._save_settings, width=12).pack(
            anchor=tk.W, padx=10, pady=(0, 6))

        # 提示訊息
        ttk.Label(
            parent,
            text="注意：請確認 Aria2 已啟動並開啟 RPC，且 FFmpeg 已加入系統 PATH 或放在本專案目錄下。",
            foreground="#888888", wraplength=600, justify=tk.LEFT,
        ).pack(anchor=tk.W, padx=10)

    # ── Settings helpers ──────────────────────────────────────────────────────

    def _load_settings_to_ui(self):
        import settings as s
        self._v_sess.set(s.sessdata)
        self._s_dir.set(s.dir)
        self._s_rpc.set(s.rpcserver)
        self._s_ua.set(s.ua)
        self._s_sync.set(s.syncdownload)
        self._s_merge.set(s.automerge)
        self._s_delete.set(s.autodelete)
        self._s_backup.set(s.backupurl)

    def _browse_dir(self):
        initial = self._s_dir.get() or os.path.expanduser("~")
        chosen = filedialog.askdirectory(initialdir=initial)
        if chosen:
            self._s_dir.set(chosen)

    def _save_settings(self, *, silent=False):
        data = {
            "dir": self._s_dir.get(),
            "sessdata": self._v_sess.get(),
            "rpcserver": self._s_rpc.get(),
            "syncdownload": self._s_sync.get(),
            "automerge": self._s_merge.get(),
            "autodelete": self._s_delete.get(),
            "ua": self._s_ua.get(),
            "quality": -1,
            "backupurl": self._s_backup.get(),
        }
        with open("settings.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        import settings as s
        importlib.reload(s)

        if not silent:
            messagebox.showinfo("設定", "設定已儲存！")

    # ── Download ──────────────────────────────────────────────────────────────

    def _start_download(self):
        if self._is_downloading:
            messagebox.showwarning("下載中", "目前仍有下載任務進行中，請稍候。")
            return

        vid = self._v_id.get().strip()
        if not vid:
            messagebox.showerror("錯誤", "請輸入影片 ID！")
            return

        sessdata = self._v_sess.get().strip()
        quality = QUALITY_OPTIONS.get(self._v_quality.get(), -1)
        range_str = self._v_range.get().strip()

        self._save_settings(silent=True)

        self._is_downloading = True
        self._btn_dl.config(state=tk.DISABLED)
        self._lbl_status.config(text="下載中...", foreground="#1e6fcc")

        self._orig_stdout = sys.stdout
        sys.stdout = _StdoutToQueue(self._log_q)

        threading.Thread(
            target=self._download_worker,
            args=(vid, sessdata, quality, range_str),
            daemon=True,
        ).start()

    def _download_worker(self, vid: str, sessdata: str, quality: int, range_str: str):
        try:
            import settings as s
            import download as d
            importlib.reload(s)
            importlib.reload(d)

            low = vid.lower()
            if low.startswith("av"):
                result = d.download_by_aid(
                    aid=vid[2:], sessdata=sessdata, quality=quality, range_str=range_str or "")
            elif low.startswith("bv"):
                result = d.download_by_bvid(
                    bvid=vid, sessdata=sessdata, quality=quality, range_str=range_str or "")
            elif low.startswith("md"):
                result = d.download_by_mdid(
                    mdid=vid[2:], sessdata=sessdata, quality=quality, range_str=range_str or "")
            elif low.startswith("ss"):
                result = d.download_by_ssid(
                    ssid=vid[2:], sessdata=sessdata, quality=quality, range_str=range_str or "")
            elif low.startswith("ep"):
                result = d.download_by_epid(
                    epid=vid[2:], sessdata=sessdata, quality=quality, range_str=range_str or "")
            else:
                print("無法識別的 ID 格式！請使用 BV / AV / MD / SS / EP 開頭的 ID。")
                self._log_q.put(("done", False))
                return

            self._log_q.put(("done", result.get("code", 1) == 0))
        except Exception as exc:
            print(f"發生例外錯誤: {exc}")
            self._log_q.put(("done", False))

    def _poll_queue(self):
        try:
            while True:
                kind, payload = self._log_q.get_nowait()
                if kind == "log":
                    self._append_log(payload)
                elif kind == "done":
                    self._on_download_done(payload)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_queue)

    def _on_download_done(self, success: bool):
        sys.stdout = self._orig_stdout
        self._is_downloading = False
        self._btn_dl.config(state=tk.NORMAL)
        if success:
            self._lbl_status.config(text="完成", foreground="#2a9d2a")
            self._append_log("\n下載任務完成！\n")
        else:
            self._lbl_status.config(text="失敗", foreground="#cc2222")
            self._append_log("\n下載任務失敗，請查看上方日誌。\n")

    def _append_log(self, text: str):
        self._log_widget.config(state=tk.NORMAL)
        self._log_widget.insert(tk.END, text)
        self._log_widget.see(tk.END)
        self._log_widget.config(state=tk.DISABLED)

    def _clear_log(self):
        self._log_widget.config(state=tk.NORMAL)
        self._log_widget.delete("1.0", tk.END)
        self._log_widget.config(state=tk.DISABLED)


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
