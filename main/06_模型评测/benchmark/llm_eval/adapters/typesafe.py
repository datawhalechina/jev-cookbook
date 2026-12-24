"""TypeSafe AI's Jev API — native System One endpoint.

Jev is NOT OpenAI-compatible. It exposes its own /v1/systemone endpoint
that takes a {state, questions} bundle and returns probabilities over
the supplied label set (or an expected value for score questions).

This adapter maps the JevBench task shape (instructions + labels +
criteria) into SystemOne questions, and converts SystemOne answers back
into the {label: prob} dict that JevBench's scorer expects. The rubric the
task was authored with is sent unchanged, and the probability distribution
the server returns is passed through unchanged.

Endpoint: https://api.typesafe.ai/v1
Models:   jev-latest, jev-preview   (discover via GET /v1/models)
Pricing:  $0.042 / 1M input tokens; output free
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import time
import urllib.error
import urllib.request
from typing import Any

from .base import AdapterError, byte_envelope


SYSTEMONE = "/v1/systemone"
# Default base_url is the API root (no /v1 suffix); the SYSTEMONE constant
# already includes /v1, so concatenation produces the right URL.
DEFAULT_BASE_URL = "https://api.typesafe.ai"


def _qtype_from_task(task) -> str:
    return {"noul": "noul", "choice": "choice", "score": "score"}.get(
        task.question_type, "choice"
    )


def _score_rubric(task) -> tuple[list, str]:
    """Return the ordered level list to send for a score task and where it came from."""
    levels = [str(x) for x in task.labels]
    criteria = task.criteria
    if isinstance(criteria, (list, tuple)) and len(criteria) != len(levels):
        # A rubric whose length disagrees with the labels would come back as a
        # distribution over the wrong number of levels; refuse to send it.
        raise AdapterError(
            f"score task {task.id!r}: {len(criteria)} rubric levels for labels {levels}"
        )
    if (
        isinstance(criteria, (list, tuple))
        and levels == [str(i) for i in range(len(levels))]
    ):
        return [str(c) for c in criteria], "task"
    return levels, "labels"


def _build_request(task, model: str) -> dict[str, Any]:
    """Wrap a JevBench task as a single-question SystemOne request.

    The task bank's own `criteria` are sent as written, so the model is judged
    against the rubric the labels were authored with:
      choice → {label: description}
      score  → ordered list of level descriptions, one per level from zero
      noul   → {"true": ..., "false": ...} descriptions of the two outcomes
    """
    q: dict[str, Any] = {
        "type": _qtype_from_task(task),
        "instructions": task.instructions,
    }
    criteria = task.criteria
    if task.question_type == "choice":
        # ChoiceQuestion expects `criteria` = {name: description}. A label the
        # bank left undescribed keeps its own name as the description.
        described = dict(criteria) if isinstance(criteria, dict) else {}
        for lab in task.labels:
            described.setdefault(str(lab), str(lab))
        q["criteria"] = described
    elif task.question_type == "score":
        q["criteria"], _ = _score_rubric(task)
    elif task.question_type == "noul":
        # System One defaults to {yes, no}; the bank's descriptions of what
        # "true" and "false" mean here are the same kind of rubric as above.
        if isinstance(criteria, dict) and any(
            criteria.get(k) is not None for k in ("true", "false")
        ):
            q["criteria"] = {
                k: criteria[k] for k in ("true", "false") if criteria.get(k) is not None
            }
    return {
        "model": model,
        "state": task.state,
        "questions": {"q": q},
    }


def _answer_to_probs(answer: dict, labels: list[str]) -> dict[str, float]:
    """Convert one SystemOne answer to a {label: prob} dict.

    noul            → {"yes": noul, "no": 1-noul} (label set must be ['yes','no'])
    choice / score  → the server's own `probabilities`, keyed by label

    A missing, incomplete or non-numeric distribution returns {} so the scorer
    records the answer as invalid. No distribution is rebuilt from `choice` or
    `score`: a synthesized shape would feed invented numbers into Brier and ECE.
    """
    qtype = answer.get("type")
    if qtype == "noul":
        value = answer.get("noul")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return {}
        p_yes = float(value)
        return {"yes": p_yes, "no": 1.0 - p_yes}
    if qtype in ("choice", "score"):
        probs = answer.get("probabilities")
        if not isinstance(probs, dict):
            return {}
        probs = {str(k): v for k, v in probs.items()}
        if set(probs) != set(labels):
            return {}
        try:
            return {lab: float(probs[lab]) for lab in labels}
        except (TypeError, ValueError):
            return {}
    return {}


class TypesafeAdapter:
    """Native Jev /v1/systemone adapter.

    Returns a dict shaped like DecisionResult.to_public(), so the rest of
    the pipeline (runner / scorer) treats it the same as verbalized
    adapters — only `source` is 'native' instead of 'verbalized'.
    """
    adapter_name = "typesafe"

    def __init__(
        self,
        *,
        base_url: str = "https://api.typesafe.ai",
        model: str = "jev-latest",
        key: str = "",
        request_options: dict | None = None,
        timeout_s: float = 120.0,
        system_prompt: str | None = None,  # ignored — native endpoint
    ):
        if not key:
            raise ValueError("Jev adapter requires an API key")
        if not base_url:
            raise ValueError("base_url is required")
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.key = key
        self.request_options = dict(request_options or {})
        self.timeout_s = timeout_s

    def _headers(self) -> dict:
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.key}",
        }

    def _post(self, url: str, body: dict) -> tuple[int, Any, float]:
        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=self._headers(), method="POST")
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                status = resp.status
                payload = resp.read().decode("utf-8", errors="replace")
                latency = time.perf_counter() - t0
        except urllib.error.HTTPError as e:
            status = e.code
            try:
                payload = e.read().decode("utf-8", errors="replace")
            except Exception:
                payload = ""
            latency = time.perf_counter() - t0
            if status in (401, 403, 429):
                raise AdapterError(
                    f"http {status}: auth/rate-limited", fatal=True, code=status
                )
            raise AdapterError(f"http {status}: {payload[:200]}", code=status) from None
        except Exception as e:
            raise AdapterError(f"network: {type(e).__name__}: {e}") from e
        try:
            return status, json.loads(payload), latency
        except json.JSONDecodeError:
            raise AdapterError(f"non-JSON response: {payload[:200]}") from None

    def worst_case_tokens(self, task) -> tuple[int, None]:
        """Input token bound for the request `call` sends, sized from the request.

        A fixed guess is wrong in both directions: the public bank's short
        tasks bill under 400 tokens, its long policy texts over 4000. Output
        is left to the runner's `max_output_tokens`; an answer is a few dozen
        tokens.
        """
        body = _build_request(task, self.model)
        return byte_envelope(len(json.dumps(body, ensure_ascii=False).encode("utf-8"))), None

    def call(self, task) -> dict:
        body = _build_request(task, self.model)
        status, parsed, latency = self._post(self.base_url + SYSTEMONE, body)
        answers = parsed.get("answers", {})
        if "q" not in answers:
            raise AdapterError(f"no 'q' answer in response: {parsed!r:.300}")
        answer = answers["q"]
        labels = [str(x) for x in task.labels]
        probs = _answer_to_probs(answer, labels)
        notes = []
        if task.question_type == "score" and _score_rubric(task)[1] == "labels":
            notes.append("score task has no rubric; level names were sent as criteria")
        if not probs:
            notes.append(
                f"{answer.get('type', task.question_type)} answer carries no usable "
                "distribution; recorded as invalid, nothing synthesized"
            )
        usage = parsed.get("usage", {}) or {}
        norm_usage = {
            "prompt_tokens": int(usage.get("input_tokens", 0) or 0),
            "completion_tokens": int(usage.get("output_tokens", 0) or 0),
            "total_tokens": (
                int(usage.get("input_tokens", 0) or 0)
                + int(usage.get("output_tokens", 0) or 0)
            ),
        }
        actual_model = parsed.get("model", self.model)
        result = {
            "probs": probs,
            "source": "native",
            "model": actual_model,
            "resolved_price_in_per_m": resolve_jev_price_in_per_m(
                actual_model, self.base_url
            ),
            "usage": norm_usage,
            "request_body": body,
            "raw": parsed,
            "latency_s": latency,
            "status": status,
        }
        if notes:
            result["adapter_note"] = "; ".join(notes)
        return result


# Defaults — used by the runner when no explicit value is given.
DEFAULT_PRICE_IN = 0.042
DEFAULT_PRICE_OUT = 0.0
PROMO_PRICE_IN_116 = 0.021
PROMO_END_116_UTC = datetime(2027, 1, 1, 0, 0, tzinfo=timezone.utc)
US_REGIONAL_HOST = "api.us.typesafe.ai"
US_REGIONAL_MULTIPLIER = 1.1
DEFAULT_BASE_URL = "https://api.typesafe.ai"
DEFAULT_MODEL = "jev-latest"


def resolve_jev_price_in_per_m(
    model: str,
    base_url: str = DEFAULT_BASE_URL,
    at_utc: datetime | None = None,
) -> float:
    """Resolve input price (USD / 1M tokens) by actual model, date, and endpoint."""
    now = at_utc or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    rate = (
        PROMO_PRICE_IN_116
        if str(model).startswith("jev-1.16") and now < PROMO_END_116_UTC
        else DEFAULT_PRICE_IN
    )
    if US_REGIONAL_HOST in str(base_url).lower():
        rate = round(rate * US_REGIONAL_MULTIPLIER, 6)
    return rate
