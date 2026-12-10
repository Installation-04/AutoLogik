export type StepType =
  | "http_request" | "log" | "condition" | "transform" | "notification" | "wait" | "email";

export interface Step {
  id: string;
  name: string;
  type: StepType;
  config: Record<string, unknown>;
  retries?: number;
  retry_delay_ms?: number;
  continue_on_error?: boolean;
  enabled?: boolean;
}

export type TriggerType = "manual" | "webhook" | "schedule";

export interface Workflow {
  id: string;
  name: string;
  description?: string;
  is_active: boolean;
  trigger_type: TriggerType;
  trigger_config: Record<string, unknown>;
  steps: Step[];
  webhook_path?: string | null;
  created_at: string;
  updated_at: string;
  execution_count: number;
  last_execution_status?: string;
}

export type WorkflowTemplate = Pick<Workflow, "name" | "description" | "trigger_type" | "trigger_config" | "steps"> & { id: string };

export interface StepResult {
  step_id: string;
  step_name: string;
  step_type: string;
  status: "success" | "failed" | "skipped" | "condition_false" | "pending" | "running";
  started_at?: string;
  completed_at?: string;
  duration_ms?: number;
  attempts?: number;
  output?: Record<string, unknown>;
  error?: string;
}

export type ExecutionStatus = "pending" | "running" | "success" | "failed" | "stopped" | "cancelled";

export interface Execution {
  id: string;
  workflow_id: string;
  workflow_name?: string;
  status: ExecutionStatus;
  trigger: string;
  input_data: Record<string, unknown>;
  step_results: StepResult[];
  error?: string;
  started_at?: string;
  completed_at?: string;
  duration_ms?: number;
  created_at: string;
}

export interface Variable {
  key: string;
  value: string;
  is_secret: boolean;
  updated_at: string;
}

export interface Stats {
  days: number;
  workflows_total: number;
  workflows_active: number;
  executions_total: number;
  executions_running: number;
  success_rate: number | null;
  avg_duration_ms: number | null;
  by_status: Record<string, number>;
  daily: { date: string; success: number; failed: number; other: number }[];
  top_failing: { workflow_id: string; name: string; failures: number }[];
}

export const isActive = (s: string) => s === "pending" || s === "running";
