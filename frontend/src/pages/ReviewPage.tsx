import React, { useEffect, useState } from "react";
import { api, getApiErrorMessage } from "../services/api";
import type { ClinicianReviewItem } from "../types/api";
import {
  Badge,
  Button,
  Card,
  ErrorState,
  LoadingState,
  Table,
  type Column,
} from "../components/ui";

export const ReviewPage: React.FC = () => {
  const [reviews, setReviews] = useState<ClinicianReviewItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reviewerName, setReviewerName] = useState("Dr. Demo Reviewer");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setReviews(await api.getReviews());
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const submitDecision = async (decision: "accept" | "edit" | "reject" | "flag") => {
    setSubmitting(true);
    try {
      await api.submitReview({
        segmentation_id: 1,
        decision,
        reviewer_name: reviewerName || "Demo Clinician",
        original_ai_summary: "Phase 1 placeholder segmentation record",
        clinician_notes: notes || `Clinician selected ${decision.toUpperCase()}`,
        spatial_mapping_approved: false,
      });
      setNotes("");
      await load();
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingState message="Loading clinician review audit log..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  const columns: Column<ClinicianReviewItem>[] = [
    {
      key: "decision",
      header: "Decision",
      render: (r) => (
        <Badge
          tone={
            r.decision === "accept"
              ? "success"
              : r.decision === "reject"
                ? "danger"
                : "warning"
          }
        >
          {r.decision}
        </Badge>
      ),
    },
    { key: "reviewer_name", header: "Reviewer", render: (r) => r.reviewer_name },
    { key: "clinician_notes", header: "Clinician Notes", render: (r) => r.clinician_notes },
    {
      key: "reviewed_at",
      header: "Timestamp",
      render: (r) => new Date(r.reviewed_at).toLocaleString(),
    },
  ];

  return (
    <div className="space-y-4">
      <Card
        title="Clinician Decision Controls"
        subtitle="Record Accept, Edit, Reject, or Flag decisions while preserving original AI output."
      >
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs text-clinical-muted">Reviewer Name</label>
            <input
              value={reviewerName}
              onChange={(e) => setReviewerName(e.target.value)}
              className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-3 py-2 text-xs text-clinical-text focus:border-clinical-cyan focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-clinical-muted">Review Notes</label>
            <input
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Optional clinical review rationale..."
              className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-3 py-2 text-xs text-clinical-text focus:border-clinical-cyan focus:outline-none"
            />
          </div>
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          <Button variant="success" size="sm" disabled={submitting} onClick={() => submitDecision("accept")}>
            Accept
          </Button>
          <Button variant="primary" size="sm" disabled={submitting} onClick={() => submitDecision("edit")}>
            Edit
          </Button>
          <Button variant="danger" size="sm" disabled={submitting} onClick={() => submitDecision("reject")}>
            Reject
          </Button>
          <Button variant="secondary" size="sm" disabled={submitting} onClick={() => submitDecision("flag")}>
            Flag for Review
          </Button>
        </div>
      </Card>

      <Card title="Review Audit History" subtitle="Immutable clinician review records">
        <Table columns={columns} data={reviews} rowKey={(r) => r.id} />
      </Card>
    </div>
  );
};
