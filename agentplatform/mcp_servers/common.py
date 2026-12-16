"""Shared pieces for the tool servers: bearer token verification and server construction.

Each tool server accepts only a short-lived exchanged token whose audience is that server and whose
actor is the agent runtime. A user's own token, or a token for another server, is refused."""

import os
import time

import httpx
import jwt
from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.transport_security import TransportSecuritySettings

from ..config import settings
from ..identity import AGENT_CLIENT_ID


class JwtVerifier:
    def __init__(self, audience: str):
        self.audience = audience
        self._jwks: jwt.PyJWKSet | None = None
        self._fetched = 0.0

    def _keys(self) -> jwt.PyJWKSet:
        if self._jwks is None or time.time() - self._fetched > 300:
            self._jwks = jwt.PyJWKSet.from_dict(httpx.get(settings.jwks_url, timeout=5).json())
            self._fetched = time.time()
        return self._jwks

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            kid = jwt.get_unverified_header(token).get("kid")
            key = next(k for k in self._keys().keys if k.key_id == kid)
            claims = jwt.decode(
                token, key.key, algorithms=["RS256"], audience=self.audience, issuer=settings.issuer
            )
        except (jwt.PyJWTError, StopIteration, httpx.HTTPError):
            return None
        if claims.get("act", {}).get("sub") != AGENT_CLIENT_ID:
            return None
        return AccessToken(
            token=token,
            client_id=AGENT_CLIENT_ID,
            scopes=claims.get("scope", "").split(),
            expires_at=claims["exp"],
            resource=self.audience,
            subject=claims["sub"],
            claims=claims,
        )


def build(name: str, audience: str, instructions: str) -> MCPServer:
    port = int(os.environ.get("PORT", "8000"))
    return MCPServer(
        name,
        instructions=instructions,
        token_verifier=JwtVerifier(audience),
        auth=AuthSettings(
            issuer_url=settings.issuer,
            resource_server_url=f"http://{audience}:{port}/mcp",
            required_scopes=["tools"],
        ),
    )


def caller() -> dict:
    """Claims of the verified caller: sub, groups, team."""
    token = get_access_token()
    if token is None or not token.claims:
        raise PermissionError("no verified caller")
    return token.claims


def run(server: MCPServer) -> None:
    hosts = os.environ.get("ALLOWED_HOSTS", "localhost:*,127.0.0.1:*").split(",")
    server.run(
        "streamable-http",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8000")),
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(allowed_hosts=hosts),
    )
