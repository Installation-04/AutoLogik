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

export interface ProgramMeta { id: string; folder_id: string | null; name: string; vendor: Vendor; description: string; plc_model: string; plc_version: string; format_ref?: string; updated_at: string }
export interface Program extends ProgramMeta { spec: string; content: Content; chat: ChatMsg[] }
export interface Folder { id: string; parent_id: string | null; name: string }

interface SimFlags { pin?: boolean; pout?: boolean; val?: number | string | null; info?: string[] }
export type LadderNode =
  | ({ type: "seq"; items: LadderNode[] } & SimFlags)
  | ({ type: "branch"; paths: LadderNode[] } & SimFlags)
  | ({ type: "inst"; name: string; args: string[]; kind: string } & SimFlags);
export interface LadderRung { number: number; comment: string; text: string; tree?: LadderNode; error?: string }

export interface ExportTarget { id: string; label: string; hint: string; vendors: Vendor[]; ext: string }
export interface Backup { name: string; size: number; created: string; kind: "manual" | "auto" | "pre-restore" }
export interface Settings {
  ai_provider: string; ai_base_url: string; ai_model: string; ai_conventions: string;
  rockwell_revision: string; controller_name: string; update_check: string; has_api_key: boolean;
}
export interface UpdateInfo { current: string; latest: string; notes: string; page: string; published: string; available: boolean; can_install: boolean; releases_url: string }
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

/** Suggestions de version du logiciel cible (saisie libre possible : la structure des fichiers varie d'une version à l'autre). */
export const VERSION_HINTS: Record<Vendor, { version: string[]; model: string[]; versionLabel: string }> = {
  rockwell: { versionLabel: "Version de Studio 5000 / firmware", version: ["v20.00", "v24.00", "v28.00", "v30.00", "v31.00", "v32.00", "v33.00", "v34.00", "v35.00", "v36.00", "v37.00"], model: ["1756-L7x ControlLogix", "1756-L8x ControlLogix", "1769-L3x CompactLogix", "5069-L3x CompactLogix", "1769-L1x Micro800"] },
  siemens: { versionLabel: "Version de TIA Portal", version: ["V15.1", "V16", "V17", "V18", "V19", "V20"], model: ["S7-1200", "S7-1500", "S7-1500 Software Controller"] },
  schneider: { versionLabel: "Version de Machine Expert", version: ["V1.2", "V2.0", "V2.1", "V2.2"], model: ["M221", "M241", "M251", "M258", "M262"] },
};

export interface Finding { level: "error" | "warning" | "info"; kind: string; where: string; message: string }
export interface XrefRow { name: string; data_type: string; direction: string; address: string; description: string; reads: number; writes: number; read_in: string[]; write_in: string[] }
export interface Analysis {
  stats: { tags: number; routines: number; aois: number; languages: Record<string, number>; size: number; instructions: Record<string, number> };
  findings: Finding[]; xref: XrefRow[]; review: string | null;
}
export interface QuoteAnalysis { summary: string; questions: string[]; tags: Tag[] }
export interface ExtractedDoc { name: string; text: string; chars: number; truncated: boolean; pages: number | null }

export interface Version { id: string; label: string; auto: boolean; created_at: string; tags: number; routines: number; aois: number }
export interface RoutineDiff { name: string; status: "added" | "removed" | "changed"; language: string; fields?: string[]; diff: string }
export interface ProgramDiff {
  identical: boolean;
  tags: { added: string[]; removed: string[]; changed: { name: string; changes: { field: string; before: unknown; after: unknown }[] }[] };
  routines: RoutineDiff[];
  aois: { name: string; status: "added" | "removed" | "changed"; parameters_changed?: boolean; locals_changed?: boolean; routines?: RoutineDiff[] }[];
}
export interface IoImport { tags: Tag[]; skipped: number; warnings: string[] }

export interface FormatRef { id: string; vendor: Vendor; name: string; kind: string; filename: string; created_at: string; software_revision: string; schema_revision: string; elements: number;
  meta?: Record<string, unknown>; samples?: Record<string, string> }
export interface RefCompare { available: boolean; note?: string; items: { level: "warn" | "info"; path: string; text: string }[]; warnings?: number; infos?: number }
