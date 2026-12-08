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
  aoi_version_id: string | null;
  product_version_id: string | null;  // the DERIVED_PRODUCT evidence version it published, if any
}

export interface Compatibility {
  visual: { allowed: boolean; how: string };
  quantitative: { allowed: boolean; reasons: string[] };
}

export interface PointValue { lon: number; lat: number; inside_raster: boolean; value: number | null }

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

  replay: (experimentId: string) =>
    apiFetch<{ experiment_id: string; config_hash: string }>(
      `/api/v1/processing-experiments/${experimentId}/replay`, { method: "POST" }),

  compatibility: (versionId: string, otherVersionId: string) =>
    apiFetch<Compatibility>(`/api/v1/evidence-versions/${versionId}/compatibility/${otherVersionId}`),

  point: (experimentId: string, lng: number, lat: number) =>
    apiFetch<PointValue>(`/api/v1/processing-experiments/${experimentId}/point/${lng.toFixed(6)}/${lat.toFixed(6)}`),

  getManifest: (experimentId: string) =>
    apiFetch<ManifestResponse>(`/api/v1/processing-experiments/${experimentId}/manifest`),
};

type Areas = Record<string, number>;

/** What a published job records (worker manifest.py); `method` is present for M05 methods. */
export interface Manifest {
  operation: { name: string; version: string; parameters?: Record<string, unknown> };
  inputs: string[];
  produced_at: string;
  output: { s3_uri: string; sha256: string; crs: string; shape: [number, number] };
  method?: {
    profile?: { id: string; validation: string };
    statistics?: {
      aoi_area_m2?: number; valid_area_m2?: number; usable_coverage?: number | null; excluded_area_m2?: Areas;
      ndvi?: { mean_area_weighted: number; p10: number; p50: number; p90: number } | null;
      common_valid_area_m2?: number; missing_area_m2?: Areas;
      difference?: { mean_area_weighted: number; p10: number; p50: number; p90: number } | null;
    };
    policy?: { id: string; validation: string; precedence: string[]; definitions: Record<string, string>;
               closure_tolerance: number; limits: string; area_weights: string };
    scope?: { evidence_version_id: string; acquired_at: string | null; footprint: string };
    assessment?: { aoi_area_m2: number; class_area_m2: Areas; class_share: Areas | null; denominator: string;
                   closure: { sum_m2: number; relative_error: number; tolerance: number }; display_rule: string };
    replay?: { reproduced: boolean; max_abs_difference: number | null; compared_pixels: number; tolerance: number;
               statistics_equal: boolean; original_manifest_id: string };
  } | null;
}

export interface ManifestResponse {
  manifest_id: string;
  checksum: string;
  published_at: string;
  manifest: Manifest;
}
