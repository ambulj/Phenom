import React, { useEffect, useRef, useState, useCallback } from 'react';
import * as THREE from 'three';
import styles from './HoloSpatialCanvas.module.css';

export interface HoloCardDef {
  id: string;
  title: string;
  type: 'goal_dag' | 'spotlight' | 'widget' | 'media_sensory' | 'system_vitals' | 'memory_loom';
  position: [number, number, number];
  rotation: [number, number, number];
  color: number;
  description: string;
}

export interface HoloSpatialCanvasProps {
  activeWaypointId?: string;
  onWaypointChange?: (waypointId: string) => void;
  onCardSelect?: (cardId: string) => void;
  isHalted?: boolean;
  gamingModeActive?: boolean;
  sendMessage?: (msg: any) => void;
}

interface WaypointConfig {
  id: string;
  name: string;
  key: string;
  position: THREE.Vector3;
  target: THREE.Vector3;
}

const WAYPOINTS: WaypointConfig[] = [
  {
    id: 'sector_overview',
    name: 'Overview',
    key: '1',
    position: new THREE.Vector3(0, 6, 14),
    target: new THREE.Vector3(0, 0, 0),
  },
  {
    id: 'sector_goal_dag',
    name: 'Goal DAG',
    key: '2',
    position: new THREE.Vector3(0, 2, 7.5),
    target: new THREE.Vector3(0, 1.2, 0),
  },
  {
    id: 'sector_memory_loom',
    name: 'Memory Loom',
    key: '3',
    position: new THREE.Vector3(-7, 3, 5),
    target: new THREE.Vector3(-3.5, 0.8, 0),
  },
  {
    id: 'sector_media_sensory',
    name: 'Media Radar',
    key: '4',
    position: new THREE.Vector3(7, 3, 5),
    target: new THREE.Vector3(3.5, 0.8, 0),
  },
  {
    id: 'sector_system_vitals',
    name: 'System Vitals',
    key: '5',
    position: new THREE.Vector3(0, 9, 4),
    target: new THREE.Vector3(0, 2.5, 0),
  },
];

const CARDS_SEED: HoloCardDef[] = [
  {
    id: 'card_goal_dag',
    title: 'Autonomous Goal DAG',
    type: 'goal_dag',
    position: [0, 1.2, 0],
    rotation: [0, 0, 0],
    color: 0x00f0ff,
    description: 'Real-time ReAct subagent execution pipelines',
  },
  {
    id: 'card_memory_loom',
    title: 'Episodic Memory Loom',
    type: 'memory_loom',
    position: [-3.8, 0.8, 0],
    rotation: [0, 0.35, 0],
    color: 0xa855f7,
    description: 'High-dimensional semantic knowledge recall',
  },
  {
    id: 'card_media_sensory',
    title: 'Media & Sensory Radar',
    type: 'media_sensory',
    position: [3.8, 0.8, 0],
    rotation: [0, -0.35, 0],
    color: 0x2ed573,
    description: 'Visual gaze, audio spectrum, & webcam presence',
  },
  {
    id: 'card_system_vitals',
    title: 'System Vitals & GPU Governor',
    type: 'system_vitals',
    position: [0, 3.2, -1.5],
    rotation: [-0.25, 0, 0],
    color: 0xffa502,
    description: 'RTX CUDA VRAM headroom & hardware telemetry',
  },
];

export const HoloSpatialCanvas: React.FC<HoloSpatialCanvasProps> = ({
  activeWaypointId = 'sector_overview',
  onWaypointChange,
  onCardSelect,
  isHalted = false,
  gamingModeActive = false,
  sendMessage,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [currentWaypoint, setCurrentWaypoint] = useState<string>(activeWaypointId);
  const [fpsDisplay, setFpsDisplay] = useState<number>(60);
  const [gpuPowerState, setGpuPowerState] = useState<'60 FPS (ACTIVE)' | '15 FPS (ECO THROTTLE)' | 'PAUSED'>(
    '60 FPS (ACTIVE)'
  );

  // References to keep Three.js state across re-renders
  const sceneRef = useRef<THREE.Scene | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const cardMeshesRef = useRef<Map<string, THREE.Group>>(new Map());
  const hoveredCardIdRef = useRef<string | null>(null);

  // Camera targets for smooth interpolation
  const targetCamPosRef = useRef<THREE.Vector3>(new THREE.Vector3(0, 6, 14));
  const targetCamLookRef = useRef<THREE.Vector3>(new THREE.Vector3(0, 0, 0));
  const currentCamLookRef = useRef<THREE.Vector3>(new THREE.Vector3(0, 0, 0));

  // Interaction tracking for GPU throttling
  const lastInteractionTimeRef = useRef<number>(Date.now());
  const isOrbitingRef = useRef<boolean>(false);
  const isPanningRef = useRef<boolean>(false);
  const prevMousePosRef = useRef<{ x: number; y: number }>({ x: 0, y: 0 });

  // Spherical camera orbit angles
  const orbitStateRef = useRef<{ theta: number; phi: number; radius: number }>({
    theta: 0,
    phi: Math.PI / 3,
    radius: 15,
  });

  // Switch camera to designated waypoint
  const setWaypoint = useCallback(
    (wpId: string) => {
      const wp = WAYPOINTS.find((w) => w.id === wpId);
      if (!wp) return;
      setCurrentWaypoint(wpId);
      targetCamPosRef.current.copy(wp.position);
      targetCamLookRef.current.copy(wp.target);

      // Reset orbit spherical coordinates to match new position
      const offset = new THREE.Vector3().subVectors(wp.position, wp.target);
      orbitStateRef.current.radius = offset.length();
      orbitStateRef.current.phi = Math.acos(Math.max(-1, Math.min(1, offset.y / orbitStateRef.current.radius)));
      orbitStateRef.current.theta = Math.atan2(offset.x, offset.z);

      lastInteractionTimeRef.current = Date.now();
      if (onWaypointChange) onWaypointChange(wpId);

      if (sendMessage) {
        sendMessage({
          type: 'holo_workspace.waypoint_change',
          payload: { waypoint_id: wpId, name: wp.name },
        });
      }
    },
    [onWaypointChange, sendMessage]
  );

  // Global hotkeys (1-5) for waypoint jumping
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      const match = WAYPOINTS.find((w) => w.key === e.key);
      if (match && !e.ctrlKey && !e.altKey && !e.metaKey) {
        setWaypoint(match.id);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [setWaypoint]);

  // Main Three.js Scene Setup
  useEffect(() => {
    if (!containerRef.current) return;
    const container = containerRef.current;
    const width = container.clientWidth || window.innerWidth;
    const height = container.clientHeight || window.innerHeight;

    // 1. Scene & Camera
    const scene = new THREE.Scene();
    sceneRef.current = scene;
    scene.fog = new THREE.FogExp2(0x050811, 0.025);

    const camera = new THREE.PerspectiveCamera(55, width / height, 0.1, 100);
    camera.position.set(0, 6, 14);
    cameraRef.current = camera;

    // 2. WebGL Renderer
    const renderer = new THREE.WebGLRenderer({
      antialias: true,
      alpha: true,
      powerPreference: 'high-performance',
    });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    rendererRef.current = renderer;
    container.appendChild(renderer.domElement);

    // 3. Ambient & Cyber Directional Lighting
    const ambientLight = new THREE.AmbientLight(0x0a1525, 2.0);
    scene.add(ambientLight);

    const cyanLight = new THREE.PointLight(0x00f0ff, 3.5, 40);
    cyanLight.position.set(0, 5, 5);
    scene.add(cyanLight);

    const purpleLight = new THREE.PointLight(0xa855f7, 2.5, 30);
    purpleLight.position.set(-8, 3, -2);
    scene.add(purpleLight);

    // 4. Central Holographic Particle Orb
    const orbParticleCount = 2400;
    const orbGeometry = new THREE.BufferGeometry();
    const orbPositions = new Float32Array(orbParticleCount * 3);
    const orbColors = new Float32Array(orbParticleCount * 3);

    for (let i = 0; i < orbParticleCount; i++) {
      const phi = Math.acos(2 * Math.random() - 1);
      const theta = 2 * Math.PI * Math.random();
      const r = 1.35 + 0.15 * Math.sin(theta * 3);

      const x = r * Math.sin(phi) * Math.cos(theta);
      const y = r * Math.sin(phi) * Math.sin(theta);
      const z = r * Math.cos(phi);

      orbPositions[i * 3] = x;
      orbPositions[i * 3 + 1] = y;
      orbPositions[i * 3 + 2] = z;

      // Electric cyan / neon teal gradient
      orbColors[i * 3] = 0.0;
      orbColors[i * 3 + 1] = 0.94;
      orbColors[i * 3 + 2] = 1.0;
    }

    orbGeometry.setAttribute('position', new THREE.BufferAttribute(orbPositions, 3));
    orbGeometry.setAttribute('color', new THREE.BufferAttribute(orbColors, 3));

    const orbMaterial = new THREE.PointsMaterial({
      size: 0.045,
      vertexColors: true,
      transparent: true,
      opacity: 0.85,
      blending: THREE.AdditiveBlending,
    });

    const orbPoints = new THREE.Points(orbGeometry, orbMaterial);
    scene.add(orbPoints);

    // 5. Starfield / Spatial Grid Particles
    const starsCount = 1200;
    const starsGeo = new THREE.BufferGeometry();
    const starsPos = new Float32Array(starsCount * 3);
    for (let i = 0; i < starsCount; i++) {
      starsPos[i * 3] = (Math.random() - 0.5) * 50;
      starsPos[i * 3 + 1] = (Math.random() - 0.5) * 40;
      starsPos[i * 3 + 2] = (Math.random() - 0.5) * 50;
    }
    starsGeo.setAttribute('position', new THREE.BufferAttribute(starsPos, 3));
    const starsMat = new THREE.PointsMaterial({
      size: 0.03,
      color: 0x80deea,
      transparent: true,
      opacity: 0.35,
    });
    const starsPoints = new THREE.Points(starsGeo, starsMat);
    scene.add(starsPoints);

    // 6. Holographic 3D Cards Creation
    cardMeshesRef.current.clear();
    CARDS_SEED.forEach((cardDef) => {
      const cardGroup = new THREE.Group();
      cardGroup.position.set(...cardDef.position);
      cardGroup.rotation.set(...cardDef.rotation);
      cardGroup.userData = { id: cardDef.id, baseRotation: [...cardDef.rotation] };

      // Card Backing Plate
      const cardGeo = new THREE.PlaneGeometry(2.4, 1.4);
      const cardMat = new THREE.MeshBasicMaterial({
        color: 0x0a101f,
        transparent: true,
        opacity: 0.75,
        side: THREE.DoubleSide,
      });
      const cardMesh = new THREE.Mesh(cardGeo, cardMat);
      cardGroup.add(cardMesh);

      // Glowing Wireframe Border
      const wireframeGeo = new THREE.EdgesGeometry(cardGeo);
      const wireframeMat = new THREE.LineBasicMaterial({
        color: cardDef.color,
        transparent: true,
        opacity: 0.65,
      });
      const wireframe = new THREE.LineSegments(wireframeGeo, wireframeMat);
      cardGroup.add(wireframe);

      // Card Label Canvas Texture
      const canvas = document.createElement('canvas');
      canvas.width = 512;
      canvas.height = 256;
      const ctx = canvas.getContext('2d');
      if (ctx) {
        ctx.fillStyle = 'rgba(10, 16, 31, 0.9)';
        ctx.fillRect(0, 0, 512, 256);

        ctx.strokeStyle = '#00f0ff';
        ctx.lineWidth = 4;
        ctx.strokeRect(8, 8, 496, 240);

        ctx.fillStyle = '#00f0ff';
        ctx.font = 'bold 28px "Segoe UI", sans-serif';
        ctx.fillText(cardDef.title.toUpperCase(), 24, 60);

        ctx.fillStyle = '#b2ebf2';
        ctx.font = '18px "Segoe UI", sans-serif';
        ctx.fillText(cardDef.description, 24, 110);

        ctx.fillStyle = '#2ed573';
        ctx.font = 'bold 16px monospace';
        ctx.fillText(`STATUS: ACTIVE [${cardDef.type.toUpperCase()}]`, 24, 210);
      }

      const texture = new THREE.CanvasTexture(canvas);
      const labelMat = new THREE.MeshBasicMaterial({
        map: texture,
        transparent: true,
        opacity: 0.95,
      });
      const labelMesh = new THREE.Mesh(cardGeo, labelMat);
      labelMesh.position.z = 0.01;
      cardGroup.add(labelMesh);

      scene.add(cardGroup);
      cardMeshesRef.current.set(cardDef.id, cardGroup);
    });

    // 7. Raycaster for Mouse Hover & Selection
    const raycaster = new THREE.Raycaster();
    const mouse = new THREE.Vector2();

    const handlePointerMove = (e: MouseEvent) => {
      lastInteractionTimeRef.current = Date.now();
      const rect = renderer.domElement.getBoundingClientRect();
      mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

      // Mouse Drag Orbit
      if (isOrbitingRef.current) {
        const dx = e.clientX - prevMousePosRef.current.x;
        const dy = e.clientY - prevMousePosRef.current.y;
        orbitStateRef.current.theta -= dx * 0.005;
        orbitStateRef.current.phi = Math.max(0.1, Math.min(Math.PI - 0.1, orbitStateRef.current.phi - dy * 0.005));

        targetCamPosRef.current.x =
          targetCamLookRef.current.x +
          orbitStateRef.current.radius * Math.sin(orbitStateRef.current.phi) * Math.sin(orbitStateRef.current.theta);
        targetCamPosRef.current.y =
          targetCamLookRef.current.y + orbitStateRef.current.radius * Math.cos(orbitStateRef.current.phi);
        targetCamPosRef.current.z =
          targetCamLookRef.current.z +
          orbitStateRef.current.radius * Math.sin(orbitStateRef.current.phi) * Math.cos(orbitStateRef.current.theta);

        prevMousePosRef.current = { x: e.clientX, y: e.clientY };
        return;
      }

      // Middle-Click Pan
      if (isPanningRef.current) {
        const dx = (e.clientX - prevMousePosRef.current.x) * 0.01;
        const dy = (e.clientY - prevMousePosRef.current.y) * 0.01;
        targetCamPosRef.current.x -= dx;
        targetCamPosRef.current.y += dy;
        targetCamLookRef.current.x -= dx;
        targetCamLookRef.current.y += dy;
        prevMousePosRef.current = { x: e.clientX, y: e.clientY };
        return;
      }

      // Card Hover Intersection Check
      raycaster.setFromCamera(mouse, camera);
      const meshesToTest: THREE.Object3D[] = [];
      cardMeshesRef.current.forEach((group) => {
        group.children.forEach((c) => meshesToTest.push(c));
      });

      const intersects = raycaster.intersectObjects(meshesToTest, false);
      if (intersects.length > 0) {
        const hitGroup = intersects[0].object.parent;
        if (hitGroup && hitGroup.userData?.id) {
          hoveredCardIdRef.current = hitGroup.userData.id;
          renderer.domElement.style.cursor = 'pointer';
        }
      } else {
        hoveredCardIdRef.current = null;
        renderer.domElement.style.cursor = 'grab';
      }
    };

    const handlePointerDown = (e: MouseEvent) => {
      lastInteractionTimeRef.current = Date.now();
      prevMousePosRef.current = { x: e.clientX, y: e.clientY };

      if (e.button === 0) {
        // Left click: if clicked on a card, select it; otherwise start orbit
        if (hoveredCardIdRef.current) {
          const cardId = hoveredCardIdRef.current;
          if (onCardSelect) onCardSelect(cardId);
          if (sendMessage) {
            sendMessage({
              type: 'holo_workspace.card_select',
              payload: { card_id: cardId },
            });
          }
        } else {
          isOrbitingRef.current = true;
          renderer.domElement.style.cursor = 'grabbing';
        }
      } else if (e.button === 1) {
        // Middle click: start pan
        isPanningRef.current = true;
      }
    };

    const handlePointerUp = () => {
      isOrbitingRef.current = false;
      isPanningRef.current = false;
      renderer.domElement.style.cursor = hoveredCardIdRef.current ? 'pointer' : 'grab';
    };

    const handleWheel = (e: WheelEvent) => {
      e.preventDefault();
      lastInteractionTimeRef.current = Date.now();
      orbitStateRef.current.radius = Math.max(4.0, Math.min(25.0, orbitStateRef.current.radius + e.deltaY * 0.01));

      targetCamPosRef.current.x =
        targetCamLookRef.current.x +
        orbitStateRef.current.radius * Math.sin(orbitStateRef.current.phi) * Math.sin(orbitStateRef.current.theta);
      targetCamPosRef.current.y =
        targetCamLookRef.current.y + orbitStateRef.current.radius * Math.cos(orbitStateRef.current.phi);
      targetCamPosRef.current.z =
        targetCamLookRef.current.z +
        orbitStateRef.current.radius * Math.sin(orbitStateRef.current.phi) * Math.cos(orbitStateRef.current.theta);
    };

    const domElement = renderer.domElement;
    domElement.addEventListener('mousemove', handlePointerMove);
    domElement.addEventListener('mousedown', handlePointerDown);
    window.addEventListener('mouseup', handlePointerUp);
    domElement.addEventListener('wheel', handleWheel, { passive: false });

    // 8. Animation & Render Loop with Adaptive GPU Throttling
    let animationFrameId: number;
    let lastRenderTime = performance.now();
    let frameCount = 0;
    let fpsTimer = performance.now();

    const animate = () => {
      animationFrameId = requestAnimationFrame(animate);

      if (isHalted) {
        setGpuPowerState('PAUSED');
        return;
      }

      const now = performance.now();
      const elapsedSinceInteraction = Date.now() - lastInteractionTimeRef.current;
      const isIdle = elapsedSinceInteraction > 8000;

      // Dynamic Frame Rate Throttle: 15fps when idle or gaming mode active
      const targetInterval = isIdle || gamingModeActive ? 1000 / 15 : 1000 / 60;
      if (now - lastRenderTime < targetInterval) {
        return;
      }
      lastRenderTime = now;

      // Update Power State Telemetry
      if (gamingModeActive || isIdle) {
        setGpuPowerState('15 FPS (ECO THROTTLE)');
      } else {
        setGpuPowerState('60 FPS (ACTIVE)');
      }

      // Smooth camera interpolation towards target
      camera.position.lerp(targetCamPosRef.current, 0.08);
      currentCamLookRef.current.lerp(targetCamLookRef.current, 0.08);
      camera.lookAt(currentCamLookRef.current);

      // Central Particle Orb gentle rotation
      orbPoints.rotation.y += 0.005;
      orbPoints.rotation.x = Math.sin(now * 0.001) * 0.1;

      // Smart Billboarding: hovered card faces camera and raises along Z
      cardMeshesRef.current.forEach((cardGroup, id) => {
        if (hoveredCardIdRef.current === id) {
          // Smoothly look at camera
          cardGroup.lookAt(camera.position);
          cardGroup.scale.lerp(new THREE.Vector3(1.08, 1.08, 1.08), 0.15);
        } else {
          // Revert to original rotation and scale
          const baseRot = cardGroup.userData.baseRotation || [0, 0, 0];
          cardGroup.rotation.x = THREE.MathUtils.lerp(cardGroup.rotation.x, baseRot[0], 0.1);
          cardGroup.rotation.y = THREE.MathUtils.lerp(cardGroup.rotation.y, baseRot[1], 0.1);
          cardGroup.rotation.z = THREE.MathUtils.lerp(cardGroup.rotation.z, baseRot[2], 0.1);
          cardGroup.scale.lerp(new THREE.Vector3(1.0, 1.0, 1.0), 0.1);
        }
      });

      renderer.render(scene, camera);

      // FPS Counter
      frameCount++;
      if (now - fpsTimer >= 1000) {
        setFpsDisplay(frameCount);
        frameCount = 0;
        fpsTimer = now;
      }
    };

    animate();

    // 9. Resize Handling
    const handleResize = () => {
      if (!container) return;
      const w = container.clientWidth || window.innerWidth;
      const h = container.clientHeight || window.innerHeight;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    window.addEventListener('resize', handleResize);

    // Cleanup
    return () => {
      cancelAnimationFrame(animationFrameId);
      window.removeEventListener('resize', handleResize);
      domElement.removeEventListener('mousemove', handlePointerMove);
      domElement.removeEventListener('mousedown', handlePointerDown);
      window.removeEventListener('mouseup', handlePointerUp);
      domElement.removeEventListener('wheel', handleWheel);

      if (renderer.domElement.parentNode) {
        renderer.domElement.parentNode.removeChild(renderer.domElement);
      }
      renderer.dispose();
    };
  }, [isHalted, gamingModeActive, onCardSelect, sendMessage]);

  return (
    <div ref={containerRef} className={styles.holoContainer}>
      {/* Top Glassmorphic Waypoint Controls Bar */}
      <div className={styles.topOverlayBar}>
        <div className={styles.titleTag}>
          <span>3D HOLO-WORKSPACE</span>
        </div>
        {WAYPOINTS.map((wp) => (
          <button
            key={wp.id}
            className={`${styles.waypointBtn} ${currentWaypoint === wp.id ? styles.waypointBtnActive : ''}`}
            onClick={() => setWaypoint(wp.id)}
          >
            <span className={styles.keyHint}>[{wp.key}]</span>
            <span>{wp.name}</span>
          </button>
        ))}
      </div>

      {/* Floating Status Telemetry Badge */}
      <div className={styles.telemetryBadge}>
        <div className={styles.telemetryRow}>
          <span className={styles.telemetryLabel}>GPU Frame Rate</span>
          <span className={styles.telemetryValue}>{fpsDisplay} FPS</span>
        </div>
        <div className={styles.telemetryRow}>
          <span className={styles.telemetryLabel}>Power State</span>
          <span
            className={
              gpuPowerState.includes('ACTIVE') ? styles.telemetryPillGreen : styles.telemetryPillAmber
            }
          >
            {gpuPowerState}
          </span>
        </div>
        <div className={styles.telemetryRow}>
          <span className={styles.telemetryLabel}>Sector View</span>
          <span className={styles.telemetryValue}>{currentWaypoint.replace('sector_', '').toUpperCase()}</span>
        </div>
      </div>

      {/* Navigation Help Pill */}
      <div className={styles.navHelpBadge}>
        <span>Left-Click Drag: Orbit</span>
        <span>|</span>
        <span>Middle-Click Drag: Pan</span>
        <span>|</span>
        <span>Wheel: Zoom</span>
        <span>|</span>
        <span>Keys [1-5]: Waypoints</span>
      </div>
    </div>
  );
};
