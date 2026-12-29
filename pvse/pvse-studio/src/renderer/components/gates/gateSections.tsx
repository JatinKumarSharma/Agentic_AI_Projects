/**
 * Gate section definitions for the PVSE Studio human-in-the-loop gates.
 * Gate #1: design approval (character designs, environment designs, style application)
 * Gate #2: animatic + audio (storyboard/animatic, audio recording, audio processing)
 * Gate #3: final (final cut, color grade, effects)
 */

import React from 'react';

export interface GateSectionView {
  id: string;
  title: string;
  component: React.ReactNode;
  required: boolean;
  collapsible: boolean;
}

// ---------------------------------------------------------------------------
// Mock data for gate previews
// ---------------------------------------------------------------------------

const designCharacters = [
  { id: 'char-1', name: 'Alex', role: 'protagonist', rig: 'hero' },
  { id: 'char-2', name: 'Sam', role: 'antagonist', rig: 'hero' },
];

const designSettings = [
  { id: 'set-1', name: 'Laboratory', type: 'interior' },
  { id: 'set-2', name: 'City Rooftops', type: 'exterior' },
];

const styleRules = [
  { scenes: 'S1-S3', primary: 'vector', secondary: 'neon', blend: 0.5 },
  { scenes: 'S4-S6', primary: 'watercolor', secondary: undefined, blend: 0 },
];

const audioLines = [
  { character: 'Alex', text: 'We never intended this.', time: '0:00' },
  { character: 'Sam', text: 'You said this would never happen.', time: '0:03' },
  { character: 'Alex', text: 'It just did.', time: '0:07' },
];

const audioSummary = {
  mode: 'character_wise',
  lines: 3,
  overlapGroups: 1,
  crossfadeMs: 50,
  mergedFile: 'audio/dialogue-merged.wav',
};

const audioStems = [
  { name: 'dialogue', format: 'wav', channels: 1 },
  { name: 'music', format: 'wav', channels: 2 },
  { name: 'sfx', format: 'wav', channels: 2 },
];

const editSummary = {
  edits: 12,
  totalFrames: 540,
  colorLook: 'cinematic',
};

const effectSummary = {
  effects: 4,
};

// ---------------------------------------------------------------------------
// Gate 1 sections: design approval
// ---------------------------------------------------------------------------

export function gateDesignSections(): GateSectionView[] {
  return [
    {
      id: 'design-characters',
      title: 'Character Designs',
      required: true,
      collapsible: false,
      component: (
        <ul className="space-y-1 text-sm">
          {designCharacters.map(c => (
            <li key={c.id} className="flex justify-between gap-2">
              <span>{c.name} ({c.role})</span>
              <span>{c.rig}</span>
            </li>
          ))}
        </ul>
      ),
    },
    {
      id: 'design-environments',
      title: 'Environment Designs',
      required: true,
      collapsible: false,
      component: (
        <ul className="space-y-1 text-sm">
          {designSettings.map(s => (
            <li key={s.id} className="flex justify-between gap-2">
              <span>{s.name}</span>
              <span>{s.type}</span>
            </li>
          ))}
        </ul>
      ),
    },
    {
      id: 'design-style-application',
      title: 'Style Application',
      required: true,
      collapsible: false,
      component: (
        <ul className="space-y-1 text-sm">
          {styleRules.map((s, i) => (
            <li key={i}>
              Scenes {s.scenes}: {s.primary}
              {s.secondary ? ` + ${s.secondary} (${s.blend})` : ''}
            </li>
          ))}
        </ul>
      ),
    },
  ];
}

// ---------------------------------------------------------------------------
// Gate 2 sections: animatic + audio
// ---------------------------------------------------------------------------

export function gateAnimaticAudioSections(): GateSectionView[] {
  return [
    {
      id: 'animatic-storyboard',
      title: 'Storyboard / Animatic',
      required: true,
      collapsible: false,
      component: (
        <ul className="space-y-1 text-sm">
          <li>6 panels, 540 total frames</li>
        </ul>
      ),
    },
    {
      id: 'audio-recording',
      title: 'Audio Recording',
      required: true,
      collapsible: false,
      component: (
        <div className="space-y-2 text-sm">
          <div>Mode: {audioSummary.mode} • Lines: {audioSummary.lines} • Overlap groups: {audioSummary.overlapGroups} • Crossfade: {audioSummary.crossfadeMs}ms</div>
          <div>Transcript:</div>
          <ul className="space-y-1 pl-4">
            {audioLines.map((l, i) => (
              <li key={i}>
                [{l.time}] {l.character}: {l.text}
              </li>
            ))}
          </ul>
          <div>Merged audio: {audioSummary.mergedFile}</div>
        </div>
      ),
    },
    {
      id: 'audio-processing',
      title: 'Audio Processing',
      required: true,
      collapsible: false,
      component: (
        <div className="space-y-2 text-sm">
          <div>Mode: {audioSummary.mode} • Stems:</div>
          <ul className="space-y-1 pl-4">
            {audioStems.map(s => (
              <li key={s.name}>
                {s.name} ({s.format}, {s.channels}ch)
              </li>
            ))}
          </ul>
          <div>Background music ducking: enabled</div>
        </div>
      ),
    },
  ];
}

// ---------------------------------------------------------------------------
// Gate 3 sections: final
// ---------------------------------------------------------------------------

export function gateFinalSections(): GateSectionView[] {
  return [
    {
      id: 'final-cut',
      title: 'Final Cut',
      required: true,
      collapsible: false,
      component: (
        <ul className="space-y-1 text-sm">
          <li>Edits: {editSummary.edits} • Total frames: {editSummary.totalFrames}</li>
          <li>Color look: {editSummary.colorLook}</li>
        </ul>
      ),
    },
    {
      id: 'final-color-grade',
      title: 'Color Grade',
      required: true,
      collapsible: false,
      component: <div className="text-sm">Look: {editSummary.colorLook}</div>,
    },
    {
      id: 'final-effects',
      title: 'Effects',
      required: true,
      collapsible: false,
      component: <div className="text-sm">Effects: {effectSummary.effects}</div>,
    },
  ];
}
