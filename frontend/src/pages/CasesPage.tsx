import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Plus, Trash2 } from "lucide-react";
import { api, getApiErrorMessage } from "../services/api";
import type { CaseSummaryItem } from "../types/api";
import {
  Badge,
  Button,
  Card,
  Dialog,
  ErrorState,
  LoadingState,
  Table,
  type Column,
} from "../components/ui";

export const CasesPage: React.FC = () => {
  const navigate = useNavigate();
  const [cases, setCases] = useState<CaseSummaryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);

  const [caseCode, setCaseCode] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [ageYears, setAgeYears] = useState("");
  const [scanDate, setScanDate] = useState("");
  const [primaryRegion, setPrimaryRegion] = useState("Frontal Lobe");
  const [clinicalSummary, setClinicalSummary] = useState("");
  const [isSynthetic, setIsSynthetic] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const loadCases = async () => {
    setLoading(true);
    setError(null);
    try {
      setCases(await api.getCasesSummary());
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadCases();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setFormError(null);
    try {
      const created = await api.createCase({
        case_code: caseCode.trim(),
        display_name: displayName.trim(),
        age_years: ageYears ? Number(ageYears) : undefined,
        scan_date: scanDate || undefined,
        primary_region: primaryRegion.trim(),
        clinical_summary: clinicalSummary.trim(),
        is_synthetic: isSynthetic,
        data_source: isSynthetic ? "SYNTHETIC_DEMO" : "CLINICAL_UPLOAD",
      });
      setDialogOpen(false);
      setCaseCode("");
      setDisplayName("");
      setAgeYears("");
      setScanDate("");
      setClinicalSummary("");
      navigate(`/cases/${created.id}`);
    } catch (err) {
      setFormError(getApiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async (row: CaseSummaryItem) => {
    if (!window.confirm(`Delete case ${row.case_code} and its local imaging files?`)) return;
    try {
      await api.deleteCase(row.id);
      await loadCases();
    } catch (err) {
      setError(getApiErrorMessage(err));
    }
  };

  const columns: Column<CaseSummaryItem>[] = [
    {
      key: "case_code",
      header: "Case ID",
      render: (r) => <span className="font-mono text-clinical-cyan">{r.case_code}</span>,
    },
    { key: "display_name", header: "Pseudonym / Label", render: (r) => r.display_name },
    {
      key: "sequences",
      header: "MRI Sequences",
      render: (r) =>
        r.sequences.length > 0 ? (
          <div className="flex flex-wrap gap-1">
            {r.sequences.map((s, idx) => (
              <Badge key={idx} tone="blue">
                {s}
              </Badge>
            ))}
          </div>
        ) : (
          <span className="text-clinical-subtle">None</span>
        ),
    },
    {
      key: "processing",
      header: "Processing",
      render: (r) => <Badge tone="neutral">{r.processing_status}</Badge>,
    },
    {
      key: "seg",
      header: "Segmentation",
      render: (r) => (
        <Badge tone={r.segmentation_status === "not_segmented" ? "neutral" : "cyan"}>
          {r.segmentation_status}
        </Badge>
      ),
    },
    {
      key: "twin",
      header: "3D Model",
      render: (r) => (
        <Badge tone={r.has_3d_model ? "success" : "neutral"}>
          {r.has_3d_model ? "Available" : "None"}
        </Badge>
      ),
    },
    {
      key: "provenance",
      header: "Source",
      render: (r) => (
        <Badge tone={r.is_synthetic ? "warning" : "cyan"}>{r.data_source}</Badge>
      ),
    },
    {
      key: "actions",
      header: "Actions",
      render: (r) => (
        <div className="flex items-center gap-1.5">
          <Link to={`/cases/${r.id}`}>
            <Button size="sm" variant="primary">
              Open
            </Button>
          </Link>
          <Button
            size="sm"
            variant="ghost"
            title="Delete case"
            onClick={() => handleDelete(r)}
          >
            <Trash2 className="h-3.5 w-3.5 text-clinical-danger" />
          </Button>
        </div>
      ),
    },
  ];

  if (loading) return <LoadingState message="Loading patient cases..." />;
  if (error) return <ErrorState message={error} onRetry={loadCases} />;

  return (
    <div className="space-y-4">
      <Card
        title="Patient Cases & Preoperative Preparation"
        subtitle="Create a pseudonymous patient case, upload preoperative DICOM/NIfTI/NRRD scans, and manage retention."
        actions={
          <Button variant="primary" size="sm" onClick={() => setDialogOpen(true)}>
            <Plus className="h-3.5 w-3.5" />
            New Patient Case
          </Button>
        }
      >
        <Table columns={columns} data={cases} rowKey={(r) => r.id} />
      </Card>

      <Dialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        title="Create Preoperative Patient Case"
      >
        <form onSubmit={handleCreate} className="space-y-3 text-xs">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-clinical-muted">Case ID (Pseudonymous)</label>
              <input
                required
                value={caseCode}
                onChange={(e) => setCaseCode(e.target.value)}
                placeholder="PT-PREOP-001"
                className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-3 py-2 font-mono text-clinical-text"
              />
            </div>
            <div>
              <label className="mb-1 block text-clinical-muted">Patient Pseudonym / Label</label>
              <input
                required
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="De-identified Glioma Case"
                className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-3 py-2 text-clinical-text"
              />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="mb-1 block text-clinical-muted">Age (Optional)</label>
              <input
                type="number"
                min={0}
                max={120}
                value={ageYears}
                onChange={(e) => setAgeYears(e.target.value)}
                placeholder="e.g. 54"
                className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-3 py-2 text-clinical-text"
              />
            </div>
            <div>
              <label className="mb-1 block text-clinical-muted">Scan Date</label>
              <input
                type="date"
                value={scanDate}
                onChange={(e) => setScanDate(e.target.value)}
                className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-3 py-2 text-clinical-text"
              />
            </div>
            <div>
              <label className="mb-1 block text-clinical-muted">Anatomical Region</label>
              <input
                value={primaryRegion}
                onChange={(e) => setPrimaryRegion(e.target.value)}
                className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-3 py-2 text-clinical-text"
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-clinical-muted">Clinical Notes</label>
            <textarea
              rows={2}
              value={clinicalSummary}
              onChange={(e) => setClinicalSummary(e.target.value)}
              placeholder="Preoperative notes (avoid unnecessary PII)..."
              className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-3 py-2 text-clinical-text"
            />
          </div>
          <label className="flex items-center gap-2 text-clinical-muted">
            <input
              type="checkbox"
              checked={isSynthetic}
              onChange={(e) => setIsSynthetic(e.target.checked)}
              className="accent-clinical-cyan"
            />
            <span>Mark as synthetic demonstration case (uncheck for de-identified clinical scans)</span>
          </label>
          {formError && <p className="text-clinical-danger">{formError}</p>}
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="ghost" onClick={() => setDialogOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" disabled={submitting}>
              {submitting ? "Creating..." : "Create & Upload Imaging"}
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
};
