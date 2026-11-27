from unittest import TestCase
from unittest.mock import patch

import httpx
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.auth import verified_wechat_identity
from app.main import app


class WechatGatewayTests(TestCase):
    def setUp(self) -> None:
        config = patch.dict("os.environ", {"WECHAT_APP_ID": "test-appid", "WECHAT_APP_SECRET": "test-app-secret"})
        config.start()
        self.addCleanup(config.stop)

    def connect(self, handler):
        client = httpx.Client(transport=httpx.MockTransport(handler))
        self.addCleanup(client.close)
        gateway = patch("app.auth.httpx.get", side_effect=client.get)
        gateway.start()
        self.addCleanup(gateway.stop)

    def test_exchanges_code_only_with_wechat_and_discards_wechat_session_key(self) -> None:
        def upstream(request: httpx.Request) -> httpx.Response:
            self.assertEqual((request.method, request.url.scheme, request.url.host, request.url.path),
                             ("GET", "https", "api.weixin.qq.com", "/sns/jscode2session"))
            self.assertEqual(dict(request.url.params), {
                "appid": "test-appid", "secret": "test-app-secret", "js_code": "temporary-code",
                "grant_type": "authorization_code",
            })
            return httpx.Response(200, json={"openid": "test-openid", "session_key": "wechat-private-key"})

        self.connect(upstream)
        self.assertEqual(verified_wechat_identity("temporary-code"), ("test-appid", "test-openid"))

    def test_invalid_code_returns_safe_error_without_accessing_database(self) -> None:
        self.connect(lambda request: httpx.Response(200, json={
            "errcode": 40029, "errmsg": "upstream details",
        }))
        response = TestClient(app).post("/api/auth/wechat", json={"code": "expired-code"})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {"detail": "微信登录凭证无效，请重试。"})

    def test_gateway_timeout_is_distinct_from_invalid_credentials(self) -> None:
        def timeout(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("upstream connection failed", request=request)

        self.connect(timeout)
        with self.assertRaises(HTTPException) as failure:
            verified_wechat_identity("temporary-code")
        self.assertEqual(failure.exception.status_code, 502)
        self.assertEqual(failure.exception.detail, "暂时无法连接微信，请重试。")

    def test_incomplete_upstream_response_is_gateway_error(self) -> None:
        self.connect(lambda request: httpx.Response(200, json={"session_key": "wechat-private-key"}))
        response = TestClient(app).post("/api/auth/wechat", json={"code": "temporary-code"})
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json(), {"detail": "微信登录响应异常。"})

    def test_secret_is_required_before_contacting_wechat(self) -> None:
        with patch.dict("os.environ", {"WECHAT_APP_SECRET": ""}), patch("app.auth.httpx.get") as gateway:
            response = TestClient(app).post("/api/auth/wechat", json={"code": "temporary-code"})
        gateway.assert_not_called()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "微信登录暂未配置。"})
