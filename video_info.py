# 由 AID,BVID 获取视频信息
import requests
import settings
import bili_sign


def get_page_list(aid="", bvid="", sessdata=""):
    if not aid and not bvid:
        print("GetVideoInfo: 必须提供aid与bvid其中之一")
        return {"code": 1, "results": []}

    cookies = {"SESSDATA": sessdata} if sessdata.strip() else {}
    params = {"avid": aid} if aid else {"bvid": bvid}
    headers = bili_sign.make_headers()

    try:
        r1 = requests.get(
            "https://api.bilibili.com/x/web-interface/view",
            params=bili_sign.sign(params),
            cookies=cookies,
            headers=headers,
        )
        r1.raise_for_status()
        jsonobj1 = r1.json()

        r2 = requests.get(
            "https://api.bilibili.com/x/player/pagelist",
            params=params,
            cookies=cookies,
            headers=headers,
        )
        r2.raise_for_status()
        jsonobj2 = r2.json()
    except requests.exceptions.RequestException as e:
        print("GetVideoInfo: 请求错误:", e)
        return {"code": 1, "results": []}

    if jsonobj1["code"] == 0 and jsonobj2["code"] == 0:
        # 使用 API 回傳的實際 aid/bvid（避免傳入其中一個為空字串）
        real_aid = str(jsonobj1["data"]["aid"])
        real_bvid = jsonobj1["data"]["bvid"]
        title = jsonobj1["data"]["title"]
        results = []
        for data in jsonobj2["data"]:
            print(f"GetVideoInfo: 取得分P:{data['page']}，标题为:{data['part']}，CID:{data['cid']}")
            results.append({
                "title": title,
                "subtitle": f"{data['page']}.{data['part']}",
                "aid": real_aid,
                "bvid": real_bvid,
                "cid": data["cid"],
            })
        return {"code": 0, "results": results}
    else:
        if jsonobj1["code"] != 0:
            print(f"GetVideoInfo: 请求: {r1.url} 错误: {jsonobj1['message']}")
        if jsonobj2["code"] != 0:
            print(f"GetVideoInfo: 请求: {r2.url} 错误: {jsonobj2['message']}")
        return {"code": 1, "results": []}


if __name__ == '__main__':
    if settings.sessdata:
        sessdata = settings.sessdata
    else:
        sessdata = input("请输入SESSDATA: ")
    id = input("请输入BVID或AID: ")
    aid = ""
    bvid = ""
    if id.startswith("av") or id.startswith("AV"):
        aid = id[2:]
    elif id.startswith("bv") or id.startswith("BV"):
        bvid = id
    else:
        print("无法识别你的输入！")
        exit()
    get_page_list(aid=aid, bvid=bvid, sessdata=sessdata)
