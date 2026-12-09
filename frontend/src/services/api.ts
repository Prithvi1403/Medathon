import axios from "axios";
import type {
  AIModelInfo,
  AssessmentItem,
  BrainTwinInfo,
  ClinicianReviewItem,
  ComparisonResponse,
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
  getCaseDetail: async (caseId: number | string): Promise<PatientCaseDetail> =>
    (await apiClient.get<PatientCaseDetail>(`/cases/${caseId}`)).data,
  getMriMetadata: async (studyId: number): Promise<StudyMetadataResponse> =>
    (await apiClient.get<StudyMetadataResponse>(`/mri/studies/${studyId}/metadata`)).data,
  getMriSlice: async (studyId: number, sliceIdx: number): Promise<MriSliceResponse> =>
    (await apiClient.get<MriSliceResponse>(`/mri/studies/${studyId}/slice/${sliceIdx}`)).data,
  getMriMpr: async (
    studyId: number,
    plane: "axial" | "coronal" | "sagittal",
    idx?: number
  ): Promise<MriMprResponse> =>
    (
      await apiClient.get<MriMprResponse>(`/mri/studies/${studyId}/mpr`, {
        params: idx !== undefined ? { plane, idx } : { plane },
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
    clinical_summary?: string;
    primary_region?: string;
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
  getComparison: async (caseId: number | string): Promise<ComparisonResponse> =>
    (await apiClient.get<ComparisonResponse>(`/comparison/${caseId}`)).data,
  getTimeline: async (): Promise<TimelineEventItem[]> =>
    (await apiClient.get<TimelineEventItem[]>("/timeline")).data,
};
