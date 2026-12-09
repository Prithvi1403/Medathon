import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus } from "lucide-react";
import { api, getApiErrorMessage } from "../services/api";
import type { PatientCase } from "../types/api";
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
  const [cases, setCases] = useState<PatientCase[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);

  const [caseCode, setCaseCode] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [primaryRegion, setPrimaryRegion] = useState("Frontal Lobe");
  const [clinicalSummary, setClinicalSummary] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const loadCases = async () => {
    setLoading(true);
    setError(null);
    try {
      setCases(await api.getCases());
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
      await api.createCase({
        case_code: caseCode.trim(),
        display_name: displayName.trim(),
        primary_region: primaryRegion.trim(),
        clinical_summary: clinicalSummary.trim(),
      });
      setDialogOpen(false);
      setCaseCode("");
      setDisplayName("");
      setClinicalSummary("");
      await loadCases();
    } catch (err) {
      setFormError(getApiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const columns: Column<PatientCase>[] = [
    {
      key: "case_code",
      header: "Case ID",
      render: (r) => <span className="font-mono text-clinical-cyan">{r.case_code}</span>,
    },
    { key: "display_name", header: "Label", render: (r) => r.display_name },
    { key: "primary_region", header: "Region", render: (r) => r.primary_region },
    {
      key: "provenance",
      header: "Provenance",
      render: (r) => (
        <Badge tone={r.is_synthetic ? "warning" : "cyan"}>{r.data_source}</Badge>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (r) => <Badge tone="neutral">{r.status}</Badge>,
    },
    {
      key: "actions",
      header: "Overview",
      render: (r) => (
        <Link to={`/cases/${r.id}`}>
          <Button size="sm" variant="primary">
            Open Case
          </Button>
        </Link>
      ),
    },
  ];

  if (loading) return <LoadingState message="Loading patient cases..." />;
  if (error) return <ErrorState message={error} onRetry={loadCases} />;

  return (
    <div className="space-y-4">
      <Card
        title="Patient & Demonstration Cases"
        subtitle="Synthetic demonstration cases are explicitly tagged; public dataset provenance will be tracked in Phase 2."
        actions={
          <Button variant="primary" size="sm" onClick={() => setDialogOpen(true)}>
            <Plus className="h-3.5 w-3.5" />
            New Demo Case
          </Button>
        }
      >
        <Table columns={columns} data={cases} rowKey={(r) => r.id} />
      </Card>

      <Dialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        title="Create Synthetic Demonstration Case"
      >
        <form onSubmit={handleCreate} className="space-y-3 text-xs">
          <div>
            <label className="mb-1 block text-clinical-muted">Case Code</label>
            <input
              required
              value={caseCode}
              onChange={(e) => setCaseCode(e.target.value)}
              placeholder="CASE-DEMO-003"
              className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-3 py-2 font-mono text-clinical-text focus:border-clinical-cyan focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-clinical-muted">Display Name</label>
            <input
              required
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="Synthetic Demo Case 03"
              className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-3 py-2 text-clinical-text focus:border-clinical-cyan focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-clinical-muted">Primary Anatomical Region</label>
            <input
              value={primaryRegion}
              onChange={(e) => setPrimaryRegion(e.target.value)}
              className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-3 py-2 text-clinical-text focus:border-clinical-cyan focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-clinical-muted">Clinical Summary (Synthetic)</label>
            <textarea
              rows={3}
              value={clinicalSummary}
              onChange={(e) => setClinicalSummary(e.target.value)}
              className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-3 py-2 text-clinical-text focus:border-clinical-cyan focus:outline-none"
            />
          </div>
          {formError && <p className="text-clinical-danger">{formError}</p>}
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="ghost" onClick={() => setDialogOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" disabled={submitting}>
              {submitting ? "Creating..." : "Create Demo Case"}
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
};
