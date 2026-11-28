import os
import socket
import subprocess
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from threading import Thread
from time import monotonic, sleep
from unittest.mock import patch
from uuid import uuid4

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database import get_engine
from app.main import app


@contextmanager
def local_server(application: FastAPI, port: int = 0):
    server = uvicorn.Server(uvicorn.Config(application, log_level="warning", access_log=False))
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", port))
        origin = f"http://127.0.0.1:{listener.getsockname()[1]}"
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = monotonic() + 5
            while not server.started and thread.is_alive() and monotonic() < deadline:
                sleep(0.05)
            if not server.started:
                raise RuntimeError("Local smoke-test server did not start.")
            yield origin
        finally:
            server.should_exit = True
            thread.join(5)


@unittest.skipUnless(os.environ.get("DATABASE_URL"), "Configure DATABASE_URL to run PostgreSQL integration tests.")
class AuthTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        self.namespace = f"test-{uuid4()}"
        self.store = None
        self.addCleanup(self.cleanup_database)

    def cleanup_database(self) -> None:
        with get_engine().begin() as connection:
            if self.store:
                connection.execute(text("DELETE FROM schedule_events WHERE store_id = :id"), {"id": self.store})
                connection.execute(text("DELETE FROM bookings WHERE store_id = :id"), {"id": self.store})
                connection.execute(text("DELETE FROM store_slots WHERE store_id = :id"), {"id": self.store})
                connection.execute(text("DELETE FROM services WHERE store_id = :id"), {"id": self.store})
                connection.execute(text("DELETE FROM store_images WHERE store_id = :id"), {"id": self.store})
                connection.execute(text("DELETE FROM store_memberships WHERE store_id = :id"), {"id": self.store})
                connection.execute(text("DELETE FROM store_customers WHERE store_id = :id"), {"id": self.store})
                connection.execute(text("DELETE FROM stores WHERE id = :id"), {"id": self.store})
            users = connection.execute(text(
                "DELETE FROM login_identities WHERE namespace = :namespace RETURNING user_id"
            ), {"namespace": self.namespace}).scalars().all()
            for user in users:
                connection.execute(text("DELETE FROM manager_logins WHERE approved_user_id = :id"), {"id": user})
                connection.execute(text("DELETE FROM booking_requests WHERE user_id = :id"), {"id": user})
                connection.execute(text("DELETE FROM sessions WHERE user_id = :id"), {"id": user})
                connection.execute(text("DELETE FROM users WHERE id = :id"), {"id": user})

    def login(self, open_id: str) -> dict:
        with patch("app.auth.verified_wechat_identity", return_value=(self.namespace, open_id)):
            response = self.client.post("/api/auth/wechat", json={"code": "test-code"})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def headers(self, result: dict) -> dict[str, str]:
        return {"Authorization": f"Bearer {result['token']}"}

    def test_wechat_login_reuses_internal_id_and_logout_revokes_session(self) -> None:
        first, second = self.login("customer"), self.login("customer")
        self.assertEqual(first["profile"], second["profile"])
        self.assertEqual(first["profile"]["memberships"], [])
        self.assertNotEqual(first["token"], second["token"])
        self.assertEqual(self.client.post("/api/auth/logout", headers=self.headers(first)).status_code, 204)
        self.assertEqual(self.client.get("/api/auth/me", headers=self.headers(first)).status_code, 401)
        self.assertEqual(self.client.get("/api/auth/me", headers=self.headers(second)).status_code, 200)

    def test_name_is_self_reported_and_does_not_change_role(self) -> None:
        customer = self.login("customer")
        self.assertTrue(customer["profile"]["needs_name"])
        headers = self.headers(customer)
        invalid = self.client.post("/api/auth/me/name", json={"name": "123"}, headers=headers)
        self.assertEqual(invalid.status_code, 422)
        result = self.client.post("/api/auth/me/name", json={"name": "  张明  "}, headers=headers)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["name"], "张明")
        self.assertFalse(result.json()["needs_name"])
        self.assertEqual(result.json()["memberships"], [])

    def test_manager_login_requires_approval_and_originating_browser_key(self) -> None:
        owner, customer = self.login("owner"), self.login("customer")
        self.create_store(owner["profile"]["id"])
        browser = TestClient(app, base_url="https://testserver")
        url = "/api/auth/manager"
        challenge = browser.post(url + "/start").json()
        approval = {"code": challenge["code"]}
        exchange = {"browser_key": challenge["browser_key"]}
        self.assertEqual(browser.post(url + "/exchange", json=exchange).json(), {"status": "pending"})
        self.assertEqual(self.client.post(url + "/approve", json=approval, headers=self.headers(customer)).status_code, 403)
        self.assertEqual(self.client.post(url + "/approve", json=approval, headers=self.headers(owner)).status_code, 204)
        self.assertEqual(self.client.post(url + "/approve", json=approval, headers=self.headers(owner)).status_code, 409)
        self.assertEqual(browser.post(url + "/exchange", json={"browser_key": "x" * 43}).status_code, 410)
        result = browser.post(url + "/exchange", json=exchange)
        self.assertEqual(result.json()["status"], "signed_in")
        self.assertIn("HttpOnly", result.headers["set-cookie"])
        self.assertIn("Secure", result.headers["set-cookie"])
        self.assertEqual(browser.get("/api/auth/me").json()["id"], owner["profile"]["id"])
        self.assertEqual(browser.post(url + "/exchange", json=exchange).status_code, 410)
        self.assertEqual(browser.post("/api/auth/logout").status_code, 204)
        self.assertEqual(browser.get("/api/auth/me").status_code, 401)

    def test_only_owner_grants_and_revokes_store_roles(self) -> None:
        manager, customer = self.login("owner"), self.login("customer")
        self.create_store(manager["profile"]["id"])
        url = f"/api/manage/stores/{self.store}/staff/{customer['profile']['id']}"
        self.assertEqual(self.client.put(url, headers=self.headers(customer)).status_code, 403)
        self.assertEqual(self.client.put(url, headers=self.headers(manager)).status_code, 204)
        profile = self.client.get("/api/auth/me", headers=self.headers(customer)).json()
        self.assertEqual(profile["memberships"][0]["role"], "staff")
        browser = TestClient(app, base_url="https://testserver")
        challenge = browser.post("/api/auth/manager/start").json()
        approval = self.client.post("/api/auth/manager/approve", json={"code": challenge["code"]},
                                    headers=self.headers(customer))
        self.assertEqual(approval.status_code, 204)
        exchange = browser.post("/api/auth/manager/exchange", json={"browser_key": challenge["browser_key"]})
        self.assertEqual(exchange.status_code, 200)
        services_url = f"/api/manage/stores/{self.store}/services"
        self.assertEqual(browser.get(services_url).status_code, 200)
        self.assertEqual(self.client.delete(url, headers=self.headers(manager)).status_code, 204)
        self.assertEqual(browser.get(services_url).status_code, 403)
        self.assertEqual(self.client.get("/api/auth/me", headers=self.headers(customer)).json()["memberships"], [])

    def test_owner_can_list_store_accounts_and_change_roles_safely(self) -> None:
        owner, other, outsider = (self.login(name) for name in ("owner", "other", "outsider"))
        owner_id, other_id, outsider_id = (item["profile"]["id"] for item in (owner, other, outsider))
        self.create_store(owner_id)
        headers, other_headers = self.headers(owner), self.headers(other)
        url = f"/api/manage/stores/{self.store}/accounts"
        with patch("app.auth.verified_wechat_identity", return_value=(self.namespace, "other")):
            login = self.client.post("/api/auth/wechat", json={"code": "test-code", "store_slug": self.namespace})
        self.assertEqual(login.status_code, 200, login.text)
        self.assertEqual({row["id"]: row["role"] for row in self.client.get(url, headers=headers).json()},
                         {owner_id: "owner", other_id: "customer"})
        self.assertEqual(self.client.get(url, headers=other_headers).status_code, 403)
        self.assertEqual(self.client.put(f"{url}/{outsider_id}/role", json={"role": "staff"},
                                         headers=headers).status_code, 404)
        self.assertEqual(self.client.put(f"{url}/{owner_id}/role", json={"role": "customer"},
                                         headers=headers).status_code, 409)
        for role in ("staff", "owner", "customer"):
            result = self.client.put(f"{url}/{other_id}/role", json={"role": role}, headers=headers)
            self.assertEqual(result.status_code, 204, result.text)
            entry = next(row for row in self.client.get(url, headers=headers).json() if row["id"] == other_id)
            self.assertEqual(entry["role"], role)
            self.assertEqual(self.client.get(url, headers=other_headers).status_code, 200 if role == "owner" else 403)
        self.assertEqual(self.client.get("/api/auth/me", headers=other_headers).json()["memberships"], [])

    def create_store(self, owner_id: str) -> None:
        with get_engine().begin() as connection:
            self.store = connection.scalar(text("""
                INSERT INTO stores (slug, name, timezone) VALUES (:slug, '测试门店', 'Asia/Shanghai')
                RETURNING id
            """), {"slug": self.namespace})
            connection.execute(text("""
                INSERT INTO store_memberships (store_id, user_id, role) VALUES (:store, :user, 'owner')
            """), {"store": self.store, "user": owner_id})

    def test_store_updates_are_visible_to_customers(self) -> None:
        owner = self.login("owner")
        self.create_store(owner["profile"]["id"])
        headers = self.headers(owner)
        manage = f"/api/manage/stores/{self.store}"
        public = f"/api/stores/{self.namespace}"
        service = {"name": "护理", "duration_minutes": 60, "price_cents": 29800,
                   "steps": ["清洁", "保湿"], "step_images": ["icon:cleanse", ""], "featured_title": "冬日护理"}
        result = self.client.post(f"{manage}/services", json=service, headers=headers)
        self.assertEqual(result.status_code, 201, result.text)
        service_id = result.json()["id"]
        self.assertEqual(self.client.get(f"{public}/services").json()[0]["price_cents"], 29800)
        self.assertEqual(self.client.get(f"{public}/services").json()[0]["steps"], ["清洁", "保湿"])
        replacement = self.client.post(f"{manage}/services", json={**service, "name": "新护理"}, headers=headers)
        self.assertEqual(replacement.status_code, 201, replacement.text)
        featured = [row for row in self.client.get(f"{public}/services").json() if row["featured_enabled"]]
        self.assertEqual({row["id"] for row in featured}, {service_id, replacement.json()["id"]})
        self.assertTrue(all(row["step_images"] == ["icon:cleanse", ""] for row in featured))
        disabled = self.client.put(f"{manage}/services/{service_id}",
                                   json={**service, "featured_enabled": False}, headers=headers)
        self.assertEqual(disabled.status_code, 200, disabled.text)
        self.assertFalse(disabled.json()["featured_enabled"])
        self.assertEqual(disabled.json()["featured_title"], "冬日护理")
        self.client.put(f"{manage}/services/{replacement.json()['id']}",
                        json={**service, "active": False}, headers=headers)
        result = self.client.put(f"{manage}/services/{service_id}",
                                 json={**service, "active": False}, headers=headers)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(self.client.get(f"{public}/services").json(), [])

        day = (date.today() + timedelta(days=2)).isoformat()
        batch = {"dates": [day], "starts_at": "10:00", "ends_at": "12:00", "capacity": 2}
        result = self.client.post(f"{manage}/slots", json=batch, headers=headers)
        self.assertEqual(result.status_code, 201, result.text)
        slot_id = result.json()["ids"][0]
        self.assertEqual(self.client.post(f"{manage}/slots", json=batch, headers=headers).status_code, 409)
        slots_url = f"{public}/slots?first={day}&last={day}"
        self.assertEqual(self.client.get(slots_url).json()[0]["remaining"], 2)
        result = self.client.put(f"{manage}/slots/{slot_id}",
                                 json={"capacity": 2, "is_open": False}, headers=headers)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(self.client.get(slots_url).json()[0]["status"], "closed")

    def test_customer_directory_is_store_scoped_and_owner_only(self) -> None:
        owner, customer, outsider = (self.login(name) for name in ("owner", "customer", "outsider"))
        self.create_store(owner["profile"]["id"])
        customer_headers = self.headers(customer)
        owner_headers = self.headers(owner)
        directory = f"/api/manage/stores/{self.store}/customers"
        result = self.client.post("/api/auth/me/name", json={"name": "王晓", "store_slug": self.namespace},
                                   headers=customer_headers)
        self.assertEqual(result.status_code, 200, result.text)
        customer_id = customer["profile"]["id"]
        entries = self.client.get(directory, headers=owner_headers).json()
        self.assertEqual([(row["id"], row["name"]) for row in entries], [(customer_id, "王晓")])
        self.assertEqual(self.client.get(directory, headers=customer_headers).status_code, 403)
        self.assertEqual(self.client.get(f"{directory}/{customer_id}/bookings", headers=owner_headers).json(), [])
        outsider_id = outsider["profile"]["id"]
        self.assertEqual(self.client.get(f"{directory}/{outsider_id}/bookings", headers=owner_headers).status_code, 404)

    def test_booking_capacity_retry_and_customer_isolation(self) -> None:
        owner, first, second = (self.login(name) for name in ("owner", "first", "second"))
        self.create_store(owner["profile"]["id"])
        manage = f"/api/manage/stores/{self.store}"
        public = f"/api/stores/{self.namespace}"
        owner_headers = self.headers(owner)
        service = {"name": "护理", "duration_minutes": 60, "price_cents": 29800}
        service_id = self.client.post(f"{manage}/services", json=service, headers=owner_headers).json()["id"]
        days = [(date.today() + timedelta(days=offset)).isoformat() for offset in (2, 3)]
        slots = self.client.post(f"{manage}/slots", headers=owner_headers, json={
            "dates": days, "starts_at": "10:00", "ends_at": "12:00", "capacity": 1,
        }).json()["ids"]
        url = f"{public}/bookings"
        bodies = [{"slot_id": slots[0], "service_id": service_id, "request_id": str(uuid4())}
                  for _ in (first, second)]

        def book(index: int):
            return self.client.post(url, json=bodies[index], headers=self.headers((first, second)[index]))

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(book, (0, 1)))
        self.assertEqual(sorted(response.status_code for response in results), [201, 409])
        winner_index = next(index for index, response in enumerate(results) if response.status_code == 201)
        winner, loser = ((first, second)[index] for index in (winner_index, 1 - winner_index))
        winner_headers, loser_headers = self.headers(winner), self.headers(loser)
        record = results[winner_index].json()
        detail = f"{url}/{record['id']}"
        self.assertEqual(book(winner_index).json(), record)
        self.assertEqual(self.client.get(detail, headers=loser_headers).status_code, 404)
        self.assertEqual(self.client.get(url, headers=loser_headers).json(), [])
        self.assertEqual(self.client.get(f"{manage}/bookings?first={days[0]}&last={days[1]}",
                                         headers=loser_headers).status_code, 403)

        second_record = self.client.post(url, headers=loser_headers, json={
            **bodies[1 - winner_index], "slot_id": slots[1],
        }).json()
        move = {"slot_id": slots[1], "request_id": str(uuid4())}
        self.assertEqual(self.client.post(detail + "/move", json=move, headers=winner_headers).status_code, 409)
        self.assertEqual(self.client.get(detail, headers=winner_headers).json()["slot_id"], slots[0])
        self.assertEqual(self.client.post(f"{url}/{second_record['id']}/cancel",
                                          headers=loser_headers).status_code, 200)
        self.assertEqual(self.client.put(f"{manage}/services/{service_id}", headers=owner_headers,
                                         json={**service, "price_cents": 32800}).status_code, 200)
        moved = self.client.post(detail + "/move", json=move, headers=winner_headers).json()
        self.assertEqual((moved["id"], moved["slot_id"], moved["price_cents"]), (record["id"], slots[1], 29800))
        board = self.client.get(f"{manage}/bookings?first={days[0]}&last={days[1]}", headers=owner_headers)
        self.assertEqual({row["status"] for row in board.json()}, {"scheduled", "cancelled"})

    def test_closing_window_keeps_booking_and_started_window_disallows_changes(self) -> None:
        owner, customer = self.login("owner"), self.login("customer")
        self.create_store(owner["profile"]["id"])
        owner_headers, customer_headers = self.headers(owner), self.headers(customer)
        manage, public = f"/api/manage/stores/{self.store}", f"/api/stores/{self.namespace}"
        service = self.client.post(f"{manage}/services", headers=owner_headers, json={
            "name": "护理", "duration_minutes": 60, "price_cents": 29800,
        }).json()
        today = date.fromisoformat(self.client.get(public).json()["today"])
        dates = [(today + timedelta(days=offset)).isoformat() for offset in (2, 3)]
        slots = self.client.post(f"{manage}/slots", headers=owner_headers, json={
            "dates": dates, "starts_at": "10:00", "ends_at": "12:00", "capacity": 2,
        }).json()["ids"]
        payload = {"request_id": str(uuid4()), "service_id": service["id"], "slot_id": slots[0]}
        response = self.client.post(f"{public}/bookings", headers=customer_headers, json=payload)
        self.assertEqual(response.status_code, 201)
        detail = f"{public}/bookings/{response.json()['id']}"
        closed = self.client.put(f"{manage}/slots/{slots[0]}", headers=owner_headers,
                                 json={"capacity": 2, "is_open": False})
        self.assertEqual(closed.status_code, 200)
        self.assertEqual(self.client.get(detail, headers=customer_headers).json()["status"], "scheduled")
        self.assertEqual(self.client.post(f"{public}/bookings", headers=customer_headers,
                                         json={**payload, "request_id": str(uuid4())}).status_code, 409)
        with get_engine().begin() as connection:
            connection.execute(text("""
                UPDATE store_slots SET is_open = true, starts_at = now() - interval '1 minute',
                    ends_at = now() + interval '1 hour' WHERE id = :slot
            """), {"slot": slots[0]})
        self.assertEqual(self.client.post(f"{public}/bookings", headers=customer_headers,
                                         json={**payload, "request_id": str(uuid4())}).status_code, 409)
        self.assertEqual(self.client.post(detail + "/move", headers=customer_headers,
                                         json={"request_id": str(uuid4()), "slot_id": slots[1]}).status_code, 409)
        self.assertEqual(self.client.post(detail + "/cancel", headers=customer_headers).status_code, 409)
        self.assertEqual(self.client.get(detail, headers=customer_headers).json()["slot_id"], slots[0])

    def test_open_in_progress_slot_releases_capacity_and_preserves_history(self) -> None:
        owner, first, second = (self.login(role) for role in ("owner", "first", "second"))
        self.create_store(owner["profile"]["id"])
        headers = self.headers(owner)
        manage, public = f"/api/manage/stores/{self.store}", f"/api/stores/{self.namespace}"
        service = self.client.post(f"{manage}/services", headers=headers, json={
            "name": "护理", "duration_minutes": 60, "price_cents": 29800,
        }).json()["id"]
        today = date.fromisoformat(self.client.get(public).json()["today"])
        days = [(today + timedelta(days=n)).isoformat() for n in (1, 2)]
        slot, target = self.client.post(f"{manage}/slots", headers=headers, json={
            "dates": days, "starts_at": "10:00", "ends_at": "12:00", "capacity": 1,
        }).json()["ids"]

        def book(customer):
            return self.client.post(f"{public}/bookings", headers=self.headers(customer), json={
                "request_id": str(uuid4()), "slot_id": slot, "service_id": service,
            })

        first_booking = book(first).json()["id"]
        with get_engine().begin() as connection:
            connection.execute(text("""
                UPDATE store_slots SET starts_at = now() - interval '1 minute',
                    ends_at = now() + interval '80 minutes' WHERE id = :slot
            """), {"slot": slot})
        availability = f"{public}/slots?first={today - timedelta(days=1)}&last={today}&service_id={service}"
        self.assertEqual(self.client.get(availability).json()[0]["status"], "full")
        self.assertEqual(book(second).status_code, 409)
        self.assertEqual(self.client.post(f"{manage}/bookings/{first_booking}/complete",
                                          headers=headers).status_code, 200)
        self.assertEqual(self.client.get(availability).json()[0]["remaining"], 1)
        result = book(second)
        self.assertEqual(result.status_code, 201, result.text)
        self.assertIsNotNone(result.json()["arrive_by"])
        booking = result.json()["id"]
        result = self.client.put(f"{manage}/slots/{slot}", headers=headers,
                                 json={"capacity": 1, "is_open": False})
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(self.client.get(availability).json()[0]["status"], "closed")
        changed = self.client.post(f"{manage}/bookings/{booking}/change", headers=headers,
                                   json={"slot_id": target, "reason": "顾客同意改期"})
        self.assertEqual(changed.status_code, 200, changed.text)
        self.assertEqual(changed.json()["id"], booking)
        self.assertEqual(changed.json()["slot_id"], target)
        self.assertIsNone(changed.json()["arrive_by"])
        events = self.client.get(f"{manage}/schedule-history/{booking}", headers=headers).json()
        self.assertEqual(events[0]["details"]["before"]["id"], slot)
        self.assertEqual(events[0]["reason"], "顾客同意改期")
        self.assertEqual(self.client.get(f"{manage}/schedule-history/{slot}", headers=headers).json()[0]["action"],
                         "slot_updated")
        self.assertEqual(self.client.get(f"{public}/bookings/{first_booking}",
                                        headers=self.headers(first)).json()["status"], "completed")

        cancel_url = f"{manage}/bookings/{booking}/change"
        self.assertEqual(self.client.post(cancel_url, headers=headers, json={"reason": " "}).status_code, 422)
        self.assertEqual(self.client.post(cancel_url, headers=self.headers(second),
                                          json={"reason": "无权限"}).status_code, 403)
        cancelled = self.client.post(cancel_url, headers=headers, json={"reason": "门店临时停业"})
        self.assertEqual(cancelled.status_code, 200, cancelled.text)
        self.assertEqual(cancelled.json()["status"], "cancelled")

    @unittest.skipUnless(os.environ.get("MINI_PROGRAM_SMOKE_BUILD"), "Provide the compiled API-mode mini program.")
    def test_compiled_mini_program_and_manager_share_booking_records(self) -> None:
        owner = self.login("owner")
        self.create_store(owner["profile"]["id"])
        with get_engine().begin() as connection:
            connection.execute(text("UPDATE stores SET slug = 'suyantang-live-smoke' WHERE id = :store"),
                               {"store": self.store})

        script = Path(__file__).resolve().parents[2] / "frontend" / "scripts" / "verify-live.cjs"
        with patch("app.auth.verified_wechat_identity", side_effect=lambda code: (self.namespace, code)):
            with local_server(app, port=8765) as origin:
                result = subprocess.run(
                    ["node", str(script), os.environ["MINI_PROGRAM_SMOKE_BUILD"], origin],
                    capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                print(result.stdout.strip())

    @unittest.skipUnless(os.environ.get("MANAGER_SMOKE_BUILD"), "Provide the compiled manager website.")
    def test_manager_website_in_browser(self) -> None:
        from manager_browser import verify_manager_page

        owner, customer = self.login("owner"), self.login("customer")
        self.create_store(owner["profile"]["id"])
        website = FastAPI()
        website.include_router(app.router)
        website.mount("/manager", StaticFiles(directory=os.environ["MANAGER_SMOKE_BUILD"], html=True))
        with local_server(website) as origin:
            verify_manager_page(origin, self.client, self.namespace, self.headers(owner),
                                customer, self.headers(customer))
