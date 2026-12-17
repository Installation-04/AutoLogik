import { useCallback, useEffect, useState } from "react";
import { ArrowUpCircle, ExternalLink, RefreshCw, X } from "lucide-react";
import { api, openExternal } from "../api";
import type { Settings, UpdateInfo } from "../types";
import { Spinner, useConfirm, useToast } from "../components/ui";

const msg = (e: unknown) => String(e instanceof Error ? e.message : e);

/** Vérifie les nouvelles versions (GitHub) au démarrage si l'option est active ; `refresh` force une vérification. */
export function useUpdate(auto: boolean) {
  const [info, setInfo] = useState<UpdateInfo | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const refresh = useCallback(async () => {
    setBusy(true); setError("");
    try { setInfo(await api.get<UpdateInfo>("/api/update/check?force=true")); } catch (e) { setError(msg(e)); } finally { setBusy(false); }
  }, []);
  useEffect(() => {
    if (!auto) return;
    let live = true;
    api.get<UpdateInfo>("/api/update/check").then((i) => live && setInfo(i)).catch(() => { /* hors ligne : silencieux au démarrage */ });
    return () => { live = false; };
  }, [auto]);
  return { info, error, busy, refresh };
}

export function useInstall() {
  const toast = useToast();
  const confirm = useConfirm();
  const [installing, setInstalling] = useState(false);
  async function install(i: UpdateInfo) {
    const ok = await confirm({
      title: `Installer la version ${i.latest} ?`,
      message: "L'application télécharge le nouvel exe, vérifie son empreinte SHA-256, crée une sauvegarde de vos données, puis se ferme et redémarre toute seule. L'ancien exe est conservé en « AutoLogik.exe.bak ». Vos programmes et réglages ne sont pas touchés.",
      confirmLabel: "Mettre à jour",
    });
    if (!ok) return;
    setInstalling(true);
    try { await api.post("/api/update/install"); toast("ok", "Mise à jour en cours : l'application redémarre…"); } catch (e) { toast("err", msg(e)); setInstalling(false); }
  }
  return { installing, install };
}

export function UpdateBanner({ info, onDetails }: { info: UpdateInfo | null; onDetails: () => void }) {
  const { installing, install } = useInstall();
  const key = info ? `al.update.dismissed.${info.latest}` : "";
  const [hidden, setHidden] = useState(false);
  if (!info?.available || hidden || localStorage.getItem(key)) return null;
  return (
    <div className="flex items-center gap-3 border-b border-brand/30 bg-brand/10 px-4 py-2 text-[13px]">
      <ArrowUpCircle size={16} className="shrink-0 text-brand" />
      <p className="min-w-0 flex-1 truncate">Nouvelle version disponible : <b>v{info.latest}</b> <span className="text-muted">(vous avez v{info.current})</span></p>
      <button className="btn" onClick={onDetails}>Détails</button>
      {info.can_install
        ? <button className="btn btn-primary" disabled={installing} onClick={() => void install(info)}>{installing ? <Spinner /> : null}Mettre à jour</button>
        : <button className="btn btn-primary" onClick={() => openExternal(info.releases_url)}><ExternalLink size={14} />Télécharger</button>}
      <button className="icon-btn" title="Ignorer cette version" onClick={() => { localStorage.setItem(key, "1"); setHidden(true); }}><X size={15} /></button>
    </div>
  );
}

export function UpdatePanel({ s, setS, known, autoRun }: { s: Settings | null; setS: (s: Settings) => void; known?: UpdateInfo | null; autoRun?: boolean }) {
  const toast = useToast();
  const { info: fetched, error, busy, refresh } = useUpdate(false);
  const info = fetched ?? known ?? null;
  useEffect(() => { if (autoRun) void refresh(); }, [autoRun, refresh]);
  const { installing, install } = useInstall();
  const on = (s?.update_check ?? "on") === "on";
  async function toggle(v: boolean) {
    if (!s) return;
    setS({ ...s, update_check: v ? "on" : "off" });
    try { await api.put("/api/settings", { values: { update_check: v ? "on" : "off" } }); } catch (e) { toast("err", msg(e)); }
  }
  return (
    <div className="space-y-3 rounded-lg border border-line p-3.5">
      <div className="flex items-center gap-3">
        <p className="flex-1 font-medium">Mises à jour</p>
        <button className="btn" disabled={busy} onClick={() => void refresh()}>{busy ? <Spinner /> : <RefreshCw size={14} />}Vérifier maintenant</button>
      </div>
      <label className="flex items-start gap-2 text-xs">
        <input type="checkbox" className="mt-0.5" checked={on} onChange={(e) => void toggle(e.target.checked)} />
        <span>Vérifier au démarrage. <span className="text-muted">Seule la page publique des releases GitHub est consultée ; aucune de vos données n'est envoyée.</span></span>
      </label>
      {error && <p className="text-xs text-err">{error}</p>}
      {info && !info.available && <p className="text-xs text-ok">À jour (v{info.current}).</p>}
      {info?.available && (
        <div className="space-y-2">
          <p className="text-[13px]">Version <b>v{info.latest}</b> disponible <span className="text-muted">(actuelle : v{info.current})</span></p>
          {info.notes && <pre className="max-h-40 overflow-auto whitespace-pre-wrap rounded-lg bg-raised p-2.5 text-xs text-muted">{info.notes}</pre>}
          <div className="flex gap-2">
            {info.can_install && <button className="btn btn-primary" disabled={installing} onClick={() => void install(info)}>{installing ? <Spinner /> : <ArrowUpCircle size={14} />}Installer et redémarrer</button>}
            <button className="btn" onClick={() => openExternal(info.page || info.releases_url)}><ExternalLink size={14} />Page de la release</button>
          </div>
          {!info.can_install && <p className="text-xs text-muted">L'installation automatique est réservée à l'exe Windows ; ici, téléchargez la release manuellement.</p>}
        </div>
      )}
    </div>
  );
}
