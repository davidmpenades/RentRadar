import {
  AmbientLight,
  ConeGeometry,
  DirectionalLight,
  DoubleSide,
  Group,
  type BufferGeometry,
  type Material,
  Mesh,
  MeshStandardMaterial,
  PerspectiveCamera,
  RingGeometry,
  Scene,
  SphereGeometry,
  WebGLRenderer,
} from "three";

import { pinTilt } from "./pinTilt";

const AMBER = 0xffb547;
const MAX_PIXEL_RATIO = 1.5;
// Con qué rapidez alcanza la inclinación la posición del puntero (por segundo)
const POINTER_FOLLOW_RATE = 6;
const PULSE_AMPLITUDE = 0.05;
const PULSE_RADIANS_PER_SECOND = 1.6;
const PULSE_PHASE_STEP = 0.9;
const RING_WIDTH = 0.035;
const RINGS = [
  { radius: 1.3, opacity: 0.8 },
  { radius: 2.0, opacity: 0.6 },
  { radius: 2.7, opacity: 0.4 },
];

type PinSceneOptions = {
  preserveDrawingBuffer: boolean;
  pixelRatio: number;
  onContextLost: () => void;
};

export type PinScene = {
  setDrawing: (drawing: boolean) => void;
  // Un fotograma en reposo, sin inclinar y con los anillos sin latir: lo usa la página que exporta la imagen
  renderStill: () => void;
  dispose: () => void;
};

export function mountPinScene(
  canvas: HTMLCanvasElement,
  { preserveDrawingBuffer, pixelRatio, onContextLost }: PinSceneOptions,
): PinScene {
  const renderer = new WebGLRenderer({
    canvas,
    alpha: true,
    antialias: true,
    powerPreference: "low-power",
    preserveDrawingBuffer,
  });
  renderer.setPixelRatio(Math.min(pixelRatio, MAX_PIXEL_RATIO));

  const scene = new Scene();
  const camera = new PerspectiveCamera(32, 1, 0.1, 50);
  camera.position.set(0, 2.1, 7.2);
  camera.lookAt(0, 0.6, 0);
  scene.add(new AmbientLight(0xffffff, 1.1));
  const key = new DirectionalLight(0xffe2b0, 3.2);
  key.position.set(3, 5, 4);
  scene.add(key);

  const geometries: BufferGeometry[] = [];
  const materials: Material[] = [];

  const amber = new MeshStandardMaterial({ color: AMBER, metalness: 0.25, roughness: 0.35 });
  materials.push(amber);
  const headGeometry = new SphereGeometry(0.62, 48, 32);
  const tipGeometry = new ConeGeometry(0.5, 1.15, 40);
  geometries.push(headGeometry, tipGeometry);
  const head = new Mesh(headGeometry, amber);
  head.position.y = 1.55;
  const tip = new Mesh(tipGeometry, amber);
  tip.rotation.x = Math.PI;
  tip.position.y = 0.72;
  // El origen del grupo está en la punta: el pin se inclina apoyado en el suelo
  const pin = new Group();
  pin.add(head, tip);
  scene.add(pin);

  const rings = RINGS.map(({ radius, opacity }) => {
    const geometry = new RingGeometry(radius - RING_WIDTH, radius, 96);
    const material = new MeshStandardMaterial({
      color: AMBER,
      emissive: AMBER,
      emissiveIntensity: 0.6,
      side: DoubleSide,
      transparent: true,
      opacity,
    });
    geometries.push(geometry);
    materials.push(material);
    const ring = new Mesh(geometry, material);
    ring.rotation.x = -Math.PI / 2;
    ring.position.y = 0.02;
    scene.add(ring);
    return ring;
  });

  let pointerClient: { x: number; y: number } | null = null;
  const onPointerMove = (event: PointerEvent) => {
    pointerClient = { x: event.clientX, y: event.clientY };
  };
  window.addEventListener("pointermove", onPointerMove, { passive: true });

  let contextLost = false;
  const onLost = (event: Event) => {
    event.preventDefault();
    contextLost = true;
    onContextLost();
  };
  canvas.addEventListener("webglcontextlost", onLost);

  // Cambiar el tamaño vacía el lienzo: se vuelve a pintar con la pose actual
  const resize = () => {
    const { clientWidth, clientHeight } = canvas;
    if (clientWidth === 0 || clientHeight === 0) return;
    renderer.setSize(clientWidth, clientHeight, false);
    camera.aspect = clientWidth / clientHeight;
    camera.updateProjectionMatrix();
    renderer.render(scene, camera);
  };
  const resizeObserver = new ResizeObserver(resize);
  resizeObserver.observe(canvas);
  resize();

  // El reloj avanza solo mientras se dibuja: al reanudar el pin sigue donde estaba
  let elapsed = 0;
  let lastTime: number | null = null;
  const followed = { x: 0, y: 0 };
  const animate = (time: number) => {
    const step = lastTime === null ? 0 : (time - lastTime) / 1000;
    elapsed += step;
    lastTime = time;
    // El puntero se mide contra el lienzo, para que moverlo cerca del pin se note
    const rect = canvas.getBoundingClientRect();
    const target = pointerClient
      ? {
          x: (pointerClient.x - (rect.left + rect.width / 2)) / rect.width,
          y: (pointerClient.y - (rect.top + rect.height / 2)) / rect.height,
        }
      : { x: 0, y: 0 };
    const ease = 1 - Math.exp(-POINTER_FOLLOW_RATE * step);
    followed.x += (target.x - followed.x) * ease;
    followed.y += (target.y - followed.y) * ease;
    const tilt = pinTilt(elapsed, followed);
    pin.rotation.set(tilt.x, 0, tilt.z);
    rings.forEach((ring, index) => {
      const scale = 1 + PULSE_AMPLITUDE * Math.sin(elapsed * PULSE_RADIANS_PER_SECOND - index * PULSE_PHASE_STEP);
      ring.scale.set(scale, scale, scale);
    });
    renderer.render(scene, camera);
  };

  return {
    setDrawing(drawing) {
      lastTime = null;
      renderer.setAnimationLoop(drawing ? animate : null);
    },
    renderStill() {
      pin.rotation.set(0, 0, 0);
      rings.forEach((ring) => ring.scale.set(1, 1, 1));
      renderer.render(scene, camera);
    },
    dispose() {
      renderer.setAnimationLoop(null);
      window.removeEventListener("pointermove", onPointerMove);
      canvas.removeEventListener("webglcontextlost", onLost);
      resizeObserver.disconnect();
      geometries.forEach((geometry) => geometry.dispose());
      materials.forEach((material) => material.dispose());
      renderer.dispose();
      // Con el contexto ya perdido la extensión no existe y three avisa en la consola
      if (!contextLost) renderer.forceContextLoss();
    },
  };
}
