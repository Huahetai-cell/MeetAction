import os
import secrets
import time
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx


def config():
    return {
        k: os.getenv("TENCENT_" + k, "")
        for k in ("CORP_ID", "SDK_ID", "SECRET", "REDIRECT_URI")
    }


def authorize(state):
    c = config()
    if not all(c.values()) or not c["REDIRECT_URI"].startswith("https://"):
        raise ValueError("请在 .env 配置腾讯会议 OAuth 应用及已登记的 HTTPS 回调地址")
    return "https://meeting.tencent.com/marketplace/authorize.html?" + urlencode(
        {
            "corp_id": c["CORP_ID"],
            "sdk_id": c["SDK_ID"],
            "redirect_uri": c["REDIRECT_URI"],
            "state": state,
        }
    )


def exchange(callback, state):
    c = config()
    uri = urlsplit(callback.strip())
    expected = urlsplit(c["REDIRECT_URI"])
    query = parse_qs(uri.query)
    if (
        not state
        or query.get("state") != [state]
        or not query.get("auth_code")
        or (uri.scheme, uri.netloc, uri.path)
        != (expected.scheme, expected.netloc, expected.path)
    ):
        raise ValueError("回调地址或授权状态不匹配，请从当前窗口重新授权")
    response = httpx.post(
        "https://meeting.tencent.com/wemeet-webapi/v2/oauth2/oauth/access_token",
        json={
            "sdk_id": c["SDK_ID"],
            "secret": c["SECRET"],
            "auth_code": query["auth_code"][0],
        },
        timeout=15,
    )
    if response.status_code != 200:
        raise ValueError("授权失败，请检查应用配置并重新授权")
    data = response.json().get("data", {})
    if not data.get("open_id") or not data.get("access_token"):
        raise ValueError("授权码无效或已过期，请重新授权")
    return data["open_id"], data["access_token"]


def query_api(path, auth, params):
    oid, token = auth
    headers = {
        "Content-Type": "application/json",
        "OpenId": oid,
        "AccessToken": token,
        "X-TC-Timestamp": str(int(time.time())),
        "X-TC-Nonce": str(secrets.randbelow(2147483646) + 1),
    }
    response = httpx.get(
        "https://api.meeting.qq.com/v1/records" + path,
        headers=headers,
        params={**params, "operator_id": oid, "operator_id_type": 2},
        timeout=20,
    )
    if response.status_code != 200 or response.json().get("error_info"):
        raise ValueError(
            "查询失败，请检查账号版本、授权有效期和回顾权限。也可以导出文档后上传。"
        )
    return response.json()


def records(auth, kind, page, code):
    end = int(time.time())
    params = {
        "start_time": end - 30 * 86400,
        "end_time": end,
        "page_size": 20,
        "page": page,
        "query_record_type": kind,
    }
    if code:
        if not code.isdigit():
            raise ValueError("会议号只能填写数字")
        params["meeting_code"] = code
    data = query_api("", auth, params)
    return [
        (m.get("subject") or "未命名会议", m.get("meeting_id"), r["record_file_id"])
        for m in data.get("record_meetings", [])
        for r in m.get("record_files", [])
        if r.get("record_file_id")
    ]


def transcript(auth, record):
    subject, mid, file_id = record
    params = {"record_file_id": file_id}
    if mid:
        params["meeting_id"] = mid
    data = query_api("/transcripts/details", auth, params)
    lines = []
    for p in data.get("minutes", {}).get("paragraphs", []):
        name = (p.get("speaker_info") or {}).get("username") or "发言人"
        text = "".join(
            w.get("text", "")
            for s in p.get("sentences", [])
            for w in s.get("words", [])
        )
        if text.strip():
            lines.append(name + "：" + text)
    if not lines or data.get("more"):
        raise ValueError("未取得完整逐字稿，请确认转写已完成，或导出文件后上传")
    return subject + "\n" + "\n".join(lines)
