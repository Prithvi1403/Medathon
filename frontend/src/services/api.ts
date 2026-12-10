import axios from "axios";
import type {
  AIModelInfo,
  AssessmentItem,
  BrainTwinInfo,
  CaseSummaryItem,
  ClinicianReviewItem,
  ComparisonResponse,
  ComparisonUsFeedFrame,
  FrameAssessmentResponse,
  HealthStatus,
  ImagingStudy,
  MriMprResponse,
  MriSegmentationResult,
  MriSliceResponse,
  PatientCase,
  PatientCaseDetail,
  ReviewableSegmentation,
  StudyMetadataResponse,
  TimelineEventItem,
  UltrasoundAdaptersResponse,
  UltrasoundFrameListResponse,
  UltrasoundSegmentationResult,
} from "../types/api";

const baseURL = import.meta.env.VITE_API_BASE_URL || "/api";

export const apiClient = axios.create({
  baseURL,
  timeout: 10000,
  headers: {
    "Content-Type": "application/json",
  },
});

export function getApiErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const serverMsg = err.response?.data?.error?.message;
    if (serverMsg) return serverMsg;
    if (err.message) return err.message;
  }
  return "An unexpected communication error occurred.";
}

export const api = {
  getHealth: async (): Promise<HealthStatus> => (await apiClient.get<HealthStatus>("/health")).data,
  getCases: async (): Promise<PatientCase[]> => (await apiClient.get<PatientCase[]>("/cases")).data,
  getCasesSummary: async (): Promise<CaseSummaryItem[]> =>
    (await apiClient.get<CaseSummaryItem[]>("/cases/summary")).data,
  getCaseDetail: async (caseId: number | string): Promise<PatientCaseDetail> =>
    (await apiClient.get<PatientCaseDetail>(`/cases/${caseId}`)).data,
  deleteCase: async (caseId: number): Promise<{ deleted: boolean }> =>
    (await apiClient.delete<{ deleted: boolean }>(`/cases/${caseId}`)).data,
  uploadPreopMri: async (
    caseId: number | string,
    sequenceName: string,
    files: FileList | File[],
    onProgress?: (pct: number) => void
  ): Promise<{ study: ImagingStudy; processing_status: string }> => {
    const form = new FormData();
    form.append("sequence_name", sequenceName);
    Array.from(files).forEach((f) => form.append("files", f));
    return (
      await apiClient.post(`/mri/cases/${caseId}/upload`, form, {
        headers: { "Content-Type": "multipart/form-data" },
        timeout: 120000,
        onUploadProgress: (ev) => {
          if (onProgress && ev.total) {
            onProgress(Math.round((ev.loaded / ev.total) * 100));
          }
        },
      })
    ).data;
  },
  importMriMask: async (
    studyId: number,
    maskFile: File
  ): Promise<{ segmentation_id: number; shape: number[] }> => {
    const form = new FormData();
    form.append("mask_file", maskFile);
    return (
      await apiClient.post(`/mri/studies/${studyId}/import-mask`, form, {
        headers: { "Content-Type": "multipart/form-data" },
        timeout: 60000,
      })
    ).data;
  },
  reconstruct3dFromStudy: async (
    studyId: number
  ): Promise<{ case_id: number; case_code: string; file_name: string }> =>
    (await apiClient.post(`/mri/studies/${studyId}/reconstruct-3d`, {}, { timeout: 120000 })).data,
  getMriMetadata: async (studyId: number): Promise<StudyMetadataResponse> =>
    (await apiClient.get<StudyMetadataResponse>(`/mri/studies/${studyId}/metadata`)).data,
  getMriSlice: async (studyId: number, sliceIdx: number): Promise<MriSliceResponse> =>
    (await apiClient.get<MriSliceResponse>(`/mri/studies/${studyId}/slice/${sliceIdx}`)).data,
  getMriMpr: async (
    studyId: number,
    plane: "axial" | "coronal" | "sagittal",
    idx?: number,
    windowCenter?: number,
    windowWidth?: number
  ): Promise<MriMprResponse> =>
    (
      await apiClient.get<MriMprResponse>(`/mri/studies/${studyId}/mpr`, {
        params: {
          plane,
          ...(idx !== undefined ? { idx } : {}),
          ...(windowCenter !== undefined ? { window_center: windowCenter } : {}),
          ...(windowWidth !== undefined ? { window_width: windowWidth } : {}),
        },
      })
    ).data,
  runMriSegmentation: async (studyId: number): Promise<MriSegmentationResult> =>
    (await apiClient.post<MriSegmentationResult>(`/mri/studies/${studyId}/segment`, {}, { timeout: 60000 })).data,
  getUltrasoundMetadata: async (studyId: number): Promise<StudyMetadataResponse> =>
    (await apiClient.get<StudyMetadataResponse>(`/ultrasound/studies/${studyId}/metadata`)).data,
  getBrainTwinInfo: async (caseId: number | string): Promise<BrainTwinInfo> =>
    (await apiClient.get<BrainTwinInfo>(`/brain-twin/${caseId}`)).data,
  importBrainTwinNifti: async (
    caseId: number | string,
    mriFile: File,
    segFile: File
  ): Promise<{ case_id: number; case_code: string; file_name: string }> => {
    const form = new FormData();
    form.append("mri_volume", mriFile);
    form.append("segmentation_mask", segFile);
    return (
      await apiClient.post(`/brain-twin/${caseId}/import-nifti`, form, {
        headers: { "Content-Type": "multipart/form-data" },
        timeout: 120000,
      })
    ).data;
  },
  createCase: async (payload: {
    case_code: string;
    display_name: string;
    age_years?: number;
    sex?: string;
    scan_date?: string;
    clinical_summary?: string;
    primary_region?: string;
    is_synthetic?: boolean;
    data_source?: string;
  }): Promise<PatientCase> => (await apiClient.post<PatientCase>("/cases", payload)).data,
  getImagingStudies: async (): Promise<ImagingStudy[]> =>
    (await apiClient.get<ImagingStudy[]>("/imaging/studies")).data,
  getMriStudies: async (): Promise<ImagingStudy[]> =>
    (await apiClient.get<ImagingStudy[]>("/mri/studies")).data,
  getUltrasoundStudies: async (): Promise<ImagingStudy[]> =>
    (await apiClient.get<ImagingStudy[]>("/ultrasound/studies")).data,
  getUltrasoundAdapters: async (): Promise<UltrasoundAdaptersResponse> =>
    (await apiClient.get<UltrasoundAdaptersResponse>("/ultrasound/adapters")).data,
  getUltrasoundFrames: async (): Promise<UltrasoundFrameListResponse> =>
    (await apiClient.get<UltrasoundFrameListResponse>("/ultrasound/frames")).data,
  renderUltrasoundFrame: async (
    frameIdx: number
  ): Promise<{ frame_index: number; is_synthetic: boolean; original_png_base64: string }> =>
    (await apiClient.get(`/ultrasound/frames/${frameIdx}/render`)).data,
  segmentUltrasoundFrame: async (frameIdx: number): Promise<UltrasoundSegmentationResult> =>
    (await apiClient.post<UltrasoundSegmentationResult>(`/ultrasound/frames/${frameIdx}/segment`, {}, { timeout: 60000 })).data,
  saveUltrasoundAnnotation: async (payload: {
    sequence_id: string;
    frame_index: number;
    frame_id: string;
    decision: string;
    reviewer_name: string;
    notes: string;
    edited_mask_base64?: string;
  }): Promise<{
    review_id: number | null;
    decision: string;
    clinician_adjusted_mask_path: string | null;
    timestamp: string;
  }> => (await apiClient.post("/ultrasound/annotation", payload)).data,
  getUltrasoundFrameSnapshot: async (
    sequenceId: string,
    frameIndex: number
  ): Promise<{
    sequence_id: string;
    frame_index: number;
    file_name: string;
    is_synthetic: boolean;
    dataset_name: string;
    dimensions_px: string;
    image_quality: string;
    cache_hit: boolean;
    original_png_base64: string;
    expert_available: boolean;
    expert_pixel_area: number | null;
    expert_mask_png_base64: string | null;
    expert_contour_png_base64: string | null;
  }> => (await apiClient.get(`/ultrasound/frame-snapshot/${sequenceId}/${frameIndex}`)).data,
  saveBaselineComparison: async (payload: {
    baseline_sequence_id: string;
    baseline_frame_index: number;
    comparison_sequence_id: string;
    comparison_frame_index: number;
    reviewer_name: string;
    notes: string;
  }): Promise<{ saved: boolean; caveat: string; timestamp: string }> =>
    (await apiClient.post("/ultrasound/baseline-comparison", payload)).data,
  getAiModels: async (): Promise<AIModelInfo[]> =>
    (await apiClient.get<AIModelInfo[]>("/ai/models")).data,
  getAssessments: async (): Promise<AssessmentItem[]> =>
    (await apiClient.get<AssessmentItem[]>("/assessment")).data,
  getFrameAssessments: async (): Promise<FrameAssessmentResponse> =>
    (await apiClient.get<FrameAssessmentResponse>("/assessment/frames")).data,
  getReviews: async (): Promise<ClinicianReviewItem[]> =>
    (await apiClient.get<ClinicianReviewItem[]>("/review")).data,
  getReviewableSegmentations: async (): Promise<ReviewableSegmentation[]> =>
    (await apiClient.get<ReviewableSegmentation[]>("/review/segmentations")).data,
  submitReview: async (payload: {
    segmentation_id: number;
    decision: string;
    reviewer_name: string;
    case_id?: number | null;
    source_image?: string;
    frame_id?: string;
    model_version?: string;
    original_ai_summary: string;
    clinician_edits_summary?: string;
    edited_mask_base64?: string;
    clinician_notes: string;
    spatial_mapping_approved: boolean;
  }): Promise<ClinicianReviewItem> =>
    (await apiClient.post<ClinicianReviewItem>("/review", payload)).data,
  getComparison: async (
    caseId: number | string,
    plane: "axial" | "coronal" | "sagittal" = "axial",
    sliceIdx?: number
  ): Promise<ComparisonResponse> =>
    (
      await apiClient.get<ComparisonResponse>(`/comparison/${caseId}`, {
        params: { plane, ...(sliceIdx !== undefined ? { slice_idx: sliceIdx } : {}) },
      })
    ).data,
  listComparisonUsFeeds: async (): Promise<{
    feed_status: string;
    hardware_connected: boolean;
    sequences: Array<{ sequence_id: string; label: string; frame_count: number; is_synthetic: boolean }>;
  }> => (await apiClient.get("/comparison/ultrasound-feed/sequences")).data,
  getComparisonUsFrame: async (
    sequenceId: string,
    frameIndex: number
  ): Promise<ComparisonUsFeedFrame> =>
    (await apiClient.get<ComparisonUsFeedFrame>(`/comparison/ultrasound-feed/${sequenceId}/${frameIndex}`)).data,
  getTimeline: async (): Promise<TimelineEventItem[]> =>
    (await apiClient.get<TimelineEventItem[]>("/timeline")).data,
  getFluorescenceCases: async (): Promise<{
    cases: Array<{
      case_id: number;
      case_code: string;
      display_name: string;
      is_synthetic: boolean;
      data_source: string;
      matched_fluorescence_available: boolean;
      registration_status: string;
      twin_3d_update_permitted: boolean;
      registration_note: string;
    }>;
  }> => (await apiClient.get("/fluorescence/cases")).data,
  analyzeFluorescenceFrame: async (
    file: Blob,
    agentId: string,
    frameIndex: number,
    signalRoi?: { x: number; y: number; w: number; h: number } | null,
    backgroundRoi?: { x: number; y: number; w: number; h: number } | null
  ): Promise<{
    ai_status: string;
    model_name: string;
    model_version: string;
    overlay_png_base64: string;
    processing_ms: number;
    candidate_region_pixels: number;
    signal_to_background_ratio: number | null;
    disclaimer: string;
  }> => {
    const form = new FormData();
    form.append("file", file, "frame.png");
    form.append("agent_id", agentId);
    form.append("frame_index", String(frameIndex));
    if (signalRoi) form.append("signal_roi_json", JSON.stringify(signalRoi));
    if (backgroundRoi) form.append("background_roi_json", JSON.stringify(backgroundRoi));
    return (await apiClient.post("/fluorescence/analyze-frame", form)).data;
  },
  listFluorescenceReviews: async (): Promise<
    Array<{
      id: string;
      agent_id: string;
      frame_index: number;
      decision: "accepted" | "rejected" | "uncertain";
      signal_mean: number | null;
      sbr: number | null;
      timestamp_iso: string;
    }>
  > => (await apiClient.get("/fluorescence/reviews")).data,
  saveFluorescenceReview: async (payload: {
    case_id?: number | null;
    agent_id: string;
    frame_index: number;
    decision: "accepted" | "rejected" | "uncertain";
    signal_mean: number | null;
    sbr: number | null;
    notes?: string;
  }): Promise<{
    id: string;
    agent_id: string;
    frame_index: number;
    decision: "accepted" | "rejected" | "uncertain";
    signal_mean: number | null;
    sbr: number | null;
    timestamp_iso: string;
  }> => (await apiClient.post("/fluorescence/review", payload)).data,
  getFluorescenceDemoMeta: async (): Promise<{
    case_id: string;
    title: string;
    banner: string;
    is_synthetic: boolean;
    total_frames: number;
    fps: number;
    histology_warning: string;
  }> => (await apiClient.get("/fluorescence/demo/tt-fgs-001")).data,
  getFluorescenceDemoFrame: async (
    frameIdx: number,
    agentId: string
  ): Promise<{
    case_id: string;
    title: string;
    banner: string;
    is_synthetic: boolean;
    frame_index: number;
    total_frames: number;
    fps: number;
    timestamp_sec: number;
    white_light_png_base64: string;
    fluorescence_png_base64: string;
    overlay_png_base64: string;
    signal_roi: { x: number; y: number; w: number; h: number };
    background_roi: { x: number; y: number; w: number; h: number };
    signal_roi_stats: { mean_intensity: number; max_intensity: number; pixel_count: number } | null;
    background_roi_stats: { mean_intensity: number; max_intensity: number; pixel_count: number } | null;
    signal_to_background_ratio: number | null;
    ai_status: string;
    processing_ms: number;
    histology_warning: string;
  }> =>
    (
      await apiClient.get(`/fluorescence/demo/tt-fgs-001/frame/${frameIdx}`, {
        params: { agent_id: agentId },
      })
    ).data,
};
