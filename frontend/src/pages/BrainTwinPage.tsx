import React, { useEffect, useRef, useState } from "react";
import { Canvas, type ThreeEvent } from "@react-three/fiber";
import { Grid, OrbitControls } from "@react-three/drei";
import { RotateCcw } from "lucide-react";
import * as THREE from "three";
import type { OrbitControls as OrbitControlsImpl } from "three-stdlib";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";

import { api, getApiErrorMessage } from "../services/api";
import type { BrainTwinInfo, PatientCase } from "../types/api";
import { Badge, Button, Card, ErrorState, LoadingState } from "../components/ui";

interface SelectedMeshInfo {
  name: string;
  role: "brain" | "tumour" | "structure";
  vertices: number;
  triangles: number;
}

interface LoadedTwinSceneProps {
  modelUrl: string;
  showBrain: boolean;
  showTumour: boolean;
  showSegmentationWireframe: boolean;
  brainOpacity: number;
  onSelectMesh: (info: SelectedMeshInfo) => void;
  onModelError: (msg: string) => void;
}

const LoadedTwinScene: React.FC<LoadedTwinSceneProps> = ({
  modelUrl,
  showBrain,
  showTumour,
  showSegmentationWireframe,
  brainOpacity,
  onSelectMesh,
  onModelError,
}) => {
  const [sceneGroup, setSceneGroup] = useState<THREE.Group | null>(null);

  useEffect(() => {
    let active = true;
    const loader = new GLTFLoader();
    loader.load(
      modelUrl,
      (gltf) => {
        if (!active) return;
        setSceneGroup(gltf.scene);
      },
      undefined,
      (err) => {
        if (!active) return;
        onModelError(err instanceof Error ? err.message : "Failed to load GLB 3D model.");
      }
    );
    return () => {
      active = false;
    };
  }, [modelUrl, onModelError]);

  useEffect(() => {
    if (!sceneGroup) return;
    sceneGroup.traverse((obj) => {
      if (obj instanceof THREE.Mesh) {
        const lower = obj.name.toLowerCase();
        const isTumour = lower.includes("tumour") || lower.includes("tumor");
        const isBrain = lower.includes("brain");

        if (isTumour) {
          obj.visible = showTumour;
        } else if (isBrain) {
          obj.visible = showBrain;
        } else {
          obj.visible = showBrain;
        }

        const mat = obj.material as THREE.MeshStandardMaterial;
        if (mat) {
          mat.wireframe = isTumour ? showSegmentationWireframe : false;
          if (isBrain) {
            mat.transparent = true;
            mat.opacity = brainOpacity;
            mat.depthWrite = brainOpacity > 0.9;
          }
          mat.needsUpdate = true;
        }
      }
    });
  }, [sceneGroup, showBrain, showTumour, showSegmentationWireframe, brainOpacity]);

  const handleClick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    const obj = e.object;
    if (!(obj instanceof THREE.Mesh)) return;
    const geom = obj.geometry;
    const vertices = geom.attributes.position ? geom.attributes.position.count : 0;
    const triangles = geom.index ? Math.floor(geom.index.count / 3) : Math.floor(vertices / 3);
    const lower = obj.name.toLowerCase();
    const role: SelectedMeshInfo["role"] =
      lower.includes("tumour") || lower.includes("tumor")
        ? "tumour"
        : lower.includes("brain")
          ? "brain"
          : "structure";
    onSelectMesh({
      name: obj.name || "Unnamed_Structure",
      role,
      vertices,
      triangles,
    });
  };

  if (!sceneGroup) return null;

  return <primitive object={sceneGroup} onClick={handleClick} />;
};

export const BrainTwinPage: React.FC = () => {
  const [cases, setCases] = useState<PatientCase[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<number | null>(null);
  const [twinInfo, setTwinInfo] = useState<BrainTwinInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [modelLoading, setModelLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [modelError, setModelError] = useState<string | null>(null);

  const [showBrain, setShowBrain] = useState(true);
  const [showTumour, setShowTumour] = useState(true);
  const [showSegmentationWireframe, setShowSegmentationWireframe] = useState(false);
  const [showGridAxes, setShowGridAxes] = useState(true);
  const [brainOpacity, setBrainOpacity] = useState(0.35);
  const [selectedMesh, setSelectedMesh] = useState<SelectedMeshInfo | null>(null);

  const controlsRef = useRef<OrbitControlsImpl | null>(null);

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
    api
      .getBrainTwinInfo(selectedCaseId)
      .then((info) => {
        if (!mounted) return;
        setTwinInfo(info);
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

  const handleResetCamera = () => {
    if (controlsRef.current) {
      controlsRef.current.object.position.set(3.2, 2.2, 3.4);
      controlsRef.current.target.set(0, 0, 0);
      controlsRef.current.update();
    }
  };

  if (loading) return <LoadingState message="Loading cases for 3D Brain Twin..." />;
  if (error) return <ErrorState message={error} />;

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
      <div className="lg:col-span-3">
        <Card
          title="Interactive 3D Brain Twin"
          subtitle={
            twinInfo
              ? `Case ${twinInfo.case_code} • ${twinInfo.file_name ?? "No 3D surface loaded"}`
              : "Select a patient case"
          }
          actions={
            <div className="flex flex-wrap items-center gap-2">
              {twinInfo && (
                <Badge tone={twinInfo.is_synthetic ? "warning" : "cyan"}>
                  {twinInfo.data_source}
                </Badge>
              )}
              <select
                aria-label="Select Patient Case"
                value={selectedCaseId ?? ""}
                onChange={(e) => setSelectedCaseId(Number(e.target.value))}
                className="rounded border border-clinical-borderStrong bg-clinical-bg px-2.5 py-1 text-xs text-clinical-text focus:border-clinical-cyan focus:outline-none"
              >
                {cases.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.case_code} — {c.display_name}
                  </option>
                ))}
              </select>
              <Button size="sm" variant="secondary" onClick={handleResetCamera}>
                <RotateCcw className="h-3.5 w-3.5" />
                Reset Camera
              </Button>
            </div>
          }
        >
          {modelLoading ? (
            <LoadingState message="Loading case-specific 3D model metadata..." />
          ) : modelError ? (
            <ErrorState message={modelError} />
          ) : !twinInfo?.has_model || !twinInfo.model_url ? (
            <div className="flex h-[460px] flex-col items-center justify-center rounded border border-clinical-border bg-[#04070E] p-6 text-center">
              <Badge tone="neutral">No 3D Model Available</Badge>
              <h3 className="mt-3 text-sm font-semibold text-clinical-text">
                No GLB/GLTF Surface Prepared for {twinInfo?.case_code}
              </h3>
              <p className="mt-1.5 max-w-md text-xs text-clinical-muted">
                TumorTwin 4D never fabricates anatomical meshes when a model is missing. Prepare
                brain and tumour surfaces in 3D Slicer and export as <code>.glb</code> to{" "}
                <code>models/</code>, or select <strong>TT-001</strong> to inspect the synthetic
                demonstration phantom.
              </p>
            </div>
          ) : (
            <div className="relative h-[460px] w-full overflow-hidden rounded border border-clinical-border bg-[#04070E]">
              <Canvas camera={{ position: [3.2, 2.2, 3.4], fov: 45 }}>
                <color attach="background" args={["#04070e"]} />
                <ambientLight intensity={0.75} />
                <directionalLight position={[5, 6, 5]} intensity={1.1} />
                <directionalLight position={[-4, -3, -4]} intensity={0.4} />
                <LoadedTwinScene
                  modelUrl={twinInfo.model_url}
                  showBrain={showBrain}
                  showTumour={showTumour}
                  showSegmentationWireframe={showSegmentationWireframe}
                  brainOpacity={brainOpacity}
                  onSelectMesh={setSelectedMesh}
                  onModelError={setModelError}
                />
                {showGridAxes && (
                  <>
                    <axesHelper args={[2.0]} />
                    <Grid
                      args={[10, 10]}
                      cellColor="#1e2d45"
                      sectionColor="#2b3f5e"
                      position={[0, -1.6, 0]}
                    />
                  </>
                )}
                <OrbitControls ref={controlsRef} enableDamping dampingFactor={0.08} />
              </Canvas>
              <div className="pointer-events-none absolute bottom-2.5 left-3 rounded bg-black/70 px-2.5 py-1 font-mono text-[11px] text-clinical-muted">
                Left-drag: Rotate • Right-drag: Pan • Scroll: Zoom • Click mesh: Inspect
              </div>
            </div>
          )}
        </Card>
      </div>

      <div className="space-y-4">
        <Card title="Viewer Controls" subtitle="Structure & segmentation visibility">
          <div className="space-y-2.5 text-xs">
            <label className="flex cursor-pointer items-center justify-between rounded border border-clinical-border bg-clinical-panel px-3 py-2">
              <span>Brain Surface</span>
              <input
                type="checkbox"
                checked={showBrain}
                onChange={(e) => setShowBrain(e.target.checked)}
                className="accent-clinical-cyan"
              />
            </label>
            <label className="flex cursor-pointer items-center justify-between rounded border border-clinical-border bg-clinical-panel px-3 py-2">
              <span>Tumour / Target Surface</span>
              <input
                type="checkbox"
                checked={showTumour}
                onChange={(e) => setShowTumour(e.target.checked)}
                className="accent-clinical-cyan"
              />
            </label>
            <label className="flex cursor-pointer items-center justify-between rounded border border-clinical-border bg-clinical-panel px-3 py-2">
              <span>Segmentation Wireframe</span>
              <input
                type="checkbox"
                checked={showSegmentationWireframe}
                onChange={(e) => setShowSegmentationWireframe(e.target.checked)}
                className="accent-clinical-cyan"
              />
            </label>
            <label className="flex cursor-pointer items-center justify-between rounded border border-clinical-border bg-clinical-panel px-3 py-2">
              <span>Coordinate Grid &amp; Axes</span>
              <input
                type="checkbox"
                checked={showGridAxes}
                onChange={(e) => setShowGridAxes(e.target.checked)}
                className="accent-clinical-cyan"
              />
            </label>

            <div className="rounded border border-clinical-border bg-clinical-panel px-3 py-2">
              <div className="mb-1 flex justify-between font-mono text-[11px] text-clinical-muted">
                <span>Brain Opacity</span>
                <span>{Math.round(brainOpacity * 100)}%</span>
              </div>
              <input
                type="range"
                min={0.1}
                max={1.0}
                step={0.05}
                value={brainOpacity}
                onChange={(e) => setBrainOpacity(Number(e.target.value))}
                className="w-full accent-clinical-cyan"
              />
            </div>
          </div>
        </Card>

        <Card title="Selection & Provenance" subtitle="Click a 3D structure to inspect">
          {selectedMesh ? (
            <div className="space-y-2 text-xs">
              <div className="font-mono text-clinical-cyan">{selectedMesh.name}</div>
              <div className="flex justify-between text-clinical-muted">
                <span>Role</span>
                <Badge tone={selectedMesh.role === "tumour" ? "danger" : "blue"}>
                  {selectedMesh.role}
                </Badge>
              </div>
              <div className="flex justify-between font-mono text-[11px] text-clinical-muted">
                <span>Vertices / Triangles</span>
                <span>
                  {selectedMesh.vertices} / {selectedMesh.triangles}
                </span>
              </div>
              <div className="flex justify-between text-clinical-muted">
                <span>Case / Provenance</span>
                <span>
                  {twinInfo?.case_code} ({twinInfo?.data_source})
                </span>
              </div>
            </div>
          ) : (
            <p className="text-xs text-clinical-muted">
              Click on the Brain or Tumour mesh inside the 3D viewport to inspect its geometry and
              provenance.
            </p>
          )}
        </Card>
      </div>
    </div>
  );
};
