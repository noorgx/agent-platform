"""Langfuse tracing. A no-op when Langfuse is not configured, so tests and local runs need nothing."""

from contextlib import contextmanager, nullcontext

from .config import settings

_client = None
if settings.langfuse_host and settings.langfuse_public_key:
    from langfuse import Langfuse

    _client = Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        host=settings.langfuse_host,
    )


def enabled() -> bool:
    return _client is not None


@contextmanager
def trace(name: str, user_id: str, team: str, question: str):
    if _client is None:
        yield None, None
        return
    from langfuse import propagate_attributes

    with (
        _client.start_as_current_observation(
            name=name, as_type="agent", input={"question": question}
        ) as span,
        propagate_attributes(
            user_id=user_id, tags=[f"team:{team}"], metadata={"team": team}, trace_name=name
        ),
    ):
        yield span, _client.get_current_trace_id()


def step(name: str, as_type: str = "span", **kw):
    if _client is None:
        return nullcontext()
    return _client.start_as_current_observation(name=name, as_type=as_type, **kw)


def score(trace_id: str | None, name: str, value, comment: str | None = None):
    """Scores go through the public REST endpoint (POST /api/public/scores): stable across server
    versions, unlike the SDK's batch ingestion, which this server version rejected."""
    if _client is None or trace_id is None or value is None:
        return
    import httpx

    body = {
        "traceId": trace_id,
        "name": name,
        "comment": comment,
        "value": (1.0 if value else 0.0) if isinstance(value, bool) else float(value),
        "dataType": "BOOLEAN" if isinstance(value, bool) else "NUMERIC",
    }
    try:
        httpx.post(
            f"{settings.langfuse_host}/api/public/scores",
            json=body,
            timeout=5,
            auth=(settings.langfuse_public_key, settings.langfuse_secret_key),
        ).raise_for_status()
    except httpx.HTTPError:
        pass  # observability must never fail an answer; the score is also in answer_audit


def flush():
    if _client is not None:
        _client.flush()
