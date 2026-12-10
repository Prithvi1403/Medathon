import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppLayout } from "./components/layout/AppLayout";
import { AssessmentPage } from "./pages/AssessmentPage";
import { BrainTwinPage } from "./pages/BrainTwinPage";
import { CaseDetailPage } from "./pages/CaseDetailPage";
import { CasesPage } from "./pages/CasesPage";
import { ComparisonPage } from "./pages/ComparisonPage";
import { DashboardPage } from "./pages/DashboardPage";
import { FluorescencePage } from "./pages/FluorescencePage";
import { IntraoperativePage } from "./pages/IntraoperativePage";
import { MriWorkspacePage } from "./pages/MriWorkspacePage";
import { ReviewPage } from "./pages/ReviewPage";
import { SettingsPage } from "./pages/SettingsPage";
import { TimelinePage } from "./pages/TimelinePage";

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/cases" element={<CasesPage />} />
          <Route path="/cases/:caseId" element={<CaseDetailPage />} />
          <Route path="/mri" element={<MriWorkspacePage />} />
          <Route path="/brain-twin" element={<BrainTwinPage />} />
          <Route path="/intraoperative" element={<IntraoperativePage />} />
          <Route path="/fluorescence" element={<FluorescencePage />} />
          <Route path="/assessment" element={<AssessmentPage />} />
          <Route path="/comparison" element={<ComparisonPage />} />
          <Route path="/review" element={<ReviewPage />} />
          <Route path="/timeline" element={<TimelinePage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
};

export default App;
