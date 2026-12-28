// Poster: a toy molecule you build. Seven glossy atoms, one per milestone,
// spring into place as the page scrolls. Drag to spin it; click to jiggle.

import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { scrollProgress, visibilityGate, type MountScene } from "../shared";

const ATOMS: { at: [number, number, number]; size: number; color: string }[] = [
  { at: [0, 0, 0], size: 1.0, color: "#1e5bff" },
  { at: [1.9, 0.9, 0.2], size: 0.7, color: "#ffffff" },
  { at: [-1.8, 1.0, -0.4], size: 0.75, color: "#121212" },
  { at: [0.4, -1.9, 0.6], size: 0.65, color: "#ffffff" },
  { at: [-1.3, -1.4, 1.2], size: 0.55, color: "#1e5bff" },
  { at: [2.2, -1.2, -0.9], size: 0.6, color: "#121212" },
  { at: [-0.2, 2.1, 1.3], size: 0.5, color: "#1e5bff" },
];
const BONDS: [number, number][] = [[0, 1], [0, 2], [0, 3], [3, 4], [1, 5], [2, 6], [3, 5]];

/** Overshooting ease: the "pop" of each atom arriving. */
const springOut = (x: number) => {
  const c = 1.9;
  return x <= 0 ? 0 : x >= 1 ? 1 : 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2;
};

export const mount: MountScene = (canvas, { lowPower }) => {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, lowPower ? 1.5 : 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = !lowPower;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 100);
  camera.position.set(0, 0.6, 12.5);

  const molecule = new THREE.Group();
  scene.add(molecule);
  const sphere = new THREE.SphereGeometry(1, lowPower ? 32 : 64, lowPower ? 24 : 48);
  const atoms = ATOMS.map(({ at, size, color }) => {
    const mesh = new THREE.Mesh(
      sphere,
      new THREE.MeshPhysicalMaterial({ color, roughness: 0.22, clearcoat: 0.8, clearcoatRoughness: 0.12 }),
    );
    mesh.position.set(...at);
    mesh.userData.size = size;
    mesh.scale.setScalar(0.0001);
    mesh.castShadow = true;
    molecule.add(mesh);
    return mesh;
  });
  const bondMaterial = new THREE.MeshPhysicalMaterial({ color: "#121212", roughness: 0.35, clearcoat: 0.4 });
  const bonds = BONDS.map(([a, b]) => {
    const start = new THREE.Vector3(...ATOMS[a].at);
    const end = new THREE.Vector3(...ATOMS[b].at);
    const length = start.distanceTo(end);
    const mesh = new THREE.Mesh(new THREE.CylinderGeometry(0.13, 0.13, length, 16), bondMaterial);
    mesh.position.copy(start).add(end).multiplyScalar(0.5);
    mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), end.clone().sub(start).normalize());
    mesh.scale.set(1, 0.0001, 1);
    mesh.castShadow = true;
    molecule.add(mesh);
    return { mesh, needs: Math.max(a, b) };
  });

  const floor = new THREE.Mesh(new THREE.PlaneGeometry(30, 30), new THREE.ShadowMaterial({ opacity: 0.18 }));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -3.3;
  floor.receiveShadow = true;
  scene.add(floor);
  const sun = new THREE.DirectionalLight("#ffffff", 2.2);
  sun.position.set(4, 9, 6);
  sun.castShadow = !lowPower;
  sun.shadow.mapSize.set(1024, 1024);
  sun.shadow.radius = 6;
  scene.add(sun, new THREE.HemisphereLight("#fff6d6", "#3a3000", 0.6));

  // Drag to spin, with inertia; click to jiggle.
  let dragging = false;
  let last = { x: 0, y: 0 };
  let downAt = { x: 0, y: 0 };
  const spin = { x: 0, y: 0.004 };
  let jiggle = 0;
  const onDown = (e: PointerEvent) => {
    dragging = true;
    last = downAt = { x: e.clientX, y: e.clientY };
    canvas.setPointerCapture(e.pointerId);
  };
  const onMoveDrag = (e: PointerEvent) => {
    if (!dragging) return;
    spin.y = (e.clientX - last.x) * 0.006;
    spin.x = (e.clientY - last.y) * 0.004;
    last = { x: e.clientX, y: e.clientY };
  };
  const onUp = (e: PointerEvent) => {
    dragging = false;
    if (Math.hypot(e.clientX - downAt.x, e.clientY - downAt.y) < 5) jiggle = 1;
  };
  canvas.addEventListener("pointerdown", onDown);
  canvas.addEventListener("pointermove", onMoveDrag);
  canvas.addEventListener("pointerup", onUp);
  canvas.style.cursor = "grab";
  canvas.style.touchAction = "pan-y";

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
  const born = atoms.map(() => -1);
  let frame = 0;
  const tick = () => {
    frame = requestAnimationFrame(tick);
    if (!gate.visible()) return;
    const t = clock.getElapsedTime();
    // Three atoms to begin with; the rest arrive as you scroll.
    const shown = Math.min(atoms.length, 3 + Math.floor(scrollProgress() * 9));
    atoms.forEach((atom, i) => {
      if (i < shown && born[i] < 0) born[i] = t + i * 0.12 * (i < 3 ? 1 : 0);
      const age = born[i] < 0 ? 0 : Math.max(0, (t - born[i]) / 0.7);
      const wobble = 1 + jiggle * 0.12 * Math.sin(t * 28 + i);
      const grown = springOut(Math.min(age, 1));
      atom.visible = grown > 0.02;
      atom.scale.setScalar(Math.max(0.0001, grown * atom.userData.size * wobble));
    });
    bonds.forEach(({ mesh, needs }) => {
      const age = born[needs] < 0 ? 0 : Math.max(0, (t - born[needs] - 0.25) / 0.5);
      const grown = springOut(Math.min(age, 1));
      mesh.visible = grown > 0.02;
      mesh.scale.y = Math.max(0.0001, grown);
    });
    jiggle *= 0.93;
    if (!dragging) {
      spin.y += (0.004 - spin.y) * 0.02;
      spin.x *= 0.95;
    }
    molecule.rotation.y += spin.y;
    molecule.rotation.x = Math.max(-0.8, Math.min(0.8, molecule.rotation.x + spin.x));
    molecule.position.y = Math.sin(t * 1.1) * 0.12;
    renderer.render(scene, camera);
  };
  tick();

  return () => {
    cancelAnimationFrame(frame);
    canvas.removeEventListener("pointerdown", onDown);
    canvas.removeEventListener("pointermove", onMoveDrag);
    canvas.removeEventListener("pointerup", onUp);
    ro.disconnect();
    gate.stop();
    pmrem.dispose();
    renderer.dispose();
  };
};
