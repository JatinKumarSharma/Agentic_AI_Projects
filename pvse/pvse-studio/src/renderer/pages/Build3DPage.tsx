import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, Box, CheckCircle2, Loader2, Play, Plus, Trash2 } from 'lucide-react';
import { api, build3dApi, mediaUrl, type Build3DProject } from '../lib/api';
import { useLanguage } from '../i18n/LanguageContext';

interface ServiceMeta {
  key: string;
  label: string;
  group: string;
  material: string;
  description: string;
  types: { id: string; label: string }[];
  default_type: string;
  units_hint: string;
  default_units: number;
  unit_options: string[];
  default_color: string;
}

interface ColorMeta {
  key: string;
  label: string;
  group: string;
  default: string;
}

interface SwatchOption {
  value: string;
  label: string;
}

interface MaterialPreset {
  id: string;
  label: string;
  description: string;
  colors: Record<string, string>;
}

interface BuildCatalog {
  services: ServiceMeta[];
  colors: ColorMeta[];
  swatches: string[];
  swatch_options?: SwatchOption[];
  material_presets?: MaterialPreset[];
  facings: string[];
  sun_times: { id: string; label: string; hour: number }[];
}

interface Vertex {
  x: number;
  d: number;
}

interface ServiceForm {
  enabled: boolean;
  type: string;
  units: number;
  unit: string;
  color: string;
}

const DEFAULTS = {
  floors: 5,
  plot_width_m: 12,
  plot_depth_m: 10,
  floor_height_m: 3.2,
  bay_width_m: 4,
  bay_depth_m: 4,
  structure: 'rcc_frame',
  brick_length_mm: 230,
  brick_width_mm: 115,
  brick_height_mm: 75,
  mortar_mm: 10,
  finish: 'plaster',
  palette: 'daylight',
  facing: 'N',
  sun_time: 'morning',
  latitude_deg: 23.5,
  duration_seconds: 24,
  workers: 4,
  xray: false,
  ghost: false,
};

const L_SHAPE: Vertex[] = [
  { x: 0, d: 0 },
  { x: 14, d: 0 },
  { x: 14, d: 6 },
  { x: 8, d: 6 },
  { x: 8, d: 11 },
  { x: 0, d: 11 },
];

const TRAPEZOID: Vertex[] = [
  { x: 0, d: 0 },
  { x: 14, d: 0 },
  { x: 11, d: 10 },
  { x: 2, d: 10 },
];

const UNITS_KEY = 'pvse.build3d.units';

function Field({
  label,
  value,
  onChange,
  min,
  max,
  step,
  suffix,
}: {
  label: string;
  value: number | string;
  onChange: (value: number) => void;
  min?: number;
  max?: number;
  step?: number;
  suffix?: string;
}) {
  return (
    <label className="flex flex-col gap-1 text-xs text-muted-foreground">
      <span>
        {label}
        {suffix ? ` (${suffix})` : ''}
      </span>
      <input
        type="number"
        aria-label={suffix ? `${label} (${suffix})` : label}
        value={value}
        min={min}
        max={max}
        step={step ?? 1}
        onChange={(e) => onChange(e.target.value === '' ? Number.NaN : Number(e.target.value))}
        className="rounded-lg border bg-background px-3 py-2 text-sm text-foreground"
      />
    </label>
  );
}

function ColorControl({
  label,
  value,
  swatches,
  options,
  onChange,
}: {
  label: string;
  value: string;
  swatches: string[];
  options?: SwatchOption[];
  onChange: (value: string) => void;
}) {
  const known = options && options.length > 0 ? options : swatches.map((swatch) => ({ value: swatch, label: swatch }));
  const matched = known.find((option) => option.value.toLowerCase() === value.toLowerCase());
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <select
        aria-label={`${label} colour option`}
        value={matched ? matched.value : ''}
        onChange={(e) => {
          if (e.target.value) onChange(e.target.value);
        }}
        className="rounded-lg border bg-background px-2 py-1.5 text-xs text-foreground"
      >
        {matched ? null : (
          <option value="">
            {value ? `Custom ${value}` : 'Custom colour'}
          </option>
        )}
        {known.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label} ({option.value})
          </option>
        ))}
      </select>
      {swatches.map((swatch) => (
        <button
          key={swatch}
          type="button"
          title={swatch}
          aria-label={`${label} preset ${swatch}`}
          onClick={() => onChange(swatch)}
          className="h-5 w-5 rounded-full border border-black/20"
          style={{ backgroundColor: swatch }}
        />
      ))}
      <input
        type="color"
        aria-label={`${label} colour picker`}
        value={/^#[0-9a-fA-F]{6}$/.test(value) ? value : '#888888'}
        onChange={(e) => onChange(e.target.value)}
        className="h-7 w-8 cursor-pointer rounded border bg-background p-0.5"
      />
      <input
        type="text"
        aria-label={`${label} colour code`}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="#b5523b"
        className="w-24 rounded-md border bg-background px-2 py-1 font-mono text-xs uppercase"
      />
    </div>
  );
}

export function Build3DPage() {
  const [form, setForm] = useState(DEFAULTS);
  const [project, setProject] = useState<Build3DProject | null>(null);
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [rendering, setRendering] = useState(false);
  const [catalog, setCatalog] = useState<BuildCatalog | null>(null);
  const [unitSystem, setUnitSystem] = useState<'metric' | 'imperial'>(() => {
    try {
      return window.localStorage.getItem(UNITS_KEY) === 'imperial' ? 'imperial' : 'metric';
    } catch {
      return 'metric';
    }
  });
  const [plotShape, setPlotShape] = useState<'rectangle' | 'custom'>('rectangle');
  const [vertices, setVertices] = useState<Vertex[]>([]);
  const [wallThickness, setWallThickness] = useState('');
  const [colors, setColors] = useState<Record<string, string>>({});
  const [paletteId, setPaletteId] = useState('standard');
  const { t } = useLanguage();
  const [services, setServices] = useState<Record<string, ServiceForm>>({});
  const [resolution, setResolution] = useState('1080p');
  const [customWidth, setCustomWidth] = useState(1920);
  const [customHeight, setCustomHeight] = useState(1080);
  const pollRef = useRef<number | null>(null);

  const set = <K extends keyof typeof DEFAULTS>(key: K, value: (typeof DEFAULTS)[K]) =>
    setForm((prev) => ({ ...prev, [key]: value }));

  useEffect(() => {
    let cancelled = false;
    void build3dApi
      .catalog()
      .then((data) => {
        if (!cancelled) setCatalog(data as unknown as BuildCatalog);
      })
      .catch(() => {});
    void api
      .videoSettings()
      .then((settings) => {
        if (cancelled) return;
        if (settings.preset === 'custom') {
          setResolution('custom');
          setCustomWidth(settings.width);
          setCustomHeight(settings.height);
        } else {
          setResolution(settings.preset);
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    try {
      window.localStorage.setItem(UNITS_KEY, unitSystem);
    } catch {
      /* storage unavailable */
    }
  }, [unitSystem]);

  const metric = unitSystem === 'metric';
  const lenScale = metric ? 1 : 3.28084; // display units per metre
  const lenName = metric ? 'm' : 'ft';
  const smallScale = metric ? 1 : 1 / 25.4; // display units per mm
  const smallName = metric ? 'mm' : 'in';
  const round = (value: number, digits = 2) => Math.round(value * 10 ** digits) / 10 ** digits;
  const setLength = (key: 'plot_width_m' | 'plot_depth_m' | 'floor_height_m' | 'bay_width_m' | 'bay_depth_m', display: number) => {
    if (Number.isFinite(display)) set(key, round(display / lenScale, 3));
  };

  const stopPolling = useCallback(() => {
    if (pollRef.current !== null) {
      window.clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, []);

  useEffect(() => stopPolling, [stopPolling]);

  const poll = useCallback(
    (id: string) => {
      stopPolling();
      pollRef.current = window.setInterval(async () => {
        try {
          const status = await build3dApi.renderStatus(id);
          setProject((prev) => (prev && prev.id === id ? { ...prev, render: status } : prev));
          if (status.status === 'completed' || status.status === 'failed' || status.status === 'cancelled') {
            stopPolling();
            setRendering(false);
            if (status.status === 'completed') {
              const fresh = await build3dApi.getProject(id);
              setProject(fresh);
            }
          }
        } catch (err) {
          stopPolling();
          setRendering(false);
          setError(err instanceof Error ? err.message : 'Lost contact with the render.');
        }
      }, 1500);
    },
    [stopPolling]
  );

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    stopPolling();
    setRendering(false);
    try {
      const cleanColors = Object.fromEntries(
        Object.entries(colors).filter(([, value]) => /^#[0-9a-fA-F]{6}$/.test(value))
      );
      const enabledServices = Object.fromEntries(
        Object.entries(services)
          .filter(([, value]) => value.enabled)
          .map(([key, value]) => [
            key,
            {
              enabled: true,
              type: value.type,
              units: value.units,
              unit: value.unit,
              color: /^#[0-9a-fA-F]{6}$/.test(value.color) ? value.color : null,
            },
          ])
      );
      const payload = {
        ...form,
        unit_system: unitSystem,
        resolution,
        width: resolution === 'custom' ? Math.round(Number(customWidth)) : null,
        height: resolution === 'custom' ? Math.round(Number(customHeight)) : null,
        wall_thickness_m: wallThickness === '' ? null : round(Number(wallThickness), 3),
        plot_shape: plotShape,
        plot_vertices_m: plotShape === 'custom' ? vertices.map((v) => [v.x, v.d]) : null,
        colors: cleanColors,
        services: enabledServices,
      };
      const created = await build3dApi.createPlan(payload);
      setProject(created);
      const withStills = await build3dApi.renderStills(created.id);
      setProject(withStills);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not plan the building.');
    } finally {
      setBusy(false);
    }
  };

  const startRender = async () => {
    if (!project || rendering) return;
    setRendering(true);
    setError(null);
    try {
      const status = await build3dApi.startRender(project.id);
      setProject({ ...project, render: status });
      if (status.status === 'completed') {
        setRendering(false);
        return;
      }
      poll(project.id);
    } catch (err) {
      setRendering(false);
      setError(err instanceof Error ? err.message : 'Could not start the render.');
    }
  };

  const serviceForm = (meta: ServiceMeta): ServiceForm =>
    services[meta.key] ?? {
      enabled: false,
      type: meta.default_type,
      units: meta.default_units,
      unit: meta.unit_options[0] ?? 'count',
      color: meta.default_color,
    };

  const updateService = (meta: ServiceMeta, patch: Partial<ServiceForm>) =>
    setServices((prev) => ({ ...prev, [meta.key]: { ...serviceForm(meta), ...patch } }));

  const progress = project?.render
    ? Math.round((100 * project.render.progress) / Math.max(1, project.render.total_frames))
    : 0;
  const videoReady = project?.render?.status === 'completed' || project?.video_url;
  const sunSummary = (project?.summary as { sun?: { summary?: string; light_dir?: number[] } } | undefined)?.sun;
  const bricks = (project?.summary as { bricks_estimate?: { per_course: number; per_floor: number; total_estimate: number } } | undefined)
    ?.bricks_estimate;
  const footprint = project?.footprint_m ?? [];
  const wallThicknessM = (project?.summary as { wall_thickness_m?: number } | undefined)?.wall_thickness_m;
  const plotArea = (project?.summary as { plot_area_m2?: number } | undefined)?.plot_area_m2;

  return (
    <div className="mx-auto w-full max-w-5xl space-y-6">
      <header className="space-y-2">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-2">
            <p className="text-xs font-medium uppercase tracking-[0.18em] text-muted-foreground">Building Studio</p>
            <h1 className="font-display text-2xl font-semibold md:text-4xl">Watch a house rise, stage by stage</h1>
          </div>
          <div
            role="group"
            aria-label="Measurement units"
            className="flex shrink-0 overflow-hidden rounded-lg border text-xs font-semibold"
          >
            <button
              type="button"
              aria-pressed={metric}
              onClick={() => setUnitSystem('metric')}
              className={`px-3 py-2 ${metric ? 'bg-primary text-primary-foreground' : 'bg-background text-muted-foreground'}`}
            >
              m / cm
            </button>
            <button
              type="button"
              aria-pressed={!metric}
              onClick={() => setUnitSystem('imperial')}
              className={`px-3 py-2 ${!metric ? 'bg-primary text-primary-foreground' : 'bg-background text-muted-foreground'}`}
            >
              ft / in
            </button>
          </div>
        </div>
        <p className="text-sm text-muted-foreground">
          Excavation, footings, columns, slabs, brick courses, plaster, services and roof — sequenced on a real day
          schedule.
        </p>
      </header>

      <form onSubmit={submit} className="space-y-6 rounded-2xl border bg-card/60 p-5">
        <section className="space-y-3">
          <h2 className="text-sm font-semibold">Plot &amp; structure</h2>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Field label="Floors" value={form.floors} min={1} max={12} onChange={(v) => set('floors', v)} />
            <label className="flex flex-col gap-1 text-xs text-muted-foreground">
              Plot shape
              <select
                aria-label="Plot shape"
                value={plotShape}
                onChange={(e) => {
                  const shape = e.target.value === 'custom' ? 'custom' : 'rectangle';
                  setPlotShape(shape);
                  if (shape === 'custom' && vertices.length === 0) setVertices(L_SHAPE);
                }}
                className="rounded-lg border bg-background px-3 py-2 text-sm text-foreground"
              >
                <option value="rectangle">Rectangle</option>
                <option value="custom">Irregular / unequal sides</option>
              </select>
            </label>
            {plotShape === 'rectangle' && (
              <>
                <Field
                  label="Plot width"
                  suffix={lenName}
                  value={round(form.plot_width_m * lenScale)}
                  min={6 * lenScale}
                  max={60 * lenScale}
                  step={0.5}
                  onChange={(v) => setLength('plot_width_m', v)}
                />
                <Field
                  label="Plot depth"
                  suffix={lenName}
                  value={round(form.plot_depth_m * lenScale)}
                  min={6 * lenScale}
                  max={60 * lenScale}
                  step={0.5}
                  onChange={(v) => setLength('plot_depth_m', v)}
                />
              </>
            )}
            <Field
              label="Floor height"
              suffix={lenName}
              value={round(form.floor_height_m * lenScale)}
              min={2.55 * lenScale}
              max={5 * lenScale}
              step={0.05}
              onChange={(v) => setLength('floor_height_m', v)}
            />
            <Field
              label="Bay width"
              suffix={lenName}
              value={round(form.bay_width_m * lenScale)}
              min={2.5 * lenScale}
              max={6 * lenScale}
              step={0.1}
              onChange={(v) => setLength('bay_width_m', v)}
            />
            <Field
              label="Bay depth"
              suffix={lenName}
              value={round(form.bay_depth_m * lenScale)}
              min={2.5 * lenScale}
              max={6 * lenScale}
              step={0.1}
              onChange={(v) => setLength('bay_depth_m', v)}
            />
            <label className="flex flex-col gap-1 text-xs text-muted-foreground">
              Structure
              <select
                aria-label="Structure"
                value={form.structure}
                onChange={(e) => set('structure', e.target.value)}
                className="rounded-lg border bg-background px-3 py-2 text-sm text-foreground"
              >
                <option value="rcc_frame">RCC frame</option>
                <option value="load_bearing">Load bearing</option>
                <option value="steel_frame">Steel frame</option>
              </select>
            </label>
          </div>

          {plotShape === 'custom' && (
            <div className="space-y-2 rounded-xl border bg-background/60 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs text-muted-foreground">
                  Corner points of the plot outline in order around it: x across from the left, d from the front
                  toward the back ({lenName}).
                </p>
                <div className="flex flex-wrap gap-1.5">
                  <button
                    type="button"
                    onClick={() => setVertices(L_SHAPE)}
                    className="rounded-md border bg-background px-2 py-1 text-[11px] hover:border-primary/50"
                  >
                    L-shape
                  </button>
                  <button
                    type="button"
                    onClick={() => setVertices(TRAPEZOID)}
                    className="rounded-md border bg-background px-2 py-1 text-[11px] hover:border-primary/50"
                  >
                    Unequal sides (trapezoid)
                  </button>
                  <button
                    type="button"
                    onClick={() => setVertices([{ x: 0, d: 0 }, { x: 12, d: 0 }, { x: 12, d: 10 }, { x: 0, d: 10 }])}
                    className="rounded-md border bg-background px-2 py-1 text-[11px] hover:border-primary/50"
                  >
                    4 corners
                  </button>
                </div>
              </div>
              <div className="space-y-1.5">
                {vertices.map((vertex, index) => (
                  <div key={index} className="flex items-center gap-2">
                    <span className="w-16 text-[11px] text-muted-foreground">Corner {index + 1}</span>
                    <input
                      type="number"
                      aria-label={`Corner ${index + 1} x (${lenName})`}
                      value={round(vertex.x * lenScale)}
                      step={0.5}
                      onChange={(e) =>
                        setVertices((prev) =>
                          prev.map((item, i) => (i === index ? { ...item, x: round(Number(e.target.value) / lenScale, 3) } : item))
                        )
                      }
                      className="w-24 rounded-md border bg-background px-2 py-1 text-sm"
                    />
                    <input
                      type="number"
                      aria-label={`Corner ${index + 1} depth (${lenName})`}
                      value={round(vertex.d * lenScale)}
                      step={0.5}
                      onChange={(e) =>
                        setVertices((prev) =>
                          prev.map((item, i) => (i === index ? { ...item, d: round(Number(e.target.value) / lenScale, 3) } : item))
                        )
                      }
                      className="w-24 rounded-md border bg-background px-2 py-1 text-sm"
                    />
                    <button
                      type="button"
                      aria-label={`Remove corner ${index + 1}`}
                      disabled={vertices.length <= 3}
                      onClick={() => setVertices((prev) => prev.filter((_, i) => i !== index))}
                      className="rounded-md p-1 text-muted-foreground hover:text-destructive disabled:opacity-30"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>
              <button
                type="button"
                onClick={() => {
                  const last = vertices[vertices.length - 1] ?? { x: 0, d: 0 };
                  setVertices((prev) => [...prev, { x: round(last.x + 2, 3), d: round(last.d + 2, 3) }]);
                }}
                className="inline-flex items-center gap-1 rounded-md border bg-background px-2 py-1 text-[11px] hover:border-primary/50"
              >
                <Plus className="h-3 w-3" /> Add corner
              </button>
            </div>
          )}
        </section>

        <section className="space-y-3">
          <div className="space-y-0.5">
            <h2 className="text-sm font-semibold">Direction &amp; sunlight</h2>
            <p className="text-xs text-muted-foreground">
              Front of the house faces this direction. Sunlight sets shading, which façades are lit and where the
              shadows fall.
            </p>
          </div>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <label className="flex flex-col gap-1 text-xs text-muted-foreground">
              House faces
              <select
                aria-label="House faces"
                value={form.facing}
                onChange={(e) => set('facing', e.target.value)}
                className="rounded-lg border bg-background px-3 py-2 text-sm text-foreground"
              >
                {(catalog?.facings ?? ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW']).map((dir) => (
                  <option key={dir} value={dir}>
                    {dir}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-xs text-muted-foreground">
              Sunlight
              <select
                aria-label="Sunlight"
                value={form.sun_time}
                onChange={(e) => set('sun_time', e.target.value)}
                className="rounded-lg border bg-background px-3 py-2 text-sm text-foreground"
              >
                {(catalog?.sun_times ?? [
                  { id: 'morning', label: 'Morning' },
                  { id: 'noon', label: 'Noon' },
                  { id: 'afternoon', label: 'Afternoon' },
                  { id: 'evening', label: 'Evening' },
                ]).map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.label}
                  </option>
                ))}
              </select>
            </label>
            <Field
              label="Site latitude"
              suffix="°"
              value={form.latitude_deg}
              min={-60}
              max={60}
              step={0.5}
              onChange={(v) => set('latitude_deg', v)}
            />
          </div>
        </section>

        <section className="space-y-3">
          <h2 className="text-sm font-semibold">Bricks &amp; wall</h2>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Field
              label="Brick length"
              suffix={smallName}
              value={round(form.brick_length_mm * smallScale)}
              min={120 * smallScale}
              max={400 * smallScale}
              step={metric ? 5 : 0.25}
              onChange={(v) => Number.isFinite(v) && set('brick_length_mm', Math.round(v / smallScale))}
            />
            <Field
              label="Brick width"
              suffix={smallName}
              value={round(form.brick_width_mm * smallScale)}
              min={50 * smallScale}
              max={300 * smallScale}
              step={metric ? 5 : 0.25}
              onChange={(v) => Number.isFinite(v) && set('brick_width_mm', Math.round(v / smallScale))}
            />
            <Field
              label="Brick height"
              suffix={smallName}
              value={round(form.brick_height_mm * smallScale)}
              min={40 * smallScale}
              max={150 * smallScale}
              step={metric ? 5 : 0.25}
              onChange={(v) => Number.isFinite(v) && set('brick_height_mm', Math.round(v / smallScale))}
            />
            <Field
              label="Mortar joint"
              suffix={smallName}
              value={round(form.mortar_mm * smallScale)}
              min={5 * smallScale}
              max={25 * smallScale}
              step={metric ? 1 : 0.05}
              onChange={(v) => Number.isFinite(v) && set('mortar_mm', Math.round(v / smallScale))}
            />
            <label className="flex flex-col gap-1 text-xs text-muted-foreground">
              Wall thickness ({smallName}, blank = brick length)
              <input
                type="number"
                aria-label="Wall thickness override"
                value={wallThickness === '' ? '' : round(Number(wallThickness) * 1000 * smallScale)}
                placeholder={`auto ${round((form.brick_length_mm * smallScale))}`}
                min={100 * smallScale}
                max={450 * smallScale}
                step={metric ? 10 : 0.5}
                onChange={(e) => setWallThickness(e.target.value === '' ? '' : String(Number(e.target.value) / (1000 * smallScale)))}
                className="rounded-lg border bg-background px-3 py-2 text-sm text-foreground"
              />
            </label>
          </div>
        </section>

        <section className="space-y-3">
          <div className="space-y-0.5">
            <h2 className="text-sm font-semibold">{t('build.materials')}</h2>
            <p className="text-xs text-muted-foreground">
              Pick a material palette, then choose from the colour dropdown, the swatches or type a hex colour code for each raw material.
            </p>
          </div>
          {catalog ? (
            <>
              {catalog.material_presets && catalog.material_presets.length > 0 ? (
                <label className="flex max-w-md flex-col gap-1 text-xs text-muted-foreground">
                  {t('build.palette')}
                  <select
                    aria-label={t('build.palette')}
                    value={paletteId}
                    onChange={(e) => {
                      const nextId = e.target.value;
                      setPaletteId(nextId);
                      const preset = catalog.material_presets?.find((item) => item.id === nextId);
                      if (preset) setColors({ ...preset.colors });
                    }}
                    className="rounded-lg border bg-background px-3 py-2 text-sm text-foreground"
                  >
                    {catalog.material_presets.map((preset) => (
                      <option key={preset.id} value={preset.id}>
                        {preset.label}
                      </option>
                    ))}
                    <option value="__custom">Custom mix</option>
                  </select>
                  <span>
                    {catalog.material_presets.find((item) => item.id === paletteId)?.description ??
                      'Your own mix of colours for each material.'}
                  </span>
                </label>
              ) : null}
              <div className="grid gap-3 md:grid-cols-2">
                {catalog.colors
                  .filter((item) => item.group === 'raw')
                  .map((item) => (
                    <div key={item.key} className="space-y-1 rounded-lg border bg-background/60 p-2.5">
                      <p className="text-xs font-medium">{item.label}</p>
                      <ColorControl
                        label={item.label}
                        value={colors[item.key] ?? item.default}
                        swatches={catalog.swatches}
                        options={catalog.swatch_options}
                        onChange={(value) => {
                          setPaletteId('__custom');
                          setColors((prev) => ({ ...prev, [item.key]: value }));
                        }}
                      />
                    </div>
                  ))}
              </div>
            </>
          ) : (
            <p className="text-xs text-muted-foreground">{t('common.loading')}</p>
          )}
        </section>

        <section className="space-y-3">
          <div className="space-y-0.5">
            <h2 className="text-sm font-semibold">House services &amp; fixtures</h2>
            <p className="text-xs text-muted-foreground">
              Electrical, plumbing, ducts, drains, water, gas, doors, windows, eaves, grills, lighting and tanks —
              set each by type, units and colour. Enabled items are built in their own stages.
            </p>
          </div>
          {catalog ? (
            <div className="space-y-2">
              {catalog.services.map((meta) => {
                const value = serviceForm(meta);
                return (
                  <div
                    key={meta.key}
                    data-service={meta.key}
                    className={`space-y-2 rounded-xl border p-3 ${value.enabled ? 'bg-background/70' : 'bg-background/30'}`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <label className="inline-flex items-center gap-2 text-xs font-semibold">
                        <input
                          type="checkbox"
                          aria-label={`Enable ${meta.label}`}
                          checked={value.enabled}
                          onChange={(e) => updateService(meta, { enabled: e.target.checked })}
                          className="h-4 w-4"
                        />
                        {meta.label}
                      </label>
                      <span className="text-[11px] text-muted-foreground">{meta.description}</span>
                    </div>
                    {value.enabled && (
                      <div className="grid gap-3 md:grid-cols-2">
                        <label className="flex flex-col gap-1 text-xs text-muted-foreground">
                          Type
                          <select
                            aria-label={`${meta.label} type`}
                            value={value.type}
                            onChange={(e) => updateService(meta, { type: e.target.value })}
                            className="rounded-lg border bg-background px-3 py-2 text-sm text-foreground"
                          >
                            {meta.types.map((type) => (
                              <option key={type.id} value={type.id}>
                                {type.label}
                              </option>
                            ))}
                          </select>
                        </label>
                        <div className="grid grid-cols-[1fr_auto] gap-2">
                          <label className="flex flex-col gap-1 text-xs text-muted-foreground">
                            Units — {meta.units_hint}
                            <input
                              type="number"
                              aria-label={`${meta.label} units`}
                              value={value.units}
                              min={0}
                              step={value.unit === 'litres' ? 100 : 1}
                              onChange={(e) => updateService(meta, { units: Number(e.target.value) })}
                              className="rounded-lg border bg-background px-3 py-2 text-sm text-foreground"
                            />
                          </label>
                          <label className="flex flex-col gap-1 text-xs text-muted-foreground">
                            Unit
                            <select
                              aria-label={`${meta.label} unit`}
                              value={value.unit}
                              onChange={(e) => updateService(meta, { unit: e.target.value })}
                              className="rounded-lg border bg-background px-3 py-2 text-sm text-foreground"
                            >
                              {meta.unit_options.map((unit) => (
                                <option key={unit} value={unit}>
                                  {unit}
                                </option>
                              ))}
                            </select>
                          </label>
                        </div>
                        <div className="space-y-1 md:col-span-2">
                          <p className="text-xs text-muted-foreground">Colour</p>
                          <ColorControl
                            label={meta.label}
                            value={value.color}
                            swatches={catalog.swatches}
                            options={catalog.swatch_options}
                            onChange={(next) => updateService(meta, { color: next })}
                          />
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          ) : null}
        </section>

        <section className="space-y-3">
          <h2 className="text-sm font-semibold">Video &amp; look</h2>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Field label="Video length (s)" value={form.duration_seconds} min={10} max={120} onChange={(v) => set('duration_seconds', v)} />
            <Field label="Workers on site" value={form.workers} min={0} max={12} onChange={(v) => set('workers', v)} />
            <label className="flex items-center gap-2 self-end py-2 text-xs text-muted-foreground">
              <input
                type="checkbox"
                aria-label="X-ray walls"
                checked={form.xray}
                onChange={(e) => set('xray', e.target.checked)}
                className="h-4 w-4"
              />
              X-ray walls (see structure inside)
            </label>
            <label className="flex items-center gap-2 self-end py-2 text-xs text-muted-foreground">
              <input
                type="checkbox"
                aria-label="Ghost previous stage"
                checked={form.ghost}
                onChange={(e) => set('ghost', e.target.checked)}
                className="h-4 w-4"
              />
              Ghost previous stage
            </label>
            <label className="flex flex-col gap-1 text-xs text-muted-foreground">
              Finish
              <select
                aria-label="Finish"
                value={form.finish}
                onChange={(e) => set('finish', e.target.value)}
                className="rounded-lg border bg-background px-3 py-2 text-sm text-foreground"
              >
                {['plaster', 'paint', 'tile', 'plain'].map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-xs text-muted-foreground">
              Look
              <select
                aria-label="Look"
                value={form.palette}
                onChange={(e) => set('palette', e.target.value)}
                className="rounded-lg border bg-background px-3 py-2 text-sm text-foreground"
              >
                {['daylight', 'dusk', 'blueprint'].map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1 text-xs text-muted-foreground">
              Resolution
              <select
                aria-label="Video resolution"
                value={resolution}
                onChange={(e) => setResolution(e.target.value)}
                className="rounded-lg border bg-background px-3 py-2 text-sm text-foreground"
              >
                {[
                  ['480p', '480p (854×480)'],
                  ['720p', '720p (1280×720)'],
                  ['1080p', '1080p (1920×1080)'],
                  ['1440p', '1440p (2560×1440)'],
                  ['2160p', '2160p (3840×2160)'],
                  ['preview', 'Preview (640×360)'],
                ].map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
                <option value="custom">Custom size…</option>
              </select>
            </label>
            {resolution === 'custom' && (
              <>
                <label className="flex flex-col gap-1 text-xs text-muted-foreground">
                  Width (px)
                  <input
                    type="number"
                    aria-label="Custom width"
                    value={customWidth}
                    min={240}
                    max={4320}
                    step={2}
                    onChange={(e) => setCustomWidth(Number(e.target.value))}
                    className="rounded-lg border bg-background px-3 py-2 text-sm text-foreground"
                  />
                </label>
                <label className="flex flex-col gap-1 text-xs text-muted-foreground">
                  Height (px)
                  <input
                    type="number"
                    aria-label="Custom height"
                    value={customHeight}
                    min={240}
                    max={4320}
                    step={2}
                    onChange={(e) => setCustomHeight(Number(e.target.value))}
                    className="rounded-lg border bg-background px-3 py-2 text-sm text-foreground"
                  />
                </label>
              </>
            )}
          </div>
        </section>

        {error && (
          <div className="flex items-start gap-2 rounded-xl border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-destructive" />
            <span className="break-words">{error}</span>
          </div>
        )}
        <button
          type="submit"
          disabled={busy}
          className="inline-flex items-center gap-2 rounded-xl bg-primary px-5 py-3 text-sm font-semibold text-primary-foreground disabled:opacity-50"
        >
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
          Build the plan
        </button>
      </form>

      {project && (
        <section className="space-y-5 rounded-2xl border bg-card/60 p-5">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="font-display text-xl font-semibold">{project.title}</h2>
            <span className="text-sm text-muted-foreground">
              {project.summary.elements} elements · {project.summary.stages} stages · {project.total_days} days ·{' '}
              {project.courses_per_floor} brick courses per floor
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-3 rounded-xl border border-primary/40 bg-primary/5 p-3">
            <button
              type="button"
              onClick={() => navigate(`/build3d/${project.id}/walk`)}
              className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground"
            >
              <Box className="h-4 w-4" />
              Explore in 3D — walk inside
            </button>
            <p className="text-xs text-muted-foreground">
              Interactive first-person world of this finished house: walk around it, enter through the front door,
              move room to room and take the stairs between floors.
            </p>
          </div>

          <div className="grid gap-2 rounded-xl border bg-background/50 p-3 text-xs text-muted-foreground md:grid-cols-2">
            {sunSummary?.summary && (
              <p>
                <span className="font-medium text-foreground">Sunlight: </span>
                {sunSummary.summary}
              </p>
            )}
            {footprint.length === 2 && (
              <p>
                <span className="font-medium text-foreground">Footprint: </span>
                {metric
                  ? `${footprint[0]} m × ${footprint[1]} m`
                  : `${round(footprint[0] * 3.28084, 1)} ft × ${round(footprint[1] * 3.28084, 1)} ft`}
                {plotArea ? ` · plot ${metric ? `${plotArea} m²` : `${round(plotArea * 10.7639, 0)} sq ft`}` : ''}
              </p>
            )}
            {wallThicknessM && bricks && (
              <p>
                <span className="font-medium text-foreground">Bricks: </span>
                {metric ? `${wallThicknessM * 1000} mm wall` : `${round(wallThicknessM * 39.37, 1)} in wall`} ·{' '}
                {bricks.per_course} per course · ≈ {bricks.total_estimate.toLocaleString()} bricks
              </p>
            )}
          </div>

          <img
            src={mediaUrl(project.preview_url) ?? project.preview_url}
            alt="Front elevation of the planned house"
            className="w-full rounded-xl border bg-[#11151d]"
          />

          <div className="grid gap-2 md:grid-cols-2">
            {project.stages.map((stage) => (
              <div key={stage.id} className="flex items-center gap-3 rounded-xl border px-3 py-2 text-sm">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-500" />
                <span className="flex-1">{stage.label}</span>
                <span className="shrink-0 text-xs text-muted-foreground">Day {stage.day_start}-{stage.day_end}</span>
              </div>
            ))}
          </div>

          {project.stills.length > 0 && (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {project.stills.map((url) => (
                <img key={url} src={mediaUrl(url) ?? url} alt="Stage still" className="w-full rounded-xl border bg-black" />
              ))}
            </div>
          )}

          <div className="space-y-3">
            {!videoReady && (
              <button
                type="button"
                disabled={rendering}
                onClick={() => void startRender()}
                className="inline-flex items-center gap-2 rounded-xl bg-primary px-5 py-3 text-sm font-semibold text-primary-foreground disabled:opacity-50"
              >
                {rendering ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
                {rendering ? `Rendering ${progress}%` : 'Render the video'}
              </button>
            )}
            {rendering && (
              <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
                <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${progress}%` }} />
              </div>
            )}
            {project.render?.status === 'failed' && (
              <p className="text-sm text-destructive">Render failed: {project.render.error}</p>
            )}
            {project.render?.note && <p className="text-xs text-muted-foreground">{project.render.note}</p>}
            {videoReady && project.render?.backend && (
              <p className="text-xs text-muted-foreground">
                Rendered on {project.render.backend === 'kaggle-gpu' ? 'Kaggle GPU' : project.render.backend === 'kaggle-cpu' ? 'Kaggle (CPU)' : 'this computer'}
              </p>
            )}
            {videoReady && (
              <div className="space-y-2">
                <video src={mediaUrl(`/api/v1/build3d/projects/${project.id}/video`) ?? undefined} controls className="w-full rounded-xl bg-black" />
                <a
                  href={mediaUrl(`/api/v1/build3d/projects/${project.id}/video`) ?? undefined}
                  download
                  className="text-sm underline underline-offset-4"
                >
                  Download MP4
                </a>
              </div>
            )}
          </div>
        </section>
      )}
    </div>
  );
}
