import os
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database import get_engine
from app.main import app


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
                connection.execute(text("DELETE FROM store_memberships WHERE store_id = :id"), {"id": self.store})
                connection.execute(text("DELETE FROM stores WHERE id = :id"), {"id": self.store})
            users = connection.execute(text(
                "DELETE FROM login_identities WHERE namespace = :namespace RETURNING user_id"
            ), {"namespace": self.namespace}).scalars().all()
            for user in users:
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

    def test_only_owner_grants_and_revokes_store_roles(self) -> None:
        manager, customer = self.login("owner"), self.login("customer")
        with get_engine().begin() as connection:
            self.store = connection.scalar(text("""
                INSERT INTO stores (slug, name, timezone) VALUES (:slug, '测试门店', 'Asia/Shanghai')
                RETURNING id
            """), {"slug": self.namespace})
            connection.execute(text("""
                INSERT INTO store_memberships (store_id, user_id, role) VALUES (:store, :user, 'owner')
            """), {"store": self.store, "user": manager["profile"]["id"]})
        url = f"/api/manage/stores/{self.store}/staff/{customer['profile']['id']}"
        self.assertEqual(self.client.put(url, headers=self.headers(customer)).status_code, 403)
        self.assertEqual(self.client.put(url, headers=self.headers(manager)).status_code, 204)
        profile = self.client.get("/api/auth/me", headers=self.headers(customer)).json()
        self.assertEqual(profile["memberships"][0]["role"], "staff")
        self.assertEqual(self.client.delete(url, headers=self.headers(manager)).status_code, 204)
        self.assertEqual(self.client.get("/api/auth/me", headers=self.headers(customer)).json()["memberships"], [])
