export interface Step {
  id: string;
  name: string;
  type: "http_request" | "log" | "condition" | "transform" | "notification" | "wait";
  config: Record<string, unknown>;
}

export interface Workflow {
  id: string;
  name: string;
  description?: string;
  is_active: boolean;
  trigger_type: "manual" | "webhook" | "schedule";
  trigger_config: Record<string, unknown>;
  steps: Step[];
  created_at: string;
  updated_at: string;
  execution_count: number;
  last_execution_status?: string;
}

export interface StepResult {
  step_id: string;
  step_name: string;
  step_type: string;
  status: "success" | "failed" | "skipped" | "condition_false" | "pending";
  started_at?: string;
  completed_at?: string;
  duration_ms?: number;
  output?: Record<string, unknown>;
  error?: string;
}

export interface Execution {
  id: string;
  workflow_id: string;
  workflow_name?: string;
  status: "pending" | "running" | "success" | "failed" | "stopped";
  trigger: string;
  input_data: Record<string, unknown>;
  step_results: StepResult[];
  error?: string;
  started_at?: string;
  completed_at?: string;
  duration_ms?: number;
  created_at: string;
}
