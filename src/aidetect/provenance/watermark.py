"""Keyed watermark scheme: Gumbel-family sampling and detection, exact null.

The self-owned configuration V1 supports (PRD-V1 §"One watermark
configuration"). Generation rides the tie-break randomness among plausible
tokens: for candidates with probabilities p_i, emit argmax u_i^(1/p_i), where
u_i is a keyed pseudorandom uniform derived from (key, preceding context,
candidate). That choice is marginally faithful to p (distortion-free per
Aaronson 2022 / Kuditipudi et al. 2024) yet leaves evidence only the key can
recover.

Detection re-derives u for each emitted token and scores -ln(1-u). Without the
key each term is Exp(1), so the sum over n scored positions is Gamma(n, 1)
EXACTLY — for integer n the upper tail has the closed form
e^-S * sum_{k<n} S^k / k!, so p-values need no approximation and no trained
calibration model. Repeated contexts are scored once (masking), the standard
guard against a single lucky n-gram being counted many times.

This module is tokenizer-agnostic: it speaks token ids. The HF tokenizer
adapter lives at the bottom behind a lazy import so the math stays
stdlib-only.
"""

from __future__ import annotations

import hashlib
import hmac
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class WatermarkConfig:
    key: bytes
    context_width: int = 4
    tokenizer: str = "hf:distilgpt2"  # informational; scoring works on ids


@dataclass(frozen=True)
class DetectionResult:
    scored_positions: int
    statistic: float  # sum of -ln(1-u) over scored positions
    z_score: float  # standardized excess over the null mean n
    p_value: float  # exact Gamma(n,1) upper tail
    log10_p: float


def keyed_uniform(config: WatermarkConfig, context: list[int], token: int) -> float:
    """Pseudorandom u in (0,1) that only the key holder can reproduce."""
    msg = b",".join(str(t).encode() for t in [*context, token])
    digest = hmac.new(config.key, msg, hashlib.sha256).digest()
    mantissa = int.from_bytes(digest[:8], "big")
    # map to the OPEN interval: never exactly 0 or 1, so logs stay finite
    return (mantissa + 1) / (2**64 + 2)


def watermark_sample(candidates: list[int], probs: list[float],
                     config: WatermarkConfig, context: list[int]) -> int:
    """Lab sampler: argmax u^(1/p) == argmax ln(u)/p."""
    best_token, best_score = candidates[0], -math.inf
    for token, p in zip(candidates, probs):
        if p <= 0:
            continue
        u = keyed_uniform(config, context, token)
        score = math.log(u) / p
        if score > best_score:
            best_token, best_score = token, score
    return best_token


def score_terms(tokens: list[int], config: WatermarkConfig) -> list[float | None]:
    """Per-position score, or None where the position is not scored (not
    enough context yet, or a repeated context — masked to avoid double
    counting). Computed once per document; windows aggregate slices of this."""
    h = config.context_width
    seen_contexts: set[tuple[int, ...]] = set()
    terms: list[float | None] = []
    for i, token in enumerate(tokens):
        if i < h:
            terms.append(None)
            continue
        context = tuple(tokens[i - h: i])
        if context in seen_contexts:
            terms.append(None)
            continue
        seen_contexts.add(context)
        u = keyed_uniform(config, list(context), token)
        terms.append(-math.log(1.0 - u))
    return terms


def aggregate(terms: list[float | None]) -> DetectionResult:
    scored = [t for t in terms if t is not None]
    n = len(scored)
    statistic = sum(scored)
    if n == 0:
        return DetectionResult(0, 0.0, 0.0, 1.0, 0.0)
    z = (statistic - n) / math.sqrt(n)
    p = gamma_upper_tail(n, statistic)
    log10_p = _log10_gamma_upper_tail(n, statistic)
    return DetectionResult(n, statistic, z, p, log10_p)


def detect(tokens: list[int], config: WatermarkConfig) -> DetectionResult:
    return aggregate(score_terms(tokens, config))


def gamma_upper_tail(n: int, s: float) -> float:
    """Exact P(Gamma(n,1) > s) for integer n: e^-s * sum_{k<n} s^k / k!."""
    return math.exp(min(0.0, _log_gamma_upper_tail(n, s)))


def _log_gamma_upper_tail(n: int, s: float) -> float:
    if s <= 0.0:
        return 0.0
    # log-space accumulation of sum_{k<n} exp(k ln s - ln k!) keeps 5000-token
    # documents from overflowing float range.
    log_term = 0.0  # k = 0
    log_sum = 0.0
    for k in range(1, n):
        log_term += math.log(s) - math.log(k)
        log_sum = _logaddexp(log_sum, log_term)
    return -s + log_sum


def _log10_gamma_upper_tail(n: int, s: float) -> float:
    return _log_gamma_upper_tail(n, s) / math.log(10)


def _logaddexp(a: float, b: float) -> float:
    hi, lo = (a, b) if a >= b else (b, a)
    return hi + math.log1p(math.exp(lo - hi))


def synthetic_stream(config: WatermarkConfig, n_tokens: int = 300, vocab: int = 1000,
                     seed: int = 7, watermarked: bool = True) -> list[int]:
    """Lab stream: synthetic candidate distributions, real watermark math.
    Used by unit tests and the evaluation corpus generator. The language-model
    part of generation only shapes the probability profiles; the watermark
    itself lives entirely in the sampler, which is the real one."""
    import random  # noqa: PLC0415 — lab-only helper

    rng = random.Random(seed)
    tokens = [rng.randrange(vocab) for _ in range(config.context_width)]
    for _ in range(n_tokens):
        candidates = rng.sample(range(vocab), 40)
        weights = [rng.random() + 0.05 for _ in candidates]
        total = sum(weights)
        probs = [w / total for w in weights]
        if watermarked:
            tok = watermark_sample(candidates, probs, config,
                                   tokens[-config.context_width:])
        else:
            tok = rng.choices(candidates, weights=probs)[0]
        tokens.append(tok)
    return tokens


def default_lab_config() -> WatermarkConfig:
    """The one supported V1 configuration. The key here is a PUBLISHED lab key
    for the checked-in evaluation corpus — real deployments must supply their
    own via config; a published key proves nothing about third-party text."""
    return WatermarkConfig(key=b"open-detection-lab-key-v1", context_width=4)


def load_hf_tokenizer(name: str):
    """Optional heavy dependency, quarantined here (ARCHITECTURE decision 6)."""
    try:
        from transformers import AutoTokenizer  # noqa: PLC0415
    except ImportError as err:  # pragma: no cover
        raise RuntimeError(
            "watermark scoring on real text needs the tokenizer extra: "
            "pip install -e '.[ml]' (or at least 'transformers')") from err
    return AutoTokenizer.from_pretrained(name, use_fast=True)
