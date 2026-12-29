/**
 * PVSE Studio - Producer Orchestrator
 * Central coordinator that manages budgets, executes pipeline stages, and handles gates
 */

import { EventEmitter } from 'events';
import {
  ProductionState,
  NormalizedNarrative,
  ProducerBudgets,
  AllocatedBudgets,
  BudgetRequirements,
  StageName,
  AgentName,
  Agent,
  AgentProgress,
  ProductionConfig,
  ProductionStatus,
  GateNumber,
  GateReviewData,
  GateSection,
  FeedbackEvent,
  BudgetUsage,
  AgentCheckpoint,
} from '@types';
import { createDatabaseService, DatabaseService } from '@db/Database';
import { PreferenceModel } from '@learning/preferences/PreferenceModel';
import { FeedbackCollector } from '@learning/feedback/FeedbackCollector';
import { EmbeddingEngine } from '@learning/embeddings/EmbeddingEngine';

export class ProducerOrchestrator extends EventEmitter {
  private dbInitPromise: Promise<void>;
  private db!: DatabaseService;
  private preferenceModel!: PreferenceModel;
  private feedbackCollector!: FeedbackCollector;
  private embeddingEngine: any;
  private agents: Map<StageName, Agent<any, any, any>> = new Map();
  private currentProduction: ProductionState | null = null;
  private budgets: ProducerBudgets;
  private config: ProductionConfig;
  private userId: string;

  constructor(config: ProductionConfig, userId: string, dataDir?: string) {
    super();
    this.config = config;
    this.userId = userId;
    this.budgets = config.budgets;

    // Initialize services (db creation is async)
    this.dbInitPromise = this.initializeServices(dataDir);
  }

  private async initializeServices(dataDir?: string): Promise<void> {
    this.db = await createDatabaseService(dataDir);
    this.embeddingEngine = new (require('@learning/embeddings/EmbeddingEngine').EmbeddingEngine)();
    this.preferenceModel = new PreferenceModel({
      db: (this.db.feedback as any).db,
      decayFactor: this.config.learning.decayFactor,
      minSamplesForPattern: this.config.learning.minSamplesForPattern,
      embeddingEngine: this.embeddingEngine,
    }, this.userId);

    this.feedbackCollector = new FeedbackCollector({
      db: (this.db.feedback as any).db,
      embeddingEngine: this.embeddingEngine,
      userId: this.userId,
    });
  }

  // ============================================================================
  // Initialization
  // ============================================================================

  async initialize(): Promise<void> {
    await this.dbInitPromise;
    await this.embeddingEngine.initialize();
    await this.preferenceModel.load();
    console.log('[ProducerOrchestrator] Initialized');
  }

  registerAgent(stage: StageName, agent: Agent<any, any, any>): void {
    this.agents.set(stage, agent);
  }

  // ============================================================================
  // Main Pipeline Execution
  // ============================================================================

  async runProduction(config: ProductionConfig): Promise<ProductionState> {
    this.config = config;
    this.budgets = config.budgets;

    // Create production record
    const productionId = this.createProductionRecord(config);
    this.currentProduction = await this.loadProduction(productionId);

    try {
      // Phase 1: Input Processing
      await this.executeStage('input_processing', config.input);

      // Phase 2: Screenwriting
      await this.executeStage('screenwriting', this.currentProduction!.narrative);

      // Phase 3: Directing
      await this.executeStage('directing', this.currentProduction!.screenplay!);

      // Gate 1: Design Approval
      await this.humanGate(1);

      // Phase 4: Parallel Design
      await this.executeParallelDesign();

      // Phase 5: Animation Planning
      await this.executeStage('planning_animation', this.currentProduction!.directorPlan!);

      // Phase 6: Storyboarding
      await this.executeStage('storyboarding', this.currentProduction!.animationPlans);

      // Phase 7: Audio Recording
      await this.executeStage('audio_recording', this.currentProduction!.animatic!);

      // Gate 2: Animatic + Audio Review
      await this.humanGate(2);

      // Phase 8: Audio Processing
      await this.executeStage('audio_processing', this.currentProduction!.audioSession!);

      // Phase 9: Rendering
      await this.executeStage('rendering', this.currentProduction!);

      // Phase 10: Editing
      await this.executeStage('editing', this.currentProduction!);

      // Phase 11: Effects
      await this.executeStage('effects', this.currentProduction!);

      // Gate 3: Final Review
      await this.humanGate(3);

      // Finalize
      await this.finalizeProduction();

      return this.currentProduction!;
    } catch (error) {
      this.currentProduction!.status = 'failed';
      await this.saveProduction();
      throw error;
    }
  }

  // ============================================================================
  // Stage Execution
  // ============================================================================

  private async executeStage<Input, Output>(
    stage: StageName,
    input: Input
  ): Promise<Output> {
    const agent = this.agents.get(stage);
    if (!agent) {
      throw new Error(`No agent registered for stage: ${stage}`);
    }

    const allocation = this.allocateBudgetsForStage(stage);
    this.currentProduction!.budgetAllocations.set(stage, allocation);
    this.currentProduction!.currentStage = stage;
    this.currentProduction!.status = stage as ProductionStatus;
    await this.saveProduction();

    this.emit('stage:start', { stage, productionId: this.currentProduction!.productionId });

    try {
      const output = await agent.execute(input, this.getAgentConfig(stage), allocation);

      // Monitor budgets during execution
      this.monitorBudgets(stage);

      this.currentProduction!.status = 'completed' as ProductionStatus;
      await this.saveProduction();

      this.emit('stage:complete', { stage, productionId: this.currentProduction!.productionId });
      return output;
    } catch (error) {
      this.emit('stage:error', { stage, productionId: this.currentProduction!.productionId, error });
      throw error;
    }
  }

  private async executeParallelDesign(): Promise<void> {
    const stages: StageName[] = [
      'designing_characters',
      'designing_environments',
    ];

    // Execute in parallel with shared budget
    const allocation = this.allocateBudgetsForStage('designing_characters');
    this.currentProduction!.budgetAllocations.set('designing_characters', allocation);
    this.currentProduction!.budgetAllocations.set('designing_environments', allocation);

    this.currentProduction!.currentStage = 'designing_characters';
    await this.saveProduction();

    this.emit('stage:start', { stage: 'parallel_design', productionId: this.currentProduction!.productionId });

    try {
      const [characterAgent, envAgent] = [
        this.agents.get('designing_characters'),
        this.agents.get('designing_environments'),
      ];

      if (!characterAgent || !envAgent) {
        throw new Error('Design agents not registered');
      }

      const [characterPackages, environmentPackages] = await Promise.all([
        characterAgent.execute(
          this.currentProduction!.directorPlan!,
          this.getAgentConfig('designing_characters'),
          allocation
        ),
        envAgent.execute(
          this.currentProduction!.directorPlan!,
          this.getAgentConfig('designing_environments'),
          allocation
        ),
      ]);

      this.currentProduction!.characterPackages = new Map(
        (characterPackages as any).map((p: any) => [p.characterId, p])
      );
      this.currentProduction!.environmentPackages = new Map(
        (environmentPackages as any).map((p: any) => [p.settingId, p])
      );

      await this.saveProduction();
      this.emit('stage:complete', { stage: 'parallel_design', productionId: this.currentProduction!.productionId });
    } catch (error) {
      this.emit('stage:error', { stage: 'parallel_design', productionId: this.currentProduction!.productionId, error });
      throw error;
    }
  }

  // ============================================================================
  // Budget Allocation
  // ============================================================================

  private allocateBudgetsForStage(stage: StageName): AllocatedBudgets {
    const stageBudget = this.getStageBudget(stage);
    
    return {
      compute: {
        cpuPercent: Math.min(stageBudget.compute.minCpuPercent, this.budgets.compute.cpuPercent),
        gpuPercent: Math.min(stageBudget.compute.minGpuPercent, this.budgets.compute.gpuPercent),
        maxConcurrent: Math.min(stageBudget.compute.preferredConcurrent, this.budgets.compute.maxConcurrentRenders),
      },
      renderQuality: {
        tier: stageBudget.renderQuality?.preferredTier || this.budgets.renderQuality.defaultTier,
        maxTier: stageBudget.renderQuality?.preferredTier || this.budgets.renderQuality.maxTierPerProject,
      },
      assetComplexity: {
        polygonBudget: stageBudget.assetComplexity?.minPolygonBudget || this.budgets.assetComplexity.maxPolygonBudget,
        textureRes: stageBudget.assetComplexity?.minTextureRes || this.budgets.assetComplexity.maxTextureResolution,
        rigTier: stageBudget.assetComplexity?.minRigTier || this.budgets.assetComplexity.maxRigComplexity,
      },
      time: {
        allocatedMinutes: stageBudget.time?.estimatedMinutes || 10,
        deadline: Date.now() + (stageBudget.time?.estimatedMinutes || 10) * 60 * 1000,
      },
    };
  }

  private getStageBudget(stage: StageName): BudgetRequirements {
    const baseRequirements: Record<StageName, BudgetRequirements> = {
      input_processing: { compute: { minCpuPercent: 5, minGpuPercent: 0, preferredConcurrent: 1 }, renderQuality: { minTier: 'draft', preferredTier: 'draft' }, assetComplexity: { minPolygonBudget: 0, minTextureRes: 0, minRigTier: 'proxy' }, time: { estimatedMinutes: 1, maxMinutes: 2 } },
      screenwriting: { compute: { minCpuPercent: 10, minGpuPercent: 0, preferredConcurrent: 1 }, renderQuality: { minTier: 'draft', preferredTier: 'draft' }, assetComplexity: { minPolygonBudget: 0, minTextureRes: 0, minRigTier: 'proxy' }, time: { estimatedMinutes: 3, maxMinutes: 5 } },
      directing: { compute: { minCpuPercent: 10, minGpuPercent: 5, preferredConcurrent: 1 }, renderQuality: { minTier: 'draft', preferredTier: 'preview' }, assetComplexity: { minPolygonBudget: 0, minTextureRes: 0, minRigTier: 'proxy' }, time: { estimatedMinutes: 3, maxMinutes: 5 } },
      designing_characters: { compute: { minCpuPercent: 15, minGpuPercent: 20, preferredConcurrent: 2 }, renderQuality: { minTier: 'preview', preferredTier: 'production' }, assetComplexity: { minPolygonBudget: 20000, minTextureRes: 1024, minRigTier: 'hero' }, time: { estimatedMinutes: 10, maxMinutes: 20 } },
      designing_environments: { compute: { minCpuPercent: 15, minGpuPercent: 25, preferredConcurrent: 2 }, renderQuality: { minTier: 'preview', preferredTier: 'production' }, assetComplexity: { minPolygonBudget: 50000, minTextureRes: 2048, minRigTier: 'standard' }, time: { estimatedMinutes: 10, maxMinutes: 20 } },
      planning_animation: { compute: { minCpuPercent: 10, minGpuPercent: 10, preferredConcurrent: 2 }, renderQuality: { minTier: 'preview', preferredTier: 'preview' }, assetComplexity: { minPolygonBudget: 10000, minTextureRes: 512, minRigTier: 'standard' }, time: { estimatedMinutes: 5, maxMinutes: 10 } },
      storyboarding: { compute: { minCpuPercent: 5, minGpuPercent: 5, preferredConcurrent: 1 }, renderQuality: { minTier: 'draft', preferredTier: 'preview' }, assetComplexity: { minPolygonBudget: 5000, minTextureRes: 512, minRigTier: 'proxy' }, time: { estimatedMinutes: 5, maxMinutes: 10 } },
      audio_recording: { compute: { minCpuPercent: 5, minGpuPercent: 0, preferredConcurrent: 1 }, renderQuality: { minTier: 'draft', preferredTier: 'draft' }, assetComplexity: { minPolygonBudget: 0, minTextureRes: 0, minRigTier: 'proxy' }, time: { estimatedMinutes: 10, maxMinutes: 30 } },
      audio_processing: { compute: { minCpuPercent: 10, minGpuPercent: 15, preferredConcurrent: 2 }, renderQuality: { minTier: 'preview', preferredTier: 'production' }, assetComplexity: { minPolygonBudget: 0, minTextureRes: 0, minRigTier: 'proxy' }, time: { estimatedMinutes: 5, maxMinutes: 10 } },
      rendering: { compute: { minCpuPercent: 30, minGpuPercent: 80, preferredConcurrent: 4 }, renderQuality: { minTier: 'preview', preferredTier: 'production' }, assetComplexity: { minPolygonBudget: 0, minTextureRes: 0, minRigTier: 'proxy' }, time: { estimatedMinutes: 30, maxMinutes: 60 } },
      editing: { compute: { minCpuPercent: 15, minGpuPercent: 20, preferredConcurrent: 2 }, renderQuality: { minTier: 'preview', preferredTier: 'production' }, assetComplexity: { minPolygonBudget: 0, minTextureRes: 0, minRigTier: 'proxy' }, time: { estimatedMinutes: 10, maxMinutes: 20 } },
      effects: { compute: { minCpuPercent: 10, minGpuPercent: 15, preferredConcurrent: 2 }, renderQuality: { minTier: 'preview', preferredTier: 'production' }, assetComplexity: { minPolygonBudget: 20000, minTextureRes: 1024, minRigTier: 'standard' }, time: { estimatedMinutes: 10, maxMinutes: 20 } },
      finalizing: { compute: { minCpuPercent: 10, minGpuPercent: 10, preferredConcurrent: 1 }, renderQuality: { minTier: 'production', preferredTier: 'master' }, assetComplexity: { minPolygonBudget: 0, minTextureRes: 0, minRigTier: 'proxy' }, time: { estimatedMinutes: 5, maxMinutes: 10 } },
    };

    return baseRequirements[stage] || { compute: { minCpuPercent: 10, minGpuPercent: 10, preferredConcurrent: 1 }, renderQuality: { minTier: 'preview', preferredTier: 'preview' }, assetComplexity: { minPolygonBudget: 0, minTextureRes: 0, minRigTier: 'proxy' }, time: { estimatedMinutes: 5, maxMinutes: 10 } };
  }

  private monitorBudgets(stage: StageName): void {
    // In a real implementation, this would monitor actual resource usage
    // and emit warnings if budgets are exceeded
    const allocation = this.currentProduction!.budgetAllocations.get(stage);
    if (!allocation) return;

    // Simulated monitoring - in reality would use actual system metrics
    setInterval(() => {
      const usage: BudgetUsage = {
        cpuPercent: Math.random() * allocation.compute.cpuPercent,
        gpuPercent: Math.random() * allocation.compute.gpuPercent,
        memoryMb: Math.random() * 4096,
        timeElapsedMs: Date.now() - (this.currentProduction!.createdAt || Date.now()),
      };

      if (usage.cpuPercent > allocation.compute.cpuPercent * 0.9) {
        this.emit('budget:warning', { stage, resource: 'cpu', usage: usage.cpuPercent, limit: allocation.compute.cpuPercent });
      }
      if (usage.gpuPercent > allocation.compute.gpuPercent * 0.9) {
        this.emit('budget:warning', { stage, resource: 'gpu', usage: usage.gpuPercent, limit: allocation.compute.gpuPercent });
      }
      if (usage.timeElapsedMs > allocation.time.allocatedMinutes * 60 * 1000 * 0.9) {
        this.emit('budget:warning', { stage, resource: 'time', usage: usage.timeElapsedMs, limit: allocation.time.allocatedMinutes * 60 * 1000 });
      }
    }, 5000);
  }

  // ============================================================================
  // Human Gates
  // ============================================================================

  async humanGate(gateNumber: GateNumber): Promise<GateReviewData> {
    if (!this.currentProduction) throw new Error('No active production');

    const gateConfig = this.getGateConfig(gateNumber);
    this.currentProduction.status = `awaiting_gate${gateNumber}` as ProductionStatus;
    await this.saveProduction();

    this.emit('gate:awaiting', { gateNumber, productionId: this.currentProduction.productionId });

    // In a real implementation, this would wait for UI interaction
    // For now, we'll simulate the gate review
    const reviewData: GateReviewData = {
      gateNumber,
      productionId: this.currentProduction.productionId,
      sections: gateConfig.sections.map(s => ({
        sectionId: s.id,
        status: 'pending',
        feedback: [],
      })),
      feedback: [],
      decision: 'approve',
      modifications: [],
      decidedBy: 'human',
    };

    // Save gate review
    await this.saveGateReview(reviewData);

    // Collect feedback for learning
    if (gateNumber === 1 || gateNumber === 2 || gateNumber === 3) {
      await this.feedbackCollector.flushPendingFeedback(this.currentProduction.productionId, this.currentProduction.projectId);
      await this.preferenceModel.processFeedbackBatch([]); // Would pass actual feedback events
    }

    // Update production status
    this.currentProduction.status = this.getNextStageAfterGate(gateNumber) as ProductionStatus;
    await this.saveProduction();

    this.emit('gate:complete', { gateNumber, productionId: this.currentProduction.productionId, decision: reviewData.decision });
    return reviewData;
  }

  private getGateConfig(gateNumber: GateNumber): { sections: GateSection[] } {
    const configs: Record<GateNumber, { sections: GateSection[] }> = {
      1: {
        sections: [
          { id: 'script', title: 'Production Screenplay', component: 'ScreenplayReviewer', required: true, collapsible: true, order: 1 },
          { id: 'shotList', title: "Director's Shot List", component: 'ShotListReviewer', required: true, collapsible: true, order: 2 },
          { id: 'characters', title: 'Character Designs', component: 'CharacterGallery', required: true, collapsible: false, order: 3 },
          { id: 'environments', title: 'Environment Concepts', component: 'EnvironmentGallery', required: true, collapsible: true, order: 4 },
          { id: 'audioScript', title: 'Audio Recording Script', component: 'AudioScriptReviewer', required: true, collapsible: true, order: 5 },
          { id: 'budget', title: 'Resource Allocation', component: 'BudgetBreakdown', required: false, collapsible: true, order: 6 },
        ],
      },
      2: {
        sections: [
          { id: 'animatic', title: 'Animatic Playback', component: 'AnimaticPlayer', required: true, collapsible: false, order: 1 },
          { id: 'audioRecordings', title: 'Voice Recordings', component: 'AudioLineReviewer', required: true, collapsible: true, order: 2 },
          { id: 'audioProcessingPreview', title: 'Processed Audio Preview', component: 'AudioStemPreview', required: true, collapsible: true, order: 3 },
          { id: 'pacing', title: 'Pacing & Transitions', component: 'PacingReviewer', required: false, collapsible: true, order: 4 },
        ],
      },
      3: {
        sections: [
          { id: 'finalVideo', title: 'Final Output', component: 'VideoPlayer', required: true, collapsible: false, order: 1 },
          { id: 'audioMix', title: 'Final Audio Mix', component: 'AudioStemPreview', required: true, collapsible: true, order: 2 },
          { id: 'technicalQC', title: 'Technical QC Report', component: 'QCReport', required: true, collapsible: true, order: 3 },
          { id: 'deliverables', title: 'Deliverables Package', component: 'DeliverablesList', required: false, collapsible: true, order: 4 },
        ],
      },
    };

    return configs[gateNumber];
  }

  private getNextStageAfterGate(gateNumber: GateNumber): ProductionStatus {
    switch (gateNumber) {
      case 1: return 'audio_recording';
      case 2: return 'rendering';
      case 3: return 'completed';
      default: return 'failed';
    }
  }

  // ============================================================================
  // Configuration & Agent Config
  // ============================================================================

  private getAgentConfig(stage: StageName): any {
    const agentMap: Record<StageName, AgentName> = {
      input_processing: 'InputProcessor',
      screenwriting: 'Screenwriter',
      directing: 'Director',
      designing_characters: 'CharacterDesigner',
      designing_environments: 'EnvironmentDesigner',
      planning_animation: 'AnimationPlanner',
      storyboarding: 'StoryboardArtist',
      audio_recording: 'AudioRecording',
      audio_processing: 'AudioProcessing',
      rendering: 'Editor',
      editing: 'Editor',
      effects: 'Effects',
      finalizing: 'Producer',
    };

    const agentName = agentMap[stage];
    if (!agentName) return {};

    const prefs = this.preferenceModel.getAgentConfig(agentName);
    return {
      ...prefs,
      stylePreset: this.config.style.preset,
      styleMix: this.config.style.mix,
      budgets: this.currentProduction?.budgetAllocations.get('input_processing'),
    };
  }

  // ============================================================================
  // Persistence
  // ============================================================================

  private createProductionRecord(config: ProductionConfig): string {
    const productionId = crypto.randomUUID();
    const now = new Date().toISOString();

    const prodRepo: any = this.db.productions;
    const stmt = prodRepo.db.prepare(`
      INSERT INTO productions (production_id, project_id, episode_id, status, current_stage, narrative_json, budgets_json, preference_model_version, created_at, updated_at)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    `);

    stmt.run(
      crypto.randomUUID(),
      config.project?.title || 'default',
      config.continuity?.reuseCharacters[0] || null,
      'initializing',
      'input_processing',
      JSON.stringify(config.input),
      JSON.stringify(config.budgets),
      0,
      now,
      now
    );

    return crypto.randomUUID();
  }

  private async loadProduction(productionId: string): Promise<ProductionState> {
    const row = this.db.productions.findById(productionId);
    if (!row) throw new Error(`Production not found: ${productionId}`);

    return {
      productionId: row.id,
      projectId: row.project_id,
      episodeId: row.episode_id || undefined,
      status: row.status as ProductionStatus,
      currentStage: row.current_stage as any,
      narrative: JSON.parse(row.narrative_json),
      budgets: JSON.parse(row.budgets_json),
      characterPackages: new Map(),
      environmentPackages: new Map(),
      animationPlans: new Map(),
      budgetAllocations: new Map(),
      feedbackEvents: [],
      preferenceModelVersion: row.preference_model_version,
      createdAt: new Date(row.created_at).getTime(),
      updatedAt: new Date(row.updated_at).getTime(),
    };
  }

  private async saveProduction(): Promise<void> {
    if (!this.currentProduction) return;

    const prodRepo: any = this.db.productions;
    const stmt = prodRepo.db.prepare(`
      UPDATE productions 
      SET status = ?, current_stage = ?, narrative_json = ?, budgets_json = ?, 
          preference_model_version = ?, updated_at = ?
      WHERE production_id = ?
    `);

    stmt.run(
      this.currentProduction.status,
      this.currentProduction.currentStage,
      JSON.stringify(this.currentProduction.narrative),
      JSON.stringify(this.currentProduction.budgets),
      this.preferenceModel.getModel()?.version || 0,
      new Date().toISOString(),
      this.currentProduction.productionId
    );

    this.currentProduction.updatedAt = Date.now();
  }

  private async saveGateReview(review: any): Promise<void> {
    // Save to gate_reviews table
  }

  private async finalizeProduction(): Promise<void> {
    this.currentProduction!.status = 'completed';
    this.currentProduction!.completedAt = Date.now();
    await this.saveProduction();

    // Save final preference model
    await this.preferenceModel.save();

    this.emit('production:complete', { productionId: this.currentProduction!.productionId });
  }

  // ============================================================================
  // Public API
  // ============================================================================

  getCurrentProduction(): ProductionState | null {
    return this.currentProduction;
  }

  getBudgets(): ProducerBudgets {
    return this.budgets;
  }

  getPreferenceModel(): PreferenceModel {
    return this.preferenceModel;
  }

  getFeedbackCollector(): FeedbackCollector {
    return this.feedbackCollector;
  }

  async shutdown(): Promise<void> {
    if (this.currentProduction) {
      await this.saveProduction();
      await this.preferenceModel.save();
    }
  }
}