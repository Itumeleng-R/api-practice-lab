"""
Mock Identity API Server
-------------------------
Simulates the shape of an enterprise identity/provisioning API
(loosely modeled on how NetIQ Identity Manager / Access Manager behave):

- OAuth2 "client credentials" token endpoint
- Short-lived access tokens (forces the client to handle expiry/refresh)
- Bearer-token-protected CRUD endpoints for a "users" resource

Run with:
    uvicorn server.main:app --reload --port 8000
"""

import time
import uuid
from typing import Optional

from fastapi import FastAPI, Form, Header, HTTPException, status
from pydantic import BaseModel

from server import db

app = FastAPI(title="Mock Identity API", version="1.0.0")


@app.on_event("startup")
def on_startup():
    db.init_db()

# --- "Registered" client credentials (in a real system: DB-backed, hashed) ---
VALID_CLIENTS = {
    "lab-client-id": "lab-client-secret",
}

# --- Token store: token -> expiry timestamp ---
ACTIVE_TOKENS: dict[str, float] = {}
TOKEN_TTL_SECONDS = 30  # deliberately short so you have to handle refresh

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class User(BaseModel):
    username: str
    role: str
    active: bool = True


def _verify_token(authorization: Optional[str]) -> None:
    """Shared bearer-token check used by every protected endpoint."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or malformed Authorization header",
        )
    token = authorization.split(" ", 1)[1]
    expiry = ACTIVE_TOKENS.get(token)
    if expiry is None:
        raise HTTPException(status_code=401, detail="Invalid token")
    if time.time() > expiry:
        del ACTIVE_TOKENS[token]
        raise HTTPException(status_code=401, detail="Token expired")


@app.post("/auth/token", response_model=TokenResponse)
def issue_token(
    grant_type: str = Form(...),
    client_id: str = Form(...),
    client_secret: str = Form(...),
):
    """OAuth2 'client credentials' grant — the standard machine-to-machine flow."""
    if grant_type != "client_credentials":
        raise HTTPException(400, "Unsupported grant_type")
    if VALID_CLIENTS.get(client_id) != client_secret:
        raise HTTPException(401, "Invalid client credentials")

    token = uuid.uuid4().hex
    ACTIVE_TOKENS[token] = time.time() + TOKEN_TTL_SECONDS
    return TokenResponse(access_token=token, expires_in=TOKEN_TTL_SECONDS)


@app.get("/api/v1/users")
def api_list_users(authorization: Optional[str] = Header(None)):
    _verify_token(authorization)
    return {"users": db.list_users()}


@app.get("/api/v1/users/{user_id}")
def api_get_user(user_id: str, authorization: Optional[str] = Header(None)):
    _verify_token(authorization)
    user = db.get_user(user_id)
    if not user:
        raise HTTPException(404, "User not found")
    return user


@app.post("/api/v1/users", status_code=201)
def api_create_user(user: User, authorization: Optional[str] = Header(None)):
    _verify_token(authorization)
    if db.username_exists(user.username):
        raise HTTPException(409, f"Username '{user.username}' already exists")
    return db.create_user(user.username, user.role, user.active)


@app.get("/health")
def health():
    return {"status": "ok"}
