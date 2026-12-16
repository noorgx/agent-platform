"""Identity: users, groups and teams, a dev token issuer, and token exchange.

Production swaps the issuer for Entra ID (same claims: sub, groups, team); the exchange step
stays: the agent never forwards the user's own token to a tool server, it gets a short-lived
token scoped to that one server, which names the agent as the actor (RFC 8693 style)."""

import time
import uuid
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from .config import settings

AGENT_CLIENT_ID = "agent-runtime"


@dataclass(frozen=True)
class User:
    id: str
    name: str
    groups: tuple[str, ...]
    team: str  # the team whose budget pays for this user's questions


USERS = {
    "alice": User("alice", "Alice Bakker", ("all-staff", "engineering"), "engineering"),
    "bob": User("bob", "Bob Meijer", ("all-staff", "finance"), "finance"),
    "carol": User("carol", "Carol Smit", ("all-staff", "hr"), "hr"),
    "dan": User("dan", "Dan Visser", ("all-staff", "sales"), "sales"),
    "erin": User("erin", "Erin de Boer", ("all-staff", "exec"), "exec"),
    # A pilot team with a tiny budget, to show the cost cap in action.
    "ivy": User("ivy", "Ivy Hendriks", ("all-staff",), "pilot"),
}


def ensure_signing_key(path: str = settings.signing_key_file) -> None:
    p = Path(path)
    if p.exists():
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    p.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        )
    )


@lru_cache
def _private_key():
    ensure_signing_key()
    return serialization.load_pem_private_key(Path(settings.signing_key_file).read_bytes(), password=None)


def kid() -> str:
    return "lab-1"


def jwks() -> dict:
    pub = _private_key().public_key()
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(pub, as_dict=True)
    jwk.update({"kid": kid(), "use": "sig", "alg": "RS256"})
    return {"keys": [jwk]}


def _sign(claims: dict, ttl: int) -> str:
    now = int(time.time())
    body = {"iss": settings.issuer, "iat": now, "exp": now + ttl, "jti": uuid.uuid4().hex, **claims}
    return jwt.encode(body, _private_key(), algorithm="RS256", headers={"kid": kid()})


def issue_user_token(user: User, ttl: int = 3600) -> str:
    return _sign(
        {
            "sub": user.id,
            "aud": "agent-platform",
            "name": user.name,
            "groups": list(user.groups),
            "team": user.team,
        },
        ttl,
    )


def verify_user_token(token: str) -> User:
    claims = jwt.decode(
        token,
        _private_key().public_key(),
        algorithms=["RS256"],
        audience="agent-platform",
        issuer=settings.issuer,
    )
    user = USERS.get(claims["sub"])
    if user is None:
        raise jwt.InvalidTokenError("unknown user")
    return user


def exchange_for_tool(user_token: str, audience: str, ttl: int = 120) -> str:
    """Token exchange: user token in, a 2-minute token for one tool server out."""
    user = verify_user_token(user_token)
    return _sign(
        {
            "sub": user.id,
            "aud": audience,
            "groups": list(user.groups),
            "team": user.team,
            "act": {"sub": AGENT_CLIENT_ID},
            "scope": "tools",
        },
        ttl,
    )
