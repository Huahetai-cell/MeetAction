"""Run with Playwright installed and Edge (or pass BROWSER=chromium)."""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import load_workbook
from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
url = sys.argv[1] if len(sys.argv) > 1 else (root / "web/index.html").as_uri()
pictures = root / "docs/images"


def check(page):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url, wait_until="load", timeout=45000)

    def click(text):
        page.get_by_role("button", name=text, exact=True).first.click(timeout=7000)

    def metric(idx, expected):
        expect(page.locator(".metric strong").nth(idx)).to_have_text(expected)

    def ask(text):
        field = page.get_by_label("输入会议指令")
        field.fill(text)
        field.press("Enter")

    def image(name):
        if os.getenv("SCREENSHOTS"):
            page.screenshot(path=pictures / (name + ".png"), full_page=True)

    metric(2, "1")
    image("demo")
    click("智能体回放")
    click("3 调整排期")
    expect(page.locator(".playback code")).to_have_count(6)
    image("replay")
    click("任务看板")
    page.get_by_label("按负责人筛选").select_option(label="小林")
    page.get_by_label("仅看时间冲突").check()
    expect(page.locator("#total")).to_contain_text("1 / 共 5")
    click("清空筛选")
    click("截止时间轴")
    expect(page.locator(".lineitem")).to_have_count(5)
    click("智能工作台")
    click("解决冲突")
    metric(2, "0")
    ask("刚才那个任务交给小陈")
    expect(page.locator(".row").last.locator(".avatar")).to_have_attribute(
        "title", "小陈"
    )
    click("完成设计")
    metric(3, "20%")
    click("撤销")
    metric(3, "0%")
    ask("数据库设计已完成")
    metric(3, "20%")
    page.reload()
    metric(3, "20%")
    click("导出成果")
    with TemporaryDirectory() as tmp:
        for fmt, label in [("xlsx", "Excel 分工表"), ("md", "Markdown 纪要")]:
            with page.expect_download(timeout=8000) as dl:
                click(label)
            path = Path(tmp) / ("report." + fmt)
            dl.value.save_as(path)
            if fmt == "xlsx":
                ws = load_workbook(path).active
                assert (ws["C6"].value, ws["E2"].value, ws["D5"].value) == (
                    "小陈",
                    "已完成",
                    "2026-12-24",
                )
            else:
                assert "撰写博客|小陈|2026-12-25" in path.read_text("utf8")
    click("关闭")
    click("新建会议")
    page.locator("[name=title]").fill("课程设计")
    page.locator("[name=notes]").fill(
        "测试接口 | 小李 | 2026-12-23\n接口联调 | 小吴 | 2026-12-22 | 1"
    )
    click("检查并创建")
    metric(2, "1")
    ask("T02 改到2026-12-26")
    metric(2, "0")
    page.locator(".task").first.click()
    page.locator("[name=dep]").select_option("2")
    click("保存修改")
    expect(page.locator("#err")).to_contain_text("循环")
    click("取消")
    click("重置示例")
    page.locator("#modal [data-act=confirm]").click()
    metric(2, "1")
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.locator("#menu").click()
    click("任务看板")
    expect(page.locator(".lane")).to_have_count(3)
    assert not errors, errors


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel=os.getenv("BROWSER", "msedge"), headless=True
        )
        page = browser.new_page(viewport={"width": 1440, "height": 920})
        check(page)
        browser.close()
        print("PASS", url)
