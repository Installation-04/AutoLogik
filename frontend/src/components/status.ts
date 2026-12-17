import { useSyncExternalStore } from "react";

/** Petit magasin partagé : les vues publient ce que la barre d'état affiche (programme ouvert, enregistrement, contrôles). */
export interface StatusState {
  program: { name: string; vendor: string; model: string; version: string } | null;
  save: "saved" | "dirty" | "saving" | "error" | null;
  errors: number; warnings: number;
}
let state: StatusState = { program: null, save: null, errors: 0, warnings: 0 };
const subs = new Set<() => void>();

export function setStatus(patch: Partial<StatusState>) {
  state = { ...state, ...patch };
  subs.forEach((f) => f());
}
export const useStatus = () => useSyncExternalStore((cb) => { subs.add(cb); return () => subs.delete(cb); }, () => state);

/** Commandes envoyées par les menus aux vues qui possèdent l'état (export, références de format). */
export const ACTIONS = { export: "al:export", refs: "al:refs", newFolder: "al:new-folder" } as const;
export const fire = (name: string) => window.dispatchEvent(new CustomEvent(name));
