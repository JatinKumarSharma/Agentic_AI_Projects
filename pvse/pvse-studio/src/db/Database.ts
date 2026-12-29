/**
 * PVSE Studio - Database Connection & Repository Layer
 * SQLite with sql.js (WASM) for cross-platform compatibility
 */

import initSqlJs, { Database as SqlJsDatabase } from 'sql.js';
import { fileURLToPath } from 'url';
import path from 'path';
import fs from 'fs';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// ============================================================================
// Types
// ============================================================================

export interface ProjectRow {
  id: string;
  user_id: string;
  title: string;
  goal: string;
  target_audience: string | null;
  max_duration_seconds: number | null;
  status: string;
  config_json: string;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

export interface EpisodeRow {
  id: string;
  project_id: string;
  episode_number: number;
  title: string | null;
  status: string;
  narrative_json: string;
  created_at: string;
  updated_at: string;
}

export interface ProductionRow {
  id: string;
  project_id: string;
  episode_id: string | null;
  status: string;
  current_stage: string;
  narrative_json: string;
  budgets_json: string;
  preference_model_version: number;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

export interface ScreenplayRow {
  id: string;
  production_id: string;
  content_json: string;
  version: number;
  created_at: string;
}

export interface DirectorPlanRow {
  id: string;
  production_id: string;
  content_json: string;
  version: number;
  created_at: string;
}

export interface CharacterPackageRow {
  id: string;
  production_id: string;
  character_id: string;
  content_json: string;
  version: number;
  created_at: string;
}

export interface EnvironmentPackageRow {
  id: string;
  production_id: string;
  setting_id: string;
  content_json: string;
  version: number;
  created_at: string;
}

export interface AnimationPlanRow {
  id: string;
  production_id: string;
  shot_id: string;
  content_json: string;
  version: number;
  created_at: string;
}

export interface AnimaticRow {
  id: string;
  production_id: string;
  content_json: string;
  version: number;
  created_at: string;
}

export interface AudioSessionRow {
  id: string;
  production_id: string;
  mode: string;
  content_json: string;
  alignment_json: string | null;
  quality_json: string | null;
  version: number;
  created_at: string;
}

export interface ProcessedAudioRow {
  id: string;
  production_id: string;
  stems_json: string;
  version: number;
  created_at: string;
}

export interface CutRow {
  id: string;
  production_id: string;
  type: 'rough' | 'fine';
  content_json: string;
  version: number;
  created_at: string;
}

export interface FinalOutputRow {
  id: string;
  production_id: string;
  video_path: string;
  audio_stems_json: string;
  qc_report_json: string | null;
  deliverables_json: string;
  version: number;
  created_at: string;
}

export interface GateReviewRow {
  id: string;
  production_id: string;
  gate_number: number;
  status: string;
  sections_json: string;
  feedback_json: string | null;
  decision: string | null;
  modifications_json: string | null;
  decided_at: string | null;
  decided_by: string | null;
  created_at: string;
}

export interface FeedbackEventRow {
  id: string;
  timestamp: number;
  user_id: string;
  project_id: string;
  episode_id: string | null;
  production_id: string | null;
  agent: string;
  stage: string;
  element_type: string;
  element_id: string;
  context_embedding: Uint8Array | null;
  action: string;
  modification_json: string | null;
  rating: number | null;
  time_spent_ms: number;
  redo_count: number;
  zoom_level: number | null;
  viewport_width: number | null;
  viewport_height: number | null;
  final_version_hash: string;
  created_at: string;
}

export interface PreferenceModelRow {
  id: string;
  user_id: string;
  version: number;
  global_json: string;
  by_agent_json: string;
  by_element_type_json: string;
  updated_at: string;
}

export interface CharacterRegistryRow {
  id: string;
  project_id: string;
  name: string;
  package_json: string;
  first_appearance_episode_id: string | null;
  last_appearance_episode_id: string | null;
  appearance_count: number;
  created_at: string;
  updated_at: string;
}

export interface EnvironmentRegistryRow {
  id: string;
  project_id: string;
  name: string;
  package_json: string;
  first_appearance_episode_id: string | null;
  last_appearance_episode_id: string | null;
  appearance_count: number;
  created_at: string;
  updated_at: string;
}

export interface BudgetAllocationRow {
  id: string;
  production_id: string;
  stage: string;
  compute_json: string;
  render_quality_json: string;
  asset_complexity_json: string;
  time_json: string;
  actual_usage_json: string | null;
  created_at: string;
}

// ============================================================================
// Database Connection (sql.js WASM)
// ============================================================================

let dbInstance: SqlJsDatabase | null = null;
let dbPath: string = '';

export async function getDatabase(dataDir?: string): Promise<SqlJsDatabase> {
  if (dbInstance) return dbInstance;

  // Initialize SQL.js with WASM
  const SQL = await initSqlJs({
    locateFile: (file) => `https://sql.js.org/dist/${file}`,
  });

  dbPath = dataDir 
    ? path.join(dataDir, 'pvse-studio.db')
    : path.join(process.cwd(), 'data', 'pvse-studio.db');

  // Ensure data directory exists
  const dataDirPath = path.dirname(dbPath);
  if (!fs.existsSync(dataDirPath)) {
    fs.mkdirSync(dataDirPath, { recursive: true });
  }

  // Load existing database or create new
  let db: SqlJsDatabase;
  if (fs.existsSync(dbPath)) {
    const filebuffer = fs.readFileSync(dbPath);
    db = new SQL.Database(new Uint8Array(filebuffer));
  } else {
    db = new SQL.Database();
  }

  // Enable foreign keys
  db.exec('PRAGMA foreign_keys = ON;');

  dbInstance = db;
  return db;
}

export function saveDatabase(): void {
  if (dbInstance && dbPath) {
    const data = dbInstance.export();
    fs.writeFileSync(dbPath, Buffer.from(data));
  }
}

export function closeDatabase(): void {
  saveDatabase();
  dbInstance = null;
}

// ============================================================================
// Migration Runner
// ============================================================================

import schemaSql from './schema.sql?raw';

export async function runMigrations(db: SqlJsDatabase): Promise<void> {
  console.log('[DB] Running migrations...');

  const statements = schemaSql
    .split(';')
    .map(s => s.trim())
    .filter(s => s.length > 0 && !s.startsWith('--') && !s.startsWith('CREATE VIRTUAL TABLE'));

  // sql.js doesn't support virtual tables (sqlite-vec), so we skip those
  // Vector operations will be handled in-memory by the learning system

  try {
    db.exec('BEGIN TRANSACTION;');
    for (const stmt of statements) {
      if (stmt.trim()) {
        db.exec(stmt);
      }
    }
    db.exec('COMMIT;');
    console.log('[DB] Migrations completed successfully');
  } catch (e) {
    db.exec('ROLLBACK;');
    console.error('[DB] Migration failed:', e);
    throw e;
  }
}

// ============================================================================
// Repository Base Class
// ============================================================================

export interface Repository<T> {
  create(data: Omit<T, 'id'>): T;
  findById(id: string): T | null;
  findAll(): T[];
  update(id: string, data: Partial<T>): T | null;
  delete(id: string): boolean;
}

export abstract class BaseRepository<T extends { id: string }> implements Repository<T> {
  protected db: SqlJsDatabase;
  protected tableName: string;
  protected columns: string[];

  constructor(db: SqlJsDatabase, tableName: string, columns: string[]) {
    this.db = db;
    this.tableName = tableName;
    this.columns = columns;
  }

  create(data: Omit<T, 'id'>): T {
    const id = crypto.randomUUID();
    const now = new Date().toISOString();
    const fullData = { ...data, id } as T;

    const cols = ['id', ...this.columns];
    const placeholders = cols.map(() => '?').join(', ');
    const values = cols.map(col => (fullData as any)[col] ?? now);

    const stmt = this.db.prepare(
      `INSERT INTO ${this.tableName} (${cols.join(', ')}) VALUES (${placeholders})`
    );
    stmt.run(values);
    stmt.free();

    return fullData;
  }

  findById(id: string): T | null {
    const stmt = this.db.prepare(`SELECT * FROM ${this.tableName} WHERE id = ?`);
    stmt.bind([id]);
    const result = stmt.getAsObject();
    stmt.free();
    return result as T | null;
  }

  findAll(): T[] {
    const stmt = this.db.prepare(`SELECT * FROM ${this.tableName} ORDER BY created_at DESC`);
    const results: T[] = [];
    while (stmt.step()) {
      results.push(stmt.getAsObject() as T);
    }
    stmt.free();
    return results;
  }

  update(id: string, data: Partial<T>): T | null {
    const existing = this.findById(id);
    if (!existing) return null;

    const updated = { ...existing, ...data, updated_at: new Date().toISOString() } as T;
    const cols = this.columns.filter(c => c !== 'id' && c !== 'created_at');
    const placeholders = cols.map(c => `${c} = ?`).join(', ');
    const values = [...cols.map(c => (updated as any)[c]), id];

    const stmt = this.db.prepare(
      `UPDATE ${this.tableName} SET ${placeholders} WHERE id = ?`
    );
    stmt.run(values);
    stmt.free();

    return updated;
  }

  delete(id: string): boolean {
    const stmt = this.db.prepare(`DELETE FROM ${this.tableName} WHERE id = ?`);
    stmt.run([id]);
    const changes = this.db.getRowsModified();
    stmt.free();
    return changes > 0;
  }

  // Helper for custom queries
  protected query(sql: string, params: any[] = []): any[] {
    const stmt = this.db.prepare(sql);
    stmt.bind(params);
    const results: any[] = [];
    while (stmt.step()) {
      results.push(stmt.getAsObject());
    }
    stmt.free();
    return results;
  }

  protected exec(sql: string): void {
    this.db.exec(sql);
  }
}

// ============================================================================
// Specific Repositories
// ============================================================================

export class ProjectRepository extends BaseRepository<ProjectRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'projects', [
      'user_id', 'title', 'goal', 'target_audience', 'max_duration_seconds',
      'status', 'config_json', 'created_at', 'updated_at', 'completed_at'
    ]);
  }

  findByUser(userId: string): ProjectRow[] {
    return this.query('SELECT * FROM projects WHERE user_id = ? ORDER BY updated_at DESC', [userId]);
  }
}

export class EpisodeRepository extends BaseRepository<EpisodeRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'episodes', [
      'project_id', 'episode_number', 'title', 'status', 'narrative_json',
      'created_at', 'updated_at'
    ]);
  }

  findByProject(projectId: string): EpisodeRow[] {
    return this.query('SELECT * FROM episodes WHERE project_id = ? ORDER BY episode_number', [projectId]);
  }
}

export class ProductionRepository extends BaseRepository<ProductionRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'productions', [
      'project_id', 'episode_id', 'status', 'current_stage', 'narrative_json',
      'budgets_json', 'preference_model_version', 'created_at', 'updated_at', 'completed_at'
    ]);
  }

  findByProject(projectId: string): ProductionRow[] {
    return this.query('SELECT * FROM productions WHERE project_id = ? ORDER BY created_at DESC', [projectId]);
  }

  findByEpisode(episodeId: string): ProductionRow[] {
    return this.query('SELECT * FROM productions WHERE episode_id = ? ORDER BY created_at DESC', [episodeId]);
  }
}

export class ScreenplayRepository extends BaseRepository<ScreenplayRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'screenplays', ['production_id', 'content_json', 'version', 'created_at']);
  }

  findByProduction(productionId: string): ScreenplayRow | null {
    const results = this.query('SELECT * FROM screenplays WHERE production_id = ? ORDER BY version DESC LIMIT 1', [productionId]);
    return results[0] || null;
  }
}

export class DirectorPlanRepository extends BaseRepository<DirectorPlanRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'director_plans', ['production_id', 'content_json', 'version', 'created_at']);
  }

  findByProduction(productionId: string): DirectorPlanRow | null {
    const results = this.query('SELECT * FROM director_plans WHERE production_id = ? ORDER BY version DESC LIMIT 1', [productionId]);
    return results[0] || null;
  }
}

export class CharacterPackageRepository extends BaseRepository<CharacterPackageRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'character_packages', ['production_id', 'character_id', 'content_json', 'version', 'created_at']);
  }

  findByProduction(productionId: string): CharacterPackageRow[] {
    return this.query('SELECT * FROM character_packages WHERE production_id = ?', [productionId]);
  }

  findByCharacter(productionId: string, characterId: string): CharacterPackageRow | null {
    const results = this.query('SELECT * FROM character_packages WHERE production_id = ? AND character_id = ? ORDER BY version DESC LIMIT 1', [productionId, characterId]);
    return results[0] || null;
  }
}

export class EnvironmentPackageRepository extends BaseRepository<EnvironmentPackageRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'environment_packages', ['production_id', 'setting_id', 'content_json', 'version', 'created_at']);
  }

  findByProduction(productionId: string): EnvironmentPackageRow[] {
    return this.query('SELECT * FROM environment_packages WHERE production_id = ?', [productionId]);
  }
}

export class AnimationPlanRepository extends BaseRepository<AnimationPlanRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'animation_plans', ['production_id', 'shot_id', 'content_json', 'version', 'created_at']);
  }

  findByProduction(productionId: string): AnimationPlanRow[] {
    return this.query('SELECT * FROM animation_plans WHERE production_id = ?', [productionId]);
  }
}

export class AnimaticRepository extends BaseRepository<AnimaticRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'animatics', ['production_id', 'content_json', 'version', 'created_at']);
  }

  findByProduction(productionId: string): AnimaticRow | null {
    const results = this.query('SELECT * FROM animatics WHERE production_id = ? ORDER BY version DESC LIMIT 1', [productionId]);
    return results[0] || null;
  }
}

export class AudioSessionRepository extends BaseRepository<AudioSessionRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'audio_sessions', ['production_id', 'mode', 'content_json', 'alignment_json', 'quality_json', 'version', 'created_at']);
  }

  findByProduction(productionId: string): AudioSessionRow | null {
    const results = this.query('SELECT * FROM audio_sessions WHERE production_id = ? ORDER BY version DESC LIMIT 1', [productionId]);
    return results[0] || null;
  }
}

export class ProcessedAudioRepository extends BaseRepository<ProcessedAudioRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'processed_audio', ['production_id', 'stems_json', 'version', 'created_at']);
  }

  findByProduction(productionId: string): ProcessedAudioRow | null {
    const results = this.query('SELECT * FROM processed_audio WHERE production_id = ? ORDER BY version DESC LIMIT 1', [productionId]);
    return results[0] || null;
  }
}

export class CutRepository extends BaseRepository<CutRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'cuts', ['production_id', 'type', 'content_json', 'version', 'created_at']);
  }

  findByProduction(productionId: string, type: 'rough' | 'fine'): CutRow | null {
    const results = this.query('SELECT * FROM cuts WHERE production_id = ? AND type = ? ORDER BY version DESC LIMIT 1', [productionId, type]);
    return results[0] || null;
  }
}

export class FinalOutputRepository extends BaseRepository<FinalOutputRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'final_outputs', ['production_id', 'video_path', 'audio_stems_json', 'qc_report_json', 'deliverables_json', 'version', 'created_at']);
  }

  findByProduction(productionId: string): FinalOutputRow | null {
    const results = this.query('SELECT * FROM final_outputs WHERE production_id = ? ORDER BY version DESC LIMIT 1', [productionId]);
    return results[0] || null;
  }
}

export class GateReviewRepository extends BaseRepository<GateReviewRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'gate_reviews', [
      'production_id', 'gate_number', 'status', 'sections_json',
      'feedback_json', 'decision', 'modifications_json', 'decided_at', 'decided_by', 'created_at'
    ]);
  }

  findByProduction(productionId: string): GateReviewRow[] {
    return this.query('SELECT * FROM gate_reviews WHERE production_id = ? ORDER BY gate_number', [productionId]);
  }

  findByGate(productionId: string, gateNumber: number): GateReviewRow | null {
    const results = this.query('SELECT * FROM gate_reviews WHERE production_id = ? AND gate_number = ? ORDER BY created_at DESC LIMIT 1', [productionId, gateNumber]);
    return results[0] || null;
  }
}

export class FeedbackRepository extends BaseRepository<FeedbackEventRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'feedback_events', [
      'timestamp', 'user_id', 'project_id', 'episode_id', 'production_id',
      'agent', 'stage', 'element_type', 'element_id', 'context_embedding',
      'action', 'modification_json', 'rating', 'time_spent_ms', 'redo_count',
      'zoom_level', 'viewport_width', 'viewport_height', 'final_version_hash', 'created_at'
    ]);
  }

  findByProduction(productionId: string): FeedbackEventRow[] {
    return this.query('SELECT * FROM feedback_events WHERE production_id = ? ORDER BY timestamp', [productionId]);
  }

  findByUser(userId: string, limit = 1000): FeedbackEventRow[] {
    return this.query('SELECT * FROM feedback_events WHERE user_id = ? ORDER BY timestamp DESC LIMIT ?', [userId, limit]);
  }
}

export class PreferenceModelRepository extends BaseRepository<PreferenceModelRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'preference_models', ['user_id', 'version', 'global_json', 'by_agent_json', 'by_element_type_json', 'updated_at']);
  }

  findByUser(userId: string): PreferenceModelRow | null {
    const results = this.query('SELECT * FROM preference_models WHERE user_id = ? ORDER BY version DESC LIMIT 1', [userId]);
    return results[0] || null;
  }

  findByUserAndVersion(userId: string, version: number): PreferenceModelRow | null {
    const results = this.query('SELECT * FROM preference_models WHERE user_id = ? AND version = ?', [userId, version]);
    return results[0] || null;
  }
}

export class CharacterRegistryRepository extends BaseRepository<CharacterRegistryRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'character_registry', [
      'project_id', 'name', 'package_json', 'first_appearance_episode_id',
      'last_appearance_episode_id', 'appearance_count', 'created_at', 'updated_at'
    ]);
  }

  findByProject(projectId: string): CharacterRegistryRow[] {
    return this.query('SELECT * FROM character_registry WHERE project_id = ? ORDER BY appearance_count DESC', [projectId]);
  }

  findByName(projectId: string, name: string): CharacterRegistryRow | null {
    const results = this.query('SELECT * FROM character_registry WHERE project_id = ? AND name = ?', [projectId, name]);
    return results[0] || null;
  }
}

export class EnvironmentRegistryRepository extends BaseRepository<EnvironmentRegistryRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'environment_registry', [
      'project_id', 'name', 'package_json', 'first_appearance_episode_id',
      'last_appearance_episode_id', 'appearance_count', 'created_at', 'updated_at'
    ]);
  }

  findByProject(projectId: string): EnvironmentRegistryRow[] {
    return this.query('SELECT * FROM environment_registry WHERE project_id = ? ORDER BY appearance_count DESC', [projectId]);
  }
}

export class BudgetAllocationRepository extends BaseRepository<BudgetAllocationRow> {
  constructor(db: SqlJsDatabase) {
    super(db, 'budget_allocations', [
      'production_id', 'stage', 'compute_json', 'render_quality_json',
      'asset_complexity_json', 'time_json', 'actual_usage_json', 'created_at'
    ]);
  }

  findByProduction(productionId: string): BudgetAllocationRow[] {
    return this.query('SELECT * FROM budget_allocations WHERE production_id = ?', [productionId]);
  }
}

// ============================================================================
// Database Service Factory
// ============================================================================

export interface DatabaseService {
  projects: ProjectRepository;
  episodes: EpisodeRepository;
  productions: ProductionRepository;
  screenplays: ScreenplayRepository;
  directorPlans: DirectorPlanRepository;
  characterPackages: CharacterPackageRepository;
  environmentPackages: EnvironmentPackageRepository;
  animationPlans: AnimationPlanRepository;
  animatics: AnimaticRepository;
  audioSessions: AudioSessionRepository;
  processedAudio: ProcessedAudioRepository;
  cuts: CutRepository;
  finalOutputs: FinalOutputRepository;
  gateReviews: GateReviewRepository;
  feedback: FeedbackRepository;
  preferenceModels: PreferenceModelRepository;
  characterRegistry: CharacterRegistryRepository;
  environmentRegistry: EnvironmentRegistryRepository;
  budgetAllocations: BudgetAllocationRepository;
  close: () => void;
  save: () => void;
}

export async function createDatabaseService(dataDir?: string): Promise<DatabaseService> {
  const db = await getDatabase(dataDir);
  await runMigrations(db);

  return {
    projects: new ProjectRepository(db),
    episodes: new EpisodeRepository(db),
    productions: new ProductionRepository(db),
    screenplays: new ScreenplayRepository(db),
    directorPlans: new DirectorPlanRepository(db),
    characterPackages: new CharacterPackageRepository(db),
    environmentPackages: new EnvironmentPackageRepository(db),
    animationPlans: new AnimationPlanRepository(db),
    animatics: new AnimaticRepository(db),
    audioSessions: new AudioSessionRepository(db),
    processedAudio: new ProcessedAudioRepository(db),
    cuts: new CutRepository(db),
    finalOutputs: new FinalOutputRepository(db),
    gateReviews: new GateReviewRepository(db),
    feedback: new FeedbackRepository(db),
    preferenceModels: new PreferenceModelRepository(db),
    characterRegistry: new CharacterRegistryRepository(db),
    environmentRegistry: new EnvironmentRegistryRepository(db),
    budgetAllocations: new BudgetAllocationRepository(db),
    close: () => closeDatabase(),
    save: () => saveDatabase(),
  };
}