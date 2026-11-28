"""Optional browser acceptance checks against a temporary, local FastAPI server."""

import os
import base64
from datetime import date, timedelta
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright


def verify_manager_page(origin, client, slug, owner_headers, customer, customer_headers):
    with sync_playwright() as playwright:
        executable = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE")
        browser = playwright.chromium.launch(headless=True, executable_path=executable)
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("dialog", lambda dialog: dialog.accept())
            page.goto(origin + "/manager/")
            page.wait_for_load_state("networkidle")
            expect(page.get_by_role("heading", name="门店管理")).to_be_visible()
            page.get_by_role("button", name="生成登录码").click()
            code_text = page.locator(".login-code code")
            expect(code_text).to_be_visible()
            code = code_text.inner_text().replace(" ", "")
            result = client.post("/api/auth/manager/approve", json={"code": code}, headers=owner_headers)
            assert result.status_code == 204, result.text
            expect(page.get_by_role("heading", name="预约列表")).to_be_visible()
            expect(page.get_by_text("当天还没有预约。")).to_be_visible()

            page.get_by_role("button", name="项目管理").click()
            page.get_by_role("button", name="新增项目").click()
            page.get_by_label("项目名称").fill("验收护理")
            page.get_by_label("价格（元）").fill("298")
            page.get_by_label("服务流程（每行一步）").fill("清洁\n保湿")
            page.get_by_label("首页主推标题（填了即主推）").fill("冬日护理")
            png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jPioAAAAASUVORK5CYII=")
            page.get_by_label("项目封面（选填）").set_input_files({"name": "cover.png", "mimeType": "image/png", "buffer": png})
            expect(page.get_by_alt_text("项目封面预览")).to_be_visible()
            page.get_by_role("button", name="保存项目").click()
            expect(page.get_by_text("项目已保存。")).to_be_visible()
            catalog = client.get(f"/api/stores/{slug}/services").json()
            service = catalog[0]
            assert service["name"] == "验收护理" and service["price_cents"] == 29800
            assert service["steps"] == ["清洁", "保湿"] and service["featured_title"] == "冬日护理"
            cover = client.get(service["cover"])
            assert cover.status_code == 200 and cover.content == png

            page.get_by_role("button", name="门店日历").click()
            field = page.get_by_label("到店日期")
            field.fill("")
            expect(page.get_by_text("请选择到店日期。")).to_be_visible()
            expect(field).to_be_visible()
            today = client.get(f"/api/stores/{slug}").json()["today"]
            future = (date.fromisoformat(today) + timedelta(days=2)).isoformat()
            field.fill(future)
            editor = page.locator(".editor")
            editor.get_by_label("接待上限").fill("2")
            editor.get_by_role("button", name="开放时段").click()
            expect(page.get_by_text("时段已开放。")).to_be_visible()
            row = page.get_by_role("article")
            expect(row).to_contain_text("已预约 0 / 2 位")
            row.get_by_label("接待上限").fill("9")
            row.get_by_role("button", name="关闭", exact=True).click()
            expect(row).to_contain_text("已关闭 · 已预约 0 / 2 位")
            row.get_by_role("button", name="重新开放").click()
            expect(row).to_contain_text("开放中 · 已预约 0 / 2 位")

            slot = client.get(f"/api/stores/{slug}/slots?first={future}&last={future}").json()[0]
            bookings_url = f"/api/stores/{slug}/bookings"
            draft = {"slot_id": slot["id"], "service_id": service["id"], "request_id": str(uuid4())}
            booked = client.post(bookings_url, json=draft, headers=customer_headers)
            assert booked.status_code == 201, booked.text
            booking_id = booked.json()["id"]
            page.get_by_role("button", name="预约列表").click()
            record = page.get_by_role("article").filter(has_text=booking_id[:8])
            expect(record).to_contain_text("验收护理")
            expect(record).to_contain_text("待服务")
            result = client.post(f"{bookings_url}/{booking_id}/cancel", headers=customer_headers)
            assert result.status_code == 200, result.text
            page.reload()
            page.get_by_label("到店日期").fill(future)
            expect(record).to_contain_text("已取消")

            draft["request_id"] = str(uuid4())
            second_booking = client.post(bookings_url, json=draft, headers=customer_headers)
            assert second_booking.status_code == 201, second_booking.text
            second_id = second_booking.json()["id"]
            page.get_by_role("button", name="门店日历").click()
            page.get_by_role("button", name="预约列表").click()
            second_record = page.get_by_role("article").filter(has_text=second_id[:8])
            second_record.get_by_role("button", name="标记完成").click()
            expect(second_record).to_contain_text("已完成")
            assert client.get(f"{bookings_url}/{second_id}", headers=customer_headers).json()["status"] == "completed"

            page.get_by_role("button", name="店员权限").click()
            page.get_by_label("店员的素颜堂账号 ID").fill(customer["profile"]["id"])
            page.get_by_role("button", name="添加店员").click()
            expect(page.get_by_text("店员权限已授予。")).to_be_visible()
            page.get_by_role("button", name="撤销权限").click()
            expect(page.get_by_text("店员权限已撤销。")).to_be_visible()
            assert client.get("/api/auth/me", headers=customer_headers).json()["memberships"] == []

            page.set_viewport_size({"width": 390, "height": 844})
            expect(page.get_by_role("heading", name="店员权限")).to_be_visible()
            assert page.locator("html").evaluate("(el) => el.scrollWidth === el.clientWidth")
            page.get_by_role("button", name="退出").click()
            expect(page.get_by_role("heading", name="门店管理")).to_be_visible()
            assert not errors, errors
        finally:
            browser.close()
