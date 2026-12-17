import { useEffect, useState } from "react";
import { Download, FileDown } from "lucide-react";
import { api, download } from "../api";
import type { ExportTarget, Program, RefCompare, Settings } from "../types";
import { Modal, useToast } from "../components/ui";

export default function ExportModal({ program, onClose }: { program: Program; onClose: () => void }) {
  const toast = useToast();
  const [targets, setTargets] = useState<ExportTarget[]>([]);
  const [rev, setRev] = useState("32.00");
  const [ctrl, setCtrl] = useState("Controller");
  const [aoi, setAoi] = useState(program.content.aois[0]?.name ?? "");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [cmp, setCmp] = useState<{ target: string; res: RefCompare } | null>(null);

  useEffect(() => {
    api.get<ExportTarget[]>("/api/export/targets").then((t) => setTargets(t.filter((x) => x.vendors.includes(program.vendor) && (x.id !== "aoi-l5x" || program.content.aois.length > 0))));
    api.get<{ settings: Settings }>("/api/settings").then((r) => { const v = (program.plc_version ?? "").trim().replace(/^[vV]/, ""); setRev(v ? (/^\d+$/.test(v) ? `${v}.00` : v) : r.settings.rockwell_revision); setCtrl(r.settings.controller_name); });
  }, [program.vendor]);

  async function run(t: ExportTarget) {
    setBusy(t.id); setError("");
    const qs = program.vendor === "rockwell" ? `?revision=${encodeURIComponent(rev)}&controller=${encodeURIComponent(ctrl)}${t.id === "aoi-l5x" ? `&aoi=${encodeURIComponent(aoi)}` : ""}` : "";
    try { toast("ok", `Fichier enregistré : ${await download(`/api/programs/${program.id}/export/${t.id}${qs}`, `${program.name}.${t.ext}`)}`); }
    catch (e) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setBusy(null); }
  }

  async function check(t: ExportTarget) {
    setError("");
    const qs = program.vendor === "rockwell" ? `?revision=${encodeURIComponent(rev)}&controller=${encodeURIComponent(ctrl)}${t.id === "aoi-l5x" ? `&aoi=${encodeURIComponent(aoi)}` : ""}` : "";
    try { setCmp({ target: t.id, res: await api.get<RefCompare>(`/api/programs/${program.id}/export-check/${t.id}${qs}`) }); }
    catch (e) { setError(e instanceof Error ? e.message : String(e)); }
  }

  return (
    <Modal title="Exporter le programme" onClose={onClose} width="max-w-2xl">
      <div className="space-y-2.5">
        {targets.map((t) => (
          <div key={t.id} className="card flex items-center gap-4 p-3.5">
            <FileDown size={20} className="shrink-0 text-brand" />
            <div className="min-w-0 flex-1">
              <p className="text-[13.5px] font-medium">{t.label} <span className="font-mono text-xs text-muted">.{t.ext}</span></p>
              <p className="text-xs leading-relaxed text-muted">{t.hint}</p>
              {t.id === "aoi-l5x" && program.content.aois.length > 1 && (
                <select className="input mt-2 !w-auto !py-1" value={aoi} onChange={(e) => setAoi(e.target.value)} aria-label="AOI à exporter">
                  {program.content.aois.map((a) => <option key={a.name}>{a.name}</option>)}
                </select>
              )}
            </div>
            {program.format_ref && ["l5x", "aoi-l5x", "plcopen"].includes(t.id) && <button className="btn" onClick={() => check(t)} title="Compare le fichier généré à ta référence de format">Comparer</button>}
            <button className="btn btn-primary" disabled={!!busy} onClick={() => run(t)}><Download size={14} /> {busy === t.id ? "…" : "Exporter"}</button>
          </div>
        ))}
      </div>
      {program.vendor === "rockwell" && (
        <div className="mt-4 grid grid-cols-2 gap-3">
          <div><label className="label">Révision logicielle (SoftwareRevision){program.plc_version ? " — reprise de la version du programme" : ""}</label><input className="input font-mono" value={rev} onChange={(e) => setRev(e.target.value)} /></div>
          <div><label className="label">Nom du contrôleur (contexte)</label><input className="input font-mono" value={ctrl} onChange={(e) => setCtrl(e.target.value)} /></div>
        </div>
      )}
      {cmp && (
        <div className="mt-4 rounded-lg border border-line bg-bg p-3 text-[12.5px]">
          <p className="font-medium">{cmp.res.available ? `Comparaison avec ta référence : ${cmp.res.warnings} point(s) à vérifier, ${cmp.res.infos} information(s)` : cmp.res.note}</p>
          {cmp.res.available && cmp.res.items.length === 0 && <p className="mt-1 text-ok">Aucun écart de structure détecté.</p>}
          <ul className="mt-1.5 max-h-48 space-y-1 overflow-auto">
            {cmp.res.items.map((i, k) => (
              <li key={k} className={i.level === "warn" ? "text-warn" : "text-muted"}><span className="font-mono text-[11px]">{i.path.split("/").slice(-2).join("/")}</span> — {i.text}</li>
            ))}
          </ul>
          <p className="mt-1.5 text-[11px] text-muted">Un écart n'est pas forcément une erreur : ta référence ne contient que ce que ton petit export utilisait. Les points « à vérifier » valent la peine d'être testés à l'import.</p>
        </div>
      )}
      {error && <div className="mt-4 rounded-lg border border-err/40 bg-err/10 px-3.5 py-2.5 text-[13px] text-err">{error}</div>}
      <p className="mt-4 text-xs leading-relaxed text-muted">
        Les formats sont générés selon la documentation publique des fabricants, mais n'ont pas tous été validés avec chaque version de logiciel.
        Importe d'abord dans un projet de test, compile, et révise la logique avant toute mise en service.
      </p>
    </Modal>
  );
}
