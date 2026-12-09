import React from "react";
import { Badge, Card } from "../components/ui";

export const ComparisonPage: React.FC = () => {
  return (
    <div className="space-y-4">
      <Card
        title="MRI – Ultrasound Spatial Comparison"
        subtitle="Comparison is enabled only when spatial correspondence between preoperative MRI and intraoperative ultrasound is established."
        actions={<Badge tone="warning">Spatial Mapping: Not Established</Badge>}
      >
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div className="flex h-72 flex-col items-center justify-center rounded border border-clinical-border bg-black/60 p-4 text-center">
            <div className="font-mono text-xs uppercase text-clinical-cyan">
              Preoperative MRI Reference
            </div>
            <p className="mt-2 text-xs text-clinical-muted">
              Awaiting calibrated MRI volume (Phase 2).
            </p>
          </div>
          <div className="flex h-72 flex-col items-center justify-center rounded border border-clinical-border bg-black/60 p-4 text-center">
            <div className="font-mono text-xs uppercase text-clinical-blue">
              Intraoperative Ultrasound Plane
            </div>
            <p className="mt-2 text-xs text-clinical-muted">
              Awaiting simulated iUS sequence &amp; spatial transform (Phase 3).
            </p>
          </div>
        </div>
      </Card>
    </div>
  );
};
