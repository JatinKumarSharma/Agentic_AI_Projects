import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft, ArrowRight, CheckCircle2, Zap, Sparkles, Image, UserRound, Film, Settings } from 'lucide-react';
import type { ProductionConfig, StylePresetName } from '@/types';

const STEPS = [
  { id: 'basics', title: 'Basics', icon: Zap, description: 'Title, goal, audience' },
  { id: 'input', title: 'Input', icon: Sparkles, description: 'Script, synopsis, or bullets' },
  { id: 'style', title: 'Style', icon: Image, description: 'Visual style & mixing' },
  { id: 'audio', title: 'Audio', icon: UserRound, description: 'Recording mode & voices' },
  { id: 'budgets', title: 'Budgets', icon: Settings, description: 'Resource allocation' },
  { id: 'review', title: 'Review', icon: Film, description: 'Confirm & create' },
];

const STYLE_PRESETS: { value: StylePresetName; label: string; description: string }[] = [
  { value: 'vector', label: 'Clean Vector', description: 'Professional flat graphics' },
  { value: 'motion_graphics', label: 'Motion Graphics', description: 'Kinetic typography & shapes' },
  { value: 'simple', label: 'Simple Flat', description: 'Minimal flat shapes' },
  { value: 'flat', label: 'Flat Design', description: 'Solid colors, no gradients' },
  { value: 'cutout', label: 'Paper Cutout', description: 'Collage/paper texture' },
  { value: 'whiteboard', label: 'Whiteboard', description: 'Hand-drawn style' },
  { value: 'silhouette', label: 'Silhouette', description: 'Solid shapes only' },
  { value: 'line_art', label: 'Ink Line Art', description: 'Pen/ink drawing style' },
  { value: 'isometric', label: 'Isometric 2.5D', description: '3D-ish isometric view' },
  { value: 'claymation', label: 'Claymation', description: 'Clay stop-motion look' },
  { value: 'paper', label: 'Paper Craft', description: 'Paper texture & folds' },
  { value: 'pop_up', label: 'Pop-Up Book', description: '3D pop-up book style' },
  { value: 'cel_shaded', label: 'Cel Shaded (Anime)', description: 'Anime/cel shading' },
  { value: 'watercolor', label: 'Watercolor', description: 'Watercolor painting' },
  { value: 'sketch', label: 'Pencil Sketch', description: 'Rough pencil/charcoal' },
  { value: 'retro', label: 'Retro Pixel', description: '80s/90s retro' },
  { value: 'glitch', label: 'Digital Glitch', description: 'Glitch effects' },
  { value: 'neon', label: 'Neon Cyberpunk', description: 'Neon sign style' },
  { value: 'abstract', label: 'Abstract Geometric', description: 'Geometric shapes' },
  { value: 'particle', label: 'Particle System', description: 'Particle effects' },
  { value: 'data_viz', label: 'Data Visualization', description: 'Charts & infographics' },
];

const GOAL_OPTIONS = [
  { value: 'explain_concept', label: 'Explain a Concept', description: 'Educational, clear visuals' },
  { value: 'tell_story', label: 'Tell a Story', description: 'Narrative, emotional engagement' },
  { value: 'marketing', label: 'Marketing Video', description: 'Promotional, persuasive' },
  { value: 'educational_series', label: 'Educational Series', description: 'Multi-episode course' },
  { value: 'social_short', label: 'Social Media Short', description: 'Vertical, fast-paced' },
];

export function ProjectWizardPage() {
  const navigate = useNavigate();
  const [currentStep, setCurrentStep] = useState(0);
  const [config, setConfig] = useState<ProductionConfig>({
    project: {
      title: '',
      goal: 'explain_concept',
      targetAudience: '',
      maxDurationSeconds: 300,
    },
    input: {
      type: 'bullet_points',
      content: '',
    },
    style: {
      preset: 'vector',
      mix: [],
    },
    audio: {
      recording: {
        mode: 'single_narrator',
        sampleRate: 48000,
        channels: 1,
        format: 'wav',
        guideTrack: true,
        autoAlign: true,
        overlapHandling: 'merge',
        crossfadeDurationMs: 50,
      },
      processing: {
        noiseReduction: true,
        noiseReductionStrength: 0.5,
        normalizeLUFS: -16,
        truePeakLimit: -1.0,
        speedRange: [0.8, 1.2],
      },
      backgroundMusic: {
        enabled: false,
        fileRef: undefined as any,
        duckingRatio: -18,
        fadeInOut: 2.0,
        loopDetection: true,
        beatAlign: true,
      },
    },
    budgets: {
      compute: { cpuPercent: 70, gpuPercent: 80, maxConcurrentRenders: 4 },
      renderQuality: { defaultTier: 'preview', heroShotTier: 'production', maxTierPerProject: 'production' },
      assetComplexity: { maxPolygonBudget: 50000, maxTextureResolution: 2048, maxRigComplexity: 'hero', maxCharactersPerScene: 3 },
      time: { maxWallClockMinutes: 60, stageTimeouts: new Map() },
    },
    continuity: {
      seriesMode: false,
      reuseCharacters: [],
      reuseEnvironments: [],
    },
    approval: {
      gate1: true,
      gate2: true,
      gate3: true,
      autoApproveIfUnderBudget: false,
    },
    learning: {
      enabled: true,
      embeddingModel: 'all-MiniLM-L6-v2',
      updateFrequency: 'per_gate',
      decayFactor: 0.99,
      minSamplesForPattern: 3,
      privacy: { localOnly: true, exportFormat: 'json', allowReset: true },
    },
    gates: {
      style: 'modal_overlay',
      showPreferenceImpact: true,
      requireAllSections: true,
      allowPartialApprove: false,
    },
  });

  const canGoNext = () => {
    switch (STEPS[currentStep].id) {
      case 'basics':
        return !!config.project.title && !!config.project.goal;
      case 'input':
        return !!config.input.content && config.input.content.trim().length > 0;
      case 'style':
        return !!config.style.preset;
      case 'audio':
        return true;
      case 'budgets':
        return true;
      case 'review':
        return true;
      default:
        return true;
    }
  };

  const handleNext = () => {
    if (currentStep < STEPS.length - 1) {
      setCurrentStep(currentStep + 1);
    } else {
      createProject();
    }
  };

  const handleBack = () => {
    if (currentStep > 0) {
      setCurrentStep(currentStep - 1);
    } else {
      navigate('/');
    }
  };

  const createProject = async () => {
    console.log('Creating project with config:', config);
    alert('Project created! (Demo - would start production)');
    navigate('/');
  };

  const renderStepContent = () => {
    switch (STEPS[currentStep].id) {
      case 'basics':
        return (
          <div className="space-y-6">
            <h2 className="text-lg font-semibold">Project Basics</h2>
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium mb-1">Project Title</label>
                <input
                  type="text"
                  className="w-full rounded-md border p-2"
                  value={config.project.title}
                  onChange={(e) => setConfig({ ...config, project: { ...config.project, title: e.target.value } })}
                  placeholder="My Animation Project"
                />
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Goal</label>
                <select
                  className="w-full rounded-md border p-2"
                  value={config.project.goal}
                  onChange={(e) => setConfig({ ...config, project: { ...config.project, goal: e.target.value as any } })}
                >
                  {GOAL_OPTIONS.map(opt => (
                    <option key={opt.value} value={opt.value}>{opt.label}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Target Audience</label>
                <input
                  type="text"
                  className="w-full rounded-md border p-2"
                  value={config.project.targetAudience}
                  onChange={(e) => setConfig({ ...config, project: { ...config.project, targetAudience: e.target.value } })}
                  placeholder="e.g., undergraduate CS students"
                />
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Max Duration (seconds)</label>
                <input
                  type="number"
                  className="w-full rounded-md border p-2"
                  value={config.project.maxDurationSeconds}
                  onChange={(e) => setConfig({ ...config, project: { ...config.project, maxDurationSeconds: parseInt(e.target.value) } })}
                />
              </div>
            </div>
          </div>
        );
      case 'input':
        return (
          <div className="space-y-6">
            <h2 className="text-lg font-semibold">Input Content</h2>
            <div>
              <label className="block text-sm font-medium mb-1">Input Type</label>
              <select
                className="w-full rounded-md border p-2"
                value={config.input.type}
                onChange={(e) => setConfig({ ...config, input: { ...config.input, type: e.target.value as any } })}
              >
                <option value="screenplay">Full Screenplay</option>
                <option value="synopsis">Short Synopsis</option>
                <option value="bullet_points">Bullet Points</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Content</label>
              <textarea
                className="w-full rounded-md border p-3 min-h-[200px]"
                value={config.input.content}
                onChange={(e) => setConfig({ ...config, input: { ...config.input, content: e.target.value } })}
                placeholder="Paste your screenplay, synopsis, or bullet points here..."
              />
            </div>
          </div>
        );
      case 'style':
        return (
          <div className="space-y-6">
            <h2 className="text-lg font-semibold">Visual Style</h2>
            <div>
              <label className="block text-sm font-medium mb-1">Style Preset</label>
              <select
                className="w-full rounded-md border p-2"
                value={config.style.preset}
                onChange={(e) => setConfig({ ...config, style: { ...config.style, preset: e.target.value as any } })}
              >
                {STYLE_PRESETS.map(preset => (
                  <option key={preset.value} value={preset.value}>{preset.label}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Style Mixing (Optional)</label>
              <p className="text-sm text-muted-foreground mb-2">Add secondary styles for specific scenes</p>
              <button className="text-sm text-primary hover:underline">Add Style Mix Rule</button>
            </div>
          </div>
        );
      case 'audio':
        return (
          <div className="space-y-6">
            <h2 className="text-lg font-semibold">Audio Settings</h2>
            <div>
              <label className="block text-sm font-medium mb-1">Recording Mode</label>
              <div className="space-y-2">
                <label className="flex items-center gap-2">
                  <input
                    type="radio"
                    name="recordingMode"
                    checked={config.audio.recording.mode === 'single_narrator'}
                    onChange={() => setConfig({ ...config, audio: { ...config.audio, recording: { ...config.audio.recording, mode: 'single_narrator' } } })}
                  />
                  <span>Single Narrator - One voice for entire video</span>
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="radio"
                    name="recordingMode"
                    checked={config.audio.recording.mode === 'character_wise'}
                    onChange={() => setConfig({ ...config, audio: { ...config.audio, recording: { ...config.audio.recording, mode: 'character_wise' } } })}
                  />
                  <span>Character-wise - Different voices per character</span>
                </label>
              </div>
            </div>
          </div>
        );
      case 'budgets':
        return (
          <div className="space-y-6">
            <h2 className="text-lg font-semibold">Resource Budgets</h2>
            <div className="grid gap-4 md:grid-cols-2">
              <div>
                <label className="block text-sm font-medium mb-1">CPU %</label>
                <input
                  type="number"
                  min="10"
                  max="100"
                  className="w-full rounded-md border p-2"
                  value={config.budgets.compute.cpuPercent}
                  onChange={(e) => setConfig({ ...config, budgets: { ...config.budgets, compute: { ...config.budgets.compute, cpuPercent: parseInt(e.target.value) } } })}
                />
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">GPU %</label>
                <input
                  type="number"
                  min="10"
                  max="100"
                  className="w-full rounded-md border p-2"
                  value={config.budgets.compute.gpuPercent}
                  onChange={(e) => setConfig({ ...config, budgets: { ...config.budgets, compute: { ...config.budgets.compute, gpuPercent: parseInt(e.target.value) } } })}
                />
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Max Concurrent Renders</label>
                <input
                  type="number"
                  min="1"
                  max="8"
                  className="w-full rounded-md border p-2"
                  value={config.budgets.compute.maxConcurrentRenders}
                  onChange={(e) => setConfig({ ...config, budgets: { ...config.budgets, compute: { ...config.budgets.compute, maxConcurrentRenders: parseInt(e.target.value) } } })}
                />
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Default Render Tier</label>
                <select
                  className="w-full rounded-md border p-2"
                  value={config.budgets.renderQuality.defaultTier}
                  onChange={(e) => setConfig({ ...config, budgets: { ...config.budgets, renderQuality: { ...config.budgets.renderQuality, defaultTier: e.target.value as any } } })}
                >
                  <option value="draft">Draft</option>
                  <option value="preview">Preview</option>
                  <option value="production">Production</option>
                  <option value="master">Master</option>
                </select>
              </div>
            </div>
          </div>
        );
      case 'review':
        return (
          <div className="space-y-6">
            <h2 className="text-lg font-semibold">Review & Create</h2>
            <div className="rounded-lg border p-4 bg-muted/50">
              <h3 className="font-medium mb-2">Project Summary</h3>
              <dl className="space-y-2 text-sm">
                <div className="flex justify-between"><dt>Title</dt><dd className="font-medium">{config.project.title || 'Untitled'}</dd></div>
                <div className="flex justify-between"><dt>Goal</dt><dd>{GOAL_OPTIONS.find(g => g.value === config.project.goal)?.label || config.project.goal}</dd></div>
                <div className="flex justify-between"><dt>Audience</dt><dd>{config.project.targetAudience || 'Not specified'}</dd></div>
                <div className="flex justify-between"><dt>Duration</dt><dd>{config.project.maxDurationSeconds}s</dd></div>
                <div className="flex justify-between"><dt>Style</dt><dd>{STYLE_PRESETS.find(s => s.value === config.style.preset)?.label || config.style.preset}</dd></div>
                <div className="flex justify-between"><dt>Audio Mode</dt><dd>{config.audio.recording.mode === 'single_narrator' ? 'Single Narrator' : 'Character-wise'}</dd></div>
              </dl>
            </div>
          </div>
        );
      default:
        return <div className="space-y-6"><h2 className="text-lg font-semibold">Step content</h2><p className="text-muted-foreground">Each step would have its own form component</p></div>;
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Progress Bar */}
      <div className="mb-8">
        <div className="flex items-center justify-between">
          {STEPS.map((step, index) => (
            <div key={step.id} className="flex flex-col items-center flex-1 relative">
              <div
                className={`flex h-10 w-10 items-center justify-center rounded-full border-2 transition-colors ${
                  index < currentStep
                    ? 'bg-primary border-primary text-primary-foreground'
                    : index === currentStep
                    ? 'bg-primary border-primary text-primary-foreground'
                    : 'bg-background border-muted text-muted-foreground'
                }`}
              >
                {index < currentStep ? (
                  <CheckCircle2 className="h-5 w-5" />
                ) : (
                  <span className="text-sm font-medium">{index + 1}</span>
                )}
              </div>
              <div className="mt-2 text-center">
                <p className={`text-sm font-medium ${index <= currentStep ? 'text-foreground' : 'text-muted-foreground'}`}>{step.title}</p>
                <p className="text-xs text-muted-foreground">{step.description}</p>
              </div>
              {index < STEPS.length - 1 && (
                <div
                  className="absolute top-5 left-[50%] right-0 h-1 bg-muted"
                  style={{ left: '50%', width: '100%' }}
                />
              )}
            </div>
          ))}
        </div>
      </div>

      <div className="rounded-xl border bg-card p-6 shadow-sm min-h-[400px]">
        {renderStepContent()}
      </div>

      {/* Navigation */}
      <div className="flex justify-between">
        <button
          onClick={handleBack}
          disabled={currentStep === 0}
          className="inline-flex items-center gap-2 rounded-md border px-4 py-2 text-sm hover:bg-accent disabled:opacity-50"
        >
          <ArrowLeft className="h-4 w-4" /> Back
        </button>
        <button
          onClick={handleNext}
          disabled={!canGoNext()}
          className="inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground shadow hover:bg-primary/90 disabled:opacity-50"
        >
          {currentStep === STEPS.length - 1 ? 'Create Project' : 'Next'}
          <ArrowRight className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}