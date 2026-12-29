/**
 * PVSE Studio - Editor Agent
 * Converts animatic panels into edit decisions, a rough cut, and a fine cut
 * with a color grade and effect instances.
 */

import { BaseAgent, AgentConfig } from '@core/AgentBase';
import {
  RoughCut,
  FineCut,
  EditDecision,
  EffectInstance,
  Animatic,
  ColorGrade,
  BudgetRequirements,
  AllocatedBudgets,
  StageName,
  AgentName,
} from '@types';

interface EditorConfig extends AgentConfig {
  colorLook?: ColorGrade['look'];
  applyEffects?: boolean;
}

export class EditorAgent extends BaseAgent<Animatic, FineCut, EditorConfig> {
  public name: AgentName = 'Editor';
  public stage: StageName = 'editing';
  public requiredBudgets: BudgetRequirements = {
    compute: { minCpuPercent: 5, minGpuPercent: 0, preferredConcurrent: 1 },
    renderQuality: { minTier: 'draft', preferredTier: 'preview' },
    assetComplexity: { minPolygonBudget: 0, minTextureRes: 0, minRigTier: 'proxy' },
    time: { estimatedMinutes: 5, maxMinutes: 10 },
  };

  private currentStep = 0;
  private totalSteps = 4;

  protected async run(input: Animatic, config: EditorConfig, budgets: AllocatedBudgets): Promise<FineCut> {
    this.reportProgress(0, 'Analyzing animatic panels...');

    // Step 1: Build edit decisions
    this.currentStep = 1;
    this.reportProgress(0.25, 'Building edit decisions...');
    const edits = this.buildEditDecisions(input);

    // Step 2: Rough cut
    this.currentStep = 2;
    this.reportProgress(0.5, 'Composing rough cut...');
    const roughCut: RoughCut = {
      edits,
      totalDurationFrames: edits.reduce((sum, e) => sum + (e.outFrame - e.inFrame), 0),
      audioStems: (input as any).audioStems || (input as any).audioStemsRef || this.createEmptyStems(),
      tempColorGrade: true,
    };

    // Step 3: Fine cut with color grade
    this.currentStep = 3;
    this.reportProgress(0.75, 'Applying color grade...');
    const colorGrade: ColorGrade = this.createColorGrade(config.colorLook);

    // Step 4: Add effects
    this.currentStep = 4;
    this.reportProgress(0.9, 'Adding effect instances...');
    const effects = this.buildEffectInstances(input);

    this.reportProgress(1.0, 'Fine cut complete');
    return {
      edits,
      totalDurationFrames: roughCut.totalDurationFrames,
      audioStems: roughCut.audioStems,
      colorGrade,
      effects,
    };
  }

  private buildEditDecisions(input: Animatic): EditDecision[] {
    const edits: EditDecision[] = [];
    input.panels.forEach((panel, idx) => {
      edits.push({
        editId: `edit-${idx}`,
        shotId: panel.shotId,
        inFrame: idx * 90,
        outFrame: idx * 90 + (panel.durationFrames || 90) - 1,
        transition: {
          type: 'cut',
          durationFrames: 12,
          easing: 'linear',
          styleAware: true,
        },
        notes: `Panel ${panel.order} of ${input.panels.length}`,
      });
    });
    return edits;
  }

  private buildEffectInstances(input: Animatic): EffectInstance[] {
    const instances: EffectInstance[] = [];
    input.panels.forEach((panel, idx) => {
      if (panel.annotations && panel.annotations.length > 0) {
        panel.annotations.forEach((annotation, aIdx) => {
          instances.push({
            effectId: `effect-${idx}-${aIdx}`,
            type: 'motion_graphics',
            shotId: panel.shotId,
            startFrame: idx * 90,
            endFrame: idx * 90 + (panel.durationFrames || 90) - 1,
            parameters: { annotationType: annotation.type },
            renderOrder: aIdx,
          });
        });
      }
    });
    return instances;
  }

  private createColorGrade(look?: ColorGrade['look']): ColorGrade {
    return {
      gradeId: 'grade-default',
      primaryCorrection: {
        exposure: 0,
        contrast: 1,
        highlights: 1,
        shadows: 1,
        whites: 1,
        blacks: 1,
        saturation: 1,
        temperature: 0,
        tint: 0,
      },
      secondaryCorrections: [],
      look: look || 'modern',
    };
  }

  private createEmptyStems() {
    return {
      dialogue: {
        fileId: 'dialogue-empty',
        url: 'audio/dialogue-empty.wav',
        format: 'wav',
        sampleRate: 48000,
        channels: 1,
        duration: 0,
        checksum: 'pending',
        metadata: {},
      },
      music: {
        fileId: 'music-empty',
        url: 'audio/music-empty.wav',
        format: 'wav',
        sampleRate: 48000,
        channels: 2,
        duration: 0,
        checksum: 'pending',
        metadata: {},
      },
      sfx: {
        fileId: 'sfx-empty',
        url: 'audio/sfx-empty.wav',
        format: 'wav',
        sampleRate: 48000,
        channels: 2,
        duration: 0,
        checksum: 'pending',
        metadata: {},
      },
    };
  }

  protected getCurrentProgress(): number {
    return (this.currentStep / this.totalSteps) * 1.0;
  }

  protected getCurrentTask(): string {
    const tasks = [
      'Analyzing animatic...',
      'Building edit decisions...',
      'Composing rough cut...',
      'Applying color grade...',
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
