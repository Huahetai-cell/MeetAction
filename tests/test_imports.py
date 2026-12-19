from io import BytesIO

import httpx
import pytest
from docx import Document
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from services import tencent
from services.imports import document, identify, public_notes


def test_docs():
    assert document("a.md", "会议".encode("gb18030")) == "会议"
    assert document("a.txt", "任务".encode("utf-8-sig")) == "任务"
    doc = Document()
    doc.add_paragraph("决定")
    doc.add_table(rows=1, cols=1).cell(0, 0).text = "小王负责测试"
    doc.add_paragraph("周五截止")
    buf = BytesIO()
    doc.save(buf)
    assert document("a.docx", buf.getvalue()) == "决定\n小王负责测试\n周五截止"


def test_pdf():
    pdf = PdfWriter()
    page = pdf.add_blank_page(600, 800)
    buf = BytesIO()
    pdf.write(buf)
    with pytest.raises(ValueError, match="OCR"):
        document("scan.pdf", buf.getvalue())
    obj = DecodedStreamObject()
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    obj.set_data(b"BT /F1 12 Tf 70 720 Td (Friday meeting) Tj ET")
    page[NameObject("/Contents")] = obj
    buf = BytesIO()
    pdf.write(buf)
    assert "Friday meeting" in document("a.pdf", buf.getvalue())


def test_links():
    _url, kind, meta = identify(
        "会议主题：项目排期\nhttps://meeting.tencent.com/dm/abc\n会议号：123-456-789\n密码：8888"
    )
    assert kind == "入会邀请" and "排期" in meta and "8888" not in meta
    assert identify("https://meeting.tencent.com/crm/record/test")[1] == "云录制 / 回顾"
    for bad in [
        "https://meeting.tencent.com.evil.invalid/",
        "https://meeting.tencent.com@127.0.0.1/",
        "https://meeting.tencent.com:8000/",
    ]:
        with pytest.raises(ValueError):
            identify(bad)


def test_public(monkeypatch):
    def fake(request):
        if request.url.path == "/redirect":
            return httpx.Response(302, headers={"location": "https://127.0.0.1/"})
        content = (
            "请先登录"
            if request.url.path == "/login"
            else "周四组会讨论项目分工，小陈负责数据库，周五截止。"
        )
        return httpx.Response(
            200,
            headers={"Content-Type": "text/html"},
            text=f"<main>{content}<script>secret</script></main>",
        )

    client = httpx.Client
    monkeypatch.setattr(
        httpx, "Client", lambda **kw: client(transport=httpx.MockTransport(fake), **kw)
    )
    url = "https://meeting.tencent.com"
    text = public_notes(url + "/minutes")
    assert "小陈" in text and "secret" not in text
    for path in ["/redirect", "/login"]:
        with pytest.raises(ValueError):
            public_notes(url + path)


def test_oauth(monkeypatch):
    for k in ("CORP_ID", "SDK_ID", "SECRET", "REDIRECT_URI"):
        monkeypatch.setenv(
            "TENCENT_" + k, "https://example.org/cb" if k == "REDIRECT_URI" else "demo"
        )
    assert "state=abc" in tencent.authorize("abc")
    callback = "https://example.org/cb?state=abc&auth_code=xyz"
    with pytest.raises(ValueError):
        tencent.exchange(callback, "invalid")
    monkeypatch.setattr(
        httpx,
        "post",
        lambda *a, **kw: httpx.Response(
            200, json={"data": {"access_token": "token", "open_id": "oid"}}
        ),
    )
    auth = tencent.exchange(callback, "abc")

    def simulate(url, headers, params, timeout):
        assert headers["AccessToken"] == "token" and params["operator_id_type"] == 2
        if url.endswith("/records"):
            return httpx.Response(
                200,
                json={
                    "record_meetings": [
                        {
                            "subject": "组会",
                            "meeting_id": "456",
                            "record_files": [{"record_file_id": "789"}],
                        }
                    ]
                },
            )
        assert params["record_file_id"] == "789"
        return httpx.Response(
            200,
            json={
                "minutes": {
                    "paragraphs": [
                        {
                            "speaker_info": {"username": "小林"},
                            "sentences": [{"words": [{"text": "周五交付"}]}],
                        }
                    ]
                }
            },
        )

    monkeypatch.setattr(httpx, "get", simulate)
    result = tencent.records(auth, 0, 1, "")
    assert tencent.transcript(auth, result[0]) == "组会\n小林：周五交付"
