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
            expect(page.get_by_role("heading", name="预约与日历")).to_be_visible()
            expect(page.get_by_text("当天还没有预约。")).to_be_visible()

            page.get_by_role("button", name="项目管理").click()
            page.get_by_role("button", name="新增项目").click()
            page.get_by_label("项目名称").fill("验收护理")
            page.get_by_label("价格（元）").fill("298")
            png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jPioAAAAASUVORK5CYII=")
            thumbnail = {"name": "step.png", "mimeType": "image/png", "buffer": png}
            page.get_by_role("button", name="添加步骤").click()
            page.get_by_role("button", name="添加步骤").click()
            first, second = (page.locator(".workflow-step").nth(index) for index in range(2))
            first.get_by_label("步骤内容").fill("保湿")
            first.get_by_label("流程图片").set_input_files(thumbnail)
            expect(first.get_by_alt_text("流程图片预览")).to_be_visible()
            second.get_by_label("步骤内容").fill("清洁")
            second.get_by_label("流程图标").select_option("icon:cleanse")
            second.get_by_role("button", name="上移").click()
            expect(first.get_by_label("步骤内容")).to_have_value("清洁")
            expect(page.get_by_label("首页活动图（选填）")).to_have_count(0)
            page.get_by_label("设为首页主推").check()
            expect(page.get_by_label("首页活动图（选填）")).to_be_visible()
            page.get_by_label("首页主推标题（选填）").fill("冬日护理")
            page.get_by_label("项目封面（选填）").set_input_files({"name": "cover.png", "mimeType": "image/png", "buffer": png})
            expect(page.get_by_alt_text("项目封面预览")).to_be_visible()
            page.get_by_role("button", name="保存项目").click()
            expect(page.get_by_text("项目已保存。")).to_be_visible()
            catalog = client.get(f"/api/stores/{slug}/services").json()
            service = catalog[0]
            assert service["name"] == "验收护理" and service["price_cents"] == 29800
            assert service["steps"] == ["清洁", "保湿"] and service["featured_title"] == "冬日护理"
            assert service["featured_enabled"] and service["step_images"][0] == "icon:cleanse"
            assert client.get(service["step_images"][1]).content == png
            cover = client.get(service["cover"])
            assert cover.status_code == 200 and cover.content == png

            page.get_by_role("button", name="预约与日历").click()
            page.get_by_role("button", name="时段管理").click()
            field = page.get_by_label("到店日期")
            field.fill("")
            expect(page.get_by_text("请选择到店日期。")).to_be_visible()
            expect(field).to_be_visible()
            store = client.get(f"/api/stores/{slug}").json()
            future = (date.fromisoformat(store["today"]) + timedelta(days=2)).isoformat()
            field.fill(future)
            editor = page.locator(".editor")
            editor.get_by_label("接待上限").fill("2")
            editor.get_by_role("button", name="开放时段").click()
            expect(page.get_by_text("时段已开放。")).to_be_visible()
            row = page.get_by_role("article")
            expect(row).to_contain_text("待服务 0 / 2 位")
            expect(row.get_by_text("已保存")).to_be_visible()
            row.get_by_role("button", name="编辑上限").click()
            row.get_by_label("接待上限").fill("9")
            row.get_by_role("button", name="取消编辑").click()
            row.get_by_role("button", name="关闭", exact=True).click()
            expect(row).to_contain_text("已关闭 · 待服务 0 / 2 位")
            row.get_by_role("button", name="重新开放").click()
            expect(row).to_contain_text("开放中 · 待服务 0 / 2 位")
            row.get_by_role("button", name="编辑上限").click()
            row.get_by_label("接待上限").fill("3")
            row.get_by_role("button", name="保存上限").click()
            expect(row).to_contain_text("待服务 0 / 3 位")
            row.get_by_role("button", name="变更记录").click()
            expect(row.locator(".record-history")).to_contain_text("上限 3")

            slot = client.get(f"/api/stores/{slug}/slots?first={future}&last={future}").json()[0]
            bookings_url = f"/api/stores/{slug}/bookings"
            draft = {"slot_id": slot["id"], "service_id": service["id"], "request_id": str(uuid4())}
            booked = client.post(bookings_url, json=draft, headers=customer_headers)
            assert booked.status_code == 201, booked.text
            booking_id = booked.json()["id"]
            page.get_by_role("button", name="查看预约").click()
            record = page.get_by_role("article").filter(has_text=booking_id[:8])
            expect(record).to_contain_text("验收护理")
            expect(record).to_contain_text("待服务")
            expect(page.locator(".record-group > h2")).to_contain_text("10:00")
            page.get_by_role("button", name="按顾客").click()
            expect(page.locator(".record-group > h2")).to_contain_text(customer["profile"]["name"])
            page.get_by_role("button", name="顾客档案").click()
            page.get_by_label("搜索顾客").fill(customer["profile"]["id"])
            expect(page.get_by_role("article")).to_contain_text(customer["profile"]["id"])
            page.get_by_role("button", name="查看预约").click()
            expect(page.locator(".customer-history")).to_contain_text("验收护理")
            page.get_by_role("button", name="预约与日历").click()
            result = client.post(f"{bookings_url}/{booking_id}/cancel", headers=customer_headers)
            assert result.status_code == 200, result.text
            page.reload()
            page.get_by_label("到店日期").fill(future)
            expect(record).to_contain_text("已取消")

            assert client.post(
                f"/api/manage/stores/{store['id']}/slots",
                json={"dates": [future], "starts_at": "14:00", "ends_at": "16:00", "capacity": 2},
                headers=owner_headers,
            ).status_code == 201
            later_slot = client.get(f"/api/stores/{slug}/slots?first={future}&last={future}").json()[1]
            draft.update(request_id=str(uuid4()), slot_id=later_slot["id"])
            second_booking = client.post(bookings_url, json=draft, headers=customer_headers)
            assert second_booking.status_code == 201, second_booking.text
            second_id = second_booking.json()["id"]
            page.get_by_role("button", name="时段管理").click()
            page.get_by_role("button", name="查看预约").click()
            expect(page.locator(".record-group > h2")).to_have_text(["10:00–12:00", "14:00–16:00"])
            page.get_by_role("button", name="按顾客").click()
            expect(page.locator(".record-group")).to_have_count(1)
            expect(page.locator(".record-group article")).to_have_count(2)
            second_record = page.get_by_role("article").filter(has_text=second_id[:8])
            second_record.get_by_role("button", name="标记完成").click()
            expect(second_record).to_contain_text("已完成")
            assert client.get(f"{bookings_url}/{second_id}", headers=customer_headers).json()["status"] == "completed"

            page.get_by_role("button", name="账号权限").click()
            owner_row = page.get_by_role("article").filter(has_text="当前账号")
            expect(owner_row).to_contain_text("店主")
            expect(owner_row.get_by_role("button", name="保存角色")).to_have_count(0)
            page.get_by_label("搜索账号").fill(customer["profile"]["id"])
            account = page.get_by_role("article").filter(has_text=customer["profile"]["id"])
            expect(page.get_by_role("article")).to_have_count(1)
            expect(account.locator(".status")).to_have_text("顾客")
            for role, label in (("staff", "店员"), ("owner", "店主"), ("customer", "顾客")):
                account.get_by_role("combobox").select_option(role)
                account.get_by_role("button", name="保存角色").click()
                expect(account.locator(".status")).to_have_text(label)
            page.get_by_label("按角色筛选").select_option("staff")
            expect(page.get_by_text("暂无匹配账号。")).to_be_visible()
            assert client.get("/api/auth/me", headers=customer_headers).json()["memberships"] == []

            page.set_viewport_size({"width": 390, "height": 844})
            expect(page.get_by_role("heading", name="账号权限")).to_be_visible()
            assert page.locator("html").evaluate("(el) => el.scrollWidth === el.clientWidth")
            page.get_by_role("button", name="退出").click()
            expect(page.get_by_role("heading", name="门店管理")).to_be_visible()
            assert not errors, errors
        finally:
            browser.close()
