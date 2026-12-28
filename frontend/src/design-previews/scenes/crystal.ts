// Specimen: a cluster of glass crystal prisms. Refracts a studio-lit room,
// leans toward the cursor, and splits along its faces as the page scrolls.

import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { scrollProgress, visibilityGate, type MountScene } from "../shared";

function prism(radius: number, length: number): THREE.BufferGeometry {
  const body = new THREE.CylinderGeometry(radius, radius * 0.92, length, 6, 1);
  const tip = new THREE.ConeGeometry(radius, radius * 1.6, 6, 1);
  tip.translate(0, length / 2 + radius * 0.8, 0);
  const merged = mergeGeometries([body.toNonIndexed(), tip.toNonIndexed()])!;
  merged.computeVertexNormals();
  return merged;
}

export const mount: MountScene = (canvas, { lowPower }) => {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: !lowPower, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, lowPower ? 1.25 : 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

  const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 100);
  camera.position.set(0, 0.4, 9);

  const glass = new THREE.MeshPhysicalMaterial({
    color: new THREE.Color("#dfe4ff"),
    metalness: 0,
    roughness: 0.02,
    transmission: 1,
    thickness: 1.6,
    ior: 1.6,
    dispersion: lowPower ? 0 : 3.5,
    clearcoat: 1,
    clearcoatRoughness: 0.04,
    attenuationColor: new THREE.Color("#3a55ff"),
    attenuationDistance: 2.6,
    specularIntensity: 1,
  });

  // A specimen backdrop: a fine measuring grid with a cobalt scale bar and a
  // sun-yellow band. It is what the glass refracts, so the crystal reads as
  // glass rather than as coloured plastic.
  const backdrop = (() => {
    const c = document.createElement("canvas");
    c.width = 1024;
    c.height = 1280;
    const g = c.getContext("2d")!;
    g.fillStyle = "#f4f5f8";
    g.fillRect(0, 0, c.width, c.height);
    g.strokeStyle = "rgba(14,15,19,0.08)";
    g.lineWidth = 2;
    for (let x = 0; x <= c.width; x += 64) {
      g.beginPath();
      g.moveTo(x, 0);
      g.lineTo(x, c.height);
      g.stroke();
    }
    for (let y = 0; y <= c.height; y += 64) {
      g.beginPath();
      g.moveTo(0, y);
      g.lineTo(c.width, y);
      g.stroke();
    }
    g.fillStyle = "#ffd60a";
    g.fillRect(0, 760, c.width, 46);
    g.fillStyle = "#2340ff";
    g.fillRect(640, 180, 14, 760);
    for (let y = 180; y <= 940; y += 38) g.fillRect(620, y, y % 190 === 0 ? 54 : 34, 6);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    return tex;
  })();
  const wall = new THREE.Mesh(new THREE.PlaneGeometry(9, 11.25), new THREE.MeshBasicMaterial({ map: backdrop }));
  wall.position.set(0, 0.4, -3.2);
  scene.add(wall);

  // Seven prisms, one per milestone, fanned from a shared base.
  const cluster = new THREE.Group();
  const spec = [
    [0.55, 2.9, 0, 0],
    [0.42, 2.2, -0.38, 0.34],
    [0.38, 1.9, 0.42, -0.3],
    [0.33, 1.6, 0.2, 0.62],
    [0.3, 1.4, -0.6, -0.25],
    [0.27, 1.2, 0.7, 0.4],
    [0.24, 1.0, -0.25, -0.7],
  ];
  const shards: { mesh: THREE.Mesh; dir: THREE.Vector3 }[] = [];
  spec.forEach(([r, len, tiltX, tiltZ]) => {
    const mesh = new THREE.Mesh(prism(r, len), glass);
    mesh.rotation.set(tiltX, 0, tiltZ);
    mesh.position.y = len / 2 - 1.2;
    cluster.add(mesh);
    shards.push({ mesh, dir: new THREE.Vector3(tiltZ * -1.6, 0.35, tiltX * 1.6) });
  });
  cluster.position.y = -0.2;
  scene.add(cluster);

  // A soft contact shadow under the specimen.
  const shadowTex = (() => {
    const c = document.createElement("canvas");
    c.width = c.height = 128;
    const g = c.getContext("2d")!;
    const grad = g.createRadialGradient(64, 64, 4, 64, 64, 64);
    grad.addColorStop(0, "rgba(10,16,60,0.35)");
    grad.addColorStop(1, "rgba(10,16,60,0)");
    g.fillStyle = grad;
    g.fillRect(0, 0, 128, 128);
    return new THREE.CanvasTexture(c);
  })();
  const shadow = new THREE.Mesh(
    new THREE.PlaneGeometry(4.6, 4.6),
    new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false }),
  );
  shadow.rotation.x = -Math.PI / 2;
  shadow.position.y = -1.45;
  scene.add(shadow);

  const key = new THREE.DirectionalLight("#ffffff", 2.4);
  key.position.set(3, 5, 4);
  scene.add(key, new THREE.AmbientLight("#ffffff", 0.3));

  const pointer = new THREE.Vector2();
  const onMove = (e: PointerEvent) => {
    pointer.set((e.clientX / window.innerWidth) * 2 - 1, (e.clientY / window.innerHeight) * 2 - 1);
  };
  window.addEventListener("pointermove", onMove, { passive: true });

  const resize = () => {
    const { clientWidth: w, clientHeight: h } = canvas;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  };
  const ro = new ResizeObserver(resize);
  ro.observe(canvas);
  resize();

  const gate = visibilityGate(canvas);
  const clock = new THREE.Clock();
  let tiltX = 0;
  let tiltY = 0;
  let split = 0;
  let frame = 0;
  const tick = () => {
    frame = requestAnimationFrame(tick);
    if (!gate.visible()) return;
    const t = clock.getElapsedTime();
    tiltX += (pointer.y * 0.25 - tiltX) * 0.04;
    tiltY += (pointer.x * 0.5 - tiltY) * 0.04;
    cluster.rotation.x = tiltX;
    cluster.rotation.y = t * 0.12 + tiltY;
    const target = Math.min(1, scrollProgress() * 2.2);
    split += (target - split) * 0.06;
    shards.forEach(({ mesh, dir }, i) => {
      const base = spec[i][1] / 2 - 1.2;
      mesh.position.set(dir.x * split, base + dir.y * split, dir.z * split);
    });
    cluster.position.y = -0.2 + Math.sin(t * 0.8) * 0.06;
    renderer.render(scene, camera);
  };
  tick();

  return () => {
    cancelAnimationFrame(frame);
    window.removeEventListener("pointermove", onMove);
    ro.disconnect();
    gate.stop();
    pmrem.dispose();
    renderer.dispose();
  };
};
