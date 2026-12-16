# 0002. Tool servers get exchanged tokens, not the user's token

Date: 2026-12-16. Status: accepted.

## Context
The agent calls MCP tool servers on the user's behalf. A tool server must know who the user is (for RLS), and a stolen or replayed token must be worth little.

## Options
1. Shared service secret plus a `user` argument: the model or an injection could name another user.
2. Forward the user's own token: every server becomes able to call every other server as the user, for the token's full life.
3. **Token exchange (RFC 8693 style)**: the API trades the user token for a 2-minute token with `aud` set to one server and `act.sub = agent-runtime`.

## Decision
Option 3. Each MCP server uses the SDK's bearer-auth hook (`TokenVerifier`) to check the signature (JWKS), its own audience and the actor. User identity comes only from the token, never from tool arguments.

## Consequences
- Tested: a user token, a token for another server and no token all get 401.
- Production replaces the dev issuer with Entra ID; the exchange step stays in the API (or moves to Entra's on-behalf-of flow).
