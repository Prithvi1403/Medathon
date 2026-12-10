import React, { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, type ThreeEvent, useThree } from "@react-three/fiber";
import { GizmoHelper, GizmoViewport, Html, Line, OrbitControls } from "@react-three/drei";
import * as THREE from "three";
import type { OrbitControls as OrbitControlsImpl } from "three-stdlib";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import type { BrainTwinStructure } from "../../types/api";

export type CameraPreset =
  | "reset"
  | "anterior"
  | "posterior"
  | "left"
  | "right"
  | "superior"
  | "inferior";

export interface LayerState {
  visible: boolean;
  opacity: number;
}

export interface SelectedMeshInfo {
  name: string;
  label: string;
  role: string;
  vertices: number;
  triangles: number;
  volume_cm3?: number;
}

interface SurgicalSceneProps {
  modelUrl: string;
  structuresMeta: BrainTwinStructure[];
  layerStates: Record<string, LayerState>;
  isolatedLayer: string | null;
  showLabels: boolean;
  showMriPlanes: boolean;
  axialImageB64?: string | null;
  coronalImageB64?: string | null;
  sagittalImageB64?: string | null;
  axialOffset: number;
  coronalOffset: number;
  sagittalOffset: number;
  sceneExtent?: number[];
  sceneCenter?: number[];
  showTargetCrosshair: boolean;
  clippingEnabled: boolean;
  clippingPlaneAxis: "axial" | "coronal" | "sagittal";
  clippingOffset: number; // -1.3 .. +1.3 in scene units
  measureMode: boolean;
  measurePoints: THREE.Vector3[];
  cameraPreset: { preset: CameraPreset; seq: number };
  onAddMeasurePoint: (pt: THREE.Vector3) => void;
  onSelectMesh: (info: SelectedMeshInfo) => void;
  onModelError: (msg: string) => void;
}

const PRESET_POSITIONS: Record<CameraPreset, [number, number, number]> = {
  reset: [2.8, 2.0, 3.0],
  anterior: [0, 0.2, 3.8],
  posterior: [0, 0.2, -3.8],
  left: [-3.8, 0.2, 0],
  right: [3.8, 0.2, 0],
  superior: [0, 3.9, 0.01],
  inferior: [0, -3.9, 0.01],
};

function disposeGroup(group: THREE.Group | null): void {
  if (!group) return;
  group.traverse((obj) => {
    if (obj instanceof THREE.Mesh) {
      obj.geometry?.dispose();
      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      mats.forEach((m) => m?.dispose());
    }
  });
}

const CameraRig: React.FC<{
  controlsRef: React.MutableRefObject<OrbitControlsImpl | null>;
  cameraPreset: { preset: CameraPreset; seq: number };
}> = ({ controlsRef, cameraPreset }) => {
  const { camera } = useThree();

  useEffect(() => {
    const pos = PRESET_POSITIONS[cameraPreset.preset];
    camera.position.set(pos[0], pos[1], pos[2]);
    if (controlsRef.current) {
      controlsRef.current.target.set(0, 0, 0);
      controlsRef.current.update();
    }
  }, [camera, controlsRef, cameraPreset]);

  return null;
};

const TexturedMriPlane: React.FC<{
  imageB64: string;
  position: [number, number, number];
  plane: "axial" | "coronal" | "sagittal";
  size: [number, number];
}> = ({ imageB64, position, plane, size }) => {
  const [texture, setTexture] = useState<THREE.Texture | null>(null);
  const geometry = useMemo(() => {
    const [width, height] = size;
    const corners: [number, number][] = [
      [-width / 2, -height / 2], [width / 2, -height / 2],
      [width / 2, height / 2], [-width / 2, height / 2],
    ];
    const coordinates = corners.flatMap(([u, v]) =>
      plane === "axial" ? [v, u, 0] : plane === "coronal" ? [u, 0, v] : [0, u, v]
    );
    const result = new THREE.BufferGeometry();
    result.setAttribute("position", new THREE.Float32BufferAttribute(coordinates, 3));
    result.setAttribute("uv", new THREE.Float32BufferAttribute([0, 0, 1, 0, 1, 1, 0, 1], 2));
    result.setIndex([0, 1, 2, 0, 2, 3]);
    result.computeVertexNormals();
    return result;
  }, [plane, size[0], size[1]]);

  useEffect(() => () => geometry.dispose(), [geometry]);

  useEffect(() => {
    let active = true;
    const loader = new THREE.TextureLoader();
    loader.load(`data:image/png;base64,${imageB64}`, (tex) => {
      if (!active) {
        tex.dispose();
        return;
      }
      tex.colorSpace = THREE.SRGBColorSpace;
      setTexture((prev) => {
        prev?.dispose();
        return tex;
      });
    });
    return () => {
      active = false;
    };
  }, [imageB64]);

  useEffect(() => {
    return () => {
      setTexture((prev) => {
        prev?.dispose();
        return null;
      });
    };
  }, []);

  if (!texture) return null;

  return (
    <mesh position={position} geometry={geometry}>
      <meshBasicMaterial
        map={texture}
        transparent
        opacity={0.82}
        side={THREE.DoubleSide}
        depthWrite={false}
      />
    </mesh>
  );
};

const SceneContent: React.FC<SurgicalSceneProps> = ({
  modelUrl,
  structuresMeta,
  layerStates,
  isolatedLayer,
  showLabels,
  showMriPlanes,
  axialImageB64,
  coronalImageB64,
  sagittalImageB64,
  axialOffset,
  coronalOffset,
  sagittalOffset,
  sceneExtent = [2.0, 2.0, 2.0],
  sceneCenter = [0, 0, 0],
  showTargetCrosshair,
  clippingEnabled,
  clippingPlaneAxis,
  clippingOffset,
  measureMode,
  measurePoints,
  cameraPreset,
  onAddMeasurePoint,
  onSelectMesh,
  onModelError,
}) => {
  const { gl } = useThree();
  const controlsRef = useRef<OrbitControlsImpl | null>(null);
  const [sceneGroup, setSceneGroup] = useState<THREE.Group | null>(null);
  const [centroids, setCentroids] = useState<Record<string, [number, number, number]>>({});

  const clipPlane = useMemo(() => new THREE.Plane(new THREE.Vector3(0, -1, 0), 0), []);

  useEffect(() => {
    gl.localClippingEnabled = true;
  }, [gl]);

  useEffect(() => {
    if (!clippingEnabled) {
      clipPlane.constant = 100;
      return;
    }
    if (clippingPlaneAxis === "axial") {
      clipPlane.normal.set(0, 0, -1);
    } else if (clippingPlaneAxis === "coronal") {
      clipPlane.normal.set(0, -1, 0);
    } else {
      clipPlane.normal.set(-1, 0, 0);
    }
    clipPlane.constant = clippingOffset;
  }, [clipPlane, clippingEnabled, clippingPlaneAxis, clippingOffset]);

  useEffect(() => {
    let active = true;
    const loader = new GLTFLoader();
    loader.load(
      modelUrl,
      (gltf) => {
        if (!active) {
          disposeGroup(gltf.scene);
          return;
        }
        const computedCentroids: Record<string, [number, number, number]> = {};
        gltf.scene.traverse((obj) => {
          if (obj instanceof THREE.Mesh) {
            obj.castShadow = true;
            obj.receiveShadow = true;
            obj.geometry.computeVertexNormals();
            obj.geometry.computeBoundingBox();
            if (obj.geometry.boundingBox) {
              const c = new THREE.Vector3();
              obj.geometry.boundingBox.getCenter(c);
              computedCentroids[obj.name] = [c.x, c.y, c.z];
            }
            const meta = structuresMeta.find((s) => s.node_name === obj.name);
            const isTumour = obj.name.toLowerCase().includes("tumour");
            const isVentricles = obj.name.toLowerCase().includes("ventricle");
            const importedMaterial = obj.material;
            const texturedMaterial = !Array.isArray(importedMaterial) &&
              importedMaterial instanceof THREE.MeshStandardMaterial && Boolean(importedMaterial.map);
            obj.material = texturedMaterial ? importedMaterial.clone() : new THREE.MeshPhysicalMaterial({
              color: meta?.color_hex ?? (isTumour ? "#d04642" : "#ccc4bc"),
              roughness: isTumour ? 0.44 : isVentricles ? 0.35 : 0.68,
              metalness: 0.02,
              clearcoat: isTumour ? 0.15 : 0.05,
              clearcoatRoughness: 0.55,
              transparent: true,
              opacity: meta?.default_opacity ?? 0.85,
              side: THREE.DoubleSide,
              clippingPlanes: [clipPlane],
              clipShadows: true,
            });
            if (importedMaterial !== obj.material) {
              (Array.isArray(importedMaterial) ? importedMaterial : [importedMaterial]).forEach((material) => material.dispose());
            }
            (obj.material as THREE.MeshStandardMaterial).side = THREE.DoubleSide;
            (obj.material as THREE.MeshStandardMaterial).clippingPlanes = [clipPlane];
          }
        });
        setCentroids(computedCentroids);
        setSceneGroup((prev) => {
          disposeGroup(prev);
          return gltf.scene;
        });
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
  }, [modelUrl, clipPlane, onModelError]);

  useEffect(() => {
    return () => {
      setSceneGroup((prev) => {
        disposeGroup(prev);
        return null;
      });
    };
  }, []);

  useEffect(() => {
    if (!sceneGroup) return;
    sceneGroup.traverse((obj) => {
      if (obj instanceof THREE.Mesh) {
        const st = layerStates[obj.name];
        const visible = isolatedLayer
          ? obj.name === isolatedLayer
          : (st?.visible ?? true);
        obj.visible = visible;
        const mat = obj.material as THREE.MeshStandardMaterial;
        if (mat) {
          const op = st?.opacity ?? 0.85;
          mat.opacity = op;
          mat.transparent = op < 0.99;
          mat.depthWrite = op >= 0.9;
          mat.clippingPlanes = clippingEnabled ? [clipPlane] : [];
          mat.needsUpdate = true;
        }
      }
    });
  }, [sceneGroup, layerStates, isolatedLayer, clippingEnabled, clipPlane]);

  const handleClick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    if (measureMode) {
      onAddMeasurePoint(e.point.clone());
      return;
    }
    const obj = e.object;
    if (!(obj instanceof THREE.Mesh)) return;
    const geom = obj.geometry;
    const vertices = geom.attributes.position ? geom.attributes.position.count : 0;
    const triangles = geom.index ? Math.floor(geom.index.count / 3) : Math.floor(vertices / 3);
    const meta = structuresMeta.find((s) => s.node_name === obj.name);
    onSelectMesh({
      name: obj.name || "Unnamed_Structure",
      label: meta?.label ?? obj.name,
      role: meta?.role ?? "structure",
      vertices,
      triangles,
      volume_cm3: meta?.volume_cm3,
    });
  };

  return (
    <>
      <color attach="background" args={["#0b0f17"]} />
      <hemisphereLight args={["#dce6f2", "#1e2430", 0.65]} />
      <directionalLight position={[4, 6, 4]} intensity={1.15} castShadow shadow-mapSize={[2048, 2048]} shadow-bias={-0.0001} />
      <directionalLight position={[-4, -2, -3]} intensity={0.45} color="#cbd5e1" />
      <directionalLight position={[0, 3, -5]} intensity={0.35} color="#e2e8f0" />

      {sceneGroup && <primitive object={sceneGroup} onClick={handleClick} />}

      {showMriPlanes && axialImageB64 && (
        <TexturedMriPlane
          imageB64={axialImageB64}
          position={[sceneCenter[0], sceneCenter[1], axialOffset]}
          plane="axial"
          size={[sceneExtent[1], sceneExtent[0]]}
        />
      )}
      {showMriPlanes && coronalImageB64 && (
        <TexturedMriPlane
          imageB64={coronalImageB64}
          position={[sceneCenter[0], coronalOffset, sceneCenter[2]]}
          plane="coronal"
          size={[sceneExtent[0], sceneExtent[2]]}
        />
      )}
      {showMriPlanes && sagittalImageB64 && (
        <TexturedMriPlane
          imageB64={sagittalImageB64}
          position={[sagittalOffset, sceneCenter[1], sceneCenter[2]]}
          plane="sagittal"
          size={[sceneExtent[1], sceneExtent[2]]}
        />
      )}

      {showTargetCrosshair &&
        (() => {
          const tumourEntry = Object.entries(centroids).find(([n]) =>
            n.toLowerCase().includes("tumour_et") || n.toLowerCase().includes("tumour")
          );
          if (!tumourEntry) return null;
          const [cx, cy, cz] = tumourEntry[1];
          return (
            <group position={[cx, cy, cz]}>
              <Line
                points={[
                  new THREE.Vector3(0, 0, 0),
                  new THREE.Vector3(cx * 0.7, cy * 0.7 + 0.9, cz * 0.7 + 0.7),
                ]}
                color="#10b981"
                lineWidth={2}
              />
              <mesh>
                <sphereGeometry args={[0.035, 12, 12]} />
                <meshBasicMaterial color="#10b981" />
              </mesh>
            </group>
          );
        })()}

      {clippingEnabled && (
        <mesh
          position={
            clippingPlaneAxis === "axial"
              ? [0, 0, clippingOffset]
              : clippingPlaneAxis === "coronal"
                ? [0, clippingOffset, 0]
                : [clippingOffset, 0, 0]
          }
          rotation={
            clippingPlaneAxis === "axial"
              ? [0, 0, 0]
              : clippingPlaneAxis === "coronal"
                ? [Math.PI / 2, 0, 0]
                : [0, Math.PI / 2, 0]
          }
        >
          <planeGeometry args={[3.2, 3.2]} />
          <meshBasicMaterial
            color="#22d3ee"
            transparent
            opacity={0.1}
            side={THREE.DoubleSide}
            depthWrite={false}
          />
        </mesh>
      )}

      {showLabels &&
        Object.entries(centroids).map(([name, pos]) => {
          const st = layerStates[name];
          if (isolatedLayer ? isolatedLayer !== name : !(st?.visible ?? true)) return null;
          const meta = structuresMeta.find((s) => s.node_name === name);
          return (
            <Html key={name} position={pos} center distanceFactor={6}>
              <div className="pointer-events-none whitespace-nowrap rounded border border-clinical-borderStrong bg-black/80 px-1.5 py-0.5 font-mono text-[10px] text-clinical-text">
                {meta?.label ?? name}
              </div>
            </Html>
          );
        })}

      {measurePoints.map((pt, i) => (
        <mesh key={i} position={pt}>
          <sphereGeometry args={[0.04, 16, 16]} />
          <meshBasicMaterial color="#f59e0b" />
        </mesh>
      ))}
      {measurePoints.length === 2 && (
        <Line points={[measurePoints[0], measurePoints[1]]} color="#f59e0b" lineWidth={2} />
      )}

      <CameraRig controlsRef={controlsRef} cameraPreset={cameraPreset} />
      <OrbitControls ref={controlsRef} enableDamping dampingFactor={0.08} />
      <GizmoHelper alignment="bottom-right" margin={[64, 64]}>
        <GizmoViewport axisColors={["#ef4444", "#10b981", "#3b82f6"]} labelColor="white" />
      </GizmoHelper>
    </>
  );
};

export const SurgicalScene: React.FC<SurgicalSceneProps> = (props) => {
  return (
    <Canvas shadows={{ type: THREE.PCFSoftShadowMap }} gl={{ toneMapping: THREE.ACESFilmicToneMapping }} camera={{ position: [2.8, 2.0, 3.0], fov: 42 }}>
      <SceneContent {...props} />
    </Canvas>
  );
};
