export class ApiError extends Error {}

function detailText(d: unknown): string {
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x: { loc?: unknown[]; msg?: string }) => `${(x.loc ?? []).slice(1).join(".")}: ${x.msg}`).join("\n");
  return "Erreur inattendue";
}

async function req<T>(method: string, url: string, body?: unknown, form?: FormData): Promise<T> {
  let res: Response;
  try {
    res = await fetch(url, {
      method,
      headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
      body: form ?? (body !== undefined ? JSON.stringify(body) : undefined),
    });
  } catch {
    throw new ApiError("Le serveur local ne répond pas.");
  }
  if (!res.ok) {
    let detail: unknown = res.statusText;
    try { detail = (await res.json()).detail; } catch { /* corps non-JSON */ }
    throw new ApiError(detailText(detail));
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

export const api = {
  get: <T>(url: string) => req<T>("GET", url),
  post: <T>(url: string, body?: unknown) => req<T>("POST", url, body ?? {}),
  put: <T>(url: string, body: unknown) => req<T>("PUT", url, body),
  patch: <T>(url: string, body: unknown) => req<T>("PATCH", url, body),
  del: (url: string) => req<void>("DELETE", url),
  upload: <T>(url: string, file: File) => { const f = new FormData(); f.append("file", file); return req<T>("POST", url, undefined, f); },
};

/** Télécharge un fichier généré par le serveur ; les erreurs (422…) sont rendues lisibles. */
export async function download(url: string, fallbackName: string): Promise<string> {
  const res = await fetch(url);
  if (!res.ok) {
    let d: unknown = res.statusText;
    try { d = (await res.json()).detail; } catch { /* ignore */ }
    throw new ApiError(detailText(d));
  }
  const cd = res.headers.get("content-disposition") ?? "";
  const name = decodeURIComponent(/filename\*=UTF-8''([^;]+)/.exec(cd)?.[1] ?? /filename="([^"]+)"/.exec(cd)?.[1] ?? fallbackName);
  const blob = await res.blob();
  const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: name });
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  return name;
}

/** Ouvre un lien dans le navigateur par défaut (la fenêtre de bureau n'ouvre pas les liens externes elle-même). */
export function openExternal(url: string) {
  void req("POST", "/api/update/open", { url }).catch(() => { window.open(url, "_blank", "noopener"); });
}
