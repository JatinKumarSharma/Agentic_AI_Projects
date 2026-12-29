/**
 * PVSE Studio - Effects Agent
 * Creates effect instances (particles, simulations, magic, sci-fi, natural,
 * motion graphics, transitions, text, logo) over shots and panels.
 */

import { BaseAgent, AgentConfig } from '@core/AgentBase';
import {
  EffectInstance,
  Animatic,
  BudgetRequirements,
  AllocatedBudgets,
  StageName,
  AgentName,
} from '@types';

interface EffectsConfig extends AgentConfig {
  effectTypes?: EffectInstance['type'][];
}

export class EffectsAgent extends BaseAgent<Animatic, EffectInstance[], EffectsConfig> {
  public name: AgentName = 'Effects';
  public stage: StageName = 'effects';
  public requiredBudgets: BudgetRequirements = {
    compute: { minCpuPercent: 5, minGpuPercent: 10, preferredConcurrent: 2 },
    renderQuality: { minTier: 'draft', preferredTier: 'preview' },
    assetComplexity: { minPolygonBudget: 0, minTextureRes: 0, minRigTier: 'proxy' },
    time: { estimatedMinutes: 5, maxMinutes: 10 },
  };

  private currentStep = 0;
  private totalSteps = 3;

  protected async run(input: Animatic, config: EffectsConfig, budgets: AllocatedBudgets): Promise<EffectInstance[]> {
    this.reportProgress(0, 'Analyzing animatic for effect opportunities...');

    // Step 1: Discover opportunities from panels/annotations
    this.currentStep = 1;
    this.reportProgress(0.33, 'Discovering effect opportunities...');
    const opportunities = this.discoverOpportunities(input);

    // Step 2: Instantiate effect instances
    this.currentStep = 2;
    this.reportProgress(0.66, 'Instantiating effects...');
    const instances = opportunities.map((opp, idx) =>
      this.createInstance(opp, idx)
    );

    this.reportProgress(1.0, 'Effects complete');
    return instances;
  }

  private discoverOpportunities(input: Animatic): { shotId: string; frame: number; type: EffectInstance['type']; parameters: Record<string, unknown> }[] {
    const ops: { shotId: string; frame: number; type: EffectInstance['type']; parameters: Record<string, unknown> }[] = [];

    input.panels.forEach((panel, idx) => {
      const frame = idx * 90;
      if (panel.annotations) {
        panel.annotations.forEach((annotation) => {
          if (annotation.type === 'camera_move') {
            ops.push({ shotId: panel.shotId, frame, type: 'motion_graphics', parameters: { camera_move: annotation.text } });
          } else if (annotation.type === 'character_action') {
            ops.push({ shotId: panel.shotId, frame, type: 'simulation', parameters: { action: annotation.text } });
          }
        });
      }
      // Scene transitions produce transition effects
      if (idx < input.panels.length - 1) {
        ops.push({ shotId: panel.shotId, frame, type: 'transition', parameters: { transition: 'cut' } });
      }
    });

    return ops;
  }

  private createInstance(
    op: { shotId: string; frame: number; type: EffectInstance['type']; parameters: Record<string, unknown> },
    idx: number
  ): EffectInstance {
    return {
      effectId: `effect-auto-${idx}`,
      type: op.type,
      shotId: op.shotId,
      startFrame: op.frame,
      endFrame: op.frame + 90,
      parameters: op.parameters,
      renderOrder: idx,
    };
  }

  protected getCurrentProgress(): number {
    return (this.currentStep / this.totalSteps) * 1.0;
  }

  protected getCurrentTask(): string {
    const tasks = [
      'Analyzing animatic...',
      'Discovering effects...',
      'Instantiating effect instances...',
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
