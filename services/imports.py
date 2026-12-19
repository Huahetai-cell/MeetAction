import os
import re
from functools import lru_cache
from io import BytesIO
from urllib.parse import urljoin, urlsplit
from zipfile import ZipFile

import httpx
from bs4 import BeautifulSoup

from db.database import folder

MB = 1024**2
HOSTS = {
    "meeting.tencent.com",
    "meeting.qq.com",
    "voovmeeting.com",
    "www.voovmeeting.com",
}
FALLBACK = "页面没有可直接读取的纪要正文。若需登录、密码或动态加载，请使用官方同步，或在腾讯会议导出文档后上传。"


def document(name, data):
    if len(data) > 20 * MB:
        raise ValueError("文档不能超过 20 MB")
    ext = name.lower().split(".")[-1]
    stream = BytesIO(data)
    if ext in ("txt", "md"):
        try:
            result = data.decode("utf-8-sig")
        except UnicodeError:
            result = data.decode("gb18030")
    elif ext == "docx":
        from docx import Document
        from docx.table import Table

        with ZipFile(stream) as archive:
            if sum(i.file_size for i in archive.infolist()) > 80 * MB:
                raise ValueError("Word 文档展开后过大，请拆分")
        lines = []
        for item in Document(stream).iter_inner_content():
            if isinstance(item, Table):
                lines.extend(" | ".join(c.text for c in row.cells) for row in item.rows)
            else:
                lines.append(item.text)
        result = "\n".join(lines)
    elif ext == "pdf":
        from pypdf import PdfReader

        reader = PdfReader(stream)
        if reader.is_encrypted:
            raise ValueError("请上传未加密的 PDF")
        if len(reader.pages) > 150:
            raise ValueError("请将 PDF 拆分为每份不超过 150 页")
        pages = [(p.extract_text() or "").strip() for p in reader.pages]
        if not any(pages):
            raise ValueError("PDF 没有可提取的文字，扫描件请先做 OCR")
        result = "\n\n".join(
            p or f"【第 {n} 页未提取到文字，请核对】" for n, p in enumerate(pages, 1)
        )
    else:
        raise ValueError("请上传 TXT、MD、DOCX 或 PDF")
    if not result.strip() or "\x00" in result:
        raise ValueError("没有可读取的文字，请检查文件编码和格式")
    return result.strip()


def validate_url(url):
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname not in HOSTS
        or parsed.port not in (443, None)
        or parsed.username is not None
        or "\\" in url
        or len(url) > 4096
    ):
        raise ValueError("仅支持腾讯会议官方 HTTPS 分享地址，请检查域名。")
    return parsed


def identify(source):
    match = re.search(r'https://[^\s<>“”"。，；（）【】]+', source)
    if not match:
        raise ValueError("请粘贴包含 https:// 的腾讯会议链接")
    url = match[0].rstrip(".,;)]")
    path = validate_url(url).path.lower()
    kind = "腾讯会议分享"
    if path.startswith(("/dm/", "/join/", "/invite/")):
        kind = "入会邀请"
    elif path.startswith("/crm/") or "record" in path or "replay" in path:
        kind = "云录制 / 回顾"
    elif "minute" in path or "transcript" in path or "summary" in path:
        kind = "会议纪要"
    fields = re.findall(
        r"(?m)^\s*(?:会议主题|会议时间|会议号|#腾讯会议)[：:][^\r\n]*", source
    )
    return url, kind, "\n".join(x.strip() for x in fields if "https://" not in x)


def public_notes(url):
    with httpx.Client(timeout=10, follow_redirects=False, trust_env=False) as client:
        for _ in range(4):
            validate_url(url)
            with client.stream("GET", url) as response:
                if response.is_redirect:
                    url = urljoin(url, response.headers["location"])
                    continue
                if response.status_code != 200:
                    raise ValueError(FALLBACK)
                mime = response.headers.get("content-type", "").split(";")[0].strip()
                if mime not in (
                    "text/plain",
                    "text/html",
                    "text/markdown",
                    "application/pdf",
                ):
                    raise ValueError(FALLBACK)
                data = bytearray()
                for chunk in response.iter_bytes(65536):
                    data.extend(chunk)
                    if len(data) > 5 * MB:
                        raise ValueError("页面超过 5 MB，请下载纪要后上传文档")
                if mime != "text/html":
                    return document(
                        "notes.pdf" if mime == "application/pdf" else "notes.txt",
                        bytes(data),
                    )
                soup = BeautifulSoup(bytes(data), "html.parser", from_encoding="utf-8")
                for el in soup.select(
                    "script,style,nav,footer,noscript,form,header,[hidden]"
                ):
                    el.decompose()
                body = (
                    soup.select_one(
                        "article,.minutes-content,.transcript-content,.summary-content"
                    )
                    or soup.select_one("main")
                    or soup.body
                )
                text = body.get_text("\n", strip=True) if body else ""
                if (
                    len(text) < 20
                    or re.search(
                        "登录后|请先登录|请输入密码|暂无权限|无权访问|开启JavaScript",
                        text,
                    )
                    or not re.search(
                        "待办|决议|讨论|负责|截止|行动项|发言人|会议内容|[0-9]{2}:[0-9]{2}:",
                        text,
                    )
                ):
                    raise ValueError(FALLBACK)
                return text
    raise ValueError(FALLBACK)


@lru_cache(maxsize=1)
def speech_model():
    from faster_whisper import WhisperModel

    model = os.getenv("WHISPER_MODEL") or "tiny"
    cache = str(folder() / "whisper")
    options = {"device": "cpu", "compute_type": "int8", "download_root": cache}
    try:
        return WhisperModel(model, local_files_only=True, **options)
    except (OSError, RuntimeError, ValueError):
        return WhisperModel(model, **options)


def transcribe(data, language):
    if len(data) > 100 * MB:
        raise ValueError("录音超过 100 MB，请先拆分")
    import av

    with av.open(BytesIO(data)) as media:
        if not media.streams.audio:
            raise ValueError("文件没有音轨")
        if not media.duration or media.duration > av.time_base * 3600:
            raise ValueError("无法确认时长或超过 60 分钟，请分段导出后重试")
    segments, _ = speech_model().transcribe(
        BytesIO(data), language=language, beam_size=3, vad_filter=True
    )
    lines = [
        f"[{int(s.start) // 60:02}:{int(s.start) % 60:02}] {s.text.strip()}"
        for s in segments
        if s.text.strip()
    ]
    if not lines:
        raise ValueError("未识别到语音，请检查录音或切换语言")
    return "\n".join(lines)
