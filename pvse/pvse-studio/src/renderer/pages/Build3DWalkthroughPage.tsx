import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import * as THREE from 'three';
import { ArrowDown, ArrowLeft, ArrowUp, Loader2, RotateCcw } from 'lucide-react';
import { build3dApi, type Build3DWorld, type Build3DWorldRoom } from '../lib/api';

interface HudState {
  floor: number;
  roomId: string;
  roomName: string;
  stair: boolean;
}

interface WalkControls {
  teleport: (room: Build3DWorldRoom) => void;
  stairs: (dir: 1 | -1) => void;
  reset: () => void;
}

interface FloorCollider {
  x1: number;
  z1: number;
  x2: number;
  z2: number;
  half: number;
}

function buildScene(world: Build3DWorld, renderer: THREE.WebGLRenderer) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(world.background);
  const reach = Math.max(world.footprint.width, world.footprint.depth) + 30;
  scene.fog = new THREE.Fog(world.background, reach * 0.9, reach * 2.6);

  scene.add(new THREE.AmbientLight(0xffffff, 0.72));
  scene.add(new THREE.HemisphereLight(0xe8f2ff, 0x6b6254, 1.0));

  const sun = new THREE.DirectionalLight(0xfff2da, 2.1);
  const span = Math.max(world.footprint.width, world.footprint.depth) * 0.9 + 6;
  sun.position.set(world.footprint.width * 0.6, world.footprint.height + 14, world.footprint.depth * 0.8);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.camera.left = -span;
  sun.shadow.camera.right = span;
  sun.shadow.camera.top = span;
  sun.shadow.camera.bottom = -span;
  sun.shadow.camera.near = 0.5;
  sun.shadow.camera.far = span * 3 + 30;
  sun.shadow.bias = -0.0006;
  scene.add(sun);
  scene.add(sun.target);

  const groundGeo = new THREE.PlaneGeometry(420, 420);
  const groundMat = new THREE.MeshStandardMaterial({ color: world.ground_color, roughness: 1, metalness: 0 });
  const ground = new THREE.Mesh(groundGeo, groundMat);
  ground.rotation.x = -Math.PI / 2;
  ground.position.y = 0;
  ground.receiveShadow = true;
  scene.add(ground);

  const boxGeo = new THREE.BoxGeometry(1, 1, 1);
  const groups = new Map<string, typeof world.elements>();
  for (const el of world.elements) {
    const key = el.material;
    const bucket = groups.get(key);
    if (bucket) bucket.push(el);
    else groups.set(key, [el]);
  }
  const disposables: { dispose: () => void }[] = [groundGeo, groundMat, boxGeo];
  const matrix = new THREE.Matrix4();
  const quat = new THREE.Quaternion();
  const euler = new THREE.Euler();
  const pos = new THREE.Vector3();
  const scale = new THREE.Vector3();

  for (const [name, items] of groups) {
    const def = world.materials[name] ?? { color: '#b8b2a6', opacity: 1 };
    const transparent = def.opacity < 0.999;
    const material = new THREE.MeshStandardMaterial({
      color: new THREE.Color(def.color),
      roughness: transparent ? 0.15 : 0.82,
      metalness: transparent ? 0.1 : 0.02,
      transparent,
      opacity: def.opacity,
      depthWrite: !transparent,
      emissive: name === 'lighting' ? new THREE.Color(def.color) : new THREE.Color(0x000000),
      emissiveIntensity: name === 'lighting' ? 0.6 : 0,
    });
    disposables.push(material);
    const mesh = new THREE.InstancedMesh(boxGeo, material, items.length);
    mesh.castShadow = !transparent && name !== 'floor_finish';
    mesh.receiveShadow = true;
    mesh.frustumCulled = false;
    for (let i = 0; i < items.length; i += 1) {
      const el = items[i];
      euler.set(0, ((el.rotation ?? 0) * Math.PI) / 180, 0);
      quat.setFromEuler(euler);
      pos.set(el.position[0], el.position[1], el.position[2]);
      scale.set(Math.max(0.001, el.size[0]), Math.max(0.001, el.size[1]), Math.max(0.001, el.size[2]));
      matrix.compose(pos, quat, scale);
      mesh.setMatrixAt(i, matrix);
    }
    mesh.instanceMatrix.needsUpdate = true;
    scene.add(mesh);
  }
  return { scene, disposables, renderer };
}

export function Build3DWalkthroughPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const [world, setWorld] = useState<Build3DWorld | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [glError, setGlError] = useState<string | null>(null);
  const [hud, setHud] = useState<HudState>({ floor: 0, roomId: 'outside', roomName: 'Outside', stair: false });
  const [locked, setLocked] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const controlsRef = useRef<WalkControls | null>(null);

  useEffect(() => {
    if (!projectId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    build3dApi
      .world(projectId)
      .then((data) => {
        if (!cancelled) setWorld(data);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Could not load the 3D world.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [projectId]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container || !world) return;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    } catch {
      setGlError('3D graphics (WebGL) is not available in this window, so the walkthrough cannot be shown here.');
      return;
    }
    setGlError(null);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;
    renderer.domElement.style.display = 'block';
    renderer.domElement.style.width = '100%';
    renderer.domElement.style.height = '100%';
    renderer.domElement.style.touchAction = 'none';
    renderer.domElement.setAttribute('aria-label', 'Interactive 3D walkthrough view');
    container.appendChild(renderer.domElement);

    const { scene, disposables } = buildScene(world, renderer);
    const camera = new THREE.PerspectiveCamera(68, 16 / 9, 0.05, 320);
    camera.rotation.order = 'YXZ';

    const collidersByFloor = new Map<number, FloorCollider[]>();
    for (const c of world.colliders) {
      const list = collidersByFloor.get(c.floor) ?? [];
      list.push({ x1: c.x1, z1: c.z1, x2: c.x2, z2: c.z2, half: c.thickness / 2 });
      collidersByFloor.set(c.floor, list);
    }
    const roomsByFloor = new Map<number, Build3DWorldRoom[]>();
    for (const r of world.rooms) {
      const list = roomsByFloor.get(r.floor) ?? [];
      list.push(r);
      roomsByFloor.set(r.floor, list);
    }

    const player = {
      x: world.spawn.x,
      z: world.spawn.z,
      yaw: world.spawn.yaw,
      pitch: 0,
      floor: world.spawn.floor,
    };
    const radius = world.player_radius;
    const bound = Math.max(world.footprint.width, world.footprint.depth) + 28;

    const resolve = (x: number, z: number, fromX: number, fromZ: number, floor: number) => {
      let px = x;
      let pz = z;
      const cols = collidersByFloor.get(floor) ?? [];
      for (let iter = 0; iter < 3; iter += 1) {
        for (const c of cols) {
          const dx = c.x2 - c.x1;
          const dz = c.z2 - c.z1;
          const len2 = dx * dx + dz * dz || 1e-9;
          const t = Math.max(0, Math.min(1, ((px - c.x1) * dx + (pz - c.z1) * dz) / len2));
          const qx = c.x1 + dx * t;
          const qz = c.z1 + dz * t;
          let ox = px - qx;
          let oz = pz - qz;
          let d = Math.hypot(ox, oz);
          const minD = radius + c.half;
          if (d < minD) {
            if (d < 1e-6) {
              const inv = 1 / Math.sqrt(len2);
              const nx = -dz * inv;
              const nz = dx * inv;
              const side = (fromX - qx) * nx + (fromZ - qz) * nz >= 0 ? 1 : -1;
              ox = nx * side;
              oz = nz * side;
              d = 1;
            }
            px = qx + (ox / d) * (minD + 0.001);
            pz = qz + (oz / d) * (minD + 0.001);
          }
        }
      }
      return { x: px, z: pz };
    };

    const roomAt = (x: number, z: number, floor: number) => {
      for (const r of roomsByFloor.get(floor) ?? []) {
        if (x >= r.x0 - 0.2 && x <= r.x1 + 0.2 && z >= r.z0 - 0.2 && z <= r.z1 + 0.2) return r;
      }
      return null;
    };

    const inStairRoom = () => {
      const r = roomAt(player.x, player.z, player.floor);
      return !!r && r.stair;
    };

    const teleport = (room: Build3DWorldRoom) => {
      player.floor = room.floor;
      if (room.stair && world.stairs) {
        player.x = world.stairs.landing.x;
        player.z = world.stairs.landing.z;
      } else {
        player.x = room.cx;
        player.z = room.cz;
      }
      player.pitch = 0;
      player.yaw = 0;
    };

    const stairs = (dir: 1 | -1) => {
      if (!world.stairs || !inStairRoom()) return;
      const target = player.floor + dir;
      if (target < 0 || target >= world.floors) return;
      player.floor = target;
      player.x = world.stairs.landing.x;
      player.z = world.stairs.landing.z;
      player.pitch = 0;
      player.yaw = 0;
    };

    const reset = () => {
      player.x = world.spawn.x;
      player.z = world.spawn.z;
      player.yaw = world.spawn.yaw;
      player.pitch = 0;
      player.floor = world.spawn.floor;
    };

    controlsRef.current = { teleport, stairs, reset };

    const keys = new Set<string>();
    const moveKeys = new Set([
      'KeyW',
      'KeyA',
      'KeyS',
      'KeyD',
      'ArrowUp',
      'ArrowDown',
      'ArrowLeft',
      'ArrowRight',
      'ShiftLeft',
      'ShiftRight',
    ]);
    const onKeyDown = (e: KeyboardEvent) => {
      if (moveKeys.has(e.code)) {
        keys.add(e.code);
        if (e.code.startsWith('Arrow')) e.preventDefault();
        return;
      }
      if (e.repeat) return;
      if (e.code === 'KeyE') stairs(1);
      else if (e.code === 'KeyQ') stairs(-1);
    };
    const onKeyUp = (e: KeyboardEvent) => {
      keys.delete(e.code);
    };
    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('keyup', onKeyUp);

    const canvas = renderer.domElement;
    let dragging = false;
    let lastX = 0;
    let lastY = 0;
    const onCanvasClick = () => {
      if (document.pointerLockElement !== canvas && canvas.requestPointerLock) {
        const result = canvas.requestPointerLock() as unknown as Promise<void> | undefined;
        if (result && typeof result.catch === 'function') result.catch(() => undefined);
      }
    };
    const onMouseMove = (e: MouseEvent) => {
      if (document.pointerLockElement === canvas) {
        player.yaw -= e.movementX * 0.0022;
        player.pitch = Math.max(-1.35, Math.min(1.35, player.pitch - e.movementY * 0.0022));
      } else if (dragging) {
        player.yaw -= (e.clientX - lastX) * 0.0045;
        player.pitch = Math.max(-1.35, Math.min(1.35, player.pitch - (e.clientY - lastY) * 0.0045));
        lastX = e.clientX;
        lastY = e.clientY;
      }
    };
    const onPointerDown = (e: PointerEvent) => {
      dragging = true;
      lastX = e.clientX;
      lastY = e.clientY;
    };
    const onPointerUp = () => {
      dragging = false;
    };
    const onLockChange = () => setLocked(document.pointerLockElement === canvas);
    canvas.addEventListener('click', onCanvasClick);
    canvas.addEventListener('pointerdown', onPointerDown);
    window.addEventListener('pointerup', onPointerUp);
    window.addEventListener('mousemove', onMouseMove);
    document.addEventListener('pointerlockchange', onLockChange);

    const resize = () => {
      const w = container.clientWidth;
      const h = container.clientHeight;
      if (w <= 0 || h <= 0) return;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h, false);
    };
    const observer = new ResizeObserver(resize);
    observer.observe(container);
    resize();

    let lastRoomId = '';
    let lastFloor = -1;
    let raf = 0;
    const clock = new THREE.Clock();
    const tick = () => {
      const dt = Math.min(0.05, clock.getDelta());
      const turn =
        ((keys.has('ArrowLeft') ? 1 : 0) - (keys.has('ArrowRight') ? 1 : 0)) * 2.0 * dt;
      player.yaw += turn;
      const forward =
        (keys.has('KeyW') || keys.has('ArrowUp') ? 1 : 0) -
        (keys.has('KeyS') || keys.has('ArrowDown') ? 1 : 0);
      const strafe = (keys.has('KeyD') ? 1 : 0) - (keys.has('KeyA') ? 1 : 0);
      if (forward !== 0 || strafe !== 0) {
        const speed = keys.has('ShiftLeft') || keys.has('ShiftRight') ? 4.8 : 2.4;
        let mx = -Math.sin(player.yaw) * forward + Math.cos(player.yaw) * strafe;
        let mz = -Math.cos(player.yaw) * forward - Math.sin(player.yaw) * strafe;
        const ml = Math.hypot(mx, mz) || 1;
        mx = (mx / ml) * speed * dt;
        mz = (mz / ml) * speed * dt;
        const moved = resolve(player.x + mx, player.z + mz, player.x, player.z, player.floor);
        player.x = Math.max(-bound, Math.min(bound, moved.x));
        player.z = Math.max(-bound, Math.min(bound, moved.z));
      }
      const eyeY = (world.floor_levels[player.floor] ?? 0) + world.eye_height;
      camera.position.set(player.x, eyeY, player.z);
      camera.rotation.set(player.pitch, player.yaw, 0);

      const room = roomAt(player.x, player.z, player.floor);
      const roomId = room ? room.id : 'outside';
      if (roomId !== lastRoomId || player.floor !== lastFloor) {
        lastRoomId = roomId;
        lastFloor = player.floor;
        setHud({
          floor: player.floor,
          roomId,
          roomName: room ? room.name : 'Outside',
          stair: !!room?.stair,
        });
      }
      renderer.render(scene, camera);
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);

    return () => {
      cancelAnimationFrame(raf);
      observer.disconnect();
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('keyup', onKeyUp);
      canvas.removeEventListener('click', onCanvasClick);
      canvas.removeEventListener('pointerdown', onPointerDown);
      window.removeEventListener('pointerup', onPointerUp);
      window.removeEventListener('mousemove', onMouseMove);
      document.removeEventListener('pointerlockchange', onLockChange);
      if (document.pointerLockElement === canvas) document.exitPointerLock?.();
      controlsRef.current = null;
      for (const item of disposables) item.dispose();
      renderer.dispose();
      if (canvas.parentElement === container) container.removeChild(canvas);
    };
  }, [world]);

  const roomsByFloor = useMemo(() => {
    if (!world) return [] as { floor: number; rooms: Build3DWorldRoom[] }[];
    return Array.from({ length: world.floors }, (_, floor) => ({
      floor,
      rooms: world.rooms.filter((r) => r.floor === floor),
    }));
  }, [world]);

  const onTeleport = useCallback((room: Build3DWorldRoom) => {
    controlsRef.current?.teleport(room);
  }, []);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => navigate('/build3d')}
            className="inline-flex items-center gap-1.5 rounded-lg border bg-background px-3 py-2 text-sm hover:border-primary/50"
          >
            <ArrowLeft className="h-4 w-4" /> Building Studio
          </button>
          <div>
            <h1 className="font-display text-2xl font-semibold">3D Walkthrough</h1>
            {world && <p className="text-xs text-muted-foreground">{world.title}</p>}
          </div>
        </div>
        <button
          type="button"
          onClick={() => controlsRef.current?.reset()}
          className="inline-flex items-center gap-1.5 rounded-lg border bg-background px-3 py-2 text-sm hover:border-primary/50"
        >
          <RotateCcw className="h-4 w-4" /> Back to entrance
        </button>
      </div>

      {loading && (
        <div className="flex items-center gap-2 rounded-xl border bg-card/60 p-5 text-sm text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin" /> Loading the 3D world…
        </div>
      )}
      {error && (
        <div className="rounded-xl border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm">{error}</div>
      )}

      {world && (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_18rem]">
          <div className="relative h-[calc(100vh-13rem)] min-h-[460px] w-full overflow-hidden rounded-2xl border bg-black">
            <div ref={containerRef} className="absolute inset-0" />
            {glError && (
              <div className="absolute inset-0 flex items-center justify-center bg-black/80 p-6 text-center text-sm text-white">
                {glError}
              </div>
            )}
            <div className="pointer-events-none absolute left-3 top-3 rounded-lg bg-black/60 px-3 py-1.5 text-xs text-white">
              Floor {hud.floor + 1} · {hud.roomName}
            </div>
            {!locked && !glError && (
              <div className="pointer-events-none absolute left-1/2 top-3 -translate-x-1/2 rounded-lg bg-black/60 px-3 py-1.5 text-xs text-white">
                Click the view to look around (Esc releases the mouse)
              </div>
            )}
            {locked && (
              <div className="pointer-events-none absolute left-1/2 top-1/2 h-1.5 w-1.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-white/80" />
            )}
            <div className="pointer-events-none absolute bottom-3 left-3 max-w-[calc(100%-1.5rem)] rounded-lg bg-black/55 px-3 py-1.5 text-[11px] leading-relaxed text-white/90">
              WASD move · mouse / drag look · Shift run · ← → turn · E upstairs · Q downstairs (in the stair hall)
            </div>
          </div>

          <aside className="flex max-h-[calc(100vh-13rem)] min-h-[460px] flex-col gap-3 overflow-y-auto rounded-2xl border bg-card/60 p-3">
            <div>
              <h2 className="text-sm font-semibold">Rooms</h2>
              <p className="text-xs text-muted-foreground">Click a room to jump there.</p>
            </div>
            {world.stairs && (
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  disabled={!hud.stair || hud.floor >= world.floors - 1}
                  onClick={() => controlsRef.current?.stairs(1)}
                  className="inline-flex items-center justify-center gap-1 rounded-lg border bg-background px-2 py-1.5 text-xs disabled:opacity-40"
                >
                  <ArrowUp className="h-3.5 w-3.5" /> Upstairs
                </button>
                <button
                  type="button"
                  disabled={!hud.stair || hud.floor <= 0}
                  onClick={() => controlsRef.current?.stairs(-1)}
                  className="inline-flex items-center justify-center gap-1 rounded-lg border bg-background px-2 py-1.5 text-xs disabled:opacity-40"
                >
                  <ArrowDown className="h-3.5 w-3.5" /> Downstairs
                </button>
              </div>
            )}
            {roomsByFloor.map(({ floor, rooms }) => (
              <div key={floor} className="space-y-1.5">
                <p className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
                  Floor {floor + 1}
                </p>
                <div className="grid gap-1">
                  {rooms.map((room) => {
                    const active = room.id === hud.roomId;
                    return (
                      <button
                        key={room.id}
                        type="button"
                        onClick={() => onTeleport(room)}
                        aria-current={active ? 'true' : undefined}
                        className={`flex items-center justify-between gap-2 rounded-lg border px-2.5 py-1.5 text-left text-xs transition-colors ${
                          active
                            ? 'border-primary/60 bg-primary/10 text-foreground'
                            : 'bg-background hover:border-primary/40'
                        }`}
                      >
                        <span>{room.name}</span>
                        <span className="shrink-0 text-[10px] text-muted-foreground">{room.area} m²</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </aside>
        </div>
      )}
    </div>
  );
}
