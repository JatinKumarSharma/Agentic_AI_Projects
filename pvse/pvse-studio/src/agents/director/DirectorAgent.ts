/**
 * PVSE Studio - Director Agent
 * Creates shot lists, camera plans, pacing maps, and visual language
 */

import { BaseAgent, AgentConfig } from '@core/AgentBase';
import {
  ProductionScreenplay,
  DirectorPlan,
  BudgetRequirements,
  AllocatedBudgets,
  StageName,
  AgentName,
} from '@types';

interface DirectorConfig extends AgentConfig {
  stylePreset?: string;
  styleMix?: any[];
}

interface ShotAnalysis {
  sceneId: string;
  shotCount: number;
  recommendedPacing: 'slow' | 'medium' | 'fast';
  cameraMovementPreference: 'static' | 'subtle' | 'dynamic';
}

export class DirectorAgent extends BaseAgent<ProductionScreenplay, DirectorPlan, DirectorConfig> {
  public name: AgentName = 'Director';
  public stage: StageName = 'directing';
  public requiredBudgets: BudgetRequirements = {
    compute: { minCpuPercent: 10, minGpuPercent: 5, preferredConcurrent: 1 },
    renderQuality: { minTier: 'draft', preferredTier: 'preview' },
    assetComplexity: { minPolygonBudget: 0, minTextureRes: 0, minRigTier: 'proxy' },
    time: { estimatedMinutes: 3, maxMinutes: 5 },
  };

  private currentStep = 0;
  private totalSteps = 4;

  protected async run(input: ProductionScreenplay, config: DirectorConfig, budgets: AllocatedBudgets): Promise<DirectorPlan> {
    this.reportProgress(0, 'Analyzing screenplay for shot planning...');

    // Step 1: Analyze scenes for shot requirements
    this.currentStep = 1;
    this.reportProgress(0.25, 'Analyzing scenes...');
    const shotAnalysis = this.analyzeScenes(input.scenes);

    // Step 2: Generate shot list
    this.currentStep = 2;
    this.reportProgress(0.5, 'Generating shot list...');
    const shotList = this.generateShotList(input.scenes, shotAnalysis);

    // Step 3: Create visual language plan
    this.currentStep = 3;
    this.reportProgress(0.75, 'Defining visual language...');
    const visualLanguage = this.defineVisualLanguage(input, config);

    // Step 4: Lighting and pacing
    this.currentStep = 4;
    this.reportProgress(1.0, 'Finalizing lighting and pacing...');

    return {
      shotList,
      editingRhythm: this.determineEditingRhythm(input),
      visualLanguage,
      lightingMood: this.createLightingPlan(input.scenes),
      pacingMap: this.createPacingMap(shotList),
    };
  }

  private analyzeScenes(scenes: any[]): ShotAnalysis[] {
    return scenes.map(scene => ({
      sceneId: scene.sceneId,
      shotCount: Math.ceil(scene.estimatedDurationSeconds / 10),
      recommendedPacing: this.inferPacing(scene),
      cameraMovementPreference: this.inferCameraMovement(scene),
    }));
  }

  private generateShotList(scenes: any[], analysis: ShotAnalysis[]): any[] {
    const shots: any[] = [];
    let shotNumber = 0;

    scenes.forEach((scene, sceneIdx) => {
      const sceneAnalysis = analysis.find(a => a.sceneId === scene.sceneId);
      const shotCount = sceneAnalysis?.shotCount || 1;

      for (let i = 0; i < shotCount; i++) {
        shots.push({
          shotId: `shot-${sceneIdx}-${i}`,
          sceneId: scene.sceneId,
          shotNumber: shotNumber++,
          shotType: i === 0 ? 'establishing' : i === shotCount - 1 ? 'insert' : 'medium',
          camera: {
            type: sceneAnalysis?.cameraMovementPreference || 'static',
            lens: 'normal',
            aperture: 2.8,
            focus: 'deep',
            movement: i % 3 === 0 ? { type: 'pan', speed: 'medium', easing: 'linear', startFrame: 0, endFrame: 30 } : undefined,
          },
          composition: {
            rule: 'rule_of_thirds',
            subjectPlacement: 'center',
            backgroundTreatment: 'environmental',
          },
          durationFrames: Math.ceil(scene.estimatedDurationSeconds * 30 / shotCount),
          emotionalWeight: scene.emotionalBeats.length > 0 ? scene.emotionalBeats[0].intensity : 0.5,
          transition: {
            type: i < shotCount - 1 ? 'cut' : 'dissolve',
            durationFrames: 12,
            easing: 'linear',
            styleAware: true,
          },
          visualNotes: `Shot ${shotNumber} of scene ${scene.sceneNumber}`,
        });
      }
    });

    return shots;
  }

  private defineVisualLanguage(input: any, config: DirectorConfig): any {
    const style = config.stylePreset || 'vector';
    return {
      establishingShotStyle: style === 'vector' ? 'wide' : 'detail_montage',
      coveragePattern: 'master_single_reverse',
      insertStrategy: 'generous',
    };
  }

  private createLightingPlan(scenes: any[]): Map<string, any> {
    const map = new Map<string, any>();
    scenes.forEach(scene => {
      map.set(scene.sceneId, {
        keyLight: { type: 'key', position: 'side', intensity: 0.8, color: '#FFFFFF', quality: 'soft' },
        fillLight: { type: 'fill', position: 'front', intensity: 0.4, color: '#FFFFFF', quality: 'diffused' },
        backLight: { type: 'back', position: 'back', intensity: 0.6, color: '#AAAAAA', quality: 'hard' },
        practicalLights: [],
        mood: scene.emotionalBeats.length > 0 ? 'chiaroscuro' : 'high_key',
        colorTemperature: 5600,
        ratio: 2.0,
      });
    });
    return map;
  }

  private createPacingMap(shotList: any[]): Map<string, any> {
    const map = new Map<string, any>();
    shotList.forEach(shot => {
      map.set(shot.shotId, {
        durationFrames: shot.durationFrames,
        emotionalWeight: shot.emotionalWeight,
      });
    });
    return map;
  }

  private inferPacing(scene: any): 'slow' | 'medium' | 'fast' {
    const lower = scene.description.toLowerCase();
    if (lower.includes('action') || lower.includes('fast')) return 'fast';
    if (lower.includes('slow') || lower.includes('contemplative')) return 'slow';
    return 'medium';
  }

  private inferCameraMovement(scene: any): 'static' | 'subtle' | 'dynamic' {
    const lower = scene.description.toLowerCase();
    if (lower.includes('static') || lower.includes('fixed')) return 'static';
    if (lower.includes('dynamic') || lower.includes('moving')) return 'dynamic';
    return 'subtle';
  }

  private determineEditingRhythm(input: any): 'slow' | 'medium' | 'fast' | 'varied' {
    return 'medium';
  }

  protected getCurrentProgress(): number {
    return (this.currentStep / this.totalSteps) * 1.0;
  }

  protected getCurrentTask(): string {
    const tasks = [
      'Analyzing screenplay...',
      'Generating shot list...',
      'Defining visual language...',
      'Finalizing lighting plan...',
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