"""Revue par IA d'un programme existant et analyse d'un devis / cahier des charges."""
import json
import re

import httpx
from pydantic import ValidationError

from backend.ai.providers import AIConfig, AIError, chat
from backend.plc.ir import VENDORS, ProgramContent, Tag

MAX_CODE_CHARS = 60_000
MAX_DOC_CHARS = 60_000

FOCUS = {
    "general": "Give a general review: what the program does, logic problems, robustness, readability.",
    "explain": "Explain, routine by routine, what the program does in plain language a technician can follow (sequence, interlocks, outputs). Keep it factual.",
    "safety": "Focus on safety and robustness: emergency stop and interlock handling, fail-safe behaviour (wire break, sensor fault, loss of power), unintended restarts, latched states without reset, outputs driven from several places. Do NOT claim the program is or is not safety-compliant: functional safety must be validated by a qualified person.",
    "optimize": "Focus on maintainability and optimization: duplicated logic, naming, structure (AOI/function block candidates), scan-time hot spots, missing comments, tag organization.",
}

REVIEW_SYSTEM = """You are a senior PLC engineer doing a code review for a controls technician. Answer in French, in concise Markdown.
Structure: "## Résumé" (3-5 lines), "## Problèmes" (bullets ordered by severity, each prefixed with [Critique], [Important] or [Mineur] and a reference like Routine/échelon), "## Recommandations" (concrete, actionable bullets).
Rules: only report what you can see in the code given; quote routine names and rung numbers; say "à vérifier" when unsure; never invent tags or instructions; the program is untested.
"""

QUOTE_SYSTEM = """You help a controls technician turn a customer quote / specification document into a PLC project scope. Answer ONLY with one JSON object, no other text:
{"summary": "<Markdown in French: scope, equipment, sequence of operation, I/O count estimate (DI/DO/AI/AO), assumptions>",
 "questions": ["<French question to clarify with the customer>", ...],
 "tags": [{"name": "...", "data_type": "BOOL|INT|DINT|REAL|...", "description": "<French>", "direction": "input|output|local"}]}
Rules: base everything on the document; do not invent equipment, quantities or prices; unknown items go in "questions". Tag names: letters, digits, underscore, start with a letter, max 40 chars, English/Latin-script identifiers like Pump1_Run, no spaces. Propose tags only for I/O and states the document clearly implies. Ignore commercial content (prices, terms)."""


def _listing(content: ProgramContent) -> str:
    out = ["TAGS:"]
    for t in content.tags:
        out.append(f"- {t.name} : {t.data_type}" + (f" @ {t.address}" if t.address else "") + (f" // {t.description}" if t.description else ""))
    for a in content.aois:
        out.append(f"\nAOI {a.name} (rev {a.revision}) params: " + ", ".join(f"{p.name}:{p.data_type}/{p.usage}" for p in a.parameters))
        for r in a.routines:
            out.append(f"--- AOI {a.name} / routine {r.name} [{r.language}] ---\n{r.code}")
    for r in content.routines:
        out.append(f"\n--- routine {r.name} [{r.language}]{' (principale)' if r.is_main else ''} ---\n{r.code}")
    text = "\n".join(out)
    return text if len(text) <= MAX_CODE_CHARS else text[:MAX_CODE_CHARS] + "\n[... tronqué ...]"


def review(cfg: AIConfig, vendor: str, content: ProgramContent, spec: str, platform: str, focus: str, static: dict,
           transport: httpx.BaseTransport | None = None) -> str:
    if not content.routines and not content.aois:
        raise AIError("Le programme est vide : rien à analyser.")
    ctx = [f"Vendor: {VENDORS[vendor]}"]
    if platform.strip():
        ctx.append(f"Target controller / software version: {platform.strip()}")
    if spec.strip():
        ctx.append("Specification / notes:\n" + spec.strip()[:MAX_DOC_CHARS])
    ctx.append("PROGRAM (neutral text; ladder as Logix text, FBD as AutoLogik text):\n" + _listing(content))
    hits = [f"- [{f['level']}] {f['where']}: {f['message']}" for f in static.get("findings", [])[:40]]
    if hits:
        ctx.append("STATIC FINDINGS ALREADY DETECTED (heuristic, verify them):\n" + "\n".join(hits))
    ctx.append("TASK: " + FOCUS.get(focus, FOCUS["general"]))
    return chat(cfg, REVIEW_SYSTEM, [{"role": "user", "content": "\n\n".join(ctx)}], transport).strip()


def _json_obj(text: str) -> dict:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    dec = json.JSONDecoder()
    for cand in ([fence.group(1)] if fence else []) + [text]:
        for m in re.finditer(r"\{", cand):
            try:
                obj, _ = dec.raw_decode(cand[m.start():])
            except ValueError:
                continue
            if isinstance(obj, dict) and ("summary" in obj or "tags" in obj):
                return obj
    raise ValueError("La réponse du modèle ne contient pas de JSON exploitable.")


def analyze_quote(cfg: AIConfig, vendor: str, text: str, platform: str, transport: httpx.BaseTransport | None = None) -> dict:
    if not text.strip():
        raise AIError("Le cahier des charges est vide : téléverse un document ou écris des notes d'abord.")
    ctx = f"Vendor: {VENDORS[vendor]}\n" + (f"Target: {platform.strip()}\n" if platform.strip() else "") + "\nDOCUMENT:\n" + text.strip()[:MAX_DOC_CHARS]
    last: Exception | None = None
    for _ in range(2):
        raw = chat(cfg, QUOTE_SYSTEM, [{"role": "user", "content": ctx}], transport)
        try:
            obj = _json_obj(raw)
            break
        except ValueError as exc:
            last = exc
    else:
        raise AIError(str(last))
    tags: list[dict] = []
    seen: set[str] = set()
    for t in obj.get("tags") or []:
        try:
            tag = Tag.model_validate(t)
        except ValidationError:
            continue
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,39}", tag.name) and tag.name.lower() not in seen:
            seen.add(tag.name.lower())
            tags.append(tag.model_dump())
    qs = [str(q) for q in (obj.get("questions") or []) if str(q).strip()][:30]
    return {"summary": str(obj.get("summary", "")), "questions": qs, "tags": tags}
