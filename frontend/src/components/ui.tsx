import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Info, X } from "lucide-react";
import type { Vendor } from "../types";
import { VENDOR_LABEL } from "../types";

/* ───────── Modal ───────── */
export function Modal({ title, onClose, children, width = "max-w-xl", footer }: {
  title: React.ReactNode; onClose: () => void; children: React.ReactNode; width?: string; footer?: React.ReactNode;
}) {
  useEffect(() => {
    const h = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4" onMouseDown={onClose}>
      <div className={`fade-in card flex max-h-[90vh] w-full flex-col shadow-2xl ${width}`} onMouseDown={(e) => e.stopPropagation()} role="dialog" aria-modal>
        <div className="flex items-center justify-between border-b border-line px-5 py-3.5">
          <h2 className="text-[16px] font-semibold">{title}</h2>
          <button className="icon-btn" onClick={onClose} aria-label="Fermer"><X size={16} /></button>
        </div>
        <div className="overflow-auto p-5">{children}</div>
        {footer && <div className="flex justify-end gap-2 rounded-b-xl border-t border-line bg-bg px-5 py-3.5">{footer}</div>}
      </div>
    </div>
  );
}

/* ───────── Toasts ───────── */
type Toast = { id: number; kind: "ok" | "err" | "info"; text: string };
const ToastCtx = createContext<(kind: Toast["kind"], text: string) => void>(() => {});
export const useToast = () => useContext(ToastCtx);

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<Toast[]>([]);
  const push = useCallback((kind: Toast["kind"], text: string) => {
    const id = Date.now() + Math.random();
    setItems((s) => [...s, { id, kind, text }]);
    setTimeout(() => setItems((s) => s.filter((t) => t.id !== id)), kind === "err" ? 8000 : 3500);
  }, []);
  const Icon = { ok: CheckCircle2, err: AlertTriangle, info: Info };
  const color = { ok: "text-ok", err: "text-err", info: "text-brand" };
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="pointer-events-none fixed bottom-4 right-4 z-[60] flex w-[360px] flex-col gap-2">
        {items.map((t) => {
          const I = Icon[t.kind];
          return (
            <div key={t.id} className="fade-in pointer-events-auto card flex items-start gap-2.5 px-3.5 py-3 shadow-xl">
              <I size={16} className={`mt-0.5 shrink-0 ${color[t.kind]}`} />
              <p className="whitespace-pre-line text-[13px] leading-snug">{t.text}</p>
            </div>
          );
        })}
      </div>
    </ToastCtx.Provider>
  );
}

/* ───────── Badges ───────── */
const VENDOR_COLOR: Record<Vendor, string> = { rockwell: "var(--c-rw)", siemens: "var(--c-si)", schneider: "var(--c-sc)" };
export function VendorDot({ vendor, size = 8 }: { vendor: Vendor; size?: number }) {
  return <span className="inline-block shrink-0 rounded-full" style={{ width: size, height: size, background: `rgb(${VENDOR_COLOR[vendor]})` }} />;
}
export function VendorBadge({ vendor }: { vendor: Vendor }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-line px-2.5 py-0.5 text-xs font-medium"
      style={{ color: `rgb(${VENDOR_COLOR[vendor]})`, background: `rgb(${VENDOR_COLOR[vendor]} / 0.1)` }}>
      <VendorDot vendor={vendor} size={6} /> {VENDOR_LABEL[vendor]}
    </span>
  );
}

export function Spinner({ size = 14 }: { size?: number }) {
  return <span className="inline-block animate-spin rounded-full border-2 border-muted/40 border-t-brand" style={{ width: size, height: size }} />;
}

/* ───────── Confirmation (remplace window.confirm, peu fiable dans une fenêtre embarquée) ───────── */
type ConfirmOpts = { title: string; message?: string; confirmLabel?: string; danger?: boolean };
const ConfirmCtx = createContext<(o: ConfirmOpts) => Promise<boolean>>(() => Promise.resolve(false));
export const useConfirm = () => useContext(ConfirmCtx);

export function ConfirmProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<{ opts: ConfirmOpts; resolve: (v: boolean) => void } | null>(null);
  const ask = useCallback((opts: ConfirmOpts) => new Promise<boolean>((resolve) => setState({ opts, resolve })), []);
  const close = (v: boolean) => { state?.resolve(v); setState(null); };
  return (
    <ConfirmCtx.Provider value={ask}>
      {children}
      {state && (
        <Modal title={state.opts.title} width="max-w-md" onClose={() => close(false)}
          footer={<>
            <button className="btn" onClick={() => close(false)}>Annuler</button>
            <button className={`btn ${state.opts.danger ? "btn-danger" : "btn-primary"}`} autoFocus onClick={() => close(true)}>{state.opts.confirmLabel ?? "Confirmer"}</button>
          </>}>
          {state.opts.message && <p className="whitespace-pre-line text-[13px] leading-relaxed text-muted">{state.opts.message}</p>}
        </Modal>
      )}
    </ConfirmCtx.Provider>
  );
}
