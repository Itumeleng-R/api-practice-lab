"""
API Client
----------
A client for the Mock Identity API that demonstrates real implementation
patterns you'll reuse against NetIQ/OpenText and most enterprise REST APIs:

- OAuth2 client-credentials token acquisition
- Token caching + automatic refresh before/after expiry
- Automatic retry-once on 401 (in case the token expired mid-flight)
- Structured, log-style output for every request (method, endpoint,
  status, latency) — useful habit carried over from SIEM/log-analysis work
"""

import time
import logging
from dataclasses import dataclass, field
from typing import Optional

import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("api_client")


@dataclass
class TokenCache:
    access_token: Optional[str] = None
    expires_at: float = 0.0

    def is_valid(self) -> bool:
        # 5s safety margin so we refresh slightly before actual expiry
        return bool(self.access_token) and time.time() < (self.expires_at - 5)


class APIClient:
    def __init__(self, base_url: str, client_id: str, client_secret: str):
        self.base_url = base_url.rstrip("/")
        self.client_id = client_id
        self.client_secret = client_secret
        self._token_cache = TokenCache()
        self.session = requests.Session()

    # ---------- Auth ----------

    def _fetch_token(self) -> None:
        resp = self.session.post(
            f"{self.base_url}/auth/token",
            data={
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
            },
        )
        resp.raise_for_status()
        payload = resp.json()
        self._token_cache = TokenCache(
            access_token=payload["access_token"],
            expires_at=time.time() + payload["expires_in"],
        )
        logger.info("Acquired new access token (expires in %ss)", payload["expires_in"])

    def _get_token(self) -> str:
        if not self._token_cache.is_valid():
            self._fetch_token()
        return self._token_cache.access_token

    # ---------- Core request wrapper ----------

    def _request(self, method: str, path: str, retry: bool = True, **kwargs) -> requests.Response:
        url = f"{self.base_url}{path}"
        headers = kwargs.pop("headers", {})
        headers["Authorization"] = f"Bearer {self._get_token()}"

        start = time.perf_counter()
        resp = self.session.request(method, url, headers=headers, **kwargs)
        latency_ms = (time.perf_counter() - start) * 1000

        logger.info(
            "%s %s -> %s (%.1fms)", method, path, resp.status_code, latency_ms
        )

        if resp.status_code == 401 and retry:
            logger.warning("Got 401, forcing token refresh and retrying once")
            self._token_cache = TokenCache()  # invalidate cache
            return self._request(method, path, retry=False, **kwargs)

        resp.raise_for_status()
        return resp

    # ---------- Public API methods ----------

    def list_users(self) -> list[dict]:
        return self._request("GET", "/api/v1/users").json()["users"]

    def get_user(self, user_id: str) -> dict:
        return self._request("GET", f"/api/v1/users/{user_id}").json()

    def create_user(self, username: str, role: str, active: bool = True) -> dict:
        return self._request(
            "POST",
            "/api/v1/users",
            json={"username": username, "role": role, "active": active},
        ).json()
