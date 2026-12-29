/**
 * PVSE Studio - Preference Learning Model
 * Bayesian updating of user preferences from feedback events
 */

import { Database } from 'better-sqlite3';
import { v4 as uuidv4 } from 'uuid';
import {
  UserPreferenceModel,
  AgentPreferences,
  ElementTypePreferences,
  EmbeddingCluster,
  ModificationRule,
  FeedbackEvent,
  ElementType,
  AgentName,
  StylePresetName,
  ProducerBudgets,
  RenderTier,
} from '@types';

export interface PreferenceModelConfig {
  db: Database;
  decayFactor: number; // λ for exponential decay
  minSamplesForPattern: number;
  embeddingEngine: any;
}

export class PreferenceModel {
  private db: Database;
  private decayFactor: number;
  private minSamplesForPattern: number;
  private embeddingEngine: any;
  private userId: string;
  private model: UserPreferenceModel | null = null;
  private dirty = false;

  constructor(config: PreferenceModelConfig, userId: string) {
    this.db = config.db;
    this.decayFactor = config.decayFactor || 0.99;
    this.minSamplesForPattern = config.minSamplesForPattern || 3;
    this.embeddingEngine = config.embeddingEngine;
    this.userId = userId;
  }

  // ============================================================================
  // Model Loading & Persistence
  // ============================================================================

  async load(): Promise<UserPreferenceModel> {
    const row = this.db.prepare('SELECT * FROM preference_models WHERE user_id = ? ORDER BY version DESC LIMIT 1').get(this.userId) as any;

    if (row) {
      this.model = {
        userId: row.user_id,
        version: row.version,
        updatedAt: new Date(row.updated_at).getTime(),
        global: this.hydrateGlobal(JSON.parse(row.global_json)),
        byAgent: new Map(Object.entries(JSON.parse(row.by_agent_json))) as Map<AgentName, AgentPreferences>,
        byElementType: new Map(Object.entries(JSON.parse(row.by_element_type_json))) as Map<ElementType, ElementTypePreferences>,
      };
    } else {
      this.model = this.createDefaultModel();
    }

    this.dirty = false;
    return this.model!;
  }

  async save(): Promise<void> {
    if (!this.model || !this.dirty) return;

    const newVersion = (this.model?.version || 0) + 1;
    const now = Date.now();

    const stmt = this.db.prepare(`
      INSERT INTO preference_models (model_id, user_id, version, global_json, by_agent_json, by_element_type_json, updated_at)
      VALUES (?, ?, ?, ?, ?, ?, ?)
    `);

    stmt.run(
      uuidv4(),
      this.userId,
      newVersion,
      JSON.stringify(this.serializeGlobal(this.model!.global)),
      JSON.stringify(Object.fromEntries(this.model!.byAgent)),
      JSON.stringify(Object.fromEntries(this.model!.byElementType)),
      now
    );

    this.model!.version = newVersion;
    this.model!.updatedAt = now;
    this.dirty = false;
  }

  getModel(): UserPreferenceModel | null {
    return this.model;
  }

  // ============================================================================
  // Feedback Integration
  // ============================================================================

  async processFeedback(event: FeedbackEvent): Promise<void> {
    if (!this.model) await this.load();

    // Update global preferences
    this.updateGlobalPreferences(event);

    // Update agent-specific preferences
    this.updateAgentPreferences(event);

    // Update element-type preferences
    this.updateElementTypePreferences(event);

    // Update embedding clusters
    await this.updateEmbeddingClusters(event);

    this.dirty = true;
  }

  async processFeedbackBatch(events: FeedbackEvent[]): Promise<void> {
    for (const event of events) {
      await this.processFeedback(event);
    }
    await this.save();
  }

  // ============================================================================
  // Preference Updates
  // ============================================================================

  private updateGlobalPreferences(event: FeedbackEvent): void {
    if (!this.model) return;

    const { global } = this.model;
    const weight = this.getActionWeight(event.action);

    // Style preferences
    if (event.elementType === 'character_design' || event.elementType === 'environment_design') {
      // Extract style from context (would need to be passed in event)
      // For now, skip - would need style context in event
    }

    // Quality threshold
    if (event.action === 'reject' && event.rating && event.rating <= 2) {
      // User rejects low quality - raise threshold
      const currentTier = global.qualityThreshold;
      const tiers: RenderTier[] = ['draft', 'preview', 'production', 'master'];
      const currentIdx = tiers.indexOf(currentTier);
      if (currentIdx < tiers.length - 1) {
        global.qualityThreshold = tiers[currentIdx + 1];
      }
    }

    // Gate strictness
    if (event.action === 'reject') {
      if (global.gateStrictness === 'lenient') global.gateStrictness = 'normal';
      else if (global.gateStrictness === 'normal') global.gateStrictness = 'strict';
    } else if (event.action === 'approve' && global.gateStrictness === 'strict') {
      global.gateStrictness = 'normal';
    }

    this.applyDecay(global);
  }

  private updateAgentPreferences(event: FeedbackEvent): void {
    if (!this.model) return;

    let agentPrefs = this.model.byAgent.get(event.agent);
    if (!agentPrefs) {
      agentPrefs = this.createDefaultAgentPreferences(event.agent);
      this.model.byAgent.set(event.agent, agentPrefs);
    }

    const weight = this.getActionWeight(event.action);

    switch (event.agent) {
      case 'CharacterDesigner':
        this.updateCharacterDesignerPrefs(agentPrefs, event, weight);
        break;
      case 'EnvironmentDesigner':
        this.updateEnvironmentDesignerPrefs(agentPrefs, event, weight);
        break;
      case 'Director':
        this.updateDirectorPrefs(agentPrefs, event, weight);
        break;
      case 'Editor':
        this.updateEditorPrefs(agentPrefs, event, weight);
        break;
      case 'AudioProcessing':
        this.updateAudioPrefs(agentPrefs, event, weight);
        break;
      case 'Effects':
        this.updateEffectsPrefs(agentPrefs, event, weight);
        break;
    }

    this.applyDecayToAgent(agentPrefs);
  }

  private updateCharacterDesignerPrefs(prefs: AgentPreferences, event: FeedbackEvent, weight: number): void {
    if (event.elementType === 'character_design') {
      if (event.action === 'approve') {
        prefs.expressionCountPreference = this.movingAverage(prefs.expressionCountPreference || 8, 8, weight);
        prefs.poseVarietyPreference = this.movingAverage(prefs.poseVarietyPreference || 5, 5, weight);
        prefs.characterComplexity = 'detailed';
      } else if (event.action === 'reject') {
        prefs.characterComplexity = 'minimal';
      }
    }
  }

  private updateEnvironmentDesignerPrefs(prefs: AgentPreferences, event: FeedbackEvent, weight: number): void {
    if (event.elementType === 'environment_design') {
      if (event.action === 'approve') {
        prefs.environmentDetailTier = '3d_set';
      } else if (event.action === 'reject') {
        prefs.environmentDetailTier = 'matte';
      }
    }
  }

  private updateDirectorPrefs(prefs: AgentPreferences, event: FeedbackEvent, weight: number): void {
    if (event.elementType === 'shot' || event.elementType === 'shot_list') {
      if (event.action === 'approve') {
        prefs.shotDensity = 'normal';
        prefs.pacingPreference = 'medium';
        prefs.cameraMovementPreference = 'subtle';
      } else if (event.action === 'reject') {
        prefs.shotDensity = 'sparse';
        prefs.cameraMovementPreference = 'static';
      }
    }
  }

  private updateEditorPrefs(prefs: AgentPreferences, event: FeedbackEvent, weight: number): void {
    if (event.elementType === 'edit' || event.elementType === 'fine_cut') {
      if (event.modification?.field === 'transition') {
        const transType = event.modification.after as string;
        const current = prefs.transitionStyle?.get(transType) || 0;
        prefs.transitionStyle = prefs.transitionStyle || new Map();
        prefs.transitionStyle.set(transType, current + weight);
      }
      prefs.cutFrequency = this.movingAverage(prefs.cutFrequency || 30, 30, weight);
    }
  }

  private updateAudioPrefs(prefs: AgentPreferences, event: FeedbackEvent, weight: number): void {
    if (event.elementType === 'audio_line' || event.elementType === 'audio_mix') {
      if (event.action === 'approve' && event.elementType === 'audio_mix') {
        prefs.musicVolumeRatio = this.movingAverage(prefs.musicVolumeRatio || -18, -18, weight);
      }
      if (event.elementType === 'audio_line' && event.modification?.field === 'voice') {
        const charType = event.elementId.split('_')[0];
        prefs.voiceStyle = prefs.voiceStyle || new Map();
        prefs.voiceStyle.set(charType, event.modification.after as any);
      }
    }
  }

  private updateEffectsPrefs(prefs: AgentPreferences, event: FeedbackEvent, weight: number): void {
    if (event.elementType === 'effect') {
      if (event.action === 'approve') {
        prefs.effectIntensity = 'moderate';
        prefs.motionGraphicsStyle = 'standard';
      } else if (event.action === 'reject') {
        prefs.effectIntensity = 'subtle';
        prefs.motionGraphicsStyle = 'minimal';
      }
    }
  }

  private updateElementTypePreferences(event: FeedbackEvent): void {
    if (!this.model) return;

    let elemPrefs = this.model.byElementType.get(event.elementType);
    if (!elemPrefs) {
      elemPrefs = {
        approvedPatterns: [],
        rejectedPatterns: [],
        modificationRules: [],
      };
      this.model.byElementType.set(event.elementType, elemPrefs);
    }

    // Add embedding to appropriate cluster
    if (event.contextEmbedding && event.contextEmbedding.length > 0) {
      if (event.action === 'approve') {
        this.addToCluster(elemPrefs.approvedPatterns, event.contextEmbedding, event.elementId);
      } else if (event.action === 'reject') {
        this.addToCluster(elemPrefs.rejectedPatterns, event.contextEmbedding, event.elementId);
      }
    }

    // Track modification rules
    if (event.modification) {
      this.updateModificationRules(elemPrefs, event.modification, event.action);
    }
  }

  private async updateEmbeddingClusters(event: FeedbackEvent): Promise<void> {
    if (!event.contextEmbedding || event.contextEmbedding.length === 0) return;
    // Clusters updated in updateElementTypePreferences
  }

  // ============================================================================
  // Cluster Management
  // ============================================================================

  private updateModificationRules(elemPrefs: ElementTypePreferences, modification: any, action: string): void {
    const ruleKey = `${modification.field}:${JSON.stringify(modification.before)}->${JSON.stringify(modification.after)}`;
    
    let rule = elemPrefs.modificationRules.find(r => r.pattern === ruleKey);
    
    if (!rule) {
      rule = {
        pattern: ruleKey,
        field: modification.field,
        typicalChange: { from: modification.before, to: modification.after },
        frequency: 0,
        confidence: 0,
      };
      elemPrefs.modificationRules.push(rule);
    }

    if (action === 'approve') {
      rule.frequency++;
      rule.confidence = Math.min(1, rule.frequency / 10);
    } else if (action === 'reject') {
      rule.confidence = Math.max(0, rule.confidence - 0.1);
    }
  }

  // ============================================================================
  // Preference Injection (for agents)
  // ============================================================================

  getAgentConfig(agent: AgentName): Partial<any> {
    if (!this.model) return {};

    const global = this.model.global;
    const agentPrefs = this.model.byAgent.get(agent);

    const baseConfig: any = {
      // Global quality floor
      minQualityTier: global.qualityThreshold,
      gateStrictness: global.gateStrictness,
    };

    if (!agentPrefs) return baseConfig;

    switch (agent) {
      case 'CharacterDesigner':
        return {
          ...baseConfig,
          targetExpressionCount: agentPrefs.expressionCountPreference || 8,
          poseVariety: agentPrefs.poseVarietyPreference || 5,
          rigComplexityBias: agentPrefs.characterComplexity || 'standard',
          avoidPatterns: this.model.byElementType.get('character_design')?.rejectedPatterns || [],
          requiredModifications: this.model.byElementType.get('character_design')?.modificationRules
            .filter(r => r.confidence > 0.5)
            .map(r => ({ field: r.field, change: r.typicalChange })) || [],
        };

      case 'EnvironmentDesigner':
        return {
          ...baseConfig,
          detailTier: agentPrefs.environmentDetailTier || '3d_set',
          reuseThreshold: agentPrefs.reuseThreshold || 0.7,
        };

      case 'Director':
        return {
          ...baseConfig,
          shotDensity: agentPrefs.shotDensity || 'normal',
          pacingPreference: agentPrefs.pacingPreference || 'medium',
          cameraMovementPreference: agentPrefs.cameraMovementPreference || 'subtle',
        };

      case 'Editor':
        return {
          ...baseConfig,
          cutFrequency: agentPrefs.cutFrequency || 30,
          preferredTransitions: Array.from((agentPrefs.transitionStyle || new Map()).entries())
            .sort((a, b) => b[1] - a[1])
            .slice(0, 3)
            .map(([t]) => t),
        };

      case 'AudioProcessing':
        return {
          ...baseConfig,
          voiceProfiles: Object.fromEntries(agentPrefs.voiceStyle || new Map()),
          musicVolumeRatio: agentPrefs.musicVolumeRatio || -18,
          musicGenres: Array.from((agentPrefs.musicGenrePreference || new Map()).entries())
            .sort((a, b) => b[1] - a[1])
            .slice(0, 3)
            .map(([g]) => g),
        };

      case 'Effects':
        return {
          ...baseConfig,
          intensity: agentPrefs.effectIntensity || 'moderate',
          motionGraphicsStyle: agentPrefs.motionGraphicsStyle || 'standard',
        };

      default:
        return baseConfig;
    }
  }

  getGlobalBudgetDefaults(): ProducerBudgets {
    return this.model?.global.defaultBudgets || this.getDefaultBudgets();
  }

  // ============================================================================
  // Helpers
  // ============================================================================

  private getActionWeight(action: string): number {
    switch (action) {
      case 'approve': return 1.0;
      case 'modify': return 0.5;
      case 'reject': return -1.0;
      case 'skip': return 0.1;
      default: return 0;
    }
  }

  private applyDecay(obj: any): void {
    for (const key of Object.keys(obj)) {
      if (typeof obj[key] === 'number' && key !== 'version') {
        obj[key] *= this.decayFactor;
      } else if (obj[key] instanceof Map) {
        for (const [k, v] of obj[key]) {
          if (typeof v === 'number') {
            obj[key].set(k, v * this.decayFactor);
          }
        }
      }
    }
  }

  private applyDecayToAgent(prefs: AgentPreferences): void {
    if (prefs.transitionStyle) {
      for (const [k, v] of prefs.transitionStyle) {
        prefs.transitionStyle.set(k, v * this.decayFactor);
      }
    }
    if (prefs.voiceStyle) {
      for (const [k, v] of prefs.voiceStyle) {
        // Voice profiles don't decay - they're specific
      }
    }
    if (prefs.musicGenrePreference) {
      for (const [k, v] of prefs.musicGenrePreference) {
        prefs.musicGenrePreference.set(k, v * this.decayFactor);
      }
    }
  }

  private movingAverage(current: number | undefined, newValue: number, weight: number): number {
    if (current === undefined) return newValue;
    return current * (1 - weight) + newValue * weight;
  }

  private addToCluster(clusters: EmbeddingCluster[], embedding: number[], elementId: string): void {
    let bestCluster: EmbeddingCluster | null = null;
    let bestDist = Infinity;

    for (const cluster of clusters) {
      const dist = this.cosineDistance(embedding, cluster.centroid);
      if (dist < bestDist) {
        bestDist = dist;
        bestCluster = cluster;
      }
    }

    const threshold = 0.3;

    if (bestCluster && bestDist < threshold) {
      const n = bestCluster.count;
      bestCluster.centroid = this.updateCentroid(bestCluster.centroid, embedding, n);
      bestCluster.count++;
      bestCluster.variance = this.updateVariance(bestCluster.variance, embedding, bestCluster.centroid, n);
      if (bestCluster.examples.length < 10) {
        bestCluster.examples.push('');
      }
    } else {
      clusters.push({
        centroid: [...embedding],
        count: 1,
        variance: 0,
        examples: [''],
      });
    }

    // Prune
    for (let i = clusters.length - 1; i >= 0; i--) {
      if (clusters[i].count < this.minSamplesForPattern) {
        clusters.splice(i, 1);
      }
    }
  }

  private updateCentroid(centroid: number[], newVec: number[], n: number): number[] {
    return centroid.map((c, i) => (c * n + newVec[i]) / (n + 1));
  }

  private updateVariance(variance: number, newVec: number[], centroid: number[], n: number): number {
    // Welford's online algorithm for variance
    const newVariance = variance + (newVec.reduce((sum, v, i) => sum + Math.pow(v - centroid[i], 2), 0) - variance) / (n + 1);
    return newVariance;
  }

  private cosineDistance(a: number[], b: number[]): number {
    let dot = 0, normA = 0, normB = 0;
    for (let i = 0; i < a.length; i++) {
      dot += a[i] * b[i];
      normA += a[i] * a[i];
      normB += b[i] * b[i];
    }
    return 1 - dot / (Math.sqrt(normA) * Math.sqrt(normB));
  }

  // ============================================================================
  // Default Models
  // ============================================================================

  private createDefaultModel(): UserPreferenceModel {
    return {
      userId: this.userId,
      version: 0,
      updatedAt: Date.now(),
      global: {
        preferredStyles: new Map(),
        avoidedStyles: new Map(),
        defaultBudgets: this.getDefaultBudgets(),
        qualityThreshold: 'preview',
        gateStrictness: 'normal',
      },
      byAgent: new Map(),
      byElementType: new Map(),
    };
  }

  private createDefaultAgentPreferences(agent: AgentName): AgentPreferences {
    return {};
  }

  private getDefaultBudgets(): ProducerBudgets {
    return {
      compute: { cpuPercent: 70, gpuPercent: 80, maxConcurrentRenders: 4 },
      renderQuality: { defaultTier: 'preview', heroShotTier: 'production', maxTierPerProject: 'production' },
      assetComplexity: { maxPolygonBudget: 50000, maxTextureResolution: 2048, maxRigComplexity: 'hero', maxCharactersPerScene: 3 },
      time: { maxWallClockMinutes: 60, stageTimeouts: new Map() },
    };
  }

  // ============================================================================
  // Export/Import
  // ============================================================================

  exportModel(): string {
    if (!this.model) return '{}';
    return JSON.stringify({
      userId: this.model.userId,
      version: this.model.version,
      updatedAt: this.model.updatedAt,
      global: this.serializeGlobal(this.model.global),
      byAgent: Object.fromEntries(this.model.byAgent),
      byElementType: Object.fromEntries(this.model.byElementType),
    }, null, 2);
  }

  private serializeGlobal(global: UserPreferenceModel['global']) {
    return {
      ...global,
      preferredStyles: Object.fromEntries(global.preferredStyles),
      avoidedStyles: Object.fromEntries(global.avoidedStyles),
      defaultBudgets: {
        ...global.defaultBudgets,
        time: {
          ...global.defaultBudgets.time,
          stageTimeouts: Object.fromEntries(global.defaultBudgets.time.stageTimeouts),
        },
      },
    };
  }

  private hydrateGlobal(global: any): UserPreferenceModel['global'] {
    const defaults = this.createDefaultModel().global;
    const g = global || {};
    return {
      ...defaults,
      ...g,
      preferredStyles: new Map(Object.entries(g.preferredStyles || {})),
      avoidedStyles: new Map(Object.entries(g.avoidedStyles || {})),
      defaultBudgets: {
        ...defaults.defaultBudgets,
        ...(g.defaultBudgets || {}),
        time: {
          ...defaults.defaultBudgets.time,
          ...(g.defaultBudgets?.time || {}),
          stageTimeouts: new Map(Object.entries(g.defaultBudgets?.time?.stageTimeouts || {})),
        },
      },
    };
  }

  async importModel(json: string): Promise<void> {
    const data = JSON.parse(json);
    this.model = {
      userId: data.userId,
      version: data.version,
      updatedAt: data.updatedAt,
      global: this.hydrateGlobal(data.global),
      byAgent: new Map(Object.entries(data.byAgent || {})) as Map<AgentName, AgentPreferences>,
      byElementType: new Map(Object.entries(data.byElementType || {})) as Map<ElementType, ElementTypePreferences>,
    };
    this.dirty = true;
    await this.save();
  }

  async reset(): Promise<void> {
    this.model = this.createDefaultModel();
    this.dirty = true;
    await this.save();
  }
}