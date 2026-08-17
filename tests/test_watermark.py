"""Keyed watermark scoring: Gumbel-family scheme with an exact analytic null.

The scheme: at generation time, each token is chosen as argmax u^(1/p) over
the candidates, where u is a keyed pseudorandom number for (context, token).
At detection time, the score of each emitted token is -ln(1-u); without the
key's influence each term is Exp(1), so the sum over n scored positions is
exactly Gamma(n,1) — the p-value is the exact tail, no approximation and no
trained calibration model.

These tests pin: PRF determinism, the exact null math, detection power on
watermarked streams, honest silence on unwatermarked streams, repeated-context
masking, and graceful signal decay under partial rewriting.
"""

import math
import random

from aidetect.provenance.watermark import (
    WatermarkConfig,
    detect,
    gamma_upper_tail,
    keyed_uniform,
    synthetic_stream as generate_stream,
    watermark_sample,
)

CFG = WatermarkConfig(key=b"unit-test-key", context_width=4)
OTHER = WatermarkConfig(key=b"a-different-key", context_width=4)


class TestKeyedUniform:
    def test_deterministic_for_same_inputs(self):
        u1 = keyed_uniform(CFG, [1, 2, 3, 4], 99)
        u2 = keyed_uniform(CFG, [1, 2, 3, 4], 99)
        assert u1 == u2

    def test_sensitive_to_key_context_and_token(self):
        base = keyed_uniform(CFG, [1, 2, 3, 4], 99)
        assert base != keyed_uniform(OTHER, [1, 2, 3, 4], 99)
        assert base != keyed_uniform(CFG, [1, 2, 3, 5], 99)
        assert base != keyed_uniform(CFG, [1, 2, 3, 4], 100)

    def test_open_unit_interval(self):
        for tok in range(500):
            u = keyed_uniform(CFG, [0, 0, 0, 0], tok)
            assert 0.0 < u < 1.0


class TestExactGammaTail:
    def test_zero_statistic_has_probability_one(self):
        assert gamma_upper_tail(3, 0.0) == 1.0

    def test_shape_one_is_plain_exponential(self):
        for s in (0.5, 1.0, 5.0):
            assert math.isclose(gamma_upper_tail(1, s), math.exp(-s), rel_tol=1e-12)

    def test_matches_closed_form_for_small_shape(self):
        # Q(2, s) = e^-s (1 + s)
        s = 3.7
        assert math.isclose(gamma_upper_tail(2, s), math.exp(-s) * (1 + s), rel_tol=1e-12)

    def test_monotone_decreasing_in_statistic(self):
        values = [gamma_upper_tail(50, s) for s in (30.0, 50.0, 70.0, 120.0)]
        assert values == sorted(values, reverse=True)

    def test_survives_large_inputs_without_overflow(self):
        p = gamma_upper_tail(5000, 6000.0)
        assert 0.0 <= p < 1.0


class TestDetection:
    def test_watermarked_stream_is_detected_decisively(self):
        tokens = generate_stream(CFG)
        r = detect(tokens, CFG)
        assert r.p_value < 1e-6
        assert r.z_score > 4.0

    def test_unwatermarked_stream_stays_quiet(self):
        tokens = generate_stream(CFG, watermarked=False)
        r = detect(tokens, CFG)
        assert r.p_value > 1e-3

    def test_wrong_key_sees_nothing(self):
        tokens = generate_stream(CFG)
        r = detect(tokens, OTHER)
        assert r.p_value > 1e-3

    def test_scored_positions_counted_and_short_text_is_weak(self):
        tokens = generate_stream(CFG, n_tokens=10)
        r = detect(tokens, CFG)
        assert r.scored_positions <= 10
        # 10 tokens must never yield overwhelming certainty
        assert r.p_value > 1e-12

    def test_repeated_contexts_are_masked_not_double_counted(self):
        tokens = [5] * 200  # identical context everywhere after the first
        r = detect(tokens, CFG)
        assert r.scored_positions <= 2

    def test_partial_rewrite_decays_but_survives(self):
        tokens = generate_stream(CFG, n_tokens=400)
        rng = random.Random(3)
        edited = [
            rng.randrange(1000) if rng.random() < 0.3 else t for t in tokens
        ]
        r = detect(edited, CFG)
        assert r.p_value < 1e-3  # weakened...
        assert r.p_value > detect(tokens, CFG).p_value  # ...but measurably weaker


class TestDistortionSanity:
    def test_sampler_only_ever_returns_a_candidate(self):
        rng = random.Random(1)
        for _ in range(100):
            candidates = rng.sample(range(1000), 10)
            probs = [1 / 10] * 10
            tok = watermark_sample(candidates, probs, CFG, [1, 2, 3, 4])
            assert tok in candidates

    def test_sampler_favors_high_probability_tokens_on_average(self):
        # Distortion-free means marginally faithful to p; a token with 90% mass
        # must win most of the time across many independent contexts.
        rng = random.Random(2)
        wins = 0
        for trial in range(300):
            candidates = [7, 8]
            probs = [0.9, 0.1]
            context = [rng.randrange(10**6) for _ in range(4)]
            if watermark_sample(candidates, probs, CFG, context) == 7:
                wins += 1
        assert wins > 240  # ~0.9 expected; far above chance either way
