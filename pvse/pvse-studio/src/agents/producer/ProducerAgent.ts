/**
 * PVSE Studio - Producer Agent
 * Finalizes the production: assembles the full ProductionState from all
 * stage outputs, computes budget usage, and emits the final production record.
 */

import { BaseAgent, AgentConfig } from '@core/AgentBase';
import {
  ProductionState,
  NormalizedNarrative,
  BudgetRequirements,
  AllocatedBudgets,
  StageName,
  AgentName,
  Timestamp,
} from '@types';

interface ProducerConfig extends AgentConfig {
  finalizeColorLook?: string;
}

export class ProducerAgent extends BaseAgent<any, ProductionState, ProducerConfig> {
  public name: AgentName = 'Producer';
  public stage: StageName = 'finalizing';
  public requiredBudgets: BudgetRequirements = {
    compute: { minCpuPercent: 10, minGpuPercent: 0, preferredConcurrent: 1 },
    renderQuality: { minTier: 'draft', preferredTier: 'production' },
    assetComplexity: { minPolygonBudget: 0, minTextureRes: 0, minRigTier: 'proxy' },
    time: { estimatedMinutes: 5, maxMinutes: 15 },
  };

  private currentStep = 0;
  private totalSteps = 4;

  protected async run(input: any, config: ProducerConfig, budgets: AllocatedBudgets): Promise<ProductionState> {
    this.reportProgress(0, 'Validating pipeline outputs...');

    // Step 1: Validate required stage outputs exist
    this.currentStep = 1;
    this.reportProgress(0.25, 'Validating stage outputs...');
    this.validatePipeline(input);

    // Step 2: Assemble production state
    this.currentStep = 2;
    this.reportProgress(0.5, 'Assembling production state...');
    const state = this.assembleState(input, budgets);

    // Step 3: Apply budget usage
    this.currentStep = 3;
    this.reportProgress(0.75, 'Computing budget usage...');
    this.applyBudgetUsage(state, input);

    // Step 4: Mark production complete
    this.currentStep = 4;
    this.reportProgress(1.0, 'Marking production complete...');
    state.status = 'completed';
    state.completedAt = Date.now();

    return state;
  }

  private validatePipeline(input: any): void {
    const required = ['screenplay', 'directorPlan', 'characterPackages', 'animationPlans', 'animatic', 'fineCut'];
    for (const key of required) {
      if (input[key] === undefined) {
        console.warn(`[Producer] Missing expected stage output: ${key}`);
      }
    }
  }

  private assembleState(input: any, budgets: AllocatedBudgets): ProductionState {
    const now = Date.now();
    return {
      productionId: input.productionId || `prod-${now}`,
      projectId: input.projectId || 'project-default',
      status: 'initializing',
      currentStage: 'finalizing',
      narrative: input.narrative || ({} as NormalizedNarrative),
      screenplay: input.screenplay,
      directorPlan: input.directorPlan,
      characterPackages: input.characterPackages || new Map(),
      environmentPackages: input.environmentPackages || new Map(),
      animationPlans: input.animationPlans || new Map(),
      animatic: input.animatic,
      audioSession: input.audioSession,
      processedAudio: input.processedAudio,
      roughCut: input.roughCut,
      fineCut: input.fineCut,
      budgets: {
        compute: { cpuPercent: budgets.compute.cpuPercent, gpuPercent: budgets.compute.gpuPercent, maxConcurrentRenders: budgets.compute.maxConcurrent },
        renderQuality: { defaultTier: budgets.renderQuality.tier, heroShotTier: budgets.renderQuality.tier, maxTierPerProject: budgets.renderQuality.maxTier },
        assetComplexity: { maxPolygonBudget: budgets.assetComplexity.polygonBudget, maxTextureResolution: budgets.assetComplexity.textureRes, maxRigComplexity: budgets.assetComplexity.rigTier, maxCharactersPerScene: (input.budgets?.assetComplexity?.maxCharactersPerScene ?? 0) },
        time: { maxWallClockMinutes: budgets.time.allocatedMinutes, stageTimeouts: new Map() },
      },
      budgetAllocations: input.budgetAllocations || new Map(),
      feedbackEvents: input.feedbackEvents || [],
      preferenceModelVersion: input.preferenceModelVersion || 1,
      createdAt: now,
      updatedAt: now,
    };
  }

  private applyBudgetUsage(state: ProductionState, input: any): void {
    // Record aggregate budget usage from allocations
    if (input.budgetAllocations) {
      for (const [stage, alloc] of input.budgetAllocations) {
        const usage = (input.budgetUsage as any)?.[stage];
        if (usage) {
          state.budgetAllocations.set(stage, alloc);
        }
      }
    }
  }

  protected getCurrentProgress(): number {
    return (this.currentStep / this.totalSteps) * 1.0;
  }

  protected getCurrentTask(): string {
    const tasks = [
      'Validating outputs...',
      'Assembling production state...',
      'Computing budget usage...',
      'Finalizing production...',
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
