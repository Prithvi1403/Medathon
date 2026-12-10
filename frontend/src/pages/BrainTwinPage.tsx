import React, { useCallback, useEffect, useState } from "react";
import { Layers, RotateCcw, Ruler, Scissors, Tag, Upload } from "lucide-react";
import * as THREE from "three";
import { api, getApiErrorMessage } from "../services/api";
import type { BrainTwinInfo, ImagingStudy, MriMprResponse, PatientCase } from "../types/api";
import { Badge, Button, Card, Dialog, ErrorState, LoadingState } from "../components/ui";
import {
  type CameraPreset,
  type LayerState,
  type SelectedMeshInfo,
  SurgicalScene,
} from "../components/brain-twin/SurgicalScene";

type ViewMode = "anatomical" | "tumour_inspection" | "surgical_context";

export const BrainTwinPage: React.FC = () => {
  const [cases, setCases] = useState<PatientCase[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<number | null>(null);
  const [twinInfo, setTwinInfo] = useState<BrainTwinInfo | null>(null);
  const [mriStudies, setMriStudies] = useState<ImagingStudy[]>([]);
  const [selectedMriId, setSelectedMriId] = useState<number | null>(null);

  const [loading, setLoading] = useState(true);
  const [modelLoading, setModelLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [modelError, setModelError] = useState<string | null>(null);

  const [detailLevel, setDetailLevel] = useState<"optimized" | "high">("optimized");
  const [viewMode, setViewMode] = useState<ViewMode>("anatomical");
  const [layerStates, setLayerStates] = useState<Record<string, LayerState>>({});
  const [isolatedLayer, setIsolatedLayer] = useState<string | null>(null);
  const [selectedMesh, setSelectedMesh] = useState<SelectedMeshInfo | null>(null);

  const [showLabels, setShowLabels] = useState(false);
  const [showMriPlanes, setShowMriPlanes] = useState(false);
  const [importOpen, setImportOpen] = useState(false);
  const [importMriFile, setImportMriFile] = useState<File | null>(null);
  const [importSegFile, setImportSegFile] = useState<File | null>(null);
  const [importAnatomyFile, setImportAnatomyFile] = useState<File | null>(null);
  const [importing, setImporting] = useState(false);
  const [modelRevision, setModelRevision] = useState(0);
  const [clippingEnabled, setClippingEnabled] = useState(false);
  const [clipAxis, setClipAxis] = useState<"axial" | "coronal" | "sagittal">("axial");
  const [clipSliceIdx, setClipSliceIdx] = useState(24);

  const [measureMode, setMeasureMode] = useState(false);
  const [measurePoints, setMeasurePoints] = useState<THREE.Vector3[]>([]);
  const [cameraPreset, setCameraPreset] = useState<{ preset: CameraPreset; seq: number }>({
    preset: "reset",
    seq: 0,
  });

  // Synchronized Axial / Coronal / Sagittal MRI slices
  const [axialSlice, setAxialSlice] = useState<MriMprResponse | null>(null);
  const [coronalSlice, setCoronalSlice] = useState<MriMprResponse | null>(null);
  const [sagittalSlice, setSagittalSlice] = useState<MriMprResponse | null>(null);
  const [axialIdx, setAxialIdx] = useState(24);
  const [coronalIdx, setCoronalIdx] = useState(32);
  const [sagittalIdx, setSagittalIdx] = useState(32);

  useEffect(() => {
    let mounted = true;
    api
      .getCases()
      .then((list) => {
        if (!mounted) return;
        setCases(list);
        const tt001 = list.find((c) => c.case_code === "TT-001");
        setSelectedCaseId(tt001 ? tt001.id : list[0]?.id ?? null);
        setLoading(false);
      })
      .catch((err) => {
        if (!mounted) return;
        setError(getApiErrorMessage(err));
        setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    if (selectedCaseId === null) return;
    let mounted = true;
    setModelLoading(true);
    setModelError(null);
    setSelectedMesh(null);
    setIsolatedLayer(null);
    setMeasurePoints([]);

    Promise.all([api.getBrainTwinInfo(selectedCaseId), api.getMriStudies()])
      .then(([info, allMri]) => {
        if (!mounted) return;
        setTwinInfo(info);
        const caseMri = allMri.filter((m) => m.case_id === selectedCaseId);
        setMriStudies(caseMri);
        const withFile = [...caseMri].reverse().find((m) => m.file_path);
        setSelectedMriId(withFile ? withFile.id : null);

        const initialLayers: Record<string, LayerState> = {};
        (info.structures ?? []).forEach((s) => {
          initialLayers[s.node_name] = { visible: true, opacity: s.default_opacity };
        });
        setLayerStates(initialLayers);
        setModelLoading(false);
      })
      .catch((err) => {
        if (!mounted) return;
        setModelError(getApiErrorMessage(err));
        setModelLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [selectedCaseId]);

  useEffect(() => {
    if (selectedMriId === null) {
      setAxialSlice(null);
      setCoronalSlice(null);
      setSagittalSlice(null);
      return;
    }
    let mounted = true;
    Promise.all([
      api.getMriMpr(selectedMriId, "axial", axialIdx),
      api.getMriMpr(selectedMriId, "coronal", coronalIdx),
      api.getMriMpr(selectedMriId, "sagittal", sagittalIdx),
    ])
      .then(([ax, cor, sag]) => {
        if (!mounted) return;
        setAxialSlice(ax);
        setCoronalSlice(cor);
        setSagittalSlice(sag);
      })
      .catch(() => {});
    return () => {
      mounted = false;
    };
  }, [selectedMriId, axialIdx, coronalIdx, sagittalIdx]);

  const applyViewMode = (mode: ViewMode) => {
    setViewMode(mode);
    setIsolatedLayer(null);
    setLayerStates((prev) => {
      const next: Record<string, LayerState> = {};
      Object.entries(prev).forEach(([name, st]) => {
        const lower = name.toLowerCase();
        const isTumour = lower.includes("tumour");
        const isBrain = lower.includes("brain_parenchyma");
        if (mode === "anatomical") {
          next[name] = {
            visible: true,
            opacity: isBrain ? 0.85 : isTumour ? 0.96 : 0.85,
          };
        } else if (mode === "tumour_inspection") {
          next[name] = {
            visible: isTumour || isBrain,
            opacity: isBrain ? 0.18 : 0.98,
          };
        } else {
          next[name] = {
            visible: true,
            opacity: isBrain ? 0.4 : isTumour ? 0.95 : 0.85,
          };
        }
        if (!st) next[name] = { visible: true, opacity: 0.85 };
      });
      return next;
    });
  };

  const handleAddMeasurePoint = useCallback((pt: THREE.Vector3) => {
    setMeasurePoints((prev) => (prev.length >= 2 ? [pt] : [...prev, pt]));
  }, []);

  const measuredMm =
    measurePoints.length === 2 && twinInfo?.scale_factor
      ? (measurePoints[0].distanceTo(measurePoints[1]) / twinInfo.scale_factor).toFixed(1)
      : null;

  // Use the same canonical voxel-to-scene transform as the GLB exporter.
  const axisIndex = clipAxis === "axial" ? 2 : clipAxis === "coronal" ? 1 : 0;
  const maxAxisSlices = twinInfo?.shape?.[axisIndex] ?? 48;
  const scenePosition = (axis: number, index: number) =>
    (twinInfo?.scene_origin?.[axis] ?? -1.2) +
    index * (twinInfo?.scene_axis_step?.[axis] ?? 2.4 / Math.max(1, (twinInfo?.shape?.[axis] ?? 64) - 1));
  const clippingOffset = scenePosition(axisIndex, clipSliceIdx);
  const axialOffset = scenePosition(2, axialIdx);
  const coronalOffset = scenePosition(1, coronalIdx);
  const sagittalOffset = scenePosition(0, sagittalIdx);
  const sceneExtent = [0, 1, 2].map((axis) =>
    (twinInfo?.scene_axis_step?.[axis] ?? 2.4 / Math.max(1, (twinInfo?.shape?.[axis] ?? 64) - 1)) *
    Math.max(1, (twinInfo?.shape?.[axis] ?? 64) - 1)
  );
  const sceneCenter = [0, 1, 2].map((axis) =>
    scenePosition(axis, Math.max(1, (twinInfo?.shape?.[axis] ?? 64) - 1) / 2)
  );

  const handleImportNifti = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCaseId || !importMriFile || !importSegFile) return;
    setImporting(true);
    try {
      await api.importBrainTwinNifti(selectedCaseId, importMriFile, importSegFile, importAnatomyFile);
      setImportOpen(false);
      setImportMriFile(null);
      setImportSegFile(null);
      setImportAnatomyFile(null);
      setModelRevision((n) => n + 1);
      const [info, allMri] = await Promise.all([
        api.getBrainTwinInfo(selectedCaseId),
        api.getMriStudies(),
      ]);
      setTwinInfo(info);
      setCases((current) => current.map((c) => c.id === selectedCaseId
        ? { ...c, is_synthetic: info.is_synthetic, data_source: info.data_source }
        : c));
      setLayerStates(Object.fromEntries((info.structures ?? []).map((s) =>
        [s.node_name, { visible: true, opacity: s.default_opacity }])));
      const caseMri = allMri.filter((m) => m.case_id === selectedCaseId);
      setMriStudies(caseMri);
      const withFile = [...caseMri].reverse().find((m) => m.file_path);
      setSelectedMriId(withFile ? withFile.id : null);
    } catch (err) {
      setModelError(getApiErrorMessage(err));
    } finally {
      setImporting(false);
    }
  };

  const structures = twinInfo?.structures ?? [];
  const tumourStructures = structures.filter((s) => s.role.startsWith("tumour"));
  const totalTumourVol = tumourStructures.reduce((acc, s) => acc + s.volume_cm3, 0);

  if (loading) return <LoadingState message="Initializing Neurosurgical 3D Brain Twin..." />;
  if (error) return <ErrorState message={error} />;

  const modelUrlWithDetail =
    twinInfo?.model_url ? `${twinInfo.model_url}?detail=${detailLevel}&revision=${modelRevision}` : null;

  return (
    <div className="space-y-3">
      {/* Top Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded border border-clinical-border bg-clinical-surface px-3.5 py-2 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Select Patient Case"
            value={selectedCaseId ?? ""}
            onChange={(e) => setSelectedCaseId(Number(e.target.value))}
            className="rounded border border-clinical-borderStrong bg-clinical-bg px-2.5 py-1 text-xs text-clinical-text"
          >
            {cases.map((c) => (
              <option key={c.id} value={c.id}>
                {c.case_code} — {c.display_name}
              </option>
            ))}
          </select>
          {twinInfo && (
            <Badge tone={twinInfo.is_synthetic ? "warning" : "cyan"}>{twinInfo.data_source}</Badge>
          )}
          <Button size="sm" variant="secondary" onClick={() => setImportOpen(true)} disabled={twinInfo?.case_code === "TT-001"} title={twinInfo?.case_code === "TT-001" ? "Create a separate case for real MRI; TT-001 stays synthetic." : undefined}>
            <Upload className="h-3.5 w-3.5" />
            Import MRI + Mask
          </Button>
          {twinInfo?.case_code === "TT-001" && <span className="text-clinical-muted">Create a separate case to import real MRI.</span>}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <Button
            size="sm"
            variant={viewMode === "anatomical" ? "primary" : "secondary"}
            onClick={() => applyViewMode("anatomical")}
          >
            Anatomical View
          </Button>
          <Button
            size="sm"
            variant={viewMode === "tumour_inspection" ? "primary" : "secondary"}
            onClick={() => applyViewMode("tumour_inspection")}
          >
            Tumour Inspection
          </Button>
          <Button
            size="sm"
            variant={viewMode === "surgical_context" ? "primary" : "secondary"}
            onClick={() => applyViewMode("surgical_context")}
          >
            Surgical Context
          </Button>
        </div>
      </div>

      {/* Main 3-Column Neurosurgical Workstation */}
      <div className="grid grid-cols-1 gap-3 lg:grid-cols-12">
        {/* LEFT PANEL: Anatomy Layers */}
        <div className="order-2 space-y-3 lg:order-1 lg:col-span-3">
          <Card title="Anatomy & Segmentation Layers" subtitle="MRI-derived surface layers">
            <div className="space-y-2 text-xs">
              {structures.length === 0 ? (
                <p className="text-clinical-muted">No segmented layers available.</p>
              ) : (
                structures.map((s) => {
                  const st = layerStates[s.node_name] ?? {
                    visible: true,
                    opacity: s.default_opacity,
                  };
                  const isIso = isolatedLayer === s.node_name;
                  return (
                    <div
                      key={s.node_name}
                      className="rounded border border-clinical-border bg-clinical-panel p-2"
                    >
                      <div className="flex items-center justify-between gap-1">
                        <label className="flex cursor-pointer items-center gap-1.5 font-medium text-clinical-text">
                          <input
                            type="checkbox"
                            checked={st.visible}
                            onChange={(e) =>
                              setLayerStates((prev) => ({
                                ...prev,
                                [s.node_name]: { ...st, visible: e.target.checked },
                              }))
                            }
                            className="accent-clinical-cyan"
                          />
                          <span
                            className="inline-block h-2.5 w-2.5 rounded-sm"
                            style={{ backgroundColor: s.color_hex }}
                          />
                          <span className="truncate">{s.label}</span>
                        </label>
                        <button
                          onClick={() => setIsolatedLayer(isIso ? null : s.node_name)}
                          className={`rounded px-1.5 py-0.5 font-mono text-[10px] ${
                            isIso
                              ? "bg-clinical-cyan/20 text-clinical-cyan"
                              : "text-clinical-muted hover:bg-clinical-elevated"
                          }`}
                        >
                          {isIso ? "Isolated" : "Isolate"}
                        </button>
                      </div>
                      <div className="mt-1.5 flex items-center gap-2">
                        <input
                          type="range"
                          min={0.05}
                          max={1}
                          step={0.05}
                          value={st.opacity}
                          onChange={(e) =>
                            setLayerStates((prev) => ({
                              ...prev,
                              [s.node_name]: { ...st, opacity: Number(e.target.value) },
                            }))
                          }
                          className="w-full accent-clinical-cyan"
                        />
                        <span className="w-8 text-right font-mono text-[10px] text-clinical-muted">
                          {Math.round(st.opacity * 100)}%
                        </span>
                      </div>
                    </div>
                  );
                })
              )}

              {(twinInfo?.unsupported_structures ?? []).length > 0 && (
                <div className="rounded border border-clinical-border bg-clinical-bg p-2 text-[11px] text-clinical-subtle">
                  <div className="font-mono uppercase text-clinical-muted">Unsupported Layers</div>
                  {twinInfo?.unsupported_structures?.map((u) => (
                    <div key={u}>• {u}</div>
                  ))}
                </div>
              )}
            </div>
          </Card>
        </div>

        {/* CENTER PANEL: Large 3D Brain Twin Viewport */}
        <div className="order-1 space-y-2 lg:order-2 lg:col-span-6">
          <Card
            title="3D Brain Twin Viewport"
            subtitle={twinInfo?.preparation_tool ?? "MRI-derived surface reconstruction"}
            actions={
              <div className="flex flex-wrap items-center gap-1.5">
                {twinInfo?.high_detail_available && (
                  <Button
                    size="sm"
                    variant={detailLevel === "high" ? "primary" : "secondary"}
                    onClick={() =>
                      setDetailLevel((d) => (d === "optimized" ? "high" : "optimized"))
                    }
                  >
                    {detailLevel === "high" ? "High Detail" : "Optimized LOD"}
                  </Button>
                )}
                <Button
                  size="sm"
                  variant={showMriPlanes ? "primary" : "secondary"}
                  onClick={() => setShowMriPlanes((p) => !p)}
                >
                  <Layers className="h-3.5 w-3.5" />
                  3D MRI Planes
                </Button>
                <Button
                  size="sm"
                  variant={showLabels ? "primary" : "secondary"}
                  onClick={() => setShowLabels((l) => !l)}
                >
                  <Tag className="h-3.5 w-3.5" />
                  Labels
                </Button>
                <Button
                  size="sm"
                  variant={clippingEnabled ? "primary" : "secondary"}
                  onClick={() => setClippingEnabled((c) => !c)}
                >
                  <Scissors className="h-3.5 w-3.5" />
                  Clip
                </Button>
                <Button
                  size="sm"
                  variant={measureMode ? "primary" : "secondary"}
                  onClick={() => {
                    setMeasureMode((m) => !m);
                    setMeasurePoints([]);
                  }}
                >
                  <Ruler className="h-3.5 w-3.5" />
                  Measure
                </Button>
              </div>
            }
          >
            <div className="mb-3 flex flex-wrap items-center gap-1.5" aria-label="Camera views">
              <span className="mr-1 text-xs font-semibold text-clinical-muted">Camera views:</span>
              {(
                [
                  ["anterior", "Front"],
                  ["posterior", "Back"],
                  ["left", "Left"],
                  ["right", "Right"],
                  ["superior", "Top"],
                  ["inferior", "Bottom"],
                ] as Array<[CameraPreset, string]>
              ).map(([preset, label]) => (
                <Button key={preset} size="sm" variant="secondary"
                  onClick={() => setCameraPreset((p) => ({ preset, seq: p.seq + 1 }))}>
                  {label}
                </Button>
              ))}
              <Button size="sm" variant="ghost"
                onClick={() => setCameraPreset((p) => ({ preset: "reset", seq: p.seq + 1 }))}>
                <RotateCcw className="h-3.5 w-3.5" /> Reset
              </Button>
            </div>
            {modelLoading ? (
              <LoadingState message="Loading 3D anatomical meshes..." />
            ) : modelError ? (
              <ErrorState message={modelError} />
            ) : !twinInfo?.has_model || !modelUrlWithDetail ? (
              <div className="flex h-[460px] flex-col items-center justify-center rounded border border-clinical-border bg-[#0B0F17] p-6 text-center">
                <Badge tone="neutral">No 3D Model Available</Badge>
                <p className="mt-2 max-w-md text-xs text-clinical-muted">
                  No GLB/GLTF surface model prepared for {twinInfo?.case_code}. Select{" "}
                  <strong>TT-001</strong> or export surfaces from 3D Slicer.
                </p>
              </div>
            ) : (
              <div className="space-y-2">
                <div className="relative h-[440px] w-full overflow-hidden rounded border border-clinical-border bg-[#0B0F17]">
                  <SurgicalScene
                    modelUrl={modelUrlWithDetail}
                    structuresMeta={structures}
                    layerStates={layerStates}
                    isolatedLayer={isolatedLayer}
                    showLabels={showLabels}
                    showMriPlanes={showMriPlanes}
                    axialImageB64={axialSlice?.mri_png_base64}
                    coronalImageB64={coronalSlice?.mri_png_base64}
                    sagittalImageB64={sagittalSlice?.mri_png_base64}
                    axialOffset={axialOffset}
                    coronalOffset={coronalOffset}
                    sagittalOffset={sagittalOffset}
                    sceneExtent={sceneExtent}
                    sceneCenter={sceneCenter}
                    showTargetCrosshair={viewMode === "surgical_context"}
                    clippingEnabled={clippingEnabled}
                    clippingPlaneAxis={clipAxis}
                    clippingOffset={clippingOffset}
                    measureMode={measureMode}
                    measurePoints={measurePoints}
                    cameraPreset={cameraPreset}
                    onAddMeasurePoint={handleAddMeasurePoint}
                    onSelectMesh={setSelectedMesh}
                    onModelError={setModelError}
                  />
                  {measuredMm !== null && (
                    <div className="absolute left-3 top-3 rounded border border-clinical-warning/40 bg-black/80 px-2.5 py-1 font-mono text-xs text-clinical-warning">
                      Distance: {measuredMm} mm {twinInfo.is_synthetic ? "(Phantom)" : ""}
                    </div>
                  )}
                </div>

                {clippingEnabled && (
                  <div className="flex flex-wrap items-center gap-3 rounded border border-clinical-border bg-clinical-panel px-3 py-2 text-xs">
                    <select
                      value={clipAxis}
                      onChange={(e) =>
                        setClipAxis(e.target.value as "axial" | "coronal" | "sagittal")
                      }
                      className="rounded border border-clinical-borderStrong bg-clinical-bg px-2 py-1 text-xs"
                    >
                      <option value="axial">Axial Clipping Plane</option>
                      <option value="coronal">Coronal Clipping Plane</option>
                      <option value="sagittal">Sagittal Clipping Plane</option>
                    </select>
                    <input
                      type="range"
                      min={0}
                      max={Math.max(1, maxAxisSlices - 1)}
                      value={clipSliceIdx}
                      onChange={(e) => {
                        const v = Number(e.target.value);
                        setClipSliceIdx(v);
                        if (clipAxis === "axial") setAxialIdx(v);
                        if (clipAxis === "coronal") setCoronalIdx(v);
                        if (clipAxis === "sagittal") setSagittalIdx(v);
                      }}
                      className="flex-1 accent-clinical-cyan"
                    />
                    <span className="font-mono text-[11px] text-clinical-muted">
                      Slice {clipSliceIdx + 1}/{maxAxisSlices}
                    </span>
                  </div>
                )}
              </div>
            )}
          </Card>
        </div>

        {/* RIGHT PANEL: Tumour Info, Measurements & Provenance */}
        <div className="order-3 space-y-3 lg:col-span-3">
          <Card title="Tumour & Spatial Metrics" subtitle="Calibrated from source NIfTI">
            <div className="space-y-2 text-xs">
              <div className="flex justify-between">
                <span className="text-clinical-muted">Total Segmented Volume</span>
                <span className="font-mono text-clinical-text">
                  {totalTumourVol > 0 ? `${totalTumourVol.toFixed(2)} cm³` : "—"}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-clinical-muted">Voxel Spacing</span>
                <span className="font-mono">
                  {twinInfo?.voxel_spacing_mm
                    ? `${twinInfo.voxel_spacing_mm.join("×")} mm`
                    : "—"}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-clinical-muted">MRI Dimensions</span>
                <span className="font-mono">
                  {twinInfo?.shape ? twinInfo.shape.join("×") : "—"}
                </span>
              </div>
              {tumourStructures.map((ts) => (
                <div
                  key={ts.node_name}
                  className="flex items-center justify-between rounded border border-clinical-border bg-clinical-panel px-2 py-1"
                >
                  <span className="truncate text-[11px]">{ts.label}</span>
                  <span className="font-mono text-[11px] text-clinical-cyan">
                    {ts.volume_cm3.toFixed(2)} cm³
                  </span>
                </div>
              ))}
            </div>
          </Card>

          <Card title="Selected Structure" subtitle="Click any 3D mesh to inspect">
            {selectedMesh ? (
              <div className="space-y-1.5 text-xs">
                <div className="font-semibold text-clinical-cyan">{selectedMesh.label}</div>
                <div className="font-mono text-[11px] text-clinical-muted">
                  Node: {selectedMesh.name}
                </div>
                <div className="flex justify-between text-clinical-muted">
                  <span>Vertices / Faces</span>
                  <span className="font-mono">
                    {selectedMesh.vertices} / {selectedMesh.triangles}
                  </span>
                </div>
                {selectedMesh.volume_cm3 !== undefined && (
                  <div className="flex justify-between text-clinical-muted">
                    <span>Structure Volume</span>
                    <span className="font-mono">{selectedMesh.volume_cm3.toFixed(2)} cm³</span>
                  </div>
                )}
              </div>
            ) : (
              <p className="text-xs text-clinical-muted">
                Click a structure in the 3D viewport to inspect its mesh metadata and volume.
              </p>
            )}
          </Card>

          <div className="rounded border border-clinical-warning/30 bg-clinical-warning/10 p-3 text-[11px] text-clinical-warning">
            Visual realism does not establish clinical accuracy or histologically confirmed margins.
            {twinInfo?.is_synthetic && " Current model is a synthetic demonstration phantom."}
          </div>
        </div>
      </div>

      {/* BOTTOM PANEL: Synchronized Axial, Coronal & Sagittal MRI */}
      {mriStudies.length > 0 && selectedMriId !== null && (
        <Card
          title="Linked Multi-Planar MRI Views"
          subtitle="Synchronized with 3D Brain Twin clipping plane & segmentation overlay"
        >
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            {(
              [
                ["Axial", axialSlice, axialIdx, setAxialIdx, "axial"],
                ["Coronal", coronalSlice, coronalIdx, setCoronalIdx, "coronal"],
                ["Sagittal", sagittalSlice, sagittalIdx, setSagittalIdx, "sagittal"],
              ] as const
            ).map(([title, slc, idx, setIdx, planeKey]) => (
              <div
                key={title}
                className="flex flex-col items-center rounded border border-clinical-border bg-black/75 p-2.5"
              >
                <div className="mb-1.5 flex w-full items-center justify-between font-mono text-[11px] text-clinical-muted">
                  <span>{title}</span>
                  <span>
                    {idx + 1} / {slc?.max_slices ?? "—"}
                  </span>
                </div>
                <div className="relative flex h-44 w-44 items-center justify-center overflow-hidden rounded border border-clinical-border bg-black">
                  {slc ? (
                    <>
                      <img
                        src={`data:image/png;base64,${slc.mri_png_base64}`}
                        alt={`${title} MRI`}
                        className="h-full w-full object-contain"
                      />
                      {slc.overlay_png_base64 && (
                        <img
                          src={`data:image/png;base64,${slc.overlay_png_base64}`}
                          alt={`${title} Seg`}
                          className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                        />
                      )}
                    </>
                  ) : (
                    <span className="text-[11px] text-clinical-muted">Loading...</span>
                  )}
                </div>
                <input
                  type="range"
                  min={0}
                  max={Math.max(0, (slc?.max_slices ?? 1) - 1)}
                  value={idx}
                  onChange={(e) => {
                    const v = Number(e.target.value);
                    setIdx(v);
                    setClipAxis(planeKey);
                    setClipSliceIdx(v);
                  }}
                  className="mt-2 w-full accent-clinical-cyan"
                />
              </div>
            ))}
          </div>
        </Card>
      )}

      <Dialog
        open={importOpen}
        onClose={() => setImportOpen(false)}
        title="Import De-Identified MRI & Segmentation (.nii / .nii.gz)"
      >
        <form onSubmit={handleImportNifti} className="space-y-3 text-xs">
          <p className="text-clinical-muted">
            Upload matching, de-identified MRI and tumour mask volumes. An optional anatomy mask
            uses labels 1=brain, 10=cerebellum, 11=brainstem, 12=ventricles. Oblique scans must
            first be resampled to axis-aligned RAS.
          </p>
          <div>
            <label className="mb-1 block text-clinical-muted">MRI Volume (.nii / .nii.gz)</label>
            <input
              type="file"
              accept=".nii,.nii.gz,.gz"
              required
              onChange={(e) => setImportMriFile(e.target.files?.[0] ?? null)}
              className="w-full text-clinical-text"
            />
          </div>
          <div>
            <label className="mb-1 block text-clinical-muted">Segmentation Mask (.nii / .nii.gz)</label>
            <input
              type="file"
              accept=".nii,.nii.gz,.gz"
              required
              onChange={(e) => setImportSegFile(e.target.files?.[0] ?? null)}
              className="w-full text-clinical-text"
            />
          </div>
          <div>
            <label className="mb-1 block text-clinical-muted">Anatomy Mask (optional, .nii / .nii.gz)</label>
            <input
              type="file"
              accept=".nii,.nii.gz"
              onChange={(e) => setImportAnatomyFile(e.target.files?.[0] ?? null)}
              className="w-full text-clinical-text"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="ghost" onClick={() => setImportOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" disabled={importing}>
              {importing ? "Reconstructing 3D GLB..." : "Import & Reconstruct"}
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
};
