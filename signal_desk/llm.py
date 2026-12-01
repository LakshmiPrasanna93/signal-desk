"""Optional LLM path for classification (stage 4) and extraction (stage 2 fallback).

Provider-agnostic: any chat-completions-compatible endpoint works. Configure with
environment variables, then run with --classifier llm:

    export LLM_BASE_URL=https://<provider>/v1      # serves POST /chat/completions
    export LLM_API_KEY=...
    export LLM_MODEL=<model name>

    python -m signal_desk.pipeline --classifier llm
    python -m eval.evaluate --classifier llm      # scored against the same answer key

Without these variables the pipeline uses the offline rules, which also serve as the
baseline the LLM must beat. Any malformed LLM answer falls back to the rules for that
group and is counted, so a bad response never blocks the run.
"""
import json
import os
import re
import urllib.request

from .classify import classify as classify_rules

CLASSIFY_PROMPT = """You route customer feature requests to the product line that owns them.

Product lines:
{lines}

Customer requests in this group (request + customer's words):
{text}

Pick exactly one product line code. Judge by which team would build it, not by which
words appear. Answer with JSON only:
{{"code": "<one of {codes}>", "confidence": <0.0-1.0>, "why": "<one short sentence>"}}"""

EXTRACT_PROMPT = """Extract the customer's feature request from this record.

Record ({source}): {text}

Answer with JSON only:
{{"request": "<short feature request, 3-10 words>", "customer_quote": "<the customer's own words, verbatim, or empty>", "context": "<business impact or follow-up, or empty>"}}"""


class LLMNotConfigured(RuntimeError):
    pass


class ChatClient:
    """Minimal client for a chat-completions-compatible endpoint (no SDK dependency)."""

    def __init__(self, base_url=None, api_key=None, model=None, timeout=60):
        self.base_url = (base_url or os.environ.get("LLM_BASE_URL", "")).rstrip("/")
        self.api_key = api_key or os.environ.get("LLM_API_KEY")
        self.model = model or os.environ.get("LLM_MODEL")
        self.timeout = timeout
        if not (self.base_url and self.api_key and self.model):
            raise LLMNotConfigured("Set LLM_BASE_URL, LLM_API_KEY and LLM_MODEL to use the LLM path.")

    def complete(self, prompt):
        body = json.dumps({"model": self.model, "temperature": 0,
                           "messages": [{"role": "user", "content": prompt}]}).encode()
        req = urllib.request.Request(f"{self.base_url}/chat/completions", data=body, headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"})
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read())["choices"][0]["message"]["content"]


def _json(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    return json.loads(m.group(0)) if m else None


def classify_llm(text, product_lines, client, max_chars=6000):
    """Classify one group. Returns the same shape as the rules classifier, plus 'source'."""
    codes = [p["code"] for p in product_lines]
    lines = "\n".join(f"- {p['code']}: {p['product_line']} ({p['scope']})" for p in product_lines)
    prompt = CLASSIFY_PROMPT.format(lines=lines, text=text[:max_chars], codes=", ".join(codes))
    try:
        out = _json(client.complete(prompt))
        code = out["code"].strip().upper()
        if code not in codes:
            raise ValueError(code)
        conf = max(0.0, min(1.0, float(out.get("confidence", 0))))
        rules = classify_rules(text)
        runner = rules["code"] if rules["code"] != code else rules["runner_up"]
        return {"code": code, "confidence": round(conf, 2), "why": str(out.get("why", ""))[:200],
                "runner_up": runner, "source": "llm"}
    except Exception:  # malformed answer or network error: fall back, and say so
        fallback = classify_rules(text)
        fallback["source"] = "rules (LLM fallback)"
        return fallback


def extract_llm(row, client):
    """Stage 2 fallback for records the per-source parser can't read."""
    try:
        out = _json(client.complete(EXTRACT_PROMPT.format(source=row["source"], text=row["raw_text"])))
        return {"request": str(out["request"]).strip(), "customer_quote": str(out.get("customer_quote", "")).strip(),
                "context": str(out.get("context", "")).strip() or "LLM extraction", "nps_score": None}
    except Exception:
        return None
