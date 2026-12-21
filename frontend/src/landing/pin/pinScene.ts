import {
  AmbientLight,
  ConeGeometry,
  DirectionalLight,
  Group,
  type BufferGeometry,
  type Material,
  Mesh,
  MeshStandardMaterial,
  PerspectiveCamera,
  Scene,
  SphereGeometry,
  WebGLRenderer,
} from "three";

import { FLOAT_RISE_PERCENT, pinRise } from "./pinFloat";

const AMBER = 0xffb547;
const MAX_PIXEL_RATIO = 1.5;
const CAMERA_FOV = 32;
// Alto visible de la escena a la profundidad de la cabeza del pin (a 7 de distancia de la cámara) y su proyección con la cámara inclinada
const VISIBLE_HEIGHT = 4.04;
const PITCH_COS = 0.979;
// El mismo recorrido que la imagen: un porcentaje de la altura del lienzo
const RISE_UNITS = ((FLOAT_RISE_PERCENT / 100) * VISIBLE_HEIGHT) / PITCH_COS;

type PinSceneOptions = {
  preserveDrawingBuffer: boolean;
  pixelRatio: number;
  onContextLost: () => void;
};

export type PinScene = {
  setDrawing: (drawing: boolean) => void;
  // Un fotograma en reposo, con el pin abajo: lo usa la página que exporta la imagen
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
  const camera = new PerspectiveCamera(CAMERA_FOV, 1, 0.1, 50);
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
  const pin = new Group();
  pin.add(head, tip);
  scene.add(pin);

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
  const animate = (time: number) => {
    if (lastTime !== null) elapsed += (time - lastTime) / 1000;
    lastTime = time;
    pin.position.y = pinRise(elapsed) * RISE_UNITS;
    renderer.render(scene, camera);
  };

  return {
    setDrawing(drawing) {
      lastTime = null;
      renderer.setAnimationLoop(drawing ? animate : null);
    },
    renderStill() {
      pin.position.y = 0;
      renderer.render(scene, camera);
    },
    dispose() {
      renderer.setAnimationLoop(null);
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
