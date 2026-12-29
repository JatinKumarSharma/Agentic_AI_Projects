import { useCallback, useEffect, useMemo, useState } from 'react';
import { Box, Download, Loader2, Play, Plus, RefreshCw, Trash2 } from 'lucide-react';
import {
  api,
  studio3dApi,
  studio3dMediaUrl,
  type Studio3DAnimation,
  type Studio3DCharacter,
  type Studio3DPart,
  type Studio3DProject,
  type Studio3DProjectDetail,
  type Studio3DRender,
} from '../lib/api';

const PRESETS: { value: string; label: string; text: string }[] = [
  { value: 'idle', label: 'Idle', text: 'Gentle breathing — stands still and alive.' },
  { value: 'walk', label: 'Walk', text: 'Looping walk on the spot.' },
  { value: 'run', label: 'Run', text: 'Faster, bigger looping run.' },
  { value: 'wave', label: 'Wave', text: 'Raises the right arm and waves.' },
  { value: 'jump', label: 'Jump', text: 'Crouches, jumps and lands.' },
  { value: 'nod', label: 'Nod', text: 'A small head nod.' },
  { value: 'turn', label: 'Turn', text: 'Turns to face the other way.' },
  { value: 'dance', label: 'Dance', text: 'Looping dance with arms and hips.' },
];

const SHAPES: { value: string; label: string; fields: [string, string][] }[] = [
  { value: 'capsule', label: 'Capsule (limbs, torso)', fields: [['radius', 'Thickness'], ['length', 'Length']] },
  { value: 'ellipsoid', label: 'Ellipsoid (head, belly)', fields: [['rx', 'Width'], ['ry', 'Height'], ['rz', 'Depth']] },
  { value: 'sphere', label: 'Sphere (joint, ball)', fields: [['radius', 'Radius']] },
  { value: 'cylinder', label: 'Cylinder (neck, hat)', fields: [['radius', 'Radius'], ['height', 'Height']] },
  { value: 'cone', label: 'Cone (nose, spike)', fields: [['radius', 'Radius'], ['height', 'Height']] },
  { value: 'box', label: 'Box (block, shoe)', fields: [['sx', 'Width'], ['sy', 'Height'], ['sz', 'Depth']] },
];

const SHAPE_DEFAULTS: Record<string, Record<string, number>> = {
  capsule: { radius: 0.06, length: 0.25 },
  ellipsoid: { rx: 0.1, ry: 0.12, rz: 0.1 },
  sphere: { radius: 0.08 },
  cylinder: { radius: 0.1, height: 0.2 },
  cone: { radius: 0.06, height: 0.14 },
  box: { sx: 0.1, sy: 0.1, sz: 0.1 },
};

const VIEWS = [
  { value: 'three_quarter', label: 'Three-quarter' },
  { value: 'front', label: 'Front' },
  { value: 'side', label: 'Side' },
  { value: 'back', label: 'Back' },
];

const PROFILES = [
  { value: '480p', label: '480p', text: '854×480' },
  { value: '720p', label: '720p', text: '1280×720' },
  { value: '1080p', label: '1080p', text: '1920×1080' },
  { value: '1440p', label: '1440p', text: '2560×1440' },
  { value: '2160p', label: '2160p', text: '3840×2160, slowest' },
  { value: 'draft', label: 'Draft', text: 'Small and fast (480×270)' },
  { value: 'preview', label: 'Preview', text: 'Good balance (640×360)' },
  { value: 'hd', label: 'HD', text: 'Sharp and slower (1280×720)' },
  { value: 'fullhd', label: 'Full HD', text: '1920×1080, slowest' },
];

const MOTION_FPS: Record<string, number> = {
  idle: 24,
  walk: 24,
  run: 24,
  wave: 24,
  jump: 24,
  nod: 24,
  turn: 24,
  dance: 24,
};

export function Studio3DPage() {
  const [projects, setProjects] = useState<Studio3DProject[]>([]);
  const [projectId, setProjectId] = useState<string | null>(null);
  const [detail, setDetail] = useState<Studio3DProjectDetail | null>(null);
  const [characters, setCharacters] = useState<Studio3DCharacter[]>([]);
  const [charId, setCharId] = useState<string | null>(null);
  const [animations, setAnimations] = useState<Studio3DAnimation[]>([]);
  const [renders, setRenders] = useState<Studio3DRender[]>([]);
  const [newProjectName, setNewProjectName] = useState('');
  const [newCharName, setNewCharName] = useState('');
  const [newCharHeight, setNewCharHeight] = useState('1.8');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Add-part form
  const [partId, setPartId] = useState('');
  const [primitive, setPrimitive] = useState('capsule');
  const [bone, setBone] = useState('head');
  const [material, setMaterial] = useState('skin');
  const [posX, setPosX] = useState('0');
  const [posY, setPosY] = useState('1.7');
  const [posZ, setPosZ] = useState('0');
  const [size, setSize] = useState<Record<string, number>>({ ...SHAPE_DEFAULTS.capsule });

  // Motion + render controls
  const [preset, setPreset] = useState('wave');
  const [animDuration, setAnimDuration] = useState('2');
  const [renderAnim, setRenderAnim] = useState<string>('');
  const [view, setView] = useState('three_quarter');
  const [profile, setProfile] = useState('draft');

  const selectedChar = useMemo(
    () => characters.find((c) => c.id === charId) ?? null,
    [characters, charId],
  );
  const shape = SHAPES.find((s) => s.value === primitive) ?? SHAPES[0];

  const [deletingProject, setDeletingProject] = useState<string | null>(null);

  const loadProjects = useCallback(async () => {
    try {
      const res = await studio3dApi.listProjects();
      setProjects(res.projects);
      setError(null);
      if (!projectId && res.projects.length > 0) setProjectId(res.projects[0].id);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [projectId]);

  const removeProject = useCallback(async (id: string) => {
    setDeletingProject(id);
    setError(null);
    try {
      await studio3dApi.deleteProject(id);
      setProjects((items) => items.filter((item) => item.id !== id));
      if (id === projectId) {
        const next = projects.find((item) => item.id !== id) ?? null;
        setProjectId(next ? next.id : null);
        setDetail(null);
        setCharacters([]);
        setRenders([]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setDeletingProject(null);
    }
  }, [projectId, projects]);

  const loadProject = useCallback(async (pid: string) => {
    try {
      const [detailRes, charsRes] = await Promise.all([
        studio3dApi.getProject(pid),
        studio3dApi.listCharacters(pid),
      ]);
      setDetail(detailRes);
      setCharacters(charsRes.characters);
      setRenders(detailRes.renders);
      setError(null);
      setCharId((current) => {
        if (current && charsRes.characters.some((c) => c.id === current)) return current;
        return charsRes.characters.length > 0 ? charsRes.characters[0].id : null;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, []);

  useEffect(() => {
    void loadProjects();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    let cancelled = false;
    api
      .videoSettings()
      .then((settings) => {
        if (cancelled) return;
        if (['480p', '720p', '1080p', '1440p', '2160p'].includes(settings.preset)) {
          setProfile(settings.preset);
        } else if (settings.preset === 'custom') {
          const width = settings.width;
          setProfile(
            width <= 854 ? '480p' : width <= 1280 ? '720p' : width <= 1920 ? '1080p' : width <= 2560 ? '1440p' : '2160p',
          );
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!projectId) return;
    setDetail(null);
    setCharacters([]);
    setRenders([]);
    setCharId(null);
    setAnimations([]);
    void loadProject(projectId);
  }, [projectId, loadProject]);

  useEffect(() => {
    if (!projectId || !detail || detail.project.id !== projectId) {
      setAnimations([]);
      return;
    }
    studio3dApi
      .listAnimations(projectId, charId ?? undefined)
      .then((res) => setAnimations(res.animations))
      .catch(() => setAnimations([]));
  }, [projectId, charId, detail]);

  // Refresh while a render is still working.
  useEffect(() => {
    if (!projectId || !detail) return;
    const active = detail.renders.some((r) => r.status === 'queued' || r.status === 'rendering');
    if (!active) return;
    const timer = window.setInterval(() => {
      void loadProject(projectId);
    }, 1200);
    return () => window.clearInterval(timer);
  }, [projectId, detail, loadProject]);

  const run = async (label: string, action: () => Promise<void>) => {
    setBusy(label);
    setError(null);
    setNotice(null);
    try {
      await action();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(null);
    }
  };

  const createProject = () =>
    run('project', async () => {
      const name = newProjectName.trim();
      if (!name) throw new Error('Type a name for your 3D project first.');
      const project = await studio3dApi.createProject(name);
      setNewProjectName('');
      setProjectId(project.id);
      await loadProjects();
      await loadProject(project.id);
    });

  const createCharacter = () =>
    run('character', async () => {
      if (!projectId) throw new Error('Choose a project first.');
      const name = newCharName.trim() || 'Hero';
      const height = Number(newCharHeight) || 1.8;
      const created = await studio3dApi.createCharacter(projectId, name, height);
      await loadProject(projectId);
      setCharId(created.id);
      setNewCharName('');
      setNotice(`Created "${created.name}" with ${created.parts.length} parts.`);
    });

  const chooseShape = (value: string) => {
    setPrimitive(value);
    setSize({ ...(SHAPE_DEFAULTS[value] ?? {}) });
  };

  const addPart = () =>
    run('part', async () => {
      if (!projectId || !charId) throw new Error('Create or pick a character first.');
      const id = partId.trim();
      if (!id) throw new Error('Give the new part a short name, like "hat" or "nose".');
      const part: Studio3DPart = {
        id,
        primitive,
        bone,
        size: { ...size },
        position: [Number(posX) || 0, Number(posY) || 0, Number(posZ) || 0],
        material,
      };
      const updated = await studio3dApi.addPart(projectId, charId, part);
      setCharacters((list) => list.map((c) => (c.id === updated.id ? updated : c)));
      setPartId('');
      setNotice(`Added "${id}" to "${updated.name}".`);
    });

  const removePart = (id: string) =>
    run(`remove-${id}`, async () => {
      if (!projectId || !charId) return;
      const updated = await studio3dApi.removePart(projectId, charId, id);
      setCharacters((list) => list.map((c) => (c.id === updated.id ? updated : c)));
      setNotice(`Removed "${id}".`);
    });

  const createMotion = () =>
    run('motion', async () => {
      if (!projectId || !charId) throw new Error('Create or pick a character first.');
      const presetInfo = PRESETS.find((p) => p.value === preset) ?? PRESETS[0];
      const seconds = Number(animDuration);
      const clip = await studio3dApi.createAnimation(
        projectId,
        charId,
        presetInfo.label,
        preset,
        seconds > 0 ? seconds : null,
        MOTION_FPS[preset] ?? 24,
      );
      if (projectId) {
        const res = await studio3dApi.listAnimations(projectId, charId);
        setAnimations(res.animations);
      }
      setRenderAnim(clip.id);
      setNotice(`Added motion "${presetInfo.label}". Press Render to make the video.`);
    });

  const startRender = () =>
    run('render', async () => {
      if (!projectId || !charId) throw new Error('Create or pick a character first.');
      const record = await studio3dApi.createRender(projectId, {
        character: charId,
        animation: renderAnim || null,
        camera: view,
        profile,
      });
      setRenders((list) => [record, ...list]);
      if (projectId) await loadProject(projectId);
      setNotice('Render started — the video appears below when it finishes.');
    });

  const renderStill = () =>
    run('still', async () => {
      if (!projectId || !charId) throw new Error('Create or pick a character first.');
      const record = await studio3dApi.createRender(projectId, {
        character: charId,
        kind: 'still',
        camera: view,
        pose: 'rest',
      });
      if (projectId) await loadProject(projectId);
      setRenders((list) => [record, ...list.filter((r) => r.id !== record.id)]);
    });

  const exportGltf = () =>
    run('export', async () => {
      if (!projectId || !charId) throw new Error('Create or pick a character first.');
      const res = await studio3dApi.exportCharacter(projectId, charId);
      setNotice(`Exported glTF: ${res.path}`);
    });

  const charRenders =
    detail && detail.project.id === projectId
      ? renders.filter((r) => r.character === charId)
      : [];
  const charAnimations = animations.filter((a) => a.character === charId);

  return (
    <div className="mx-auto w-full max-w-5xl space-y-8">
      <header className="space-y-3">
        <p className="flex items-center gap-2 text-xs font-medium uppercase tracking-[0.18em] text-muted-foreground">
          <span className="h-1.5 w-1.5 rounded-full bg-primary" aria-hidden="true" />
          3D Character Studio
        </p>
        <h1 className="font-display text-3xl font-semibold leading-tight tracking-tight md:text-4xl">
          Build a 3D character, give it motion, render a video
        </h1>
        <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
          A separate workspace from your vector shows. Start from a full human body made of parts, then add,
          reshape or remove pieces one by one. Each part is attached to a bone, so moving a bone moves the part.
        </p>
      </header>

      {error && (
        <div className="rounded-xl border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-destructive">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-xl border border-primary/30 bg-primary/10 px-4 py-3 text-sm">{notice}</div>
      )}

      {/* Step 1: project */}
      <section className="rounded-2xl border bg-card/85 p-5 shadow-xl shadow-black/20 md:p-6">
        <div className="mb-4 flex items-center gap-3">
          <span className="font-mono text-xs text-primary">01</span>
          <h2 className="font-display text-lg font-semibold">Choose a 3D project</h2>
        </div>
        <div className="flex flex-col gap-3 sm:flex-row">
          <input
            value={newProjectName}
            onChange={(e) => setNewProjectName(e.target.value)}
            placeholder="New project name, e.g. Robot short film"
            className="flex-1 rounded-xl border border-input bg-background/60 px-4 py-2.5 text-sm focus:border-primary/70 focus:outline-none focus:ring-2 focus:ring-primary/20"
          />
          <button
            onClick={createProject}
            disabled={busy !== null}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground disabled:opacity-50"
          >
            {busy === 'project' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
            Create project
          </button>
        </div>
        {projects.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-2">
            {projects.map((p) => (
              <span key={p.id} className="inline-flex items-center overflow-hidden rounded-full border">
                <button
                  onClick={() => setProjectId(p.id)}
                  className={`px-3 py-1.5 text-xs transition-colors ${
                    p.id === projectId
                      ? 'bg-primary/10 text-foreground'
                      : 'text-muted-foreground hover:text-foreground'
                  }`}
                >
                  {p.name}
                </button>
                <button
                  type="button"
                  onClick={() => void removeProject(p.id)}
                  disabled={deletingProject === p.id}
                  className="border-l px-2 py-1.5 text-xs text-muted-foreground hover:bg-destructive/10 hover:text-destructive disabled:opacity-40"
                  title="Delete project"
                  aria-label={`Delete project ${p.name}`}
                >
                  ×
                </button>
              </span>
            ))}
          </div>
        )}
        {projects.length === 0 && (
          <p className="mt-3 text-xs text-muted-foreground">
            No 3D projects yet — type a name above and press Create project.
          </p>
        )}
      </section>

      {projectId && detail && (
        <>
          {/* Step 2: character */}
          <section className="rounded-2xl border bg-card/85 p-5 shadow-xl shadow-black/20 md:p-6">
            <div className="mb-4 flex items-center gap-3">
              <span className="font-mono text-xs text-primary">02</span>
              <h2 className="font-display text-lg font-semibold">Create or pick a character</h2>
            </div>
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
              <input
                value={newCharName}
                onChange={(e) => setNewCharName(e.target.value)}
                placeholder="Character name, e.g. Hero"
                className="flex-1 rounded-xl border border-input bg-background/60 px-4 py-2.5 text-sm focus:border-primary/70 focus:outline-none focus:ring-2 focus:ring-primary/20"
              />
              <label className="flex items-center gap-2 text-xs text-muted-foreground">
                Height (m)
                <input
                  value={newCharHeight}
                  onChange={(e) => setNewCharHeight(e.target.value)}
                  className="w-20 rounded-xl border border-input bg-background/60 px-3 py-2.5 text-sm text-foreground focus:border-primary/70 focus:outline-none"
                />
              </label>
              <button
                onClick={createCharacter}
                disabled={busy !== null}
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground disabled:opacity-50"
              >
                {busy === 'character' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
                Add character
              </button>
            </div>
            {characters.length > 0 && (
              <div className="mt-4 flex flex-wrap gap-2">
                {characters.map((c) => (
                  <button
                    key={c.id}
                    onClick={() => setCharId(c.id)}
                    className={`rounded-full border px-3 py-1.5 text-xs transition-colors ${
                      c.id === charId
                        ? 'border-primary/60 bg-primary/10 text-foreground'
                        : 'text-muted-foreground hover:border-primary/40 hover:text-foreground'
                    }`}
                  >
                    {c.name} · {c.parts.length} parts
                  </button>
                ))}
              </div>
            )}
          </section>

          {selectedChar && (
            <div className="grid gap-6 lg:grid-cols-[1.2fr_1fr]">
              {/* Parts */}
              <section className="rounded-2xl border bg-card/85 p-5 shadow-xl shadow-black/20 md:p-6">
                <div className="mb-4 flex items-center gap-3">
                  <span className="font-mono text-xs text-primary">03</span>
                  <h2 className="font-display text-lg font-semibold">Parts of {selectedChar.name}</h2>
                </div>
                <p className="mb-4 text-xs leading-relaxed text-muted-foreground">
                  Every piece of the body is listed here. “Bone” is the joint that moves it. Remove a piece or add
                  your own below.
                </p>
                <div className="max-h-80 overflow-y-auto rounded-xl border">
                  <table className="w-full text-left text-xs">
                    <thead className="sticky top-0 bg-secondary/90 text-muted-foreground">
                      <tr>
                        <th className="px-3 py-2 font-medium">Part</th>
                        <th className="px-3 py-2 font-medium">Shape</th>
                        <th className="px-3 py-2 font-medium">Bone</th>
                        <th className="px-3 py-2 font-medium">Colour</th>
                        <th className="px-3 py-2"><span className="sr-only">Remove</span></th>
                      </tr>
                    </thead>
                    <tbody>
                      {selectedChar.parts.map((part) => (
                        <tr key={part.id} className="border-t">
                          <td className="px-3 py-2 font-medium">{part.id}</td>
                          <td className="px-3 py-2 text-muted-foreground">{part.primitive}</td>
                          <td className="px-3 py-2 text-muted-foreground">{part.bone}</td>
                          <td className="px-3 py-2">
                            <span
                              className="inline-block h-3.5 w-3.5 rounded-full border"
                              style={{ background: selectedChar.materials[part.material]?.color ?? '#cccccc' }}
                            />
                          </td>
                          <td className="px-3 py-2 text-right">
                            <button
                              onClick={() => removePart(part.id)}
                              disabled={busy !== null}
                              className="rounded-md p-1 text-muted-foreground hover:bg-destructive/10 hover:text-destructive disabled:opacity-40"
                              aria-label={`Remove ${part.id}`}
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="mt-5 space-y-3 rounded-xl border bg-background/40 p-4">
                  <p className="text-sm font-medium">Add a new part</p>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <label className="space-y-1 text-xs text-muted-foreground">
                      Part name
                      <input
                        value={partId}
                        onChange={(e) => setPartId(e.target.value)}
                        placeholder="hat, nose, tail…"
                        className="w-full rounded-lg border border-input bg-background/60 px-3 py-2 text-sm text-foreground focus:border-primary/70 focus:outline-none"
                      />
                    </label>
                    <label className="space-y-1 text-xs text-muted-foreground">
                      Shape
                      <select
                        value={primitive}
                        onChange={(e) => chooseShape(e.target.value)}
                        className="w-full rounded-lg border border-input bg-background/60 px-3 py-2 text-sm text-foreground focus:border-primary/70 focus:outline-none"
                      >
                        {SHAPES.map((s) => (
                          <option key={s.value} value={s.value}>
                            {s.label}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="space-y-1 text-xs text-muted-foreground">
                      Moves with bone
                      <select
                        value={bone}
                        onChange={(e) => setBone(e.target.value)}
                        className="w-full rounded-lg border border-input bg-background/60 px-3 py-2 text-sm text-foreground focus:border-primary/70 focus:outline-none"
                      >
                        {selectedChar.skeleton.map((b) => (
                          <option key={b.name} value={b.name}>
                            {b.name}
                            {b.parent ? ` (child of ${b.parent})` : ' (root)'}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="space-y-1 text-xs text-muted-foreground">
                      Colour
                      <select
                        value={material}
                        onChange={(e) => setMaterial(e.target.value)}
                        className="w-full rounded-lg border border-input bg-background/60 px-3 py-2 text-sm text-foreground focus:border-primary/70 focus:outline-none"
                      >
                        {Object.keys(selectedChar.materials).map((m) => (
                          <option key={m} value={m}>
                            {m}
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-3">
                    {shape.fields.map(([key, label]) => (
                      <label key={key} className="space-y-1 text-xs text-muted-foreground">
                        {label}
                        <input
                          type="number"
                          step="0.01"
                          value={size[key] ?? 0}
                          onChange={(e) => setSize((prev) => ({ ...prev, [key]: Number(e.target.value) }))}
                          className="w-full rounded-lg border border-input bg-background/60 px-3 py-2 text-sm text-foreground focus:border-primary/70 focus:outline-none"
                        />
                      </label>
                    ))}
                  </div>
                  <div className="grid gap-3 sm:grid-cols-3">
                    {[
                      ['Left/right (X)', posX, setPosX],
                      ['Up/down (Y)', posY, setPosY],
                      ['Front/back (Z)', posZ, setPosZ],
                    ].map(([label, value, setter]) => (
                      <label key={label as string} className="space-y-1 text-xs text-muted-foreground">
                        {label as string}
                        <input
                          type="number"
                          step="0.05"
                          value={value as string}
                          onChange={(e) => (setter as (v: string) => void)(e.target.value)}
                          className="w-full rounded-lg border border-input bg-background/60 px-3 py-2 text-sm text-foreground focus:border-primary/70 focus:outline-none"
                        />
                      </label>
                    ))}
                  </div>
                  <button
                    onClick={addPart}
                    disabled={busy !== null}
                    className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50"
                  >
                    {busy === 'part' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
                    Add part
                  </button>
                </div>
              </section>

              {/* Motion + render */}
              <div className="space-y-6">
                <section className="rounded-2xl border bg-card/85 p-5 shadow-xl shadow-black/20 md:p-6">
                  <div className="mb-4 flex items-center gap-3">
                    <span className="font-mono text-xs text-primary">04</span>
                    <h2 className="font-display text-lg font-semibold">Give it motion</h2>
                  </div>
                  <p className="mb-3 text-xs leading-relaxed text-muted-foreground">
                    Pick a ready-made move, set how long it lasts, then add it to this character.
                  </p>
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                    {PRESETS.map((p) => (
                      <button
                        key={p.value}
                        onClick={() => setPreset(p.value)}
                        title={p.text}
                        className={`rounded-lg border px-2 py-2 text-xs transition-colors ${
                          preset === p.value
                            ? 'border-primary/60 bg-primary/10 text-foreground'
                            : 'text-muted-foreground hover:border-primary/40 hover:text-foreground'
                        }`}
                      >
                        {p.label}
                      </button>
                    ))}
                  </div>
                  <p className="mt-2 text-xs text-muted-foreground">
                    {(PRESETS.find((p) => p.value === preset) ?? PRESETS[0]).text}
                  </p>
                  <div className="mt-3 flex flex-wrap items-center gap-3">
                    <label className="flex items-center gap-2 text-xs text-muted-foreground">
                      Seconds
                      <input
                        type="number"
                        step="0.5"
                        min="0.2"
                        value={animDuration}
                        onChange={(e) => setAnimDuration(e.target.value)}
                        className="w-20 rounded-lg border border-input bg-background/60 px-3 py-2 text-sm text-foreground focus:border-primary/70 focus:outline-none"
                      />
                    </label>
                    <button
                      onClick={createMotion}
                      disabled={busy !== null}
                      className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50"
                    >
                      {busy === 'motion' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
                      Add motion
                    </button>
                  </div>
                  {charAnimations.length > 0 && (
                    <p className="mt-3 text-xs text-muted-foreground">
                      Saved motions: {charAnimations.map((a) => a.name ?? a.id).join(', ')}
                    </p>
                  )}
                </section>

                <section className="rounded-2xl border bg-card/85 p-5 shadow-xl shadow-black/20 md:p-6">
                  <div className="mb-4 flex items-center gap-3">
                    <span className="font-mono text-xs text-primary">05</span>
                    <h2 className="font-display text-lg font-semibold">Render a video</h2>
                  </div>
                  <div className="space-y-3">
                    <label className="block space-y-1 text-xs text-muted-foreground">
                      Motion
                      <select
                        value={renderAnim}
                        onChange={(e) => setRenderAnim(e.target.value)}
                        className="w-full rounded-lg border border-input bg-background/60 px-3 py-2 text-sm text-foreground focus:border-primary/70 focus:outline-none"
                      >
                        <option value="">Static hold (no motion)</option>
                        {charAnimations.map((a) => (
                          <option key={a.id} value={a.id}>
                            {a.name ?? a.id} ({a.preset})
                          </option>
                        ))}
                      </select>
                    </label>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <label className="space-y-1 text-xs text-muted-foreground">
                        Camera view
                        <select
                          value={view}
                          onChange={(e) => setView(e.target.value)}
                          className="w-full rounded-lg border border-input bg-background/60 px-3 py-2 text-sm text-foreground focus:border-primary/70 focus:outline-none"
                        >
                          {VIEWS.map((v) => (
                            <option key={v.value} value={v.value}>
                              {v.label}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label className="space-y-1 text-xs text-muted-foreground">
                        Quality
                        <select
                          value={profile}
                          onChange={(e) => setProfile(e.target.value)}
                          className="w-full rounded-lg border border-input bg-background/60 px-3 py-2 text-sm text-foreground focus:border-primary/70 focus:outline-none"
                        >
                          {PROFILES.map((p) => (
                            <option key={p.value} value={p.value}>
                              {p.label} — {p.text}
                            </option>
                          ))}
                        </select>
                      </label>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <button
                        onClick={startRender}
                        disabled={busy !== null}
                        className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground disabled:opacity-50"
                      >
                        {busy === 'render' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
                        Render video
                      </button>
                      <button
                        onClick={renderStill}
                        disabled={busy !== null}
                        className="inline-flex items-center gap-2 rounded-xl border px-4 py-2.5 text-sm font-medium text-muted-foreground hover:text-foreground disabled:opacity-50"
                      >
                        {busy === 'still' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Box className="h-4 w-4" />}
                        Preview still
                      </button>
                      <button
                        onClick={exportGltf}
                        disabled={busy !== null}
                        className="inline-flex items-center gap-2 rounded-xl border px-4 py-2.5 text-sm font-medium text-muted-foreground hover:text-foreground disabled:opacity-50"
                      >
                        {busy === 'export' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
                        Export glTF
                      </button>
                    </div>
                  </div>
                </section>
              </div>
            </div>
          )}

          {selectedChar && (
            <section className="rounded-2xl border bg-card/85 p-5 shadow-xl shadow-black/20 md:p-6">
              <div className="mb-4 flex items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span className="font-mono text-xs text-primary">06</span>
                  <h2 className="font-display text-lg font-semibold">Your renders</h2>
                </div>
                <button
                  onClick={() => projectId && loadProject(projectId)}
                  className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs text-muted-foreground hover:text-foreground"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  Refresh
                </button>
              </div>
              {charRenders.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  Nothing rendered yet. Press “Render video” above and it will show up here.
                </p>
              ) : (
                <div className="grid gap-4 sm:grid-cols-2">
                  {charRenders.map((r) => (
                    <div key={r.id} className="overflow-hidden rounded-xl border bg-background/40">
                      {r.kind === 'still' && r.status === 'completed' && (
                        <img
                          src={studio3dMediaUrl(`/studio3d/projects/${projectId}/renders/${r.id}/still`)}
                          alt="Character preview"
                          className="aspect-video w-full bg-black/30 object-contain"
                        />
                      )}
                      {r.kind !== 'still' && r.status === 'completed' && (
                        <video
                          controls
                          src={studio3dMediaUrl(`/studio3d/projects/${projectId}/renders/${r.id}/video`)}
                          className="aspect-video w-full bg-black/30"
                        />
                      )}
                      <div className="space-y-1 border-t px-3 py-2 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-medium capitalize">{r.kind === 'still' ? 'Still' : r.animation || 'Static hold'}</span>
                          <span
                            className={`rounded-full px-2 py-0.5 text-[11px] ${
                              r.status === 'completed'
                                ? 'bg-emerald-500/15 text-emerald-400'
                                : r.status === 'failed'
                                  ? 'bg-destructive/15 text-destructive'
                                  : 'bg-primary/15 text-primary'
                            }`}
                          >
                            {r.status}
                          </span>
                        </div>
                        <p className="text-muted-foreground">
                          {r.status === 'completed' && r.kind !== 'still'
                            ? `${r.frames ?? 0} frames · ${r.fps ?? 0} fps · ${r.camera ?? 'three_quarter'} · ${r.profile ?? 'preview'}`
                            : r.camera
                              ? `View: ${r.camera}`
                              : ''}
                        </p>
                        {r.backend && r.status === 'completed' && (
                          <p className="text-muted-foreground">
                            Rendered on {r.backend === 'kaggle-gpu' ? 'Kaggle GPU' : r.backend === 'kaggle-cpu' ? 'Kaggle (CPU)' : r.backend === 'local-gpu' ? 'this computer (GPU)' : 'this computer'}
                          </p>
                        )}
                        {r.note && <p className="text-muted-foreground">{r.note}</p>}
                        {r.error && <p className="text-destructive">{r.error}</p>}
                        {r.status === 'completed' && r.kind !== 'still' && (
                          <a
                            href={studio3dMediaUrl(`/studio3d/projects/${projectId}/renders/${r.id}/video`)}
                            download={`${selectedChar.id}-${r.id}.mp4`}
                            className="inline-flex items-center gap-1.5 text-primary hover:underline"
                          >
                            <Download className="h-3.5 w-3.5" />
                            Download MP4
                          </a>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          )}
        </>
      )}
    </div>
  );
}
