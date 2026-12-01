"""Stage 2: turn raw multi-source text into one clean row per request.

Offline prototype: each source has a known shape, so a per-source parser extracts
the request summary and the customer's own words. In production this step would be
an LLM extraction call per raw record.
"""
import re

_FORM = re.compile(
    r'Request: (?P<req>.+?)\. Details: Customer reports: "(?P<quote>.*?)" Business impact: (?P<impact>.*)$')
_CALL = re.compile(
    r'^(?P<lead>.+?) (?:brought up|raised|discussed|call on) (?P<req>.+?)\. '
    r'(?P<who>[^"(]+?) \((?P<title>[^)]*)\): "(?P<quote>.*?)" CSM follow-up: (?P<follow>.+?)\.$')
_NPS = re.compile(r'^NPS score: (?P<score>\d+)/10\. Comment: "(?P<comment>.*)"$')
_ASK = re.compile(r'(?:Please add|Would love|Biggest gap for us:|Missing) (?P<req>.+?)\.$')


def _cap(s):
    return s[:1].upper() + s[1:] if s else s


def normalize(row):
    text, src = row["raw_text"], row["source"]
    out = {"request": "", "customer_quote": "", "context": "", "nps_score": None}
    if src == "Product Intake Form" and (m := _FORM.match(text)):
        out.update(request=m["req"], customer_quote=m["quote"], context=m["impact"])
    elif src == "Call Recording" and (m := _CALL.match(text)):
        out.update(request=m["req"], customer_quote=m["quote"],
                   context=f"CSM follow-up: {m['follow']}")
    elif src == "NPS" and (m := _NPS.match(text)):
        comment = m["comment"]
        ask = _ASK.search(comment)
        out["nps_score"] = int(m["score"])
        out["request"] = ask["req"] if ask else comment
        quote = comment[:ask.start()].strip() if ask else ""
        out["customer_quote"] = quote
        out["context"] = f"NPS {m['score']}/10"
    else:  # unparseable: keep the whole text so nothing is lost
        out["request"] = text
        out["context"] = "PARSE_FALLBACK"
    out["request"] = _cap(out["request"].strip())
    return out
