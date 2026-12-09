import React, { useEffect, useRef, useState } from "react";
import { Eraser, Pencil, Trash2 } from "lucide-react";
import { api, getApiErrorMessage } from "../services/api";
import type { ClinicianReviewItem, ReviewableSegmentation } from "../types/api";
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
  const [segs, setSegs] = useState<ReviewableSegmentation[]>([]);
  const [selectedSegId, setSelectedSegId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [reviewerName, setReviewerName] = useState("Dr. Demo Reviewer");
  const [notes, setNotes] = useState("");
  const [editsSummary, setEditsSummary] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [drawing, setDrawing] = useState(false);
  const [tool, setTool] = useState<"draw" | "erase">("draw");
  const [hasCanvasEdits, setHasCanvasEdits] = useState(false);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [revList, segList] = await Promise.all([
        api.getReviews(),
        api.getReviewableSegmentations(),
      ]);
      setReviews(revList);
      setSegs(segList);
      if (selectedSegId === null && segList.length > 0) {
        setSelectedSegId(segList[0].segmentation_id);
      }
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const clearCanvas = () => {
    const c = canvasRef.current;
    if (!c) return;
    const ctx = c.getContext("2d");
    ctx?.clearRect(0, 0, c.width, c.height);
    setHasCanvasEdits(false);
  };

  const paintAt = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const c = canvasRef.current;
    if (!c) return;
    const ctx = c.getContext("2d");
    if (!ctx) return;
    const rect = c.getBoundingClientRect();
    const x = ((e.clientX - rect.left) / rect.width) * c.width;
    const y = ((e.clientY - rect.top) / rect.height) * c.height;

    ctx.beginPath();
    ctx.arc(x, y, 6, 0, Math.PI * 2);
    if (tool === "draw") {
      ctx.globalCompositeOperation = "source-over";
      ctx.fillStyle = "rgba(34, 211, 238, 0.75)";
      ctx.fill();
    } else {
      ctx.globalCompositeOperation = "destination-out";
      ctx.fill();
    }
    setHasCanvasEdits(true);
  };

  const selectedSeg = segs.find((s) => s.segmentation_id === selectedSegId) ?? segs[0];

  const submitDecision = async (decision: "accept" | "edit" | "reject" | "flag") => {
    if (!selectedSeg) return;
    setSubmitting(true);
    try {
      const editedB64 =
        decision === "edit" && hasCanvasEdits && canvasRef.current
          ? canvasRef.current.toDataURL("image/png")
          : undefined;

      await api.submitReview({
        segmentation_id: selectedSeg.segmentation_id,
        decision,
        reviewer_name: reviewerName || "Demo Clinician",
        case_id: selectedSeg.case_id,
        source_image: selectedSeg.source_image,
        model_version: selectedSeg.model_version,
        original_ai_summary: `${selectedSeg.model_name} (${selectedSeg.inference_type})`,
        clinician_edits_summary:
          decision === "edit"
            ? editsSummary || (editedB64 ? "Manual brush mask adjustment saved" : "Textual edit")
            : "",
        edited_mask_base64: editedB64,
        clinician_notes: notes || `Clinician selected ${decision.toUpperCase()}`,
        spatial_mapping_approved: false,
      });
      setNotes("");
      setEditsSummary("");
      clearCanvas();
      await load();
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingState message="Loading clinician review & audit history..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  const columns: Column<ClinicianReviewItem>[] = [
    {
      key: "case_id",
      header: "Case",
      render: (r) => <span className="font-mono">{r.case_id ?? "—"}</span>,
    },
    {
      key: "source",
      header: "Source / Frame",
      render: (r) => (
        <span className="font-mono text-[11px] text-clinical-muted">
          {r.source_image ?? "—"} {r.frame_id ? `(${r.frame_id})` : ""}
        </span>
      ),
    },
    {
      key: "model",
      header: "Model",
      render: (r) => <span className="font-mono text-[11px]">{r.model_version ?? "—"}</span>,
    },
    {
      key: "decision",
      header: "Action",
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
    {
      key: "edits",
      header: "Clinician Edits",
      render: (r) =>
        r.clinician_adjusted_mask_path
          ? "Adjusted mask saved separately"
          : r.clinician_edits_summary || "None",
    },
    { key: "notes", header: "Comments", render: (r) => r.clinician_notes },
    {
      key: "status",
      header: "Review Status",
      render: (r) => <Badge tone="neutral">{r.review_status}</Badge>,
    },
    {
      key: "reviewed_at",
      header: "Timestamp",
      render: (r) => (
        <span className="font-mono text-[11px]">{new Date(r.reviewed_at).toLocaleString()}</span>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card
          title="Clinician Review & Decision Controls"
          subtitle="Original AI output is always preserved; clinician mask edits are saved separately."
          className="lg:col-span-2"
        >
          <div className="space-y-3 text-xs">
            <div>
              <label className="mb-1 block text-clinical-muted">Target AI Prediction</label>
              <select
                value={selectedSeg?.segmentation_id ?? ""}
                onChange={(e) => setSelectedSegId(Number(e.target.value))}
                className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-3 py-2 text-clinical-text"
              >
                {segs.map((s) => (
                  <option key={s.segmentation_id} value={s.segmentation_id}>
                    Seg #{s.segmentation_id} • {s.modality} • {s.source_image} ({s.review_status})
                  </option>
                ))}
              </select>
            </div>

            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              <div>
                <label className="mb-1 block text-clinical-muted">Reviewer Name</label>
                <input
                  value={reviewerName}
                  onChange={(e) => setReviewerName(e.target.value)}
                  className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-3 py-2 text-clinical-text"
                />
              </div>
              <div>
                <label className="mb-1 block text-clinical-muted">Edit Summary (if editing)</label>
                <input
                  value={editsSummary}
                  onChange={(e) => setEditsSummary(e.target.value)}
                  placeholder="Describe boundary refinement..."
                  className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-3 py-2 text-clinical-text"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block text-clinical-muted">Clinician Comments</label>
              <input
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Clinical review notes..."
                className="w-full rounded border border-clinical-borderStrong bg-clinical-bg px-3 py-2 text-clinical-text"
              />
            </div>

            <div className="flex flex-wrap gap-2 pt-1">
              <Button variant="success" size="sm" disabled={submitting || !selectedSeg} onClick={() => submitDecision("accept")}>
                Accept
              </Button>
              <Button variant="primary" size="sm" disabled={submitting || !selectedSeg} onClick={() => submitDecision("edit")}>
                Save Edit
              </Button>
              <Button variant="danger" size="sm" disabled={submitting || !selectedSeg} onClick={() => submitDecision("reject")}>
                Reject
              </Button>
              <Button variant="secondary" size="sm" disabled={submitting || !selectedSeg} onClick={() => submitDecision("flag")}>
                Flag for Review
              </Button>
            </div>
          </div>
        </Card>

        <Card title="Mask Adjustment Canvas" subtitle="Draw or erase clinician mask overlay">
          <div className="flex flex-col items-center space-y-2">
            <canvas
              ref={canvasRef}
              width={192}
              height={192}
              onMouseDown={(e) => {
                setDrawing(true);
                paintAt(e);
              }}
              onMouseMove={(e) => {
                if (drawing) paintAt(e);
              }}
              onMouseUp={() => setDrawing(false)}
              onMouseLeave={() => setDrawing(false)}
              className="cursor-crosshair rounded border border-clinical-borderStrong bg-black/80"
            />
            <div className="flex gap-2">
              <Button
                size="sm"
                variant={tool === "draw" ? "primary" : "secondary"}
                onClick={() => setTool("draw")}
              >
                <Pencil className="h-3.5 w-3.5" />
                Brush
              </Button>
              <Button
                size="sm"
                variant={tool === "erase" ? "primary" : "secondary"}
                onClick={() => setTool("erase")}
              >
                <Eraser className="h-3.5 w-3.5" />
                Eraser
              </Button>
              <Button size="sm" variant="ghost" onClick={clearCanvas}>
                <Trash2 className="h-3.5 w-3.5" />
                Clear
              </Button>
            </div>
          </div>
        </Card>
      </div>

      <Card title="Clinician Audit History" subtitle="Immutable log preserving original AI predictions and clinician edits">
        <Table columns={columns} data={reviews} rowKey={(r) => r.id} />
      </Card>
    </div>
  );
};
