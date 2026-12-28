// The Research Coach molecule. Seven atoms, one per milestone, bonded in the
// order a project is built. Used three ways:
//   hero       the landing page: every atom solid, assembles on load
//   progress   inside the app: finished milestones solid, the rest unbuilt
//   celebrate  the full-yellow moment when a milestone is finished
//
// Every atom sits on a spring, so the molecule reacts physically: the cursor
// pushes atoms aside, a light follows the cursor, dragging spins it with
// inertia, clicking sends a shockwave, and scrolling spins and loosens it.

import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { visibilityGate } from "../shared";

export type Variant = "hero" | "progress" | "celebrate";
export type Theme = "light" | "dark";

export interface MoleculeOptions {
  lowPower: boolean;
  variant: Variant;
  theme: Theme;
  /** Which milestones are finished (progress and celebrate). */
  done?: boolean[];
  /** The milestone to work on next; it gets a pulsing ring. */
  next?: number | null;
  /** Hovered atom, with its position in canvas pixels. */
  onHover?: (index: number | null, x: number, y: number) => void;
  onPick?: (index: number) => void;
}

export interface MoleculeHandle {
  update(options: Partial<Pick<MoleculeOptions, "done" | "next" | "theme">>): void;
  /** Finish a milestone with a pop, a shockwave and confetti. */
  celebrate(index: number): void;
  dispose(): void;
}

// Positions follow the build order: question, background, hypothesis,
// method, data, analysis, poster.
// A ring: the last milestone bonds back to the first. A round molecule
// fills its frame from every angle, where a long one would look small.
const SPREAD = 1.25;
const LAYOUT: { at: [number, number, number]; size: number }[] = [
  { at: [-1.7, 1.2, 0.5], size: 0.95 },
  { at: [-0.2, 2.0, -0.6], size: 0.72 },
  { at: [1.4, 1.1, 0.6], size: 0.84 },
  { at: [0.0, 0.0, 1.5], size: 0.76 },
  { at: [1.6, -0.9, -0.4], size: 0.88 },
  { at: [-0.1, -1.9, -0.3], size: 0.74 },
  { at: [-1.7, -0.9, -0.8], size: 0.9 },
].map((a) => ({ at: a.at.map((v) => v * SPREAD) as [number, number, number], size: a.size }));
const BONDS: [number, number][] = [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 0], [0, 3]];
/** How far an atom may stray from its place: cursor, shockwave or scroll. */
const MAX_STRAY = 0.55;

const COLOURS = {
  yellow: "#ffd23f",
  blue: "#1e5bff",
  ink: "#151515",
  white: "#f6f6f1",
};

/** Solid atom colours. The landing page is yellow, so it has no yellow atoms. */
function palette(variant: Variant, theme: Theme): string[] {
  if (variant !== "progress") {
    return [COLOURS.blue, COLOURS.white, COLOURS.ink, COLOURS.white, COLOURS.blue, COLOURS.ink, COLOURS.blue];
  }
  const third = theme === "dark" ? COLOURS.white : COLOURS.ink;
  return [COLOURS.yellow, COLOURS.blue, third, COLOURS.yellow, COLOURS.blue, third, COLOURS.yellow];
}

function atomMaterial(): THREE.MeshPhysicalMaterial {
  return new THREE.MeshPhysicalMaterial({
    roughness: 0.22,
    metalness: 0,
    clearcoat: 1,
    clearcoatRoughness: 0.06,
    sheen: 0.35,
    sheenRoughness: 0.5,
    sheenColor: new THREE.Color("#ffffff"),
    iridescenceIOR: 1.4,
  });
}

function paint(material: THREE.MeshPhysicalMaterial, colour: string) {
  material.color.set(colour);
  const dark = colour === COLOURS.ink;
  material.roughness = dark ? 0.14 : 0.24;
  material.sheen = dark ? 0 : 0.35;
  material.iridescence = colour === COLOURS.white ? 0.35 : 0;
}

const springOut = (x: number) => {
  const c = 1.7;
  return x <= 0 ? 0 : x >= 1 ? 1 : 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2;
};

export function mount(canvas: HTMLCanvasElement, options: MoleculeOptions): MoleculeHandle {
  const { lowPower, variant } = options;
  let theme = options.theme;
  let done = (options.done ?? LAYOUT.map(() => true)).slice();
  let next = options.next ?? null;

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, lowPower ? 1.5 : 2));
  // Neutral tone mapping keeps the brand yellow and blue true; ACES would
  // wash them toward cream and sky blue.
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 1.0;

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envTexture = pmrem.fromScene(new RoomEnvironment(), 0.03).texture;
  scene.environment = envTexture;
  scene.environmentIntensity = 0.9;

  const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 200);
  const clock = new THREE.Clock();

  // ---- Lights: an overhead key, a cool rim from behind, and a warm light
  // that follows the cursor so highlights slide across the atoms.
  const key = new THREE.DirectionalLight("#ffffff", 2.4);
  key.position.set(-2, 9, 5);
  const rim = new THREE.DirectionalLight("#dfe8ff", 2.2);
  rim.position.set(3, 4, -7);
  const fill = new THREE.HemisphereLight("#fff7da", "#6b5a12", 0.5);
  const cursorLight = new THREE.PointLight("#fff3d1", 0, 14, 1.6);
  scene.add(key, rim, fill, cursorLight);

  // ---- The molecule.
  const molecule = new THREE.Group();
  const spin = new THREE.Group();
  spin.add(molecule);
  scene.add(spin);

  const centre = new THREE.Vector3();
  LAYOUT.forEach((a) => centre.add(new THREE.Vector3(...a.at)));
  centre.divideScalar(LAYOUT.length);
  const rest = LAYOUT.map((a) => new THREE.Vector3(...a.at).sub(centre));
  const radius = Math.max(...rest.map((p, i) => p.length() + LAYOUT[i].size));

  const sphere = new THREE.SphereGeometry(1, lowPower ? 40 : 72, lowPower ? 28 : 54);
  const unbuiltShell = new THREE.IcosahedronGeometry(1, 2);
  const ghostMaterial = new THREE.MeshPhysicalMaterial({
    color: "#151515",
    transparent: true,
    opacity: 0.08,
    roughness: 0.2,
    clearcoat: 1,
    depthWrite: false,
  });
  const wireMaterial = new THREE.MeshBasicMaterial({ color: "#151515", wireframe: true, transparent: true, opacity: 0.32 });

  interface Atom {
    solid: THREE.Mesh<THREE.SphereGeometry, THREE.MeshPhysicalMaterial>;
    ghost: THREE.Mesh;
    wire: THREE.Mesh;
    pos: THREE.Vector3;
    vel: THREE.Vector3;
    born: number;
    popAt: number;
    hover: number;
  }
  const atoms: Atom[] = LAYOUT.map((_, i) => {
    const solid = new THREE.Mesh(sphere, atomMaterial());
    solid.userData.index = i;
    const ghost = new THREE.Mesh(sphere, ghostMaterial);
    ghost.userData.index = i;
    const wire = new THREE.Mesh(unbuiltShell, wireMaterial);
    molecule.add(solid, ghost, wire);
    // The landing page assembles from scattered atoms; the app starts settled.
    const start = variant === "hero" ? rest[i].clone().multiplyScalar(2.6).add(new THREE.Vector3(0, 0, -4)) : rest[i].clone();
    return { solid, ghost, wire, pos: start, vel: new THREE.Vector3(), born: variant === "hero" ? 0.25 + i * 0.11 : 0, popAt: -10, hover: 0 };
  });

  const bondGeometry = new THREE.CylinderGeometry(1, 1, 1, 20, 1, true);
  const bondSolid = new THREE.MeshPhysicalMaterial({ color: "#151515", roughness: 0.3, clearcoat: 0.8, clearcoatRoughness: 0.1 });
  const bondGhost = new THREE.MeshBasicMaterial({ color: "#151515", transparent: true, opacity: 0.18, depthWrite: false });
  const bonds = BONDS.map(([a, b]) => {
    const mesh = new THREE.Mesh<THREE.BufferGeometry, THREE.Material>(bondGeometry, bondSolid);
    molecule.add(mesh);
    return { mesh, a, b };
  });

  // The ring that marks the next milestone: a flat yellow band with an ink
  // border, always facing the viewer, so it reads on light and dark alike.
  const ring = new THREE.Mesh(
    new THREE.RingGeometry(0.93, 1.07, 96),
    new THREE.MeshBasicMaterial({ color: COLOURS.yellow, toneMapped: false, side: THREE.DoubleSide }),
  );
  ring.position.z = 0.01;
  const ringOutline = new THREE.Mesh(
    new THREE.RingGeometry(0.89, 1.11, 96),
    new THREE.MeshBasicMaterial({ color: "#151515", toneMapped: false, side: THREE.DoubleSide }),
  );
  const ringGroup = new THREE.Group();
  ringGroup.add(ringOutline, ring);
  scene.add(ringGroup);

  // Confetti for celebrations: one instanced mesh with simple gravity.
  const CONFETTI = lowPower ? 60 : 140;
  const confetti = new THREE.InstancedMesh(
    new THREE.BoxGeometry(0.14, 0.05, 0.09),
    new THREE.MeshStandardMaterial({ roughness: 0.4 }),
    CONFETTI,
  );
  confetti.frustumCulled = false;
  const confettiColours = [COLOURS.yellow, COLOURS.blue, COLOURS.ink, COLOURS.white];
  const bits = Array.from({ length: CONFETTI }, (_, i) => {
    confetti.setColorAt(i, new THREE.Color(confettiColours[i % 4]));
    confetti.setMatrixAt(i, new THREE.Matrix4().makeScale(0, 0, 0));
    return { p: new THREE.Vector3(), v: new THREE.Vector3(), r: new THREE.Euler(), spin: new THREE.Vector3(), life: 0 };
  });
  scene.add(confetti);

  // Soft contact shadows: one blurred disc on the floor under each atom,
  // larger and fainter the higher the atom floats.
  const blob = (() => {
    const c = document.createElement("canvas");
    c.width = c.height = 128;
    const g = c.getContext("2d")!;
    const grad = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    grad.addColorStop(0, "rgba(255,255,255,1)");
    grad.addColorStop(0.45, "rgba(255,255,255,0.55)");
    grad.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = grad;
    g.fillRect(0, 0, 128, 128);
    return new THREE.CanvasTexture(c);
  })();
  const shadowPlane = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
  const shadows = atoms.map(() => {
    const m = new THREE.Mesh(shadowPlane, new THREE.MeshBasicMaterial({ map: blob, transparent: true, depthWrite: false, toneMapped: false }));
    m.renderOrder = -1;
    scene.add(m);
    return m;
  });
  let floorY = 0;
  let shadowStrength = 0.4;

  function applyTheme() {
    const colours = palette(variant, theme);
    atoms.forEach((atom, i) => paint(atom.solid.material, colours[i]));
    const line = theme === "dark" && variant === "progress" ? "#f2f2ee" : "#151515";
    ghostMaterial.color.set(line);
    ghostMaterial.opacity = theme === "dark" ? 0.1 : 0.07;
    wireMaterial.color.set(line);
    wireMaterial.opacity = theme === "dark" ? 0.38 : 0.3;
    bondGhost.color.set(line);
    bondSolid.color.set(theme === "dark" && variant === "progress" ? "#d9d9d4" : "#151515");
    const shadowColour = variant === "progress" ? "#000000" : "#6b4f00";
    shadowStrength = variant === "progress" ? (theme === "dark" ? 0.7 : 0.22) : 0.42;
    shadows.forEach((m) => m.material.color.set(shadowColour));
    fill.intensity = theme === "dark" && variant === "progress" ? 0.25 : 0.5;
  }
  applyTheme();

  // ---- Framing: the whole molecule, its wobble included, always fits.
  // Wide hero canvases put it in the right half; the text is on the left.
  const margin = ((radius + MAX_STRAY) / radius) * 1.03;
  function frame() {
    const w = canvas.clientWidth || 1;
    const h = canvas.clientHeight || 1;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    const wide = variant === "hero" && w / h > 1.15;
    const regionWidth = wide ? 0.5 : 1;
    const tanHalf = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
    const distance = (radius * margin) / (tanHalf * Math.min(1, camera.aspect * regionWidth));
    camera.position.set(0, distance * 0.14, distance);
    camera.lookAt(0, 0, 0);
    camera.updateProjectionMatrix();
    const regionCentre = wide ? distance * tanHalf * camera.aspect * 0.46 : 0;
    spin.position.x = regionCentre;
    floorY = -radius * 0.98;
  }
  const ro = new ResizeObserver(frame);
  ro.observe(canvas);
  frame();

  // ---- Input.
  const pointer = new THREE.Vector2(0, 0); // whole window, -1..1
  const canvasPointer = new THREE.Vector2(9, 9); // over the canvas, NDC
  const pointerWorld = new THREE.Vector3(99, 99, 99);
  let pointerInside = false;
  let dragging = false;
  let dragMoved = 0;
  let last = { x: 0, y: 0 };
  const spinVel = { x: 0, y: 0 };
  let hovered: number | null = null;
  const raycaster = new THREE.Raycaster();
  const shock: { at: THREE.Vector3; t: number }[] = [];

  const toCanvas = (e: PointerEvent) => {
    const r = canvas.getBoundingClientRect();
    canvasPointer.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    pointerInside = e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom;
  };
  const onWindowMove = (e: PointerEvent) => {
    pointer.set((e.clientX / window.innerWidth) * 2 - 1, -(e.clientY / window.innerHeight) * 2 + 1);
    toCanvas(e);
    if (dragging) {
      spinVel.y = (e.clientX - last.x) * 0.008;
      spinVel.x = (e.clientY - last.y) * 0.006;
      dragMoved += Math.abs(e.clientX - last.x) + Math.abs(e.clientY - last.y);
      last = { x: e.clientX, y: e.clientY };
    }
  };
  const onDown = (e: PointerEvent) => {
    toCanvas(e);
    dragging = true;
    dragMoved = 0;
    last = { x: e.clientX, y: e.clientY };
  };
  const onUp = () => {
    if (!dragging) return;
    dragging = false;
    if (dragMoved < 6) {
      if (hovered !== null) {
        atoms[hovered].popAt = clock.getElapsedTime();
        options.onPick?.(hovered);
      }
      shock.push({ at: pointerWorld.clone(), t: clock.getElapsedTime() });
    }
  };
  const onLeave = () => {
    pointerInside = false;
  };
  window.addEventListener("pointermove", onWindowMove, { passive: true });
  window.addEventListener("pointerup", onUp);
  canvas.addEventListener("pointerdown", onDown);
  canvas.addEventListener("pointerleave", onLeave);
  canvas.style.touchAction = "pan-y";
  canvas.style.cursor = "grab";

  // Scroll: speed turns the molecule and loosens its bonds.
  let lastScroll = window.scrollY;
  let scrollKick = 0;
  const onScroll = () => {
    const dy = window.scrollY - lastScroll;
    lastScroll = window.scrollY;
    scrollKick = Math.max(-1.5, Math.min(1.5, scrollKick + dy * 0.004));
  };
  window.addEventListener("scroll", onScroll, { passive: true });

  // ---- Simulation.
  const gate = visibilityGate(canvas);
  const plane = new THREE.Plane(new THREE.Vector3(0, 0, 1), -0.6);
  const tmp = new THREE.Vector3();
  const away = new THREE.Vector3();
  const localPointer = new THREE.Vector3();
  const up = new THREE.Vector3(0, 1, 0);
  const matrix = new THREE.Matrix4();
  const quaternion = new THREE.Quaternion();
  const scaleVec = new THREE.Vector3();
  let yaw = variant === "hero" ? -0.6 : 0;
  let pitch = 0;
  let tiltX = 0;
  let tiltY = 0;
  let previous = 0;
  let frameId = 0;

  const tick = () => {
    frameId = requestAnimationFrame(tick);
    if (!gate.visible()) return;
    const t = clock.getElapsedTime();
    const dt = Math.min(1 / 30, Math.max(0.001, t - previous));
    previous = t;

    // Where the cursor is in the scene.
    raycaster.setFromCamera(canvasPointer, camera);
    if (!raycaster.ray.intersectPlane(plane, pointerWorld)) pointerWorld.set(99, 99, 99);
    cursorLight.position.copy(pointerWorld).setZ(3.2);
    cursorLight.intensity += ((pointerInside ? 26 : 0) - cursorLight.intensity) * 0.08;

    // Whole-molecule motion: tilt toward the cursor, idle turn, drag
    // inertia and scroll speed.
    tiltX += (-pointer.y * 0.35 - tiltX) * 0.05;
    tiltY += (pointer.x * 0.55 - tiltY) * 0.05;
    if (!dragging) {
      spinVel.y *= 0.95;
      spinVel.x *= 0.92;
    }
    scrollKick *= 0.92;
    yaw += spinVel.y + dt * (variant === "progress" ? 0.1 : 0.18) + scrollKick * 0.06;
    pitch = THREE.MathUtils.clamp(pitch + spinVel.x, -0.9, 0.9) * 0.985;
    spin.rotation.set(pitch + tiltX, yaw + tiltY, 0);
    spin.position.y = Math.sin(t * 1.1) * 0.12;
    spin.updateMatrixWorld();

    // Hover: solid atoms, and unbuilt ones in the progress view.
    const pickable = atoms.flatMap((a, i) => (done[i] ? [a.solid] : variant === "progress" ? [a.ghost] : []));
    const hit = pointerInside && !dragging ? raycaster.intersectObjects(pickable, false)[0] : undefined;
    const nowHovered = hit ? (hit.object.userData.index as number) : null;
    if (nowHovered !== hovered) {
      hovered = nowHovered;
      canvas.style.cursor = hovered !== null ? "pointer" : "grab";
      if (hovered === null) options.onHover?.(null, 0, 0);
    }

    // Atoms: springs to rest, pushed by the cursor, shockwaves and scroll.
    const spread = 1 + Math.min(0.2, Math.abs(scrollKick) * 0.16);
    molecule.worldToLocal(localPointer.copy(pointerWorld));
    atoms.forEach((atom, i) => {
      const force = tmp.copy(rest[i]).multiplyScalar(spread).sub(atom.pos).multiplyScalar(70);
      if (pointerInside && !dragging) {
        away.copy(atom.pos).sub(localPointer);
        const d = away.length();
        const reach = 2.1;
        if (d < reach && d > 0.0001) force.addScaledVector(away, (((reach - d) / reach) * 120) / d);
      }
      shock.forEach((s) => {
        const age = t - s.t;
        if (age < 0 || age > 0.25) return;
        away.copy(atom.pos).sub(molecule.worldToLocal(s.at.clone())).normalize();
        force.addScaledVector(away, 900 * (0.25 - age));
      });
      if (t >= atom.born) {
        atom.vel.addScaledVector(force, dt).multiplyScalar(1 - 7 * dt);
        atom.pos.addScaledVector(atom.vel, dt);
        // Keep every atom within MAX_STRAY of its place, so the framing,
        // which allows for exactly that, can never clip it.
        const stray = away.copy(atom.pos).sub(rest[i]);
        if (stray.length() > MAX_STRAY && t > atom.born + 1.2) atom.pos.copy(rest[i]).add(stray.setLength(MAX_STRAY));
      }

      const appear = springOut(Math.min(Math.max(0, (t - atom.born) / 0.75), 1));
      const popAge = (t - atom.popAt) / 0.6;
      const pop = popAge >= 0 && popAge < 1 ? Math.sin(popAge * Math.PI) * 0.28 * (1 - popAge) : 0;
      atom.hover += ((hovered === i ? 1 : 0) - atom.hover) * 0.18;
      const scale = Math.max(0.0001, LAYOUT[i].size * (done[i] ? appear : 1) * (1 + pop + atom.hover * 0.12));

      atom.solid.visible = done[i] && appear > 0.01;
      atom.ghost.visible = atom.wire.visible = !done[i];
      for (const mesh of [atom.solid, atom.ghost, atom.wire]) {
        mesh.position.copy(atom.pos);
        mesh.scale.setScalar(scale);
      }
      atom.wire.rotation.y = t * 0.3 + i;
    });

    // Contact shadows follow their atoms.
    atoms.forEach((atom, i) => {
      const world = molecule.localToWorld(tmp.copy(atom.pos));
      const height = Math.max(0, world.y - floorY);
      const m = shadows[i];
      const s = atom.solid.visible ? atom.solid.scale.x : atom.ghost.scale.x * 0.6;
      m.position.set(world.x, floorY, world.z);
      m.scale.setScalar(s * (2.4 + height * 0.35));
      m.material.opacity = shadowStrength * Math.max(0.15, 1 - height / (radius * 2.2)) * (done[i] ? 1 : 0.35);
    });

    // Bonds follow their atoms.
    bonds.forEach(({ mesh, a, b }) => {
      const pa = atoms[a].pos;
      const pb = atoms[b].pos;
      const built = done[a] && done[b];
      const grown = Math.min(atoms[a].solid.scale.x / LAYOUT[a].size, atoms[b].solid.scale.x / LAYOUT[b].size);
      mesh.material = built ? bondSolid : bondGhost;
      mesh.visible = !built || grown > 0.4;
      mesh.position.copy(pa).add(pb).multiplyScalar(0.5);
      mesh.quaternion.setFromUnitVectors(up, tmp.copy(pb).sub(pa).normalize());
      const thick = built ? 0.13 : 0.045;
      mesh.scale.set(thick, pa.distanceTo(pb), thick);
    });

    // Ring on the next milestone, facing the viewer.
    if (next !== null && !done[next]) {
      const atom = atoms[next];
      ringGroup.visible = true;
      molecule.localToWorld(ringGroup.position.copy(atom.pos));
      ringGroup.quaternion.copy(camera.quaternion);
      ringGroup.scale.setScalar(LAYOUT[next].size * 1.35 * (1 + Math.sin(t * 3.2) * 0.07) * (1 + atom.hover * 0.12));
    } else {
      ringGroup.visible = false;
    }

    // Tell the page where the hovered atom is, so it can label it.
    if (hovered !== null) {
      molecule.localToWorld(tmp.copy(atoms[hovered].pos)).project(camera);
      options.onHover?.(hovered, ((tmp.x + 1) / 2) * canvas.clientWidth, ((1 - tmp.y) / 2) * canvas.clientHeight);
    }

    // Confetti.
    let live = false;
    bits.forEach((bit, i) => {
      if (bit.life <= 0) return;
      live = true;
      bit.life -= dt;
      bit.v.y -= 9 * dt;
      bit.v.multiplyScalar(1 - 1.2 * dt);
      bit.p.addScaledVector(bit.v, dt);
      bit.r.x += bit.spin.x * dt;
      bit.r.y += bit.spin.y * dt;
      quaternion.setFromEuler(bit.r);
      matrix.compose(bit.p, quaternion, scaleVec.setScalar(Math.max(0, Math.min(1, bit.life * 2))));
      confetti.setMatrixAt(i, matrix);
    });
    if (live) confetti.instanceMatrix.needsUpdate = true;

    while (shock.length && t - shock[0].t > 0.3) shock.shift();
    renderer.render(scene, camera);
  };
  tick();

  return {
    update(change) {
      if (change.done) done = change.done.slice();
      if (change.next !== undefined) next = change.next;
      if (change.theme && change.theme !== theme) {
        theme = change.theme;
        applyTheme();
      }
    },
    celebrate(index) {
      const t = clock.getElapsedTime();
      done[index] = true;
      const atom = atoms[index];
      atom.born = t;
      atom.popAt = t + 0.45;
      const origin = molecule.localToWorld(atom.pos.clone());
      shock.push({ at: origin.clone(), t: t + 0.05 });
      bits.forEach((bit, i) => {
        bit.p.copy(origin);
        const a = (i / bits.length) * Math.PI * 2 + Math.random() * 0.4;
        const speed = 4 + Math.random() * 6;
        bit.v.set(Math.cos(a) * speed, 4 + Math.random() * 7, Math.sin(a) * speed * 0.6 + 2);
        bit.spin.set(Math.random() * 12 - 6, Math.random() * 12 - 6, 0);
        bit.life = 1.6 + Math.random() * 1.2;
      });
    },
    dispose() {
      cancelAnimationFrame(frameId);
      window.removeEventListener("pointermove", onWindowMove);
      window.removeEventListener("pointerup", onUp);
      window.removeEventListener("scroll", onScroll);
      canvas.removeEventListener("pointerdown", onDown);
      canvas.removeEventListener("pointerleave", onLeave);
      ro.disconnect();
      gate.stop();
      envTexture.dispose();
      pmrem.dispose();
      renderer.dispose();
    },
  };
}
