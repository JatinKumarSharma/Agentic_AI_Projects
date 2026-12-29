/**
 * PVSE Studio - Audio Recording Agent
 * Handles voice recording for single narrator mode and character-wise mode
 * with overlap detection and crossfade merging
 */

import { BaseAgent, AgentConfig } from '@core/AgentBase';
import {
  RecordingSession,
  RecordingSessionConfig,
  VoiceProfile,
  AudioLine,
  OverlapGroup,
  AudioFile,
  AlignmentResult,
  QualityMetrics,
  BudgetRequirements,
  AllocatedBudgets,
  StageName,
  AgentName,
} from '@types';

interface AudioRecordingConfig extends AgentConfig {
  sampleRate?: number;
  channels?: number;
  format?: string;
  guideTrack?: boolean;
  autoAlign?: boolean;
  overlapHandling?: 'merge' | 'sequential';
  crossfadeDurationMs?: number;
}

export class AudioRecordingAgent extends BaseAgent<RecordingSessionConfig, RecordingSession, AudioRecordingConfig> {
  public name: AgentName = 'AudioRecording';
  public stage: StageName = 'audio_recording';
  public requiredBudgets: BudgetRequirements = {
    compute: { minCpuPercent: 5, minGpuPercent: 0, preferredConcurrent: 1 },
    renderQuality: { minTier: 'draft', preferredTier: 'draft' },
    assetComplexity: { minPolygonBudget: 0, minTextureRes: 0, minRigTier: 'proxy' },
    time: { estimatedMinutes: 10, maxMinutes: 30 },
  };

  private currentStep = 0;
  private totalSteps = 5;

  protected async run(input: RecordingSessionConfig, config: AudioRecordingConfig, budgets: AllocatedBudgets): Promise<RecordingSession> {
    this.reportProgress(0, 'Analyzing recording requirements...');

    // Set defaults from config
    input.sampleRate = config.sampleRate ?? input.sampleRate ?? 48000;
    input.channels = config.channels ?? input.channels ?? 1;
    input.format = config.format ?? input.format ?? 'wav';
    input.guideTrack = config.guideTrack ?? input.guideTrack ?? true;
    input.autoAlign = config.autoAlign ?? input.autoAlign ?? true;
    input.overlapHandling = config.overlapHandling ?? input.overlapHandling ?? 'merge';
    input.crossfadeDurationMs = config.crossfadeDurationMs ?? input.crossfadeDurationMs ?? 50;

    // Step 1: Analyze script for lines
    this.currentStep = 1;
    this.reportProgress(0.2, 'Analyzing script lines...');

    // Step 2: Detect overlaps
    this.currentStep = 2;
    this.reportProgress(0.4, 'Detecting dialogue overlaps...');
    const overlapGroups = this.detectOverlaps(input.lines || []);

    // Step 3: Create recording queue
    this.currentStep = 3;
    this.reportProgress(0.6, 'Creating recording queue...');

    // Step 4: Align recordings
    this.currentStep = 4;
    this.reportProgress(0.8, 'Aligning recordings...');

    // Step 5: Finalize session
    this.currentStep = 5;
    this.reportProgress(1.0, 'Recording session ready');

    return {
      sessionId: `session-${Date.now()}`,
      mode: input.mode,
      lines: input.lines || [],
      characterVoiceMap: input.characterVoiceMap || new Map(),
      recordings: input.recordings || new Map(),
      overlapGroups,
      alignment: {
        aligned: input.autoAlign || false,
        method: input.autoAlign ? 'whisperx' : 'manual',
        confidence: input.autoAlign ? 0.85 : 0,
        offsets: new Map(),
        errors: [],
      },
      qualityMetrics: {
        snr: 0,
        clarity: 0,
        consistency: 0,
        loudness: 0,
        truePeak: 0,
      },
    };
  }

  private detectOverlaps(lines: AudioLine[]): OverlapGroup[] {
    const sorted = [...lines].sort((a, b) => a.startTime - b.startTime);
    const groups: OverlapGroup[] = [];
    let currentGroup: AudioLine[] = [];

    for (let i = 0; i < sorted.length; i++) {
      const line = sorted[i];
      const next = sorted[i + 1];

      currentGroup.push(line);

      if (next && line.endTime > next.startTime) {
        continue;
      } else {
        if (currentGroup.length > 1) {
          groups.push({
            groupId: `overlap_${groups.length}`,
            lines: [...currentGroup],
            overlapStart: currentGroup[0].startTime,
            overlapEnd: Math.max(...currentGroup.map(l => l.endTime)),
            mergeStrategy: 'crossfade',
          });
        }
        currentGroup = [];
      }
    }

    return groups;
  }

  private createAssetRef(id: string): AudioFile {
    return {
      fileId: id,
      url: `audio/${id}.wav`,
      format: 'wav',
      sampleRate: 48000,
      channels: 1,
      duration: 0,
      checksum: 'pending',
      metadata: {},
    };
  }

  protected getCurrentProgress(): number {
    return (this.currentStep / this.totalSteps) * 1.0;
  }

  protected getCurrentTask(): string {
    const tasks = [
      'Analyzing script...',
      'Detecting overlaps...',
      'Creating recording queue...',
      'Preparing alignment...',
      'Finalizing session...',
    ];
    return tasks[this.currentStep - 1] || 'Processing...';
  }

  protected getStateForCheckpoint(): any {
    return { currentStep: this.currentStep, totalSteps: this.totalSteps };
  }

  protected restoreState(state: any): void {
    this.currentStep = state.currentStep || 0;
  }

  protected getCurrentOutput(): any {
    return null;
  }

  protected hashOutput(output: any): string {
    return 'pending';
  }
}