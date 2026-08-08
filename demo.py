"""
Demo: exercises the full client -> server flow.

Run the server first, in a separate terminal:
    uvicorn server.main:app --reload --port 8000

Then run this:
    python demo.py

Note: the server persists data in identity.db across restarts (see
server/db.py). This script creates a new user each run using a unique,
timestamped username so repeated runs don't collide with earlier ones.
Delete identity.db any time you want to reset back to the two seed users.
"""

import time
from client.api_client import APIClient

BASE_URL = "http://127.0.0.1:8000"


def main():
    client = APIClient(
        base_url=BASE_URL,
        client_id="lab-client-id",
        client_secret="lab-client-secret",
    )

    print("\n--- 1. List existing users (triggers first token fetch) ---")
    users = client.list_users()
    for u in users:
        print(f"  {u}")

    print("\n--- 2. Create a new user ---")
    # Unique username per run, since the server now persists data across
    # restarts -- a fixed name would collide on the second run.
    unique_username = f"demo.user.{int(time.time())}"
    new_user = client.create_user(username=unique_username, role="analyst")
    print(f"  Created: {new_user}")

    print("\n--- 3. Fetch that user by id ---")
    fetched = client.get_user(new_user["id"])
    print(f"  Fetched: {fetched}")

    print("\n--- 4. Proactive refresh: wait past expiry, call again ---")
    print("  (server tokens expire after 30s — sleeping 32s)")
    print("  The client checks token validity BEFORE sending, so it refreshes")
    print("  quietly here rather than getting a 401 back.")
    time.sleep(32)
    users_after_expiry = client.list_users()
    print(f"  Still works. User count: {len(users_after_expiry)}")

    print("\n--- 5. Reactive refresh: simulate a token going bad mid-flight ---")
    print("  (e.g. server-side revocation) to trigger the actual 401 -> refresh -> retry path")
    client._token_cache.access_token = "deliberately-invalid-token"
    # Keep expires_at valid so is_valid() still returns True and the client
    # trusts its cache -- forcing the server to be the one that says no.
    users_after_bad_token = client.list_users()
    print(f"  Recovered via retry. User count: {len(users_after_bad_token)}")

    print("\nDone. Check the log lines above:")
    print("  - Step 4 shows a quiet proactive refresh (no 401 in the log)")
    print("  - Step 5 shows GET -> 401 -> 'forcing token refresh' -> GET -> 200")


if __name__ == "__main__":
    main()
