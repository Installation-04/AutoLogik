"""Mise en forme de la demande : transforme une demande libre + documents fournis + contexte du programme en brief structuré.

Déterministe (aucun appel au modèle, fonctionne sans clé) : le texte produit est montré à l'utilisateur, modifiable, puis envoyé à l'IA.
"""
import re

from backend.plc.ir import ProgramContent

VENDORS = {"rockwell": "Rockwell / Allen-Bradley (Studio 5000, Logix)", "siemens": "Siemens (TIA Portal, SCL)", "schneider": "Schneider Electric (Machine Expert, PLCopen)"}
SCOPES = {"program": "Programme complet", "routine": "Une routine", "aoi": "Une AOI / un bloc fonctionnel"}
MAX_DOC = 4000

# (motif cherché dans la demande + documents, question à poser s'il est absent)
_CHECKS = [
    (r"urgence|e-?stop|estop|arr[êe]t d.?urg", "Arrêt d'urgence / sécurité : comment est-il câblé (NF ?) et que doit faire la logique en cas d'arrêt ?"),
    (r"d[ée]faut|alarme|fault|alarm|surcharge|thermique", "Défauts et alarmes : lesquels, mémorisés ou non, et comment les acquitter ?"),
    (r"manuel|auto|mode\b|mode ", "Modes de marche (manuel / automatique) : faut-il les prévoir ?"),
    (r"\bs\b|sec|ms|minute|d[ée]lai|temporis|timer|retard|\d+\s?(?:s|ms)\b", "Temporisations : délais de démarrage, de confirmation de marche, de défaut ?"),
    (r"entr[ée]e|sortie|capteur|d[ée]tecteur|bouton|voyant|vanne|moteur|pompe|v[ée]rin|\bio\b|e/s|di\b|do\b|ai\b|ao\b", "Entrées / sorties : liste des capteurs et actionneurs (nom, type, adresse si connue) ?"),
]


def _clip(text: str, n: int = MAX_DOC) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text if len(text) <= n else text[:n].rstrip() + "\n[… texte tronqué, " + str(len(text) - n) + " caractères omis]"


def _context(content: ProgramContent) -> list[str]:
    if not (content.tags or content.routines or content.aois):
        return ["Programme vide : à créer à partir de zéro."]
    out = [f"{len(content.tags)} tag(s), {len(content.routines)} routine(s), {len(content.aois)} AOI/bloc(s)."]
    if content.routines:
        out.append("Routines : " + ", ".join(f"{r.name} ({r.language}{', principale' if r.is_main else ''})" for r in content.routines[:20]))
    if content.aois:
        out.append("AOI / blocs : " + ", ".join(a.name for a in content.aois[:20]))
    if content.tags:
        shown = ", ".join(f"{t.name}:{t.data_type}" for t in content.tags[:40])
        out.append("Tags existants : " + shown + (f" … (+{len(content.tags) - 40})" if len(content.tags) > 40 else ""))
    return out


def build(vendor: str, request: str, *, platform: str = "", scope: str = "program", target: str = "", spec: str = "", conventions: str = "",
          content: ProgramContent | None = None, attachments: list[dict] | None = None, reference: str = "") -> dict:
    content = content or ProgramContent()
    attachments = [a for a in (attachments or []) if (a.get("text") or "").strip()]
    request = request.strip()
    sections: list[str] = []

    sections.append("## Objectif\n" + (request or "(à préciser)"))

    plat = [f"- Fabricant / logiciel : {VENDORS.get(vendor, vendor)}"]
    plat.append(f"- Automate / version cible : {platform.strip()}" if platform.strip() else "- Automate / version cible : non précisés → n'utiliser que des instructions de base, disponibles partout")
    if reference.strip():
        plat.append("- Référence de format fournie (extrait d'un export réel) :\n  " + _clip(reference, 1200).replace("\n", "\n  "))
    sections.append("## Plateforme cible\n" + "\n".join(plat))

    scope_line = SCOPES.get(scope, scope)
    if scope in ("routine", "aoi"):
        scope_line += f" — {'remplacer « ' + target + ' »' if target else 'création d’un nouvel élément'} ; conserver tout le reste du programme tel quel"
    else:
        scope_line += " — remplace la logique et les tags actuels"
    sections.append("## Portée\n" + scope_line)

    sections.append("## Programme actuel\n" + "\n".join(f"- {x}" for x in _context(content)))

    if spec.strip():
        sections.append("## Cahier des charges enregistré\n" + _clip(spec))
    for a in attachments:
        sections.append(f"## Document fourni : {a.get('name', 'document')}\n" + _clip(a["text"]))

    rules = ["Noms de tags explicites (pas d'espaces), sans doublons ; déclarer chaque tag utilisé.",
             "Arrêt d'urgence / arrêts : logique à sécurité positive (contact NF), sans court-circuiter les arrêts.",
             "Commenter chaque échelon / bloc en français ; ne rien inventer qui ne soit ni dans la demande ni dans les documents : signaler les hypothèses."]
    if conventions.strip():
        rules.append("Conventions de l'utilisateur : " + conventions.strip())
    sections.append("## Contraintes\n" + "\n".join(f"- {r}" for r in rules))

    sections.append("## Livrable attendu\n- Tags (nom, type, description, direction, adresse si connue) puis routines/AOI dans la forme requise par l'application.\n"
                    "- Un court message qui résume ce qui a été fait, les hypothèses retenues et les points à confirmer.")

    haystack = (request + "\n" + spec + "\n" + "\n".join(a["text"] for a in attachments)).lower()
    questions = [q for pat, q in _CHECKS if not re.search(pat, haystack)]
    if questions:
        sections.append("## Points à confirmer (si absents, faire une hypothèse prudente et la signaler)\n" + "\n".join(f"- {q}" for q in questions))
    return {"brief": "\n\n".join(sections), "questions": questions, "attachments": [a.get("name", "") for a in attachments], "chars": sum(len(s) for s in sections)}
