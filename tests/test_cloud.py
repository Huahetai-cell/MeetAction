from streamlit.testing.v1 import AppTest

from db.database import ROOT, workspace


def test_cloud_isolation(tmp_path, monkeypatch):
    monkeypatch.setenv("MEET_DATA", str(tmp_path))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("MEET_ACCESS_CODE", raising=False)

    def start():
        return AppTest.from_file(str(ROOT / "cloud.py"), default_timeout=45).run()

    assert start().error
    monkeypatch.setenv("MEET_ACCESS_CODE", "课堂-test")

    def login():
        page = start()
        page.text_input[0].set_value("wrong")
        page.button[0].click().run()
        assert page.error and not page.text_area
        page.text_input[0].set_value("课堂-test")
        page.button[0].click().run()
        assert not page.exception and page.text_area
        return page

    def press(page, label):
        next(b for b in page.button if b.label == label).click().run()
        assert not page.exception

    a = login()
    press(a, "生成任务草稿")
    assert a.session_state.mid
    b = login()
    assert not b.session_state.mid
    assert a.session_state["_workspace"].name != b.session_state["_workspace"].name
    assert a.run().session_state.mid
    press(a, "清空本次会话")
    assert a.text_input and not a.text_area
    assert not list(tmp_path.iterdir())
    assert workspace.get() is None
