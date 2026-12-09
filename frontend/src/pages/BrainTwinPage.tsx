import React, { useState } from "react";
import { Canvas } from "@react-three/fiber";
import { Grid, OrbitControls } from "@react-three/drei";
import { Badge, Button, Card } from "../components/ui";

const ReferenceBrainShell: React.FC<{ showWireframe: boolean }> = ({ showWireframe }) => {
  return (
    <group>
      {/* Translucent reference cranial volume */}
      <mesh scale={[1.15, 0.95, 1.35]}>
        <sphereGeometry args={[1.4, 32, 24]} />
        <meshStandardMaterial
          color="#22d3ee"
          transparent
          opacity={0.14}
          wireframe={showWireframe}
        />
      </mesh>
      {/* Reference anatomical coordinate axes */}
      <axesHelper args={[2.2]} />
    </group>
  );
};

export const BrainTwinPage: React.FC = () => {
  const [wireframe, setWireframe] = useState(true);

  return (
    <div className="space-y-4">
      <Card
        title="Interactive 3D Brain Twin Viewport"
        subtitle="Three.js / React Three Fiber spatial viewport — Phase 1 reference geometry (patient MRI mesh loads in Phase 2)"
        actions={
          <div className="flex items-center gap-2">
            <Badge tone="warning">Reference Geometry Only</Badge>
            <Button size="sm" variant="secondary" onClick={() => setWireframe((w) => !w)}>
              {wireframe ? "Solid Shell" : "Wireframe Shell"}
            </Button>
          </div>
        }
      >
        <div className="h-[460px] w-full overflow-hidden rounded border border-clinical-border bg-[#04070E]">
          <Canvas camera={{ position: [3.2, 2.4, 3.6], fov: 45 }}>
            <color attach="background" args={["#04070e"]} />
            <ambientLight intensity={0.6} />
            <directionalLight position={[5, 5, 5]} intensity={1.1} />
            <ReferenceBrainShell showWireframe={wireframe} />
            <Grid
              args={[10, 10]}
              cellColor="#1e2d45"
              sectionColor="#2b3f5e"
              position={[0, -1.6, 0]}
            />
            <OrbitControls enableDamping dampingFactor={0.08} />
          </Canvas>
        </div>
      </Card>
    </div>
  );
};
