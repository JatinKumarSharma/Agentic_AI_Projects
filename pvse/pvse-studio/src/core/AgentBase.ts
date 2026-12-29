/**
 * PVSE Studio - Base Agent Class
 * Abstract base class for all production agents
 */

import { EventEmitter } from 'events';
import {
  Agent,
  AgentProgress,
  AgentCheckpoint,
  BudgetRequirements,
  AllocatedBudgets,
  BudgetUsage,
  StageName,
  AgentName,
} from '@types';

export interface AgentConfig {
  // Common config options
  stylePreset?: string;
  styleMix?: any[];
  budgets?: any;
  [key: string]: any;
}

export abstract class BaseAgent<Input, Output, Config extends AgentConfig> extends EventEmitter implements Agent<Input, Output, Config> {
  public abstract name: AgentName;
  public abstract stage: StageName;
  public abstract requiredBudgets: BudgetRequirements;

  protected config: Config = {} as Config;
  protected allocatedBudgets: AllocatedBudgets | null = null;
  protected currentInput: Input | null = null;
  protected checkpoints: AgentCheckpoint[] = [];
  protected startTime: number = 0;
  protected progressInterval: NodeJS.Timeout | null = null;

  constructor() {
    super();
  }

  public onProgress: (progress: AgentProgress) => void = (progress) => {
    this.emit('progress', progress);
  };

  // ============================================================================
  // Main Execution
  // ============================================================================

  async execute(input: Input, config: Config, budgets: AllocatedBudgets): Promise<Output> {
    this.config = config;
    this.allocatedBudgets = budgets;
    this.currentInput = input;
    this.startTime = Date.now();

    this.emit('start', { input, config, budgets });

    try {
      // Validate budgets
      this.validateBudgets(budgets);

      // Start progress reporting
      this.startProgressReporting();

      // Execute the agent's logic
      const output = await this.run(input, config, budgets);

      // Create final checkpoint
      this.checkpoint();

      this.stopProgressReporting();
      this.emit('complete', { output });

      return output;
    } catch (error) {
      this.stopProgressReporting();
      this.emit('error', { error });
      throw error;
    }
  }

  // ============================================================================
  // Abstract Methods (to be implemented by subclasses)
  // ============================================================================

  protected abstract run(input: Input, config: Config, budgets: AllocatedBudgets): Promise<Output>;

  // ============================================================================
  // Progress Reporting
  // ============================================================================

  protected reportProgress(progress: number, currentTask: string): void {
    const progressData: AgentProgress = {
      agent: this.name,
      stage: this.stage,
      progress: Math.max(0, Math.min(1, progress)),
      currentTask,
      estimatedRemainingMs: this.estimateRemaining(progress),
      budgetUsage: this.getBudgetUsage(),
    };

    this.emit('progress', progressData);
  }

  private startProgressReporting(): void {
    this.progressInterval = setInterval(() => {
      const elapsed = Date.now() - this.startTime;
      const progress = this.getCurrentProgress();
      this.reportProgress(progress, this.getCurrentTask());
    }, 1000);
  }

  private stopProgressReporting(): void {
    if (this.progressInterval) {
      clearInterval(this.progressInterval);
      this.progressInterval = null;
    }
  }

  protected abstract getCurrentProgress(): number;
  protected abstract getCurrentTask(): string;

  protected estimateRemaining(progress: number): number {
    if (!this.allocatedBudgets) return 60000;
    if (progress <= 0) return this.allocatedBudgets.time.allocatedMinutes * 60 * 1000 || 60000;
    const elapsed = Date.now() - this.startTime;
    const estimatedTotal = elapsed / progress;
    return Math.max(0, estimatedTotal - elapsed);
  }

  protected getBudgetUsage(): BudgetUsage {
    // In a real implementation, this would query actual system metrics
    const b = this.allocatedBudgets;
    return {
      cpuPercent: b ? b.compute.cpuPercent * Math.random() : 0,
      gpuPercent: b ? b.compute.gpuPercent * Math.random() : 0,
      memoryMb: Math.random() * 2048,
      timeElapsedMs: Date.now() - this.startTime,
    };
  }

  // ============================================================================
  // Budget Validation
  // ============================================================================

  private validateBudgets(budgets: AllocatedBudgets): void {
    const req = this.requiredBudgets;
    const alloc = budgets;

    if (alloc.compute.cpuPercent < req.compute.minCpuPercent) {
      console.warn(`[${this.name}] CPU budget below minimum: ${alloc.compute.cpuPercent}% < ${req.compute.minCpuPercent}%`);
    }
    if (alloc.compute.gpuPercent < req.compute.minGpuPercent) {
      console.warn(`[${this.name}] GPU budget below minimum: ${alloc.compute.gpuPercent}% < ${req.compute.minGpuPercent}%`);
    }
    if (this.getTierValue(alloc.renderQuality.tier) < this.getTierValue(req.renderQuality.minTier)) {
      console.warn(`[${this.name}] Render tier below minimum`);
    }
    if (alloc.assetComplexity.polygonBudget < req.assetComplexity.minPolygonBudget) {
      console.warn(`[${this.name}] Polygon budget below minimum`);
    }
    if (alloc.time.allocatedMinutes < req.time.estimatedMinutes) {
      console.warn(`[${this.name}] Time budget below estimate: ${alloc.time.allocatedMinutes}min < ${req.time.estimatedMinutes}min`);
    }
  }

  private getTierValue(tier: string): number {
    const tiers = { draft: 0, preview: 1, production: 2, master: 3 };
    return tiers[tier as keyof typeof tiers] || 0;
  }

  // ============================================================================
  // Checkpointing
  // ============================================================================

  checkpoint(): AgentCheckpoint {
    const checkpoint: AgentCheckpoint = {
      agent: this.name,
      stage: this.stage,
      timestamp: Date.now(),
      state: this.getStateForCheckpoint(),
      outputHash: this.hashOutput(this.getCurrentOutput()),
    };

    this.checkpoints.push(checkpoint);
    this.emit('checkpoint', checkpoint);
    return checkpoint;
  }

  restore(checkpoint: AgentCheckpoint): void {
    if (checkpoint.agent !== this.name) {
      throw new Error(`Checkpoint agent mismatch: ${checkpoint.agent} vs ${this.name}`);
    }

    this.restoreState(checkpoint.state);
    this.emit('restored', checkpoint);
  }

  protected abstract getStateForCheckpoint(): any;
  protected abstract restoreState(state: any): void;
  protected abstract getCurrentOutput(): any;
  protected abstract hashOutput(output: any): string;

  // ============================================================================
  // Utility Methods
  // ============================================================================

  protected getBudget(key: string): number {
    if (!this.allocatedBudgets) return 0;
    const keys = key.split('.');
    let value: any = this.allocatedBudgets;
    for (const k of keys) {
      value = value?.[k];
    }
    return value ?? 0;
  }

  protected isBudgetExceeded(resource: 'cpu' | 'gpu' | 'time', threshold = 0.9): boolean {
    if (!this.allocatedBudgets) return false;
    
    switch (resource) {
      case 'cpu':
        return this.getBudgetUsage().cpuPercent > this.allocatedBudgets!.compute.cpuPercent * 0.9;
      case 'gpu':
        return this.getBudgetUsage().gpuPercent > this.allocatedBudgets!.compute.gpuPercent * 0.9;
      case 'time':
        return Date.now() - this.startTime > this.allocatedBudgets!.time.allocatedMinutes * 60 * 1000 * 0.9;
      default:
        return false;
    }
  }

  protected sleep(ms: number): Promise<void> {
    return new Promise(resolve => setTimeout(resolve, ms));
  }

  protected async withTimeout<T>(promise: Promise<T>, ms: number, errorMsg = 'Operation timed out'): Promise<T> {
    const timeout = new Promise<never>((_, reject) => 
      setTimeout(() => reject(new Error(errorMsg)), ms)
    );
    return Promise.race([promise, timeout]);
  }

  protected async withRetry<T>(
    fn: () => Promise<T>,
    retries = 3,
    delay = 1000,
    backoff = 2
  ): Promise<T> {
    let lastError: Error;
    
    for (let i = 0; i <= retries; i++) {
      try {
        return await fn();
      } catch (error) {
        lastError = error as Error;
        if (i < retries) {
          await this.sleep(delay * Math.pow(backoff, i));
        }
      }
    }
    
    throw lastError!;
  }

  // ============================================================================
  // Cleanup
  // ============================================================================

  dispose(): void {
    this.stopProgressReporting();
    this.removeAllListeners();
  }
}

// ============================================================================
// Agent Registry
// ============================================================================

export class AgentRegistry {
  private agents: Map<StageName, any> = new Map();

  register(agent: any): void {
    this.agents.set(agent.stage, agent);
  }

  get(stage: StageName): any {
    return this.agents.get(stage);
  }

  getAll(): Map<StageName, any> {
    return new Map(this.agents);
  }

  has(stage: StageName): boolean {
    return this.agents.has(stage);
  }
}

export const agentRegistry = new AgentRegistry();