/**
 * PVSE Studio - Storyboard Artist Agent
 * Creates storyboard panels and animatics with timing and annotations
 */

import { BaseAgent, AgentConfig } from '@core/AgentBase';
import {
  Animatic,
  StoryboardPanel,
  AudioCueRef,
  BudgetRequirements,
  AllocatedBudgets,
  StageName,
  AgentName,
} from '@types';

interface StoryboardArtistConfig extends AgentConfig {
  panelStyle?: string;
  showAnnotations?: boolean;
}

export class StoryboardArtistAgent extends BaseAgent<any, Animatic, StoryboardArtistConfig> {
  public name: AgentName = 'StoryboardArtist';
  public stage: StageName = 'storyboarding';
  public requiredBudgets: BudgetRequirements = {
    compute: { minCpuPercent: 5, minGpuPercent: 5, preferredConcurrent: 1 },
    renderQuality: { minTier: 'draft', preferredTier: 'preview' },
    assetComplexity: { minPolygonBudget: 5000, minTextureRes: 512, minRigTier: 'proxy' },
    time: { estimatedMinutes: 5, maxMinutes: 10 },
  };

  private currentStep = 0;
  private totalSteps = 3;

  protected async run(input: any, config: StoryboardArtistConfig, budgets: AllocatedBudgets): Promise<Animatic> {
    this.reportProgress(0, 'Analyzing shots for storyboarding...');

    const shots = input.shots || input.directorPlan?.shotList || [];
    const panelStyle = config.panelStyle || 'sketch';

    this.reportProgress(0.33, 'Creating storyboard panels...');

    const panels: StoryboardPanel[] = shots.map((shot: any, idx: number) => ({
      panelId: `panel-${shot.shotId}`,
      shotId: shot.shotId,
      order: shot.shotNumber || idx + 1,
      imageRef: this.createAssetRef(`panel-${shot.shotId}`),
      durationFrames: shot.duration_frames || 90,
      annotations: this.createAnnotations(shot),
      audioCue: this.createAudioCue(shot),
    }));

    this.reportProgress(0.66, 'Assembling animatic...');

    const totalDuration = panels.reduce((sum, p) => sum + p.durationFrames, 0);

    this.reportProgress(1.0, 'Animatic complete');

    return {
      panels,
      totalDurationFrames: totalDuration,
      scratchAudioRef: this.createAssetRef('scratch-audio'),
      pacingMap: new Map(panels.map(p => [p.panelId, p.durationFrames])),
    };
  }

  private createAnnotations(shot: any): any[] {
    return [
      {
        type: 'camera_move' as const,
        text: shot.camera?.type || 'static',
        position: { x: 0.5, y: 0.1 },
        color: '#333333',
      },
      {
        type: 'character_action' as const,
        text: 'Character performance',
        position: { x: 0.5, y: 0.8 },
        color: '#666666',
      },
    ];
  }

  private createAudioCue(shot: any): AudioCueRef | undefined {
    if (shot.layers && shot.layers.length > 0) {
      return {
        cueId: `audio-${shot.shotId}`,
        type: 'dialogue',
        startFrame: 0,
        durationFrames: shot.duration_frames || 90,
      };
    }
    return undefined;
  }

  private createAssetRef(id: string): any {
    return {
      assetId: id,
      version: 'v1.0.0',
      url: `assets/${id}.png`,
      checksum: 'pending',
      metadata: {},
    };
  }

  protected getCurrentProgress(): number {
    return (this.currentStep / this.totalSteps) * 1.0;
  }

  protected getCurrentTask(): string {
    const tasks = [
      'Analyzing shots...',
      'Creating storyboard panels...',
      'Assembling animatic...',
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