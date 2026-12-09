import React, { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Box, Eye, Upload } from "lucide-react";
import { api, getApiErrorMessage } from "../services/api";
import type { PatientCaseDetail, StudyMetadataResponse } from "../types/api";
import { Badge, Button, Card, ErrorState, LoadingState } from "../components/ui";

export const CaseDetailPage: React.FC = () => {
  const { caseId } = useParams<{ caseId: string }>();
  const navigate = useNavigate();
  const [detail, setDetail] = useState<PatientCaseDetail | null>(null);
  const [studyMeta, setStudyMeta] = useState<Record<number, StudyMetadataResponse>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Preoperative upload state
  const [sequenceName, setSequenceName] = useState("T1c");
  const [selectedFiles, setSelectedFiles] = useState<FileList | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadPct, setUploadPct] = useState(0);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [actionNotice, setActionNotice] = useState<string | null>(null);

  const load = async () => {
    if (!caseId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await api.getCaseDetail(caseId);
      setDetail(data);

      const metaEntries = await Promise.all(
        data.studies.map(async (s) => {
          const meta =
            s.modality === "MRI"
              ? await api.getMriMetadata(s.id)
              : await api.getUltrasoundMetadata(s.id);
          return [s.id, meta] as const;
        })
      );
      setStudyMeta(Object.fromEntries(metaEntries));
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, [caseId]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!caseId || !selectedFiles || selectedFiles.length === 0) return;
    setUploading(true);
    setUploadPct(0);
    setUploadError(null);
    try {
      const res = await api.uploadPreopMri(caseId, sequenceName, selectedFiles, setUploadPct);
      if (res.study.file_path) {
        // Automatically open MRI workspace on successful 3D volume upload
        navigate(`/mri?studyId=${res.study.id}`);
        return;
      }
      setActionNotice(`Uploaded 2D preview (${res.processing_status}).`);
      setSelectedFiles(null);
      await load();
    } catch (err) {
      setUploadError(getApiErrorMessage(err));
    } finally {
      setUploading(false);
    }
  };

  const handleReconstruct3d = async (studyId: number) => {
    setUploadError(null);
    setActionNotice(null);
    try {
      const res = await api.reconstruct3dFromStudy(studyId);
      setActionNotice(`Reconstructed 3D Brain Twin (${res.file_name}).`);
      navigate("/brain-twin");
    } catch (err) {
      setUploadError(getApiErrorMessage(err));
    }
  };

  if (loading) return <LoadingState message="Loading case overview and imaging metadata..." />;
  if (error || !detail) return <ErrorState message={error ?? "Case not found"} onRetry={load} />;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <Link to="/cases">
          <Button size="sm" variant="ghost">
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Patient Cases
          </Button>
        </Link>
        <div className="flex items-center gap-2">
          <Badge tone={detail.is_synthetic ? "warning" : "cyan"}>{detail.data_source}</Badge>
          <Badge tone="neutral">{detail.status}</Badge>
        </div>
      </div>

      <Card
        title={`${detail.case_code} — ${detail.display_name}`}
        subtitle={`Primary Region: ${detail.primary_region}${detail.scan_date ? ` • Scan Date: ${detail.scan_date}` : ""}`}
      >
        <p className="text-xs leading-relaxed text-clinical-muted">{detail.clinical_summary}</p>
        {detail.is_synthetic && (
          <div className="mt-3 rounded border border-clinical-warning/30 bg-clinical-warning/10 p-2.5 text-xs text-clinical-warning">
            Synthetic Demonstration Case: Metadata and phantom imaging files are for software
            verification only and do not represent a real patient.
          </div>
        )}
      </Card>

      {/* Preoperative Imaging Upload */}
      <Card
        title="Upload Preoperative Medical Imaging"
        subtitle="Supports NIfTI (.nii, .nii.gz), NRRD (.nrrd), complete DICOM series (.dcm or .zip), or PNG/JPEG preview. Originals are preserved untouched."
      >
        <form onSubmit={handleUpload} className="space-y-3 text-xs">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <div>
              <label className="mb-1 block text-clinical-muted">MRI Sequence</label>
              <select
                value={sequenceName}
                onChange={(e) => setSequenceName(e.target.value)}
                className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-3 py-2 text-clinical-text"
              >
                <option value="T1">T1</option>
                <option value="T1c">T1 with Contrast (T1c)</option>
                <option value="T2">T2</option>
                <option value="FLAIR">FLAIR</option>
                <option value="Other">Other</option>
              </select>
            </div>
            <div className="md:col-span-2">
              <label className="mb-1 block text-clinical-muted">
                Select Medical Image File(s) or DICOM ZIP
              </label>
              <input
                type="file"
                multiple
                accept=".nii,.nii.gz,.gz,.nrrd,.nhdr,.dcm,.zip,.png,.jpg,.jpeg"
                onChange={(e) => setSelectedFiles(e.target.files)}
                className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-3 py-1.5 text-clinical-text"
              />
            </div>
          </div>

          {uploading && (
            <div className="space-y-1">
              <div className="h-1.5 w-full overflow-hidden rounded bg-clinical-panel">
                <div className="h-full bg-clinical-cyan transition-all" style={{ width: `${uploadPct}%` }} />
              </div>
              <div className="font-mono text-[11px] text-clinical-muted">Uploading &amp; validating... {uploadPct}%</div>
            </div>
          )}

          {uploadError && (
            <div className="rounded border border-clinical-danger/40 bg-clinical-danger/10 p-2 text-clinical-danger">
              {uploadError}
            </div>
          )}
          {actionNotice && (
            <div className="rounded border border-clinical-success/40 bg-clinical-success/10 p-2 text-clinical-success">
              {actionNotice}
            </div>
          )}

          <Button type="submit" variant="primary" size="sm" disabled={uploading || !selectedFiles?.length}>
            <Upload className="h-3.5 w-3.5" />
            {uploading ? "Processing Upload..." : "Upload & Open MRI Viewer"}
          </Button>
        </form>
      </Card>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card title="Imaging Studies & Data Availability" subtitle="Verified file & metadata status">
          <div className="space-y-3 text-xs">
            {detail.studies.map((s) => {
              const meta = studyMeta[s.id];
              return (
                <div
                  key={s.id}
                  className="rounded border border-clinical-border bg-clinical-panel p-3"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-clinical-text">{s.sequence_name}</span>
                    <div className="flex gap-1.5">
                      <Badge tone="blue">{s.modality}</Badge>
                      <Badge tone={meta?.data_available ? "success" : "neutral"}>
                        {meta?.data_available ? "3D Volume Ready" : s.processing_status ?? "Metadata Only"}
                      </Badge>
                    </div>
                  </div>
                  <div className="mt-2 grid grid-cols-2 gap-1 font-mono text-[11px] text-clinical-muted">
                    <div>Format: {s.file_format ?? meta?.format ?? "—"}</div>
                    <div>Dimensions: {meta?.dimensions ?? s.dimensions ?? "—"}</div>
                    <div>Spacing: {meta?.voxel_spacing_mm ?? s.voxel_spacing_mm ?? "—"}</div>
                    <div>Orientation: {s.orientation ?? meta?.orientation ?? "—"}</div>
                  </div>
                  {s.modality === "MRI" && s.file_path && (
                    <div className="mt-2.5 flex flex-wrap gap-2">
                      <Link to={`/mri?studyId=${s.id}`}>
                        <Button size="sm" variant="primary">
                          <Eye className="h-3.5 w-3.5" />
                          Open MRI Viewer
                        </Button>
                      </Link>
                      <Button size="sm" variant="secondary" onClick={() => handleReconstruct3d(s.id)}>
                        <Box className="h-3.5 w-3.5" />
                        Reconstruct 3D Twin
                      </Button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </Card>

        <Card title="Case Demonstration Timeline" subtitle="Chronological imaging & audit events">
          <div className="space-y-2 text-xs">
            {detail.timeline_events.map((ev) => (
              <div
                key={ev.id}
                className="rounded border border-clinical-border bg-clinical-panel p-2.5"
              >
                <div className="flex items-center justify-between">
                  <span className="font-medium text-clinical-text">{ev.title}</span>
                  <Badge tone="cyan">{ev.event_type}</Badge>
                </div>
                <p className="mt-1 text-clinical-muted">{ev.description}</p>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
};
