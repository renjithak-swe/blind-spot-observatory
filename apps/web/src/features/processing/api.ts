import { apiFetch } from "../../shared/api/client";

export interface JobSummary {
  job_id: string;
  status: string;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  error_code: string | null;
  experiment_id: string;
  experiment_name: string;
  operation_name: string;
  operation_version: string;
}

export interface JobDetail extends JobSummary {
  attempt_count: number;
  error_detail: string | null;
  attempts: Array<{
    id: string;
    attempt_number: number;
    state: string;
    worker_id: string | null;
    started_at: string | null;
    finished_at: string | null;
    failure_code: string | null;
  }>;
}

export interface CreateExperimentRequest {
  investigation_id: string;
  name: string;
  operation_name: string;
  operation_version: string;
  parameters: Record<string, unknown>;
  aoi_version_id: string;  // analysis area; NDVI accepts at most the server's method limit (M03-S1)
  inputs: Array<{ evidence_version_id: string; input_role: string; input_order: number }>;
}

export const processingApi = {
  listJobs: (investigationId: string) =>
    apiFetch<JobSummary[]>(`/api/v1/investigations/${investigationId}/processing-jobs`),

  createExperiment: (body: CreateExperimentRequest) =>
    apiFetch<{ experiment_id: string; config_hash: string }>("/api/v1/processing-experiments", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),

  queueJob: (experimentId: string) =>
    apiFetch<{ job_id: string; status: string; was_existing: boolean }>(
      `/api/v1/processing-experiments/${experimentId}/jobs`,
      {
        method: "POST",
        headers: { "Idempotency-Key": `${experimentId}-${Date.now()}` },
      },
    ),

  getJob: (jobId: string) =>
    apiFetch<JobDetail>(`/api/v1/processing-jobs/${jobId}`),

  getManifest: (experimentId: string) =>
    apiFetch<Record<string, unknown>>(`/api/v1/processing-experiments/${experimentId}/manifest`),
};
