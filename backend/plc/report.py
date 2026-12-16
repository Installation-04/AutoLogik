"""Documentation HTML autonome et imprimable d'un programme (livrable client / dossier de projet)."""
from datetime import datetime
from html import escape as e

from backend.plc import analysis, validate
from backend.plc.ir import VENDORS, ProgramContent

_CSS = """
body{font:14px/1.5 system-ui,Segoe UI,Arial,sans-serif;color:#1b1f24;max-width:980px;margin:2rem auto;padding:0 1.2rem}
h1{font-size:1.7rem;margin:.2rem 0}h2{margin-top:2rem;border-bottom:2px solid #f5a524;padding-bottom:.2rem}h3{margin-top:1.4rem}
table{border-collapse:collapse;width:100%;margin:.6rem 0;font-size:13px}th,td{border:1px solid #d5d9de;padding:4px 8px;text-align:left;vertical-align:top}
th{background:#f3f4f6}pre{background:#f6f7f9;border:1px solid #e1e4e8;border-radius:6px;padding:.7rem;overflow:auto;font:12.5px/1.45 Consolas,Menlo,monospace;white-space:pre-wrap}
.meta{color:#5b6570}.err{color:#b42318;font-weight:600}.warn{color:#b54708;font-weight:600}.info{color:#475467}
code{font-family:Consolas,Menlo,monospace}.note{background:#fff8e6;border:1px solid #f5d28a;padding:.6rem .8rem;border-radius:6px}
@media print{body{margin:0;max-width:none}h2{break-after:avoid}pre,table{break-inside:avoid}}
"""


def _table(headers: list[str], rows: list[list[str]]) -> str:
    if not rows:
        return '<p class="meta">Aucun.</p>'
    th = "".join(f"<th>{e(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"


def build_html(name: str, vendor: str, content: ProgramContent, *, description: str = "", spec: str = "", model: str = "", version: str = "") -> str:
    issues = validate.validate(vendor, content)
    an = analysis.analyze(vendor, content)
    target = " · ".join(x for x in (model, version) if x and x.strip())
    h = [f"<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'><title>{e(name)} — Documentation</title><style>{_CSS}</style></head><body>",
         f"<h1>{e(name)}</h1><p class='meta'>{e(VENDORS[vendor])}" + (f" · Cible : {e(target)}" if target else "") + f" · Généré par AutoLogik le {datetime.now():%Y-%m-%d %H:%M}</p>"]
    if description:
        h.append(f"<p>{e(description)}</p>")
    s = an["stats"]
    h.append(f"<p>{s['tags']} tags · {s['routines']} routine(s) · {s['aois']} AOI / bloc(s) fonctionnel(s).</p>")
    if spec.strip():
        h.append(f"<h2>Cahier des charges</h2><pre>{e(spec.strip())}</pre>")
    h.append("<h2>Liste des tags</h2>" + _table(["Nom", "Type", "Direction", "Adresse", "Valeur initiale", "Description"],
             [[f"<code>{e(t.name)}</code>", e(t.data_type), e(t.direction), e(t.address), e(t.initial or ""), e(t.description)] for t in content.tags]))
    h.append("<h2>Logique</h2>")
    for r in content.routines:
        h.append(f"<h3>{e(r.name)} <span class='meta'>[{e(r.language)}{' · principale' if r.is_main else ''}]</span></h3>")
        if r.description:
            h.append(f"<p>{e(r.description)}</p>")
        h.append(f"<pre>{e(r.code)}</pre>")
    if content.aois:
        h.append("<h2>AOI / blocs fonctionnels</h2>")
        for a in content.aois:
            h.append(f"<h3>{e(a.name)} <span class='meta'>rév. {e(a.revision)}</span></h3>" + (f"<p>{e(a.description)}</p>" if a.description else ""))
            h.append(_table(["Paramètre", "Type", "Usage", "Description"], [[f"<code>{e(p.name)}</code>", e(p.data_type), e(p.usage), e(p.description)] for p in a.parameters]))
            if a.locals:
                h.append(_table(["Variable locale", "Type", "Description"], [[f"<code>{e(t.name)}</code>", e(t.data_type), e(t.description)] for t in a.locals]))
            for r in a.routines:
                h.append(f"<p><b>{e(r.name)}</b> <span class='meta'>[{e(r.language)}]</span></p><pre>{e(r.code)}</pre>")
    h.append("<h2>Références croisées</h2>" + _table(["Tag", "Lectures", "Écritures", "Écrit par", "Lu dans"],
             [[f"<code>{e(x['name'])}</code>", str(x["reads"]), str(x["writes"]), e(", ".join(x["write_in"])), e(", ".join(x["read_in"]))] for x in an["xref"]]))
    rows = [[f"<span class='{i.level if i.level in ('err', 'warn') else i.level}'>{e({'error': 'Erreur', 'warning': 'Avertissement', 'info': 'Info'}[i.level])}</span>", e(i.where), e(i.message)] for i in issues]
    rows += [[f"<span class='{f['level']}'>{e({'error': 'Erreur', 'warning': 'Avertissement', 'info': 'Info'}[f['level']])}</span> (analyse)", e(f["where"]), e(f["message"])] for f in an["findings"]]
    h.append("<h2>Contrôles et constats</h2>" + _table(["Niveau", "Où", "Message"], rows))
    h.append("<p class='note'>Document généré automatiquement. Le programme doit être relu, simulé et testé par une personne qualifiée avant toute mise en service ; il ne remplace pas la validation de sécurité fonctionnelle.</p></body></html>")
    return "".join(h)
