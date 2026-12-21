// Declaración mínima de lo que usa la escena del pin; se quita cuando three traiga sus tipos
declare module "three" {
  export const DoubleSide: 2;

  export class Vector3 {
    x: number;
    y: number;
    z: number;
    set(x: number, y: number, z: number): this;
  }

  export class Euler {
    x: number;
    y: number;
    z: number;
    set(x: number, y: number, z: number): this;
  }

  export class Object3D {
    position: Vector3;
    rotation: Euler;
    scale: Vector3;
    add(...objects: Object3D[]): this;
  }

  export class Scene extends Object3D {}
  export class Group extends Object3D {}

  export class AmbientLight extends Object3D {
    constructor(color: number, intensity: number);
  }

  export class DirectionalLight extends Object3D {
    constructor(color: number, intensity: number);
  }

  export class PerspectiveCamera extends Object3D {
    aspect: number;
    constructor(fov: number, aspect: number, near: number, far: number);
    lookAt(x: number, y: number, z: number): void;
    updateProjectionMatrix(): void;
  }

  export class BufferGeometry {
    dispose(): void;
  }

  export class SphereGeometry extends BufferGeometry {
    constructor(radius: number, widthSegments: number, heightSegments: number);
  }

  export class ConeGeometry extends BufferGeometry {
    constructor(radius: number, height: number, radialSegments: number);
  }

  export class RingGeometry extends BufferGeometry {
    constructor(innerRadius: number, outerRadius: number, thetaSegments: number);
  }

  export class Material {
    dispose(): void;
  }

  export class MeshStandardMaterial extends Material {
    constructor(parameters: {
      color: number;
      metalness?: number;
      roughness?: number;
      emissive?: number;
      emissiveIntensity?: number;
      side?: typeof DoubleSide;
      transparent?: boolean;
      opacity?: number;
    });
  }

  export class Mesh extends Object3D {
    constructor(geometry: BufferGeometry, material: Material);
  }

  export class WebGLRenderer {
    constructor(parameters: {
      canvas: HTMLCanvasElement;
      alpha: boolean;
      antialias: boolean;
      powerPreference: "default" | "high-performance" | "low-power";
      preserveDrawingBuffer: boolean;
    });
    setPixelRatio(ratio: number): void;
    setSize(width: number, height: number, updateStyle: boolean): void;
    render(scene: Scene, camera: PerspectiveCamera): void;
    setAnimationLoop(callback: ((time: number) => void) | null): void;
    dispose(): void;
    forceContextLoss(): void;
  }
}
