"""Stage 4: map each group to a product line.

Offline prototype: weighted keyword rules written from each product line's scope.
Confidence = winning score / total score, so a request that matches two product lines
equally gets ~50%. In production this would be an LLM call with the product-line scope
as context; the rules double as a cheap baseline for that LLM's eval.
"""
import re

KEYWORDS = {
    "ADM": {"user": 1, "users": 1, "role": 2, "roles": 2, "permission": 2, "permissions": 2,
            "admin": 2, "access": 1, "sso": 3, "saml": 3, "okta": 2, "sign-on": 3, "login": 2,
            "password": 2, "deprovisioning": 3, "provisioning": 2, "scim": 3, "offboarding": 2,
            "deactivate": 2, "deactivation": 2, "audit": 2, "who changed": 3, "security": 1,
            "idp": 2, "identity": 2, "leavers": 2, "staff": 1, "delegation": 2, "administer": 2},
    "RPT": {"report": 2, "reports": 2, "reporting": 2, "dashboard": 3, "dashboards": 3,
            "export": 2, "excel": 1, "csv": 1, "trend": 3, "trends": 3, "benchmark": 3,
            "benchmarking": 3, "peer": 2, "peers": 2, "analytics": 2, "bi": 2, "snowflake": 3,
            "bigquery": 3, "power bi": 3, "warehouse": 3, "year-over-year": 3, "last year": 2,
            "widgets": 2, "numbers": 1, "data feed": 2},
    "INT": {"api": 3, "rate limit": 3, "rate limits": 3, "webhook": 3, "webhooks": 3,
            "integration": 2, "sync": 2, "salesforce": 3, "servicenow": 3, "itsm": 3,
            "workday": 3, "hris": 3, "hr system": 3, "connector": 2, "api key": 3,
            "api keys": 3, "sandbox": 2, "polling": 2, "developers": 2, "tickets": 1,
            "events": 1},
    "WFL": {"approval": 3, "approvals": 3, "approve": 2, "workflow": 3, "workflows": 3,
            "assign": 2, "auto-assign": 3, "route": 2, "assignment": 2, "sla": 3,
            "escalate": 3, "escalation": 3, "deadline": 2, "overdue": 2, "recurring": 3,
            "template": 2, "templates": 2, "checklist": 2, "checklists": 2, "bulk": 2,
            "reassign": 2, "mass": 2, "notifications": 1, "alerts": 2, "slack": 2, "teams": 2,
            "sign-offs": 2, "triaged": 2},
    "MOB": {"mobile": 3, "app": 2, "phone": 3, "offline": 3, "signal": 2, "photo": 3,
            "photos": 3, "scanning": 2, "push": 3, "notifications": 1, "language": 3,
            "spanish": 3, "french": 3, "localised": 3, "translate": 2, "fonts": 2, "text": 1,
            "dark mode": 3, "accessibility": 3, "screen-reader": 3, "field": 2, "drivers": 2,
            "on the go": 3, "one-tap": 3, "quiet hours": 3},
}


def classify(text):
    t = text.lower()
    scores, hits = {}, {}
    for pl, kws in KEYWORDS.items():
        s, h = 0, []
        for kw, w in kws.items():
            n = len(re.findall(rf"(?<![\w-]){re.escape(kw)}(?![\w-])", t))
            if n:
                s += w * min(n, 3)  # cap repeats so one noisy word can't dominate
                h.append(kw)
        scores[pl], hits[pl] = s, h
    total = sum(scores.values())
    best = max(scores, key=lambda k: (scores[k], k))
    if total == 0:
        return {"code": None, "confidence": 0.0, "why": "No product-line keywords matched",
                "runner_up": None}
    ranked = sorted(scores, key=lambda k: -scores[k])
    runner = ranked[1] if scores[ranked[1]] > 0 else None
    return {"code": best, "confidence": round(scores[best] / total, 2),
            "why": "Matched: " + ", ".join(hits[best][:6]), "runner_up": runner}
