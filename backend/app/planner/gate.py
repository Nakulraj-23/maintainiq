"""The evidence gate: plain code that checks every statement the model made.

A language model can write a confident sentence with no basis. Before anyone
sees a diagnosis, each claim must point to proof the system actually holds:
  - "chunk:<id>"   a passage from the failure-mode library that was retrieved
                   for THIS alert (the model cannot cite what it was not shown);
  - "signal:<key>" a sensor feature in THIS alert's evidence;
  - "tool:<name>"  the output of a planner tool call (stock, slot, cost).

Checks, in order (the first failure decides the reason):
  1. has_ref       the claim cites at least one reference
  2. ref_exists    every cited reference exists in the allowed set
  3. direction     words like "rises/higher" or "falls/lower" next to a signal
                   must match that signal's measured direction
  4. numbers       every number in the claim appears in the cited evidence
                   (within 5%), so no invented figures
  5. support       the claim shares enough content words with the cited
                   passages and signal labels (lexical entailment check)
  6. relevance     a cited library passage must itself describe the claim, so a
                   reading cannot be tied to a failure mode just by citing it

Claims that fail are removed and shown separately with the reason. The final
verdict: "supported" (everything kept), "partial" (core diagnosis kept, some
claims removed) or "abstain" (the diagnosis itself is unsupported, so the
system says "I don't know" instead of guessing).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.knowledge.embed import TOKEN, tokens

UP = {"higher", "high", "rise", "rises", "rising", "risen", "increase", "increases", "increased",
      "increasing", "more", "faster", "longer", "above", "elevated", "climbs", "climbing", "up"}
DOWN = {"lower", "low", "fall", "falls", "falling", "drop", "drops", "dropped", "decrease",
        "decreases", "decreased", "decreasing", "less", "slower", "shorter", "below", "reduced", "down"}
NUM = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?")
MINUS = re.compile(r"[\u2212\u2013\u2014\u2011\u2012](?=\d)")  # typographic minus signs written by models
REF_TAG = re.compile(r"\(?\b(?:chunk|signal|tool):[\w.]+\)?")  # "(chunk:43)" is a citation, not a figure
CITED_IN_TEXT = re.compile(r"\b(chunk|signal|tool):([\w.]+?)(?=[\s,;)]|\.?$)")
CLAUSE = re.compile(r"[,;(]|\bwhereas\b|\bbut\b|\bversus\b|\bvs\b")
NAME_FILLER = {"compressor", "pressure", "time", "times", "the", "is", "off", "on"}
MIN_SUPPORT = 0.5  # share of the claim's content words found in its cited evidence
MIN_RELEVANCE = 0.34  # share of them found in the cited library passage alone
GENERIC = {"far", "much", "very", "compressor", "air", "normal", "system", "unit", "time", "alert", "window", "value",
           "suggests", "indicates", "consistent", "likely", "points", "shows", "observed",
           "vs", "per", "hour", "hours", "about", "around", "approximately", "roughly", "because", "which"}


@dataclass
class Allowed:
    chunks: dict[int, str]                       # chunk id -> passage text (with title, section)
    signals: dict[str, dict]                      # feature key -> evidence entry
    tools: dict[str, dict] = field(default_factory=dict)  # tool name -> its output


@dataclass
class ClaimResult:
    kind: str
    text: str
    refs: list[str]
    kept: bool
    check: str            # name of the failed check, or "passed"
    reason: str
    support: float


# Plain names used in the interface for the words the library uses ("power draw" is the motor current).
PLAIN_WORDS = {"draw": "current", "tank": "reservoir", "output": "outlet"}


def stem(w: str) -> str:
    """Very light stemming so 'estimated' matches 'estimate' and 'rests' matches 'rest'.

    Also maps the plain names of signals to the library's words, so 'Motor power draw' matches 'motor current'.
    """
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: -len(suf)]
            break
    w = w.rstrip("e") if len(w) > 3 else w
    return PLAIN_WORDS.get(w, w)


NAME_SYNONYMS = {stem(w) for w in ("fall", "drop")}


def _parse_ref(ref: str) -> tuple[str, str]:
    kind, _, val = str(ref).partition(":")
    return kind.strip().lower(), val.strip()


def _numbers(text: str) -> list[float]:
    return [float(x) for x in NUM.findall(text)]


def _evidence_numbers(allowed: Allowed, refs: list[tuple[str, str]]) -> list[float]:
    nums: list[float] = []
    for kind, val in refs:
        if kind == "chunk":
            nums += _numbers(allowed.chunks[int(val)])
        elif kind == "signal":
            e = allowed.signals[val]
            nums += [e["observed"], e["normal"], abs(e["z"])]
            if e.get("unit") == "fraction":  # 0.37 may be written as 37%
                nums += [e["observed"] * 100, e["normal"] * 100]
        elif kind == "tool":
            nums += _numbers(str(allowed.tools[val]))
    return nums


def _evidence_text(allowed: Allowed, refs: list[tuple[str, str]]) -> str:
    out = []
    for kind, val in refs:
        if kind == "chunk":
            out.append(allowed.chunks[int(val)])
        elif kind == "signal":
            e = allowed.signals[val]
            out.append(f"{e['label']} {e['direction']} {e.get('unit', '')} {val.replace('_', ' ')}")
        elif kind == "tool":
            out.append(f"{val.replace('_', ' ')} {allowed.tools[val]}".replace("_", " "))
    return " ".join(out)


def _normalise(text: str) -> str:
    return REF_TAG.sub(" ", MINUS.sub("-", text))


def _said_direction(text: str, label: str, n_signals: int) -> str | None:
    """The up/down word that talks about THIS signal: taken from the clause that names it.

    A claim like "outlet pressure is 8.3 vs 0.6, showing a large drop across the separator" must not be read as
    "outlet pressure dropped". If no clause names the signal, the whole claim is used only when it cites one signal.
    """
    name = {stem(w) for w in tokens(label)}
    if name & NAME_SYNONYMS:  # "Pressure drop" is also written "pressure fall"
        name |= NAME_SYNONYMS
    distinct = {w for w in name if w not in {stem(x) for x in NAME_FILLER}}
    clauses = [c for c in CLAUSE.split(text.lower()) if c.strip()]
    hit = next((c for c in clauses if distinct & {stem(w) for w in TOKEN.findall(c)}), None)
    if hit is None:
        if n_signals > 1:
            return None
        hit = text.lower()
    # Raw words here: the search tokenizer drops "more"/"less" as stop words.
    return next((("higher" if w in UP else "lower") for w in TOKEN.findall(hit)
                 if stem(w) not in name and (w in UP or w in DOWN)), None)


def check_claim(kind: str, text: str, refs: list[str], allowed: Allowed) -> ClaimResult:
    text_shown, text = text, _normalise(text)

    def res(kept, check, reason, support=0.0):
        return ClaimResult(kind, text_shown, list(refs), kept, check, reason, round(support, 2))

    if not refs:
        return res(False, "has_ref", "No evidence was cited.")
    parsed = [_parse_ref(r) for r in refs]
    for k, v in parsed:
        ok = ((k == "chunk" and v.isdigit() and int(v) in allowed.chunks)
              or (k == "signal" and v in allowed.signals)
              or (k == "tool" and v in allowed.tools))
        if not ok:
            return res(False, "ref_exists", "It cited a source that is not part of this alert's evidence.")

    # Direction: the up/down word in the clause that names the signal, ignoring words that are
    # part of the signal's own name ("Pressure fall rate" is a name, not a fall).
    sig_refs = [v for k, v in parsed if k == "signal"]
    for v in sig_refs:
        e = allowed.signals[v]
        said = _said_direction(text, e["label"], len(sig_refs))
        if said and said != e["direction"]:
            return res(False, "direction", f"Says {e['label'].lower()} went {'up' if said == 'higher' else 'down'}; "
                                           f"it went {'up' if e['direction'] == 'higher' else 'down'}.")

    ev_nums = _evidence_numbers(allowed, parsed)
    for n in _numbers(text):  # a z-score may be written with its sign; the evidence keeps its size
        if not any(abs(m - e) <= max(0.05 * abs(e), 0.011) for e in ev_nums for m in (n, abs(n))):
            return res(False, "numbers", f"The number {n:g} does not appear in the cited evidence.")

    # Numbers were checked above; units come with the signal. Neither counts as a key word.
    content = set(tokens(NUM.sub(" ", text))) - GENERIC - UP - DOWN
    if not content:
        return res(True, "passed", "Short claim; references verified.", 1.0)
    ev_words = {stem(w) for w in tokens(_evidence_text(allowed, parsed))}
    support = sum(1 for w in content if stem(w) in ev_words) / len(content)
    if support < MIN_SUPPORT:
        return res(False, "support", f"Only {support:.0%} of the claim's key words appear in the cited evidence.",
                   support)
    # A cited passage must itself be about the claim. Otherwise a sensor reading
    # could be "linked" to any failure mode just by citing its document.
    chunk_refs = [(k, v) for k, v in parsed if k == "chunk"]
    if chunk_refs:
        chunk_words = {stem(w) for w in tokens(_evidence_text(allowed, chunk_refs))}
        # "pressure" alone says nothing about which part is meant, so it cannot make a passage relevant.
        topical = {w for w in content if stem(w) != stem("pressure")} or content
        relevance = sum(1 for w in topical if stem(w) in chunk_words) / len(topical)
        if relevance < MIN_RELEVANCE:
            # A plain sensor reading, fully backed by its own signal, is still true: keep it, but it does not count
            # as evidence for the fault (gate() only counts findings that passed every check).
            sig_only = [(k, v) for k, v in parsed if k == "signal"]
            if sig_only:
                sig_words = {stem(w) for w in tokens(_evidence_text(allowed, sig_only))}
                if sum(1 for w in content if stem(w) in sig_words) / len(content) >= MIN_SUPPORT:
                    return res(True, "reading_only", "The sensor reading is backed, but the cited note does not "
                                                     "describe it, so it is not counted as proof of the fault.",
                               relevance)
            return res(False, "relevance", f"The cited passage does not describe this ({relevance:.0%} overlap).",
                       relevance)
    return res(True, "passed", "Every check passed.", support)


def gate(answer: dict, allowed: Allowed, valid_modes: set[str]) -> dict:
    """Check a diagnosis (or plan) answer. Returns kept/removed claims and a verdict."""
    results: list[ClaimResult] = []
    for section in ("findings", "checks", "actions"):
        for item in answer.get(section) or []:
            if isinstance(item, dict):
                text = str(item.get("text", ""))
                refs = [str(r) for r in item.get("refs") or []]
                if not refs:  # some models write "(signal:x, chunk:5)" in the sentence and leave refs empty
                    refs = [f"{k}:{v}" for k, v in CITED_IN_TEXT.findall(text)]
                results.append(check_claim(section, text, refs, allowed))
    mode = str(answer.get("failure_mode", "")).strip()
    findings_kept = [r for r in results if r.kind == "findings" and r.kept and r.check == "passed"]
    removed = [r for r in results if not r.kept]

    if mode not in valid_modes:
        verdict, why = "abstain", f"The suggested fault '{mode}' is not one of the library notes that were searched."
    elif not findings_kept:
        verdict, why = "abstain", "No statement linking the sensor readings to this fault survived the fact check."
    elif removed:
        verdict, why = "partial", f"{len(removed)} of {len(results)} statements were removed by the fact check."
    else:
        verdict, why = "supported", "Every statement is backed by cited evidence."
    return {
        "verdict": verdict,
        "reason": why,
        "failure_mode": mode if verdict != "abstain" else None,
        "kept": [r.__dict__ for r in results if r.kept],
        "removed": [r.__dict__ for r in removed],
        "counts": {"total": len(results), "kept": len(results) - len(removed), "removed": len(removed)},
    }
