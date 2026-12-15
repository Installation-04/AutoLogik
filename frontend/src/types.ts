export type Vendor = "rockwell" | "siemens" | "schneider";
export type Direction = "local" | "input" | "output";

export interface Tag { name: string; data_type: string; description: string; initial: string | null; direction: Direction; address: string }
export type Language = "ST" | "RLL" | "FBD";
export interface Routine { name: string; language: Language; description: string; code: string; is_main: boolean }
export interface Param { name: string; data_type: string; usage: "input" | "output" | "inout"; description: string; required: boolean; visible: boolean; default: string | null }
export interface AOI { name: string; description: string; revision: string; parameters: Param[]; locals: Tag[]; routines: Routine[] }
export interface Content { tags: Tag[]; routines: Routine[]; aois: AOI[] }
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
export const emptyContent = (): Content => ({ tags: [], routines: [], aois: [] });

export interface FbdNode { id: number; net: number; col: number; row: number; kind: "in" | "out" | "block"; label?: string; literal?: boolean; type?: string; inst?: string; ins?: string[]; outs?: string[]; stateful?: boolean }
export interface FbdEdge { from: number; from_pin: string | null; to: number; to_pin: string }
export interface FbdNetwork { number: number; comment: string; text: string; error: string | null; row: number; rows: number }
export interface FbdGraph { nodes: FbdNode[]; edges: FbdEdge[]; networks: FbdNetwork[]; errors: { net: number; level: string; message: string }[] }
