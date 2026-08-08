"""
GitHub API Client
------------------
Same shape as client/api_client.py, but pointed at a REAL API with REAL
OAuth2-style bearer tokens, so you can compare the simulated version
against production behavior.

Key differences from the mock client, worth noticing:

1. No token *endpoint* to call here. A GitHub Personal Access Token (PAT)
   is a long-lived credential you generate once in GitHub's UI — it IS
   the bearer token, there's no client_id/client_secret exchange step.
   (GitHub OAuth Apps DO have a real exchange flow — see
   github_device_flow.py for that — but PATs are the simplest way to
   get a real bearer token into a script.)
2. Real rate limiting. GitHub tells you your quota via response headers
   (X-RateLimit-Remaining, X-RateLimit-Reset) instead of just a bare
   429. Production clients should read and respect these.
3. Unauthenticated requests still work (60/hour), just at a much lower
   rate limit than authenticated ones (5,000/hour) — useful for seeing
   the *difference* auth makes without needing a token at all.

Usage:
    export GITHUB_TOKEN=ghp_xxxxxxxxxxxx   # optional
    python demo_github.py
"""

import logging
import os
import time

import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("github_client")


class GitHubClient:
    def __init__(self, token: str | None = None):
        self.base_url = "https://api.github.com"
        self.token = token
        self.session = requests.Session()

    def _headers(self) -> dict:
        headers = {"Accept": "application/vnd.github+json"}
        if self.token:
            # This is the exact same Bearer scheme as our mock client --
            # the difference is entirely in how the token was obtained.
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _request(self, method: str, path: str, **kwargs) -> requests.Response:
        url = f"{self.base_url}{path}"
        start = time.perf_counter()
        resp = self.session.request(method, url, headers=self._headers(), **kwargs)
        latency_ms = (time.perf_counter() - start) * 1000

        remaining = resp.headers.get("X-RateLimit-Remaining")
        limit = resp.headers.get("X-RateLimit-Limit")
        auth_state = "authenticated" if self.token else "unauthenticated"

        logger.info(
            "%s %s -> %s (%.1fms) | %s | rate limit: %s/%s remaining",
            method, path, resp.status_code, latency_ms, auth_state, remaining, limit,
        )

        if resp.status_code == 403 and remaining == "0":
            reset_ts = resp.headers.get("X-RateLimit-Reset")
            logger.warning(
                "Rate limit exhausted. Resets at unix timestamp %s (in %ss)",
                reset_ts,
                int(reset_ts) - int(time.time()) if reset_ts else "?",
            )

        resp.raise_for_status()
        return resp

    def get_user(self, username: str) -> dict:
        return self._request("GET", f"/users/{username}").json()

    def get_authenticated_user(self) -> dict:
        """Requires a token -- there's no username for 'who am I'."""
        if not self.token:
            raise ValueError("get_authenticated_user requires a token")
        return self._request("GET", "/user").json()

    def list_public_repos(self, username: str, per_page: int = 5) -> list[dict]:
        return self._request(
            "GET", f"/users/{username}/repos", params={"per_page": per_page, "sort": "updated"}
        ).json()

    def rate_limit_status(self) -> dict:
        return self._request("GET", "/rate_limit").json()


if __name__ == "__main__":
    token = os.environ.get("GITHUB_TOKEN")
    client = GitHubClient(token=token)
    print(client.rate_limit_status())
