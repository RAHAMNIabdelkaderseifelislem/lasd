"""LLM strategist: schema-constrained function-calling over typed decomposition
tools, with configurable inference backends.

Backends
--------
* ``local``       : llama-cpp-python with a GGUF model (evaluated in this work;
                    model file SHA-256, quantization, threads and decoding are
                    recorded in every results file).
* ``openai``      : any OpenAI-compatible chat endpoint (base_url + api key
                    from environment) -- implemented for external models; not
                    used in the reported experiments because no API credentials
                    were available in this environment.

The strategist never requires private chain-of-thought: the auditable record is
(model id, prompt hash, tool schema, selected tool, reason code, tokens,
verifier outcome).  Decoding is deterministic (temperature 0) for the reported
runs; the JSON response is grammar-constrained by an enum over the *applicable*
tool set, so malformed calls are rare and are still handled with a validated
fallback (never an invalid execution).
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from typing import Any, Dict, List, Optional

from . import operators as O
from .policies import BasePolicy, DIRECT, _ctx_vec

# --------------------------------------------------------------------------- #
# backend
# --------------------------------------------------------------------------- #
class LLMBackend:
    def chat_json(self, system: str, user: str, schema: Dict[str, Any],
                  max_tokens: int = 64) -> Dict[str, Any]:
        raise NotImplementedError

    def info(self) -> Dict[str, Any]:
        return {}


class LocalLlamaBackend(LLMBackend):
    def __init__(self, model_path: str, n_ctx: int = 2048, n_threads: int = 2,
                 temperature: float = 0.0, seed: int = 1234):
        from llama_cpp import Llama
        self.model_path = model_path
        self.temperature = temperature
        self.seed = seed
        import os as _os
        self._llm = Llama(model_path=model_path, n_ctx=n_ctx, n_threads=n_threads,
                          verbose=_os.environ.get("LASD_LLM_VERBOSE") == "1",
                          use_mmap=True, use_mlock=False,
                          seed=seed)
        import hashlib as _h
        h = _h.sha256()
        with open(model_path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 22), b""):
                h.update(chunk)
        self.sha256 = h.hexdigest()

    def chat_json(self, system, user, schema, max_tokens=64):
        t0 = time.monotonic()
        resp = self._llm.create_chat_completion(
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": user}],
            temperature=self.temperature, seed=self.seed,
            response_format={"type": "json_object", "schema": schema},
            max_tokens=max_tokens)
        # note: llama-cpp-python 0.3.38 auto-reuses the shared KV prefix
        # across calls on this instance (longest-prefix match); no kwarg.
        dt = time.monotonic() - t0
        content = resp["choices"][0]["message"]["content"]
        usage = resp.get("usage", {})
        import os as _o
        tr = _o.environ.get("LASD_LLM_TRACE")
        if tr:
            import json as _j, time as _t
            with open(tr, "a") as _f:
                _f.write(_j.dumps({
                    "t": _t.time(), "dt": round(dt, 2),
                    "usage": usage,
                    "finish": resp["choices"][0].get("finish_reason"),
                    "content": content[:120],
                    "prompt_len": len(system) + len(user),
                }) + "\n")
        return {"content": content, "usage": usage, "latency_s": dt}

    def info(self) -> Dict[str, Any]:
        return {"backend": "local_llama", "model_path": self.model_path,
                "model_sha256": getattr(self, "sha256", ""),
                "temperature": self.temperature, "seed": self.seed,
                "llama_cpp": __import__("llama_cpp").__version__}


class OpenAICompatBackend(LLMBackend):
    """OpenAI-compatible endpoint (requires OPENAI_API_KEY / LASD_LLM_BASE_URL).
    Implemented for external-model evaluation; not exercised in reported runs."""

    def __init__(self, model: str, base_url: Optional[str] = None,
                 api_key: Optional[str] = None, temperature: float = 0.0):
        import openai  # optional dependency
        self.client = openai.OpenAI(base_url=base_url or os.environ.get("LASD_LLM_BASE_URL"),
                                    api_key=api_key or os.environ.get("OPENAI_API_KEY"))
        self.model = model
        self.temperature = temperature

    def chat_json(self, system, user, schema, max_tokens=64):
        t0 = time.monotonic()
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": user}],
            temperature=self.temperature, max_tokens=max_tokens,
            response_format={"type": "json_object"})
        dt = time.monotonic() - t0
        content = resp.choices[0].message.content
        usage = {"prompt_tokens": resp.usage.prompt_tokens,
                 "completion_tokens": resp.usage.completion_tokens}
        return {"content": content, "usage": usage, "latency_s": dt}

    def info(self) -> Dict[str, Any]:
        return {"backend": "openai_compat", "model": self.model,
                "temperature": self.temperature}


# --------------------------------------------------------------------------- #
# prompt construction
# --------------------------------------------------------------------------- #
FEATURE_KEYS = ["is_sum", "n_terms", "is_product", "n_factors", "is_quotient",
                "has_transcendental", "trans_funcs", "composition", "degree",
                "is_poly", "den_degree", "node_count", "max_exp", "has_ln",
                "has_trig", "has_exp"]

SYSTEM_PROMPT = (
    "You are the strategy selector of a symbolic-math decomposition agent. "
    "You do not solve problems; you choose exactly one decomposition tool for "
    "the current node. Match the tool precondition to the structure of the "
    "goal. When a decomposition precondition matches the structure, prefer it "
    "over direct solving, because children are smaller and independently "
    "verified. Use direct only when no decomposition precondition matches. "
    "Examples: sum -> linearity; product of non-constant factors -> "
    "product_rule (diff) ; composition F(g(x)) -> chain_rule; "
    "poly*(sin|cos|exp) or ln factor -> parts_int; proper rational with "
    "several denominators -> partial_fractions_int; h(u)*u\' pattern -> "
    "substitution_int; even-power equation -> substitution_eq; polynomial "
    "splits into distinct factors -> factor_eq. "
    "Reply with a single JSON object and nothing else."
)


def build_user_prompt(ctx: Dict[str, Any], evidence: List[Dict[str, Any]],
                      stats: Optional[Dict[str, Dict[str, float]]] = None,
                      suggestion: Optional[str] = None,
                      evidence_kind: str = "none") -> str:
    lines = []
    lines.append(f"TASK FAMILY: {ctx['family']}")
    lines.append(f"GOAL: {ctx['goal']}")
    if ctx.get("rhs") is not None:
        lines.append(f"RIGHT-HAND SIDE: {ctx['rhs']}")
    lines.append(f"VARIABLE: {ctx.get('var', 'x')}   DEPTH: {ctx.get('depth', 0)}")
    try:
        from .problems import features_from
        f = features_from(ctx["family"], ctx["goal"], ctx.get("rhs"), ctx.get("var", "x"))
        feat = ", ".join(f"{k}={f[k]}" for k in FEATURE_KEYS if k in f)
        lines.append(f"STRUCTURE: {feat}")
    except Exception:
        pass
    lines.append("")
    lines.append("APPLICABLE TOOLS (name: precondition):")
    for name in ctx["applicable"]:
        spec = O.REGISTRY[name]
        lines.append(f"- {name}: {spec.precondition_text}")
    if ctx.get("failed_ops"):
        lines.append(f"ALREADY TRIED AND FAILED HERE: {', '.join(ctx['failed_ops'])}")
    lines.append(f"REMAINING WALL BUDGET: {ctx.get('remaining_wall_s', 0.0):.1f} s")
    if stats:
        lines.append("VERIFIED STATISTICS FOR THIS FAMILY (op: rate, n, mean_s):")
        for k, v in sorted(stats.items()):
            lines.append(f"- {k}: {v['rate']:.2f}, n={int(v['n'])}, {v['mean_cost']:.2f}s")
    if suggestion:
        lines.append(f"STATISTICAL SUGGESTION (contextual bandit): {suggestion}")
    if evidence and evidence_kind != "none":
        lines.append("EVIDENCE FROM PAST VERIFIED EPISODES (structure | op | result | cost):")
        for r in evidence[:3]:
            lines.append(f"- {r.get('family')} | ops={r.get('ops')} | "
                         f"{r.get('outcome')} | {float(r.get('wall_s') or 0):.2f}s")
    if evidence_kind == "sd":
        lines.append("Select one decomposition APPROACH for the whole task; "
                     "report your confidence that the approach will succeed.")
        lines.append('Reply with JSON only: {"tool":"<name>","confidence":<0..1>"}')
    else:
        lines.append('Reply with JSON only: {"tool":"<name>"}')
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# policy
# --------------------------------------------------------------------------- #
class LLMStrategist(BasePolicy):
    def __init__(self, backend: LLMBackend, mode: str = "llm_only",
                 max_llm_calls: int = 4, evidence_k: int = 3,
                 sd_confidence_threshold: float = 0.7):  # S&D paper default T=0.7
        assert mode in ("llm_only", "llm_retrieval", "llm_bandit", "sd")
        self.backend = backend
        self.mode = mode
        self.name = {"llm_only": "llm_only", "llm_retrieval": "llm_retrieval",
                     "llm_bandit": "llm_bandit", "sd": "sd_analogue"}[mode]
        self.max_llm_calls = max_llm_calls
        self.evidence_k = evidence_k
        self.sd_threshold = sd_confidence_threshold
        self._ep_calls: Dict[str, int] = {}
        self._ep_stats: Dict[str, Dict[str, Any]] = {}
        self.last_llm_info: Dict[str, Any] = {}
        # internal bandit for llm_bandit mode (LinUCB evidence)
        from .policies import LinUCBPolicy
        self._bandit = LinUCBPolicy(seed=7, alpha=0.5) if mode == "llm_bandit" else None

    # ------------------------------------------------------------------ #
    def select(self, ctx: Dict[str, Any]) -> str:
        pid = ctx.get("pid") or ctx.get("node_id", "").split(".")[0] or "root"
        calls = self._ep_calls.get(pid, 0)
        st = self._ep_stats.setdefault(pid, {"llm_calls": 0, "tokens_in": 0,
                                             "tokens_out": 0, "llm_s": 0.0,
                                             "fallback": 0, "malformed": 0})
        direct = DIRECT[ctx["family"]]
        # budget guard: never start an LLM call without enough wall budget
        if ctx.get("remaining_wall_s", 99) < 2.0 or calls >= self.max_llm_calls:
            st["fallback"] += 1
            self.last_llm_info = {"fallback": "budget" if calls >= self.max_llm_calls
                                  else "low_wall_budget"}
            return direct if direct in ctx["applicable"] else ctx["applicable"][0]

        evidence, stats, suggestion = [], None, None
        if self.mode == "llm_retrieval":
            evidence = self._evidence(ctx)
        elif self.mode == "llm_bandit":
            evidence = self._evidence(ctx)
            suggestion = self._suggestion(ctx)
        elif self.mode == "sd":
            evidence = self._evidence(ctx)

        prompt = build_user_prompt(ctx, evidence, stats, suggestion,
                                   evidence_kind=self.mode)
        schema = self._schema(ctx)
        try:
            out = self.backend.chat_json(SYSTEM_PROMPT, prompt, schema, max_tokens=16)
        except Exception as ex:
            st["fallback"] += 1
            self.last_llm_info = {"fallback": "llm_error", "error": str(ex)[:200]}
            return direct if direct in ctx["applicable"] else ctx["applicable"][0]

        usage = out.get("usage", {})
        st["llm_calls"] += 1
        st["tokens_in"] += int(usage.get("prompt_tokens", 0))
        st["tokens_out"] += int(usage.get("completion_tokens", 0))
        st["llm_s"] += float(out.get("latency_s", 0.0))
        self._ep_calls[pid] = calls + 1

        choice = self._parse(out["content"], ctx, st)
        self.last_llm_info = {
            "mode": self.mode, "tool": choice,
            "prompt_sha": hashlib.sha256(prompt.encode()).hexdigest()[:16],
            "content": out["content"][:300],
            "latency_s": out.get("latency_s"), "usage": usage,
        }
        return choice

    # ------------------------------------------------------------------ #
    def _schema(self, ctx):
        tools = list(ctx["applicable"])
        if self.mode == "sd":
            return {"type": "object",
                    "properties": {"tool": {"type": "string", "enum": tools},
                                   "confidence": {"type": "number"},
                                   "rc": {"type": "string"}},
                    "required": ["tool", "confidence"]}
        return {"type": "object",
                "properties": {"tool": {"type": "string", "enum": tools}},
                "required": ["tool"]}

    def _parse(self, content: str, ctx, st) -> str:
        try:
            data = json.loads(content)
            tool = data.get("tool")
            if self.mode == "sd":
                conf = float(data.get("confidence", 0.0))
                if conf < self.sd_threshold:
                    st["fallback"] += 1  # confidence-gated fallback (S&D style)
                    return DIRECT[ctx["family"]] if DIRECT[ctx["family"]] in ctx["applicable"] \
                        else ctx["applicable"][0]
            if tool in ctx["applicable"]:
                return tool
        except Exception:
            pass
        st["malformed"] += 1
        # one grammar retry is implicit (schema-constrained); fall back safely
        d = DIRECT[ctx["family"]]
        return d if d in ctx["applicable"] else ctx["applicable"][0]

    def _evidence(self, ctx) -> List[Dict[str, Any]]:
        mem = self._memory
        if mem is None:
            return []
        vec = None
        try:
            vec = _ctx_vec(ctx).tolist()
        except Exception:
            pass
        try:
            return mem.evidence_for(ctx["family"], vec)
        except Exception:
            return []

    def _suggestion(self, ctx) -> Optional[str]:
        if self._bandit is None:
            return None
        try:
            return self._bandit.select(ctx)
        except Exception:
            return None

    # ------------------------------------------------------------------ #
    _memory = None

    def bind_memory(self, memory) -> None:
        self._memory = memory

    def observe(self, event, memory=None) -> None:
        if memory is not None:
            self._memory = memory
        if self._bandit is not None:
            self._bandit.observe(event, memory)

    def finish_episode(self, pid: str) -> Dict[str, Any]:
        st = self._ep_stats.pop(pid, {})
        self._ep_calls.pop(pid, None)
        st.update(self.backend.info())
        return st
