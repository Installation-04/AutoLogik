export type Vendor = "rockwell" | "siemens" | "schneider";
export type Direction = "local" | "input" | "output";

export interface Tag { name: string; data_type: string; description: string; initial: string | null; direction: Direction; address: string }
export interface Routine { name: string; language: "ST" | "RLL"; description: string; code: string; is_main: boolean }
export interface Content { tags: Tag[]; routines: Routine[] }
export interface Issue { level: "error" | "warning" | "info"; where: string; message: string }

export interface Proposal { program: Content; issues: Issue[]; repaired: boolean }
export interface ChatMsg { role: "user" | "assistant"; content: string; proposal?: Proposal; applied?: boolean; error?: boolean }

export interface ProgramMeta { id: string; folder_id: string | null; name: string; vendor: Vendor; description: string; updated_at: string }
export interface Program extends ProgramMeta { spec: string; content: Content; chat: ChatMsg[] }
export interface Folder { id: string; parent_id: string | null; name: string }

export type LadderNode =
  | { type: "seq"; items: LadderNode[] }
  | { type: "branch"; paths: LadderNode[] }
  | { type: "inst"; name: string; args: string[]; kind: string };
export interface LadderRung { number: number; comment: string; text: string; tree?: LadderNode; error?: string }

export interface ExportTarget { id: string; label: string; hint: string; vendors: Vendor[]; ext: string }
export interface Backup { name: string; size: number; created: string; kind: "manual" | "auto" | "pre-restore" }
export interface Settings {
  ai_provider: string; ai_base_url: string; ai_model: string; ai_conventions: string;
  rockwell_revision: string; controller_name: string; has_api_key: boolean;
}
export interface Preset { label: string; base_url: string; needs_key: boolean }

export const VENDOR_LABEL: Record<Vendor, string> = { rockwell: "Rockwell", siemens: "Siemens", schneider: "Schneider" };
export const VENDOR_LONG: Record<Vendor, string> = {
  rockwell: "Rockwell / Allen-Bradley · Studio 5000",
  siemens: "Siemens · TIA Portal",
  schneider: "Schneider · Machine Expert",
};
export const emptyContent = (): Content => ({ tags: [], routines: [] });
