// ./client/src/components/ModelViewer.jsx
import React, { Suspense } from 'react';
import { Canvas, useLoader } from '@react-three/fiber';
import { OrbitControls, Bounds, Html, Environment } from '@react-three/drei';
import { OBJLoader } from 'three/examples/jsm/loaders/OBJLoader.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
// import './ModelViewer.css';

function ObjModel({ url }) {
    const obj = useLoader(OBJLoader, url);
    return <primitive object={obj} />;
}

function GltfModel({ url }) {
    const gltf = useLoader(GLTFLoader, url);
    return <primitive object={gltf.scene} />;
}

function AnyModel({ url }) {
    const ext = (url.split('.').pop() || '').toLowerCase().split('?')[0];
    return ext === 'obj' ? <ObjModel url={url} /> : <GltfModel url={url} />;
}

export default function ModelViewer({ url, height = 420 }) {
    return (
        <div className="model-canvas" style={{ height }}>
            <Canvas camera={{ position: [0, 0, 6], fov: 50 }}>
                {/* Lighting */}
                <ambientLight intensity={0.5} />
                <directionalLight position={[10, 10, 10]} intensity={1} />
                <Environment preset="city" />

                {/* Lazy-load model */}
                <Suspense fallback={<Html center>Loading 3D…</Html>}>
                    {/* Bounds auto-centers and frames the model */}
                    <Bounds fit clip margin={0.3} observe>
                        <AnyModel url={url} />
                    </Bounds>
                </Suspense>

                <OrbitControls
                    enableDamping
                    dampingFactor={0.1}
                    rotateSpeed={0.7}
                    zoomSpeed={0.6}
                    panSpeed={1.2}
                    screenSpacePanning
                    minDistance={2}
                    maxDistance={12}
                    target={[0, 0, 0]}
                />
            </Canvas>
        </div>
    );
}
