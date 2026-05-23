# BilibiliDownloader NiceGUI

一個以 Python + NiceGUI 建構的 B 站影片下載工具，提供簡潔的網頁介面，支援掃碼登入、網址自動解析、多種 ID 格式與畫質選擇。

A Bilibili video downloader built with Python and NiceGUI. Features a clean web UI, QR code login, automatic URL parsing, and support for multiple ID formats and quality levels.

---

## 功能特色 Features

- **網頁 UI** — 以 NiceGUI 驅動，啟動後自動開啟瀏覽器，無需命令列操作
- **網址自動解析** — 貼上任意 Bilibili 網址，自動擷取影片 ID
- **Cookie 快速填入** — 貼上完整 Cookie 字串，自動擷取 SESSDATA
- **QR Code 掃碼登入** — 在下載頁點擊「掃碼登入」，用 Bilibili App 掃描即可自動填入 SESSDATA
- **多格式支援** — BV 號、AV 號（番劇：MD / SS / EP）全部支援
- **畫質選擇** — 可指定畫質代碼，或留空自動選最高畫質
- **分集範圍** — 支援 `1-5`、`3` 等範圍格式，僅下載指定集數
- **自動合併** — 下載完成後，Aria2 → FFmpeg 自動將視訊 + 音訊合併為 `.mp4`
- **WBI 簽名** — 自動為 API 請求附加 `wts` / `w_rid` 簽名，繞過 412 反爬限制

---

## 環境需求 Requirements

| 工具 | 說明 |
|------|------|
| [Python 3.10+](https://www.python.org/downloads/) | 執行環境 |
| [Aria2](https://aria2.github.io/) | 負責實際下載，須以 RPC 模式啟動 |
| [FFmpeg](https://ffmpeg.org/download.html) | 合併視訊與音訊 |

---

## 安裝步驟 Installation

### 1. 安裝 Python 套件

```bash
pip install -r requirements.txt
```

### 2. 啟動 Aria2（開啟 RPC）

```bash
aria2c --enable-rpc --rpc-listen-all=true --rpc-listen-port=6800
```

> Windows 用戶可直接使用專案內附的 `aria2c.exe`。

### 3. 安裝 FFmpeg

從 [ffmpeg.org](https://ffmpeg.org/download.html) 下載後，將 `ffmpeg.exe` 放入專案目錄，或加入系統 PATH。

---

## 使用方式 Usage

### 啟動 Web UI（推薦）

```bash
python app.py
```

程式會自動尋找可用 Port（從 7860 開始）並開啟瀏覽器。

**下載頁操作流程：**

1. 將 Bilibili 網址或 ID（`BVxxxxxxxx`、`avxxxxxxx`、`ssXX`…）貼入「影片 ID」欄位
2. 需要高畫質或番劇？點擊「掃碼登入」用 App 掃描，或手動填入 SESSDATA / Cookie
3. 選擇畫質（留空 = 自動最高）與分集範圍（留空 = 全部）
4. 點擊「開始下載」，下方日誌即時顯示進度

### 純命令列

```bash
python download.py
```

---

## 支援的 ID 格式 Supported ID Formats

| 格式 | 範例 | 說明 |
|------|------|------|
| BVID | `BV1xXoVYPERi` | 普通影片 BV 號 |
| AID  | `av170001`      | 普通影片 AV 號 |
| MDID | `md28228752`    | 番劇 Media ID |
| SSID | `ss12`          | 番劇 Season ID |
| EPID | `ep84776`       | 番劇單集 Episode ID |

---

## 畫質代碼 Quality Codes

| 代碼 | 畫質 |
|------|------|
| 127  | 8K 超高清 |
| 126  | 杜比視界 |
| 125  | HDR 真彩 |
| 120  | 4K 超清 |
| 116  | 1080P60 |
| 112  | 1080P+ |
| 80   | 1080P |
| 64   | 720P |
| 32   | 480P |
| 16   | 360P |

> 高畫質（1080P+以上）需登入帳號。

---

## 設定說明 Settings

設定儲存於 `settings.json`（首次執行自動生成）。

| 欄位 | 說明 | 預設值 |
|------|------|--------|
| `dir` | 下載儲存目錄 | `D:\Download` |
| `sessdata` | Bilibili 登入憑證 | `""` |
| `rpcserver` | Aria2 RPC 位址 | `http://localhost:6800/rpc` |
| `syncdownload` | 同步等待下載完成 | `true` |
| `automerge` | 自動合併視訊音訊 | `true` |
| `autodelete` | 合併後刪除原始 .m4s | `true` |
| `quality` | 預設畫質代碼（-1 自動最高） | `-1` |
| `backupurl` | 使用備用下載網址 | `false` |

---

## 專案結構 Project Structure

```
.
├── app.py            # NiceGUI 網頁 UI 主程式
├── bili_sign.py      # WBI 簽名（wts / w_rid）
├── download.py       # 下載排程與流程控制
├── download_info.py  # 取得 DASH 下載網址
├── video_info.py     # 普通影片資訊 (AID / BVID)
├── bangumi_info.py   # 番劇資訊 (MDID / SSID / EPID)
├── process.py        # FFmpeg 視訊合併
├── settings.py       # 設定讀寫
├── requirements.txt  # Python 套件清單
└── aria2-*/          # 附帶的 Aria2 執行檔（Windows）
```

---

## 聲明 Disclaimer

本專案僅供學習與個人研究使用，請勿用於任何商業或違法用途。使用本工具下載的內容請遵守 Bilibili 使用者協議及相關法律法規。作者不承擔任何因使用本專案而產生的法律責任。

This project is for personal learning and research only. Do not use it for commercial or illegal purposes. Content downloaded using this tool must comply with Bilibili's Terms of Service and applicable laws. The author assumes no legal responsibility for any use of this project.
