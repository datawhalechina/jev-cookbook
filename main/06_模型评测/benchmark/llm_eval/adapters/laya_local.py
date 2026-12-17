"""Laya-local adapter — points at a local `python -m laya.serve` exposing
`/v1/systemone` on 127.0.0.1:8811.

Wire format is identical to TypeSafe's Jev (`{state, questions} → {answers}`),
so this adapter inherits `TypesafeAdapter` entirely and only overrides the
default endpoint / model / key. No new HTTP or decoding code lives here.

Cost basis is "local self-hosted": there is no provider bill, which is a
*known* zero tariff, so `price_in_per_m=0.0`, `price_out_per_m=0.0` and the
Cost axis scores 100. That is deliberately different from `None`, which
means the price is unknown and leaves the Cost axis (and with it the
composite) unset. Electricity and machine time are not costed either way.
"""
from __future__ import annotations

from .typesafe import TypesafeAdapter


DEFAULT_BASE_URL = "http://127.0.0.1:8811"
DEFAULT_MODEL = "laya-multilingual"


class LayaLocalAdapter(TypesafeAdapter):
    """Native Laya serve adapter — same call shape as `TypesafeAdapter`."""

    adapter_name = "laya_local"

    def __init__(
        self,
        *,
        base_url: str = DEFAULT_BASE_URL,
        model: str = DEFAULT_MODEL,
        key: str = "",
        request_options: dict | None = None,
        timeout_s: float = 120.0,
    ):
        # The local serve binds to loopback with no auth; we still pass a
        # non-empty placeholder so TypesafeAdapter.__init__'s `if not key`
        # guard doesn't fire. The local server ignores Authorization.
        super().__init__(
            base_url=base_url,
            model=model,
            key=key or "no-key-needed",
            request_options=request_options,
            timeout_s=timeout_s,
        )


# Defaults consumed by the runner / factory: self-hosted, so a known zero
# tariff rather than an unknown price.
DEFAULT_PRICE_IN = 0.0
DEFAULT_PRICE_OUT = 0.0