"""
Demo: real GitHub API, real bearer-token auth.

Run without a token:
    python demo_github.py
    -> works, but shares a 60-requests/hour quota with the whole sandbox/IP.
       If that's exhausted you'll see a 403 with rate-limit details logged --
       that's the demo working correctly, not a bug.

Run with a token (recommended -- generate one at
https://github.com/settings/tokens, no scopes needed for public read access):
    export GITHUB_TOKEN=ghp_xxxxxxxxxxxx
    python demo_github.py
    -> 5,000 requests/hour instead of 60, and unlocks /user (who am I).
"""

import os
from client.github_client import GitHubClient


def main():
    token = os.environ.get("GITHUB_TOKEN")
    client = GitHubClient(token=token)

    print(f"\nRunning {'WITH' if token else 'WITHOUT'} a GITHUB_TOKEN\n")

    print("--- Rate limit status ---")
    status = client.rate_limit_status()
    core = status["rate"]
    print(f"  {core['remaining']}/{core['limit']} requests remaining this window")

    print("\n--- Public user lookup (no auth required) ---")
    try:
        user = client.get_user("torvalds")
        print(f"  {user['login']} | {user['public_repos']} public repos | {user['followers']} followers")
    except Exception as e:
        print(f"  Failed: {e}")
        print("  (If this is a 403, you've hit the unauthenticated rate limit --")
        print("   that IS the lesson. Set GITHUB_TOKEN and re-run to compare.)")

    if token:
        print("\n--- Authenticated 'who am I' (only possible with a token) ---")
        try:
            me = client.get_authenticated_user()
            print(f"  Authenticated as: {me['login']}")
        except Exception as e:
            print(f"  Failed: {e}")
    else:
        print("\n--- Skipping 'who am I' -- no token set, this endpoint requires one ---")

    print("\nCompare the log lines above to demo.py's output:")
    print("  - Same Bearer-token pattern in the Authorization header")
    print("  - But no /auth/token exchange step -- the PAT IS the token")
    print("  - Real rate-limit headers instead of a bare 401/429")


if __name__ == "__main__":
    main()
