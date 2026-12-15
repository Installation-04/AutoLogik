"""Génération / modification d'un programme par l'IA, avec extraction JSON robuste et une passe de réparation."""
import json
import re

import httpx
from pydantic import ValidationError

from backend.ai.providers import AIConfig, AIError, chat
from backend.plc.ir import Issue, ProgramContent, VENDORS
from backend.plc.validate import validate

VENDOR_RULES = {
    "rockwell": """Target: Rockwell Logix (Studio 5000). Tag data types: BOOL, SINT, INT, DINT, LINT, REAL, STRING, TIMER, COUNTER, CONTROL (arrays as DINT[10]).
Tag names: letters/digits/underscore, max 40 chars, no '__', no trailing '_'.
Three routine languages are allowed ("RLL", "ST", "FBD"):
- "RLL" (ladder): `code` holds one rung per statement in Logix neutral text, each ending with ';'. Branches use [path1,path2]. Example:
  // Motor seal-in
  XIC(Start)[XIO(Stop),XIC(Motor_Run)]OTE(Motor_Run);
  Supported instructions: XIC XIO OTE OTL OTU ONS TON TOF RTO CTU CTD RES EQU NEQ LES LEQ GRT GEQ LIM MOV CLR ADD SUB MUL DIV CPT JSR.
  Timers: TON(Timer_Tag,?,?) — the preset is set via the TIMER tag's "initial" (milliseconds); always write the two '?' operands.
  Lines starting with // immediately before a rung are that rung's comment.
- "ST" (structured text): IEC 61131-3 with ':=' assignments; timer instructions in ST are written like TONR(tag) only if you are certain; otherwise prefer RLL for timers.
- "FBD": see the FBD text format below. Supported blocks for Rockwell export: AND OR XOR NOT ADD SUB MUL DIV GT GE LT LE EQ NE TON TOF CTU and user AOIs.
Prefer ladder for discrete logic, FBD for signal/data flow, and ST for math/sequencing. Physical I/O: declare an alias tag with "address" like Local:1:I.Data.0.""",
    "siemens": """Target: Siemens TIA Portal, S7-1200/1500. Prefer "ST" routines (SCL); "RLL" and "FBD" are accepted and are converted to SCL at export. Types: Bool, Int, DInt, Real, Time, String and IEC timers/counters as TON, TOF, TP, CTU, CTD instances.
Refer to declared variables by their plain name (the exporter adds the '#' prefix). Use `direction` to place tags in VAR_INPUT / VAR_OUTPUT / VAR (local).
Timers: declare a tag of data_type TON and call it as Timer(IN := cond, PT := T#5s); then read Timer.Q.""",
    "schneider": """Target: Schneider EcoStruxure Machine Expert (CODESYS, IEC 61131-3). Prefer "ST" routines; "FBD" (native when it is the only routine) and "RLL" (converted to ST) are accepted. Types: BOOL, INT, DINT, REAL, TIME, STRING; function blocks TON, TOF, TP, CTU, CTD, R_TRIG, F_TRIG.
Use `direction` for inputs/outputs; physical I/O goes in `address` using IEC syntax like %IX0.0 / %QX0.0.
Timers: declare tag of data_type TON and call Timer(IN := cond, PT := T#5s); read Timer.Q.""",
}

COMMON = """
FBD TEXT FORMAT ("FBD" routines): one statement per ';', a // line before a statement is that network's comment.
  Run_Req := OR(AND(Start_PB, NOT(Stop_PB)), Run_Req);      // output := block expression (nesting = wiring)
  T1: TON(IN := Run_Req, PT := T#3s);                       // blocks with memory (TON TOF CTU CTD R_TRIG F_TRIG, AOIs) MUST have an instance name; declare it as a tag of that type
  Motor_Run := T1.Q;                                         // read an instance output with Name.Pin
  Blocks: AND OR XOR (2+ inputs) NOT ADD SUB MUL DIV GT GE LT LE EQ NE SEL MOVE TON(IN,PT→Q,ET) TOF CTU(CU,RESET,PV→Q,CV) CTD R_TRIG F_TRIG.
CUSTOM INSTRUCTIONS (AOI): when the user asks for a reusable instruction/function block, put it in "aois": each has name, description, revision,
  "parameters" [{"name","data_type","usage":"input|output|inout","description","required":true,"visible":true,"default":null}],
  "locals" (internal tags, kept between calls) and "routines" (the "Logic", any of RLL/ST/FBD, is_main=true; use parameter/local names directly).
  Use it: declare a tag whose data_type is the AOI name (the instance), then
  - ladder: AOIName(Instance, Param1, Param2, ...)   (instance first, then the parameters in the order declared)
  - FBD:    Inst1: AOIName(Cmd := x);  Y := Inst1.Out;
  - ST:     Inst1(Cmd := x);  y := Inst1.Out;
  Do NOT reuse the name of a standard instruction/block as an AOI name.
"""

SYSTEM = """You are a senior PLC programmer helping a controls technician. You write clear, conservative, well-commented industrial control logic.
{vendor_rules}
{common}

OUTPUT FORMAT — reply with ONE JSON object and nothing else (no markdown fences, no prose outside JSON):
{{"message": "<short explanation for the technician: what you did, assumptions, things to verify>",
 "program": {{"tags": [{{"name": "...", "data_type": "BOOL", "description": "...", "initial": null, "direction": "local", "address": ""}}],
              "routines": [{{"name": "MainRoutine", "language": "RLL", "description": "...", "code": "...", "is_main": true}}],
              "aois": []}}}}

RULES
- "program" is the COMPLETE program after your change (not a diff). Keep everything that was not asked to change.
- Declare every tag that the logic uses. Give each tag a short description.
- Exactly one routine has is_main=true. Keep existing "aois" unless asked to change them.
- Standard industrial practice: fail-safe states, E-stop handling as normally-closed logic, no double coils, no outputs written from several places.
- This is a draft that a qualified human reviews and tests before any use on a machine. Never claim it is safety-rated; point out safety assumptions in "message".
- Write descriptions, comments and "message" in the language of the user's request (default: French).
{conventions}"""


def build_system(vendor: str, conventions: str = "") -> str:
    conv = f"\nProject conventions given by the user (follow them):\n{conventions.strip()}" if conventions.strip() else ""
    return SYSTEM.format(vendor_rules=VENDOR_RULES[vendor], common=COMMON, conventions=conv)


def extract_json(text: str) -> dict:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    candidates = [fence.group(1)] if fence else []
    candidates.append(text)
    dec = json.JSONDecoder()
    for cand in candidates:
        for m in re.finditer(r"\{", cand):
            try:
                obj, _ = dec.raw_decode(cand[m.start():])
            except ValueError:
                continue
            if isinstance(obj, dict) and "program" in obj:
                return obj
    raise ValueError("La réponse du modèle ne contient pas de JSON exploitable.")


def _parse(text: str) -> tuple[str, ProgramContent]:
    obj = extract_json(text)
    return str(obj.get("message", "")), ProgramContent.model_validate(obj["program"])


SCOPES = ("program", "routine", "aoi")


def scope_instruction(scope: str, target: str) -> str:
    if scope == "routine":
        who = f'the routine named "{target}" (rewrite it completely)' if target else "ONE new routine"
        return (f"SCOPE: work on {who} only. In \"program\" return ONLY that routine under \"routines\" (language of your choice among those allowed), "
                "plus under \"tags\" only the tags it needs that do not exist yet or whose definition must change. Do not return other routines or AOIs; "
                "they are kept as they are. The server merges your result into the current program.")
    if scope == "aoi":
        who = f'the AOI named "{target}" (rewrite it completely)' if target else "ONE new AOI (reusable instruction / function block)"
        return (f"SCOPE: work on {who} only. In \"program\" return ONLY that AOI under \"aois\", plus under \"tags\" an instance tag of that AOI type if "
                "none exists. Do not return other routines or AOIs. The server merges your result into the current program.")
    return ""


def merge(current: ProgramContent, part: ProgramContent) -> ProgramContent:
    """Fusionne un résultat partiel (une routine / une AOI) dans le programme courant : remplace par nom, sinon ajoute, ne supprime rien."""
    out = current.model_copy(deep=True)

    def upsert(items: list, new: list, fix=None) -> None:
        idx = {i.name.lower(): k for k, i in enumerate(items)}
        for n in new:
            k = idx.get(n.name.lower())
            if k is None:
                items.append(n)
                idx[n.name.lower()] = len(items) - 1
                if fix:
                    fix(items[-1], None)
            else:
                old = items[k]
                items[k] = n
                if fix:
                    fix(items[k], old)

    def routine_fix(new, old):
        new.is_main = old.is_main if old is not None else False

    upsert(out.tags, part.tags)
    upsert(out.routines, part.routines, routine_fix)
    upsert(out.aois, part.aois)
    if out.routines and not any(r.is_main for r in out.routines):
        out.routines[0].is_main = True
    return out


def run(cfg: AIConfig, vendor: str, current: ProgramContent, history: list[dict], prompt: str,
        spec: str = "", conventions: str = "", transport: httpx.BaseTransport | None = None,
        scope: str = "program", target: str = "", platform: str = "") -> dict:
    system = build_system(vendor, conventions)
    ctx = [f"Vendor: {VENDORS[vendor]}"]
    if platform.strip():
        ctx.append(f"Target controller / software version: {platform.strip()}. Only use instructions and features available on it; if unsure, prefer basic ones.")
    if spec.strip():
        ctx.append(f"Program notes / specification:\n{spec.strip()}")
    if current.tags or current.routines:
        ctx.append("CURRENT PROGRAM (JSON):\n" + json.dumps(current.model_dump(), ensure_ascii=False))
    else:
        ctx.append("The program is empty: create it from scratch.")
    extra = scope_instruction(scope, target.strip())
    messages = [*history[-8:], {"role": "user", "content": "\n\n".join(ctx) + (f"\n\n{extra}" if extra else "") + "\n\nREQUEST:\n" + prompt}]

    raw = chat(cfg, system, messages, transport)
    repaired = False
    for attempt in range(3):  # 1 réponse + au plus 2 relances de réparation
        try:
            message, program = _parse(raw)
            if scope in ("routine", "aoi"):
                program = merge(current, program)
        except (ValueError, ValidationError) as exc:
            if attempt == 2:
                raise AIError(f"Le modèle n'a pas respecté le format attendu : {exc}") from exc
            messages += [{"role": "assistant", "content": raw},
                         {"role": "user", "content": f"Your reply was not valid ({str(exc)[:300]}). Reply again with ONLY the JSON object in the required format."}]
            raw, repaired = chat(cfg, system, messages, transport), True
            continue
        issues = validate(vendor, program)
        errors = [i for i in issues if i.level == "error"]
        if errors and attempt < 2:
            listing = "\n".join(f"- {i.where}: {i.message}" for i in errors[:12])
            messages += [{"role": "assistant", "content": raw},
                         {"role": "user", "content": f"The static checker found errors. Fix them and return the complete corrected JSON object:\n{listing}"}]
            raw, repaired = chat(cfg, system, messages, transport), True
            continue
        return {"message": message, "program": program.model_dump(), "issues": [i.model_dump() for i in issues], "repaired": repaired}
    raise AIError("Échec de génération.")  # pragma: no cover
