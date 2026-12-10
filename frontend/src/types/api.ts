export interface HealthStatus {
  status: string;
  service: string;
  version: string;
  environment: string;
  database: string;
  timestamp: string;
  prototype_notice: string;
}

export interface PatientCase {
  id: number;
  case_code: string;
  display_name: string;
  age_years: number | null;
  sex: string | null;
  scan_date?: string | null;
  clinical_summary: string;
  primary_region: string;
  status: string;
  review_status?: string;
  data_source: string;
  is_synthetic: boolean;
  created_at: string;
}

export interface CaseSummaryItem {
  id: number;
  case_code: string;
  display_name: string;
  age_years: number | null;
  sex: string | null;
  scan_date: string | null;
  primary_region: string;
  status: string;
  review_status: string;
  data_source: string;
  is_synthetic: boolean;
  created_at: string;
  sequences: string[];
  processing_status: string;
  segmentation_status: string;
  has_3d_model: boolean;
}

export interface ImagingStudy {
  id: number;
  case_id: number;
  modality: string;
  sequence_name: string;
  file_path: string | null;
  original_file_path?: string | null;
  file_format?: string | null;
  processing_status?: string;
  orientation?: string | null;
  origin_mm?: string | null;
  spatial_calibrated: boolean;
  voxel_spacing_mm: string | null;
  dimensions: string | null;
  data_source: string;
  is_synthetic: boolean;
  acquired_at: string;
}

export interface AIModelInfo {
  id: number;
  model_name: string;
  model_version: string;
  input_modality: string;
  status: string;
  training_status: string;
  model_file_location: string | null;
  inference_mode: string;
  notes: string;
  updated_at: string;
}

export interface AssessmentItem {
  id: number;
  case_id: number;
  segmentation_id: number | null;
  modality: string;
  suspected_region_detected: boolean | null;
  estimated_area_mm2: number | null;
  calibrated_dimensions_mm: string | null;
  volume_cm3: number | null;
  image_quality: string;
  model_uncertainty: string;
  review_status: string;
  caveat_note: string;
  created_at: string;
}

export interface ClinicianReviewItem {
  id: number;
  segmentation_id: number;
  case_id: number | null;
  source_image: string | null;
  frame_id: string | null;
  model_version: string | null;
  decision: string;
  review_status: string;
  reviewer_name: string;
  original_ai_summary: string;
  clinician_edits_summary: string;
  clinician_adjusted_mask_path: string | null;
  clinician_notes: string;
  spatial_mapping_approved: boolean;
  reviewed_at: string;
}

export interface ReviewableSegmentation {
  segmentation_id: number;
  case_id: number | null;
  modality: string;
  sequence_name: string;
  source_image: string;
  model_name: string;
  model_version: string;
  inference_type: string;
  suspected_region_detected: boolean;
  review_status: string;
  mask_file_path: string | null;
  created_at: string;
}

export interface ComparisonResponse {
  case_id: number;
  case_code: string;
  display_name: string;
  is_synthetic: boolean;
  data_source: string;
  mri: {
    study_id: number;
    sequence_name: string;
    dimensions: string | null;
    voxel_spacing_mm: string | null;
    plane: "axial" | "coronal" | "sagittal";
    slice_idx: number;
    max_slices: number;
    orientation: string;
    image_png_base64: string;
    overlay_png_base64: string | null;
    segmentation_type: string | null;
  } | null;
  ultrasound: {
    study_id: number;
    sequence_name: string;
    dimensions: string | null;
    image_png_base64: string;
    overlay_png_base64: string | null;
    segmentation_mode?: string;
    confidence_info?: string;
  } | null;
  registration: {
    status: string;
    spatial_correspondence_established: boolean;
    quality: string;
    reason: string;
  };
  twin_3d_update_permitted: boolean;
  measurements: {
    latest_ius_pixel_area: number | null;
    latest_ius_dimensions: string | null;
    latest_ius_quality: string | null;
    case_assessments_count: number;
  };
}

export interface ComparisonUsFeedFrame {
  feed_status: string;
  hardware_connected: boolean;
  sequence_id: string;
  frame_index: number;
  total_frames: number;
  file_name: string;
  dataset_name: string;
  license_name: string;
  is_synthetic: boolean;
  dimensions_px: string;
  cache_hit: boolean;
  image_png_base64: string;
  overlay_png_base64: string | null;
  segmentation_mode: string;
  confidence_info: string;
  is_clinically_validated: boolean;
  note: string;
}

export interface TimelineEventItem {
  id: number;
  case_id: number;
  event_type: string;
  title: string;
  description: string;
  actor: string;
  occurred_at: string;
}

export interface UltrasoundAdaptersResponse {
  active_adapter: string;
  hardware_connected: boolean;
  adapters: Array<{
    name: string;
    status: string;
    description: string;
  }>;
}

export interface PatientCaseDetail extends PatientCase {
  studies: ImagingStudy[];
  assessments: AssessmentItem[];
  timeline_events: TimelineEventItem[];
}

export interface StudyMetadataResponse {
  study_id: number;
  data_available: boolean;
  data_source: string;
  is_synthetic: boolean;
  file_name?: string;
  format?: string;
  dimensions?: string;
  voxel_spacing_mm?: string;
  orientation?: string;
  message?: string;
}

export interface BrainTwinStructure {
  node_name: string;
  label: string;
  role: string;
  vertices: number;
  faces: number;
  volume_cm3: number;
  color_hex: string;
  default_opacity: number;
}

export interface BrainTwinInfo {
  case_id: number;
  case_code: string;
  has_model: boolean;
  is_synthetic: boolean;
  data_source: string;
  model_url: string | null;
  high_detail_available?: boolean;
  file_name: string | null;
  format: string | null;
  preparation_tool?: string;
  shape?: number[];
  voxel_spacing_mm?: number[];
  center_offset_mm?: number[];
  scale_factor?: number;
  scene_origin?: number[];
  scene_axis_step?: number[];
  structures?: BrainTwinStructure[];
  unsupported_structures?: string[];
  message?: string;
}

export interface MriMprResponse {
  study_id: number;
  plane: "axial" | "coronal" | "sagittal";
  slice_idx: number;
  max_slices: number;
  orientation?: string;
  intensity_min?: number;
  intensity_max?: number;
  mri_png_base64: string;
  overlay_png_base64: string | null;
}

export interface MriSliceResponse {
  study_id: number;
  slice_idx: number;
  max_slices: number;
  mri_png_base64: string;
  overlay_png_base64: string | null;
  segmentation_id: number | null;
  inference_type: string | null;
}

export interface MriSegmentationResult {
  segmentation_id: number;
  segmentation_reference: string;
  model_name: string;
  model_version: string;
  processing_time_ms: number;
  available_tumour_labels: Array<{ label_id: number; name: string }>;
  inference_status: string;
  inference_type: string;
  is_trained: boolean;
  device: string;
}

export interface UltrasoundFrameListResponse {
  case_code: string;
  is_synthetic: boolean;
  temporal_type: string;
  frames: Array<{ frame_index: number; file_name: string }>;
}

export interface UltrasoundSegmentationResult {
  frame_index: number;
  segmentation_id: number | null;
  review_status: string;
  model_name: string;
  model_version: string;
  device: string;
  is_trained: boolean;
  inference_type: string;
  inference_status: string;
  processing_time_ms: number;
  suspected_region_detected: boolean;
  predicted_foreground_pixels: number;
  quality: {
    image_quality: string;
    quality_flags: string[];
    contrast_std: number;
    dynamic_range: number;
    sharpness_laplacian_var: number;
  };
  uncertainty: {
    mean_predictive_std: number;
    foreground_predictive_std: number;
    uncertain_prediction: boolean;
    uncertainty_note: string;
  };
  original_png_base64: string;
  mask_png_base64: string;
  contour_png_base64: string;
}

export interface FrameAssessmentRecord {
  id: number;
  case_id: number | null;
  source_frame: string;
  timestamp_iso: string;
  is_synthetic: boolean;
  detection_status: string;
  detection_label: string;
  review_status: string;
  pixel_area: number;
  pixel_dimensions: string;
  physical_area_mm2: number | null;
  physical_dimensions_mm: string | null;
  measurement_availability: string;
  volume_cm3: number | null;
  volume_availability: string;
  image_quality: string;
  uncertainty: string;
  model_version: string;
  caveat: string;
}

export interface FrameAssessmentResponse {
  latest: FrameAssessmentRecord | null;
  frames: FrameAssessmentRecord[];
  temporal_comparison: {
    frame_count: number;
    spatial_correspondence_known: boolean;
    caveat: string;
    entries: Array<{
      sequence_order: number;
      source_frame: string;
      timestamp_iso: string;
      pixel_area: number;
      delta_pixel_area: number | null;
      pct_change_segmentation_area: number | null;
      detection_label: string;
      image_quality: string;
    }>;
  };
}


