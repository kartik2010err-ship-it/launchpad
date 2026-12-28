// Observatory: a sky of prior research. Each star is something already known;
// the cursor is a telescope lens that brightens what it passes over, and
// scrolling draws one constellation, seven stars, that is your project.

import * as THREE from "three";
import { scrollProgress, visibilityGate, type MountScene } from "../shared";

const STAR_VERTEX = /* glsl */ `
  attribute float aSize;
  attribute float aPhase;
  uniform float uTime;
  uniform vec2 uPointer;
  uniform float uPixelRatio;
  varying float vGlow;
  void main() {
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    vec4 clip = projectionMatrix * mv;
    vec2 ndc = clip.xy / clip.w;
    float lens = smoothstep(0.32, 0.0, distance(ndc, uPointer));
    float twinkle = 0.65 + 0.35 * sin(uTime * 1.3 + aPhase);
    vGlow = twinkle + lens * 1.6;
    gl_PointSize = aSize * uPixelRatio * (1.0 + lens * 1.8) * (85.0 / -mv.z);
    gl_Position = clip;
  }
`;
const STAR_FRAGMENT = /* glsl */ `
  uniform vec3 uColor;
  varying float vGlow;
  void main() {
    float d = length(gl_PointCoord - 0.5);
    float core = smoothstep(0.5, 0.0, d);
    gl_FragColor = vec4(uColor * vGlow, core * core * min(vGlow, 1.0));
  }
`;

export const mount: MountScene = (canvas, { lowPower }) => {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: true });
  const pixelRatio = Math.min(window.devicePixelRatio, lowPower ? 1.25 : 2);
  renderer.setPixelRatio(pixelRatio);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(55, 1, 0.1, 400);
  camera.position.set(0, 0, 40);

  // The field of known work.
  const count = lowPower ? 2500 : 7000;
  const positions = new Float32Array(count * 3);
  const sizes = new Float32Array(count);
  const phases = new Float32Array(count);
  for (let i = 0; i < count; i++) {
    const r = 30 + Math.random() * 120;
    const theta = Math.random() * Math.PI * 2;
    const phi = Math.acos(2 * Math.random() - 1);
    positions.set([r * Math.sin(phi) * Math.cos(theta), r * Math.sin(phi) * Math.sin(theta) * 0.6, r * Math.cos(phi) - 60], i * 3);
    sizes[i] = 0.6 + Math.random() ** 3 * 3.2;
    phases[i] = Math.random() * Math.PI * 2;
  }
  const field = new THREE.BufferGeometry();
  field.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  field.setAttribute("aSize", new THREE.BufferAttribute(sizes, 1));
  field.setAttribute("aPhase", new THREE.BufferAttribute(phases, 1));
  const uniforms = {
    uTime: { value: 0 },
    uPointer: { value: new THREE.Vector2(10, 10) },
    uPixelRatio: { value: pixelRatio },
    uColor: { value: new THREE.Color("#f4efe6") },
  };
  const starMaterial = new THREE.ShaderMaterial({
    vertexShader: STAR_VERTEX,
    fragmentShader: STAR_FRAGMENT,
    uniforms,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const sky = new THREE.Points(field, starMaterial);
  scene.add(sky);

  // The constellation: question, background, hypothesis, method, data,
  // analysis, poster. Drawn segment by segment as the page scrolls.
  const nodes = [
    [3, 9, 6], [7, 11, 4], [10, 7, 7], [14, 9, 5], [16, 3, 6], [12, -1, 7], [15, -6, 5],
  ].map(([x, y, z]) => new THREE.Vector3(x, y, z));
  const constellation = new THREE.Group();
  scene.add(constellation);
  const coral = new THREE.Color("#ff6b5b");
  const nodeGeometry = new THREE.SphereGeometry(0.32, 20, 20);
  const nodeMeshes = nodes.map((p) => {
    const m = new THREE.Mesh(nodeGeometry, new THREE.MeshBasicMaterial({ color: coral, transparent: true, opacity: 0 }));
    m.position.copy(p);
    constellation.add(m);
    return m;
  });
  const halo = new THREE.SpriteMaterial({
    map: (() => {
      const c = document.createElement("canvas");
      c.width = c.height = 64;
      const g = c.getContext("2d")!;
      const grad = g.createRadialGradient(32, 32, 0, 32, 32, 32);
      grad.addColorStop(0, "rgba(255,107,91,0.9)");
      grad.addColorStop(1, "rgba(255,107,91,0)");
      g.fillStyle = grad;
      g.fillRect(0, 0, 64, 64);
      return new THREE.CanvasTexture(c);
    })(),
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    opacity: 0,
  });
  const halos = nodes.map((p) => {
    const s = new THREE.Sprite(halo.clone());
    s.position.copy(p);
    s.scale.setScalar(3.2);
    constellation.add(s);
    return s;
  });
  const lineGeometry = new THREE.BufferGeometry().setFromPoints(nodes);
  const line = new THREE.Line(lineGeometry, new THREE.LineBasicMaterial({ color: coral, transparent: true, opacity: 0.85 }));
  lineGeometry.setDrawRange(0, 0);
  constellation.add(line);

  const pointer = new THREE.Vector2(10, 10);
  const onMove = (e: PointerEvent) => {
    const rect = canvas.getBoundingClientRect();
    pointer.set(((e.clientX - rect.left) / rect.width) * 2 - 1, -(((e.clientY - rect.top) / rect.height) * 2 - 1));
  };
  window.addEventListener("pointermove", onMove, { passive: true });

  const resize = () => {
    const { clientWidth: w, clientHeight: h } = canvas;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    // On a tall phone screen the open sky is above the headline, not beside it.
    const portrait = w / h < 0.8;
    constellation.position.set(portrait ? -6 : 8, portrait ? 10 : -4, 0);
    constellation.scale.setScalar(portrait ? 0.5 : 1);
  };
  const ro = new ResizeObserver(resize);
  ro.observe(canvas);
  resize();

  const gate = visibilityGate(canvas);
  const clock = new THREE.Clock();
  let drawn = 0;
  let frame = 0;
  const tick = () => {
    frame = requestAnimationFrame(tick);
    if (!gate.visible()) return;
    const t = clock.getElapsedTime();
    uniforms.uTime.value = t;
    uniforms.uPointer.value.lerp(pointer, 0.12);
    sky.rotation.y = t * 0.008;
    const progress = scrollProgress();
    camera.position.z = 40 - progress * 14;
    camera.position.x = Math.sin(t * 0.05) * 1.5;
    camera.lookAt(0, 1, 0);
    // A short intro draw, then the rest follows the scroll.
    // Three stars join up on arrival; scrolling draws the rest.
    const target = Math.min(nodes.length, Math.min(t / 1.5, 1) * 3 + progress * nodes.length * 1.4);
    drawn += (target - drawn) * 0.05;
    lineGeometry.setDrawRange(0, Math.max(0, Math.floor(drawn)));
    nodeMeshes.forEach((m, i) => {
      const on = Math.min(1, Math.max(0, drawn - i));
      (m.material as THREE.MeshBasicMaterial).opacity = on;
      halos[i].material.opacity = on * (0.6 + 0.4 * Math.sin(t * 2 + i));
    });
    renderer.render(scene, camera);
  };
  tick();

  return () => {
    cancelAnimationFrame(frame);
    window.removeEventListener("pointermove", onMove);
    ro.disconnect();
    gate.stop();
    renderer.dispose();
  };
};
