const STATUS_MAP: Record<string, { label: string; cls: string }> = {
  success: { label: "Success", cls: "bg-green-50 text-green-700 ring-green-600/20" },
  failed: { label: "Failed", cls: "bg-red-50 text-red-700 ring-red-600/20" },
  running: { label: "Running", cls: "bg-blue-50 text-blue-700 ring-blue-600/20" },
  pending: { label: "Pending", cls: "bg-yellow-50 text-yellow-700 ring-yellow-600/20" },
  cancelled: { label: "Cancelled", cls: "bg-slate-100 text-slate-600 ring-slate-500/20" },
  stopped: { label: "Stopped", cls: "bg-slate-100 text-slate-600 ring-slate-500/20" },
  condition_false: { label: "Stopped (condition)", cls: "bg-orange-50 text-orange-700 ring-orange-600/20" },
  skipped: { label: "Skipped", cls: "bg-slate-50 text-slate-500 ring-slate-400/20" },
};

interface Props {
  status: string;
  size?: "sm" | "md";
}

export default function StatusBadge({ status, size = "md" }: Props) {
  const cfg = STATUS_MAP[status] ?? { label: status, cls: "bg-slate-50 text-slate-700 ring-slate-600/20" };
  const pad = size === "sm" ? "px-2 py-0.5 text-xs" : "px-2.5 py-1 text-xs";
  return (
    <span className={`inline-flex items-center rounded-full ring-1 ring-inset font-medium ${cfg.cls} ${pad}`}>
      {cfg.label}
    </span>
  );
}
