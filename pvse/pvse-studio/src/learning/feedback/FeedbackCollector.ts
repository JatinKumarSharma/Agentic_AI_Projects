/**
 * PVSE Studio - Feedback Collection System
 * Captures explicit and implicit feedback at every gate and interaction
 */

import { v4 as uuidv4 } from 'uuid';
import { Database } from 'better-sqlite3';
import {
  FeedbackEvent,
  ElementFeedback,
  Modification,
  ChangeRequest,
  ElementType,
  AgentName,
  StageName,
} from '@types';

export interface FeedbackCollectorConfig {
  db: Database;
  embeddingEngine: any; // EmbeddingEngine
  userId: string;
}

export class FeedbackCollector {
  private db: Database;
  private embeddingEngine: any;
  private userId: string;
  private pendingFeedback: Map<string, FeedbackEvent> = new Map();
  private sessionStartTimes: Map<string, number> = new Map();
  private interactionCounts: Map<string, number> = new Map();

  constructor(config: FeedbackCollectorConfig) {
    this.db = config.db;
    this.embeddingEngine = config.embeddingEngine;
    this.userId = config.userId;
  }

  // ============================================================================
  // Explicit Feedback Collection
  // ============================================================================

  async collectGateFeedback(
    productionId: string,
    gateNumber: 1 | 2 | 3,
    sections: Array<{
      sectionId: string;
      status: 'approved' | 'rejected' | 'changes_requested';
      feedback: ElementFeedback[];
    }>,
    agent: AgentName,
    stage: StageName
  ): Promise<FeedbackEvent[]> {
    const events: FeedbackEvent[] = [];

    for (const section of sections) {
      for (const fb of section.feedback) {
        const event = await this.createFeedbackEvent({
          productionId,
          agent,
          stage,
          elementType: this.mapSectionToElementType(section.sectionId),
          elementId: fb.elementId,
          action: fb.action,
          modification: fb.modification,
          rating: fb.rating,
          finalVersionHash: fb.finalVersionHash || '',
        });
        events.push(event);
      }
    }

    // Store all events
    await this.persistEvents(events);
    return events;
  }

  async collectElementFeedback(
    productionId: string,
    agent: AgentName,
    stage: StageName,
    elementType: ElementType,
    elementId: string,
    feedback: ElementFeedback
  ): Promise<FeedbackEvent> {
    const event = await this.createFeedbackEvent({
      productionId,
      agent,
      stage,
      elementType,
      elementId,
      action: feedback.action,
      modification: feedback.modification,
      rating: feedback.rating,
      finalVersionHash: feedback.finalVersionHash || '',
    });

    await this.persistEvents([event]);
    return event;
  }

  async collectModification(
    productionId: string,
    agent: AgentName,
    stage: StageName,
    modification: Modification
  ): Promise<FeedbackEvent> {
    const event = await this.createFeedbackEvent({
      productionId,
      agent,
      stage,
      elementType: this.inferElementType(modification.elementId),
      elementId: modification.elementId,
      action: 'modify',
      modification: { field: modification.field, before: modification.before, after: modification.after },
      finalVersionHash: JSON.stringify(modification.after),
    });

    await this.persistEvents([event]);
    return event;
  }

  // ============================================================================
  // Implicit Feedback Collection
  // ============================================================================

  startInteraction(elementId: string): void {
    this.sessionStartTimes.set(elementId, Date.now());
    this.interactionCounts.set(elementId, (this.interactionCounts.get(elementId) || 0) + 1);
  }

  endInteraction(
    productionId: string,
    agent: AgentName,
    stage: StageName,
    elementType: ElementType,
    elementId: string,
    finalVersionHash: string,
    zoomLevel?: number,
    viewportSize?: { w: number; h: number }
  ): void {
    const startTime = this.sessionStartTimes.get(elementId);
    const timeSpentMs = startTime ? Date.now() - startTime : 0;
    const redoCount = (this.interactionCounts.get(elementId) || 1) - 1;

    const event: FeedbackEvent = {
      eventId: uuidv4(),
      timestamp: Date.now(),
      userId: this.userId,
      projectId: '', // Will be filled from production
      productionId,
      agent,
      stage,
      elementType,
      elementId,
      contextEmbedding: [], // Will be filled
      action: 'approve', // Implicit approval by completing interaction
      timeSpentMs,
      redoCount,
      zoomLevel,
      viewportWidth: viewportSize?.w,
      viewportHeight: viewportSize?.h,
      finalVersionHash,
    };

    this.sessionStartTimes.delete(elementId);
    // Don't persist immediately - batch with explicit feedback
    this.pendingFeedback.set(elementId, event);
  }

  async flushPendingFeedback(productionId: string, projectId: string): Promise<void> {
    const events = Array.from(this.pendingFeedback.values());
    if (events.length === 0) return;

    // Enrich with projectId and embeddings
    for (const event of events) {
      event.projectId = projectId;
      event.contextEmbedding = await this.generateContextEmbedding(event);
    }

    await this.persistEvents(events);
    this.pendingFeedback.clear();
  }

  // ============================================================================
  // Internal Methods
  // ============================================================================

  private async createFeedbackEvent(params: {
    productionId: string;
    agent: AgentName;
    stage: StageName;
    elementType: ElementType;
    elementId: string;
    action: 'approve' | 'reject' | 'modify' | 'skip';
    modification?: { field: string; before: unknown; after: unknown };
    rating?: 1 | 2 | 3 | 4 | 5;
    finalVersionHash: string;
  }): Promise<FeedbackEvent> {
    const contextEmbedding = await this.generateContextEmbedding({
      productionId: params.productionId,
      agent: params.agent,
      stage: params.stage,
      elementType: params.elementType,
      elementId: params.elementId,
    } as any);

    return {
      eventId: uuidv4(),
      timestamp: Date.now(),
      userId: this.userId,
      projectId: '', // Will be filled by caller
      productionId: params.productionId,
      agent: params.agent,
      stage: params.stage,
      elementType: params.elementType,
      elementId: params.elementId,
      contextEmbedding,
      action: params.action,
      modification: params.modification,
      rating: params.rating,
      timeSpentMs: 0,
      redoCount: 0,
      finalVersionHash: params.finalVersionHash,
    };
  }

  private async generateContextEmbedding(event: {
    productionId?: string;
    agent: AgentName;
    stage: StageName;
    elementType: ElementType;
    elementId: string;
  }): Promise<number[]> {
    // Create context string for embedding
    const context = `${event.agent} ${event.stage} ${event.elementType} ${event.elementId}`;
    return this.embeddingEngine.embed(context);
  }

  private async persistEvents(events: FeedbackEvent[]): Promise<void> {
    const stmt = this.db.prepare(`
      INSERT INTO feedback_events (
        event_id, timestamp, user_id, project_id, episode_id, production_id,
        agent, stage, element_type, element_id, context_embedding,
        action, modification_json, rating, time_spent_ms, redo_count,
        zoom_level, viewport_width, viewport_height, final_version_hash
      ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    `);

    const insert = this.db.transaction((evts: FeedbackEvent[]) => {
      for (const event of evts) {
        stmt.run(
          event.eventId,
          event.timestamp,
          event.userId,
          event.projectId,
          event.episodeId || null,
          event.productionId || null,
          event.agent,
          event.stage,
          event.elementType,
          event.elementId,
          event.contextEmbedding ? Buffer.from(new Float32Array(event.contextEmbedding).buffer) : null,
          event.action,
          event.modification ? JSON.stringify(event.modification) : null,
          event.rating || null,
          event.timeSpentMs,
          event.redoCount,
          event.zoomLevel || null,
          event.viewportWidth || null,
          event.viewportHeight || null,
          event.finalVersionHash
        );
      }
    });

    insert(events);
  }

  // ============================================================================
  // Helpers
  // ============================================================================

  private mapSectionToElementType(sectionId: string): ElementType {
    const map: Record<string, ElementType> = {
      'script': 'shot_list',
      'shotList': 'shot_list',
      'characters': 'character_design',
      'environments': 'environment_design',
      'audioScript': 'audio_line',
      'budget': 'shot_list',
      'animatic': 'animatic',
      'audioRecordings': 'audio_line',
      'audioProcessingPreview': 'audio_mix',
      'pacing': 'edit',
      'finalVideo': 'fine_cut',
      'audioMix': 'audio_mix',
      'technicalQC': 'fine_cut',
      'deliverables': 'fine_cut',
    };
    return map[sectionId] || 'shot_list';
  }

  private inferElementType(elementId: string): ElementType {
    if (elementId.startsWith('char_')) return 'character_design';
    if (elementId.startsWith('env_') || elementId.startsWith('setting_')) return 'environment_design';
    if (elementId.startsWith('shot_')) return 'shot';
    if (elementId.startsWith('line_') || elementId.startsWith('audio_')) return 'audio_line';
    if (elementId.startsWith('edit_')) return 'edit';
    if (elementId.startsWith('effect_')) return 'effect';
    return 'shot_list';
  }
}

// ============================================================================
// Feedback Query Service
// ============================================================================

export interface FeedbackQueryService {
  getFeedbackForProduction(productionId: string): Promise<any[]>;
  getFeedbackForElement(elementType: string, elementId: string): Promise<any[]>;
  getUserFeedbackHistory(userId: string, limit?: number): Promise<any[]>;
  getApprovalRateByAgent(agent: string): Promise<number>;
  getCommonModifications(elementType: string): Promise<any[]>;
}

export function createFeedbackQueryService(db: Database): FeedbackQueryService {
  return {
    async getFeedbackForProduction(productionId: string) {
      const stmt = db.prepare('SELECT * FROM feedback_events WHERE production_id = ? ORDER BY timestamp');
      return stmt.all(productionId);
    },

    async getFeedbackForElement(elementType: string, elementId: string) {
      const stmt = db.prepare('SELECT * FROM feedback_events WHERE element_type = ? AND element_id = ? ORDER BY timestamp');
      return stmt.all(elementType, elementId);
    },

    async getUserFeedbackHistory(userId: string, limit = 100) {
      const stmt = db.prepare('SELECT * FROM feedback_events WHERE user_id = ? ORDER BY timestamp DESC LIMIT ?');
      return stmt.all(userId, limit);
    },

    async getApprovalRateByAgent(agent: string) {
      const stmt = db.prepare(`
        SELECT 
          COUNT(*) as total,
          SUM(CASE WHEN action = 'approve' THEN 1 ELSE 0 END) as approved
        FROM feedback_events WHERE agent = ?
      `);
      const result = stmt.get(agent) as { total: number; approved: number };
      return result.total > 0 ? result.approved / result.total : 0;
    },

    async getCommonModifications(elementType: string) {
      const stmt = db.prepare(`
        SELECT modification_json, COUNT(*) as count
        FROM feedback_events 
        WHERE element_type = ? AND action = 'modify' AND modification_json IS NOT NULL
        GROUP BY modification_json
        ORDER BY count DESC
        LIMIT 20
      `);
      return stmt.all(elementType);
    }
  };
}