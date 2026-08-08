"""
GitHub OAuth2 Device Authorization Flow (RFC 8628)
----------------------------------------------------
This is the REAL multi-step OAuth2 exchange, as opposed to a
Personal Access Token (which skips the exchange entirely).

Unlike the "Authorization Code" flow (the one that needs a web server
to catch a redirect), Device Flow is designed for CLIs and headless
scripts: you show the user a code, they enter it in a browser, and you
poll GitHub until they approve it. NetIQ/Access Manager style systems
often support an analogous flow for CLI tooling, so this is worth
understanding even though today you're using it against GitHub.

SETUP (one-time, ~2 minutes):
1. Go to https://github.com/settings/developers -> "New OAuth App"
2. Fill in any name/homepage/callback URL (callback isn't used by device
   flow, but GitHub requires the field -- e.g. http://localhost)
3. After creating it, tick "Enable Device Flow" in the app settings
4. Copy the Client ID (no client secret needed for this flow)

RUN:
    export GITHUB_CLIENT_ID=your_client_id_here
    python client/github_device_flow.py
"""

import os
import time

import requests

DEVICE_CODE_URL = "https://github.com/login/device/code"
TOKEN_URL = "https://github.com/login/oauth/access_token"


def request_device_code(client_id: str, scope: str = "read:user") -> dict:
    resp = requests.post(
        DEVICE_CODE_URL,
        data={"client_id": client_id, "scope": scope},
        headers={"Accept": "application/json"},
    )
    resp.raise_for_status()
    return resp.json()


def poll_for_token(client_id: str, device_code: str, interval: int) -> dict:
    """Poll GitHub until the user approves the device code (or it expires)."""
    while True:
        time.sleep(interval)
        resp = requests.post(
            TOKEN_URL,
            data={
                "client_id": client_id,
                "device_code": device_code,
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            },
            headers={"Accept": "application/json"},
        )
        payload = resp.json()

        if "access_token" in payload:
            return payload

        error = payload.get("error")
        if error == "authorization_pending":
            print("  ...still waiting for you to approve in the browser")
            continue
        elif error == "slow_down":
            interval += 5
            continue
        else:
            raise RuntimeError(f"Device flow failed: {payload}")


def main():
    client_id = os.environ.get("GITHUB_CLIENT_ID")
    if not client_id:
        print("Set GITHUB_CLIENT_ID first -- see the module docstring for setup steps.")
        return

    print("Requesting device code from GitHub...")
    device = request_device_code(client_id)

    print(f"\n1. Open: {device['verification_uri']}")
    print(f"2. Enter this code: {device['user_code']}")
    print(f"\nWaiting for approval (expires in {device['expires_in']}s)...\n")

    token_payload = poll_for_token(
        client_id, device["device_code"], device["interval"]
    )
    print("\nApproved! Received a real OAuth2 access token.")
    print(f"Token type: {token_payload.get('token_type')}")
    print(f"Scope granted: {token_payload.get('scope')}")
    print("\nYou can now pass this token into GitHubClient(token=...) directly.")


if __name__ == "__main__":
    main()
