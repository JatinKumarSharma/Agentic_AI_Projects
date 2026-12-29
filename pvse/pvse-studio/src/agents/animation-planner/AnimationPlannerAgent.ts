/**
 * PVSE Studio - Animation Planner Agent
 * Creates animation state machines, keyframe tracks, and lip-sync plans per character per shot
 */

import { BaseAgent, AgentConfig } from '@core/AgentBase';
import {
  AnimationPlan,
  AnimationStateMachine,
  AnimationTrack,
  Keyframe,
  BudgetRequirements,
  AllocatedBudgets,
  StageName,
  AgentName,
} from '@types';

interface AnimationPlannerConfig extends AgentConfig {
  stylePreset?: string;
  easePreset?: string;
}

export class AnimationPlannerAgent extends BaseAgent<any, AnimationPlan[], AnimationPlannerConfig> {
  public name: AgentName = 'AnimationPlanner';
  public stage: StageName = 'planning_animation';
  public requiredBudgets: BudgetRequirements = {
    compute: { minCpuPercent: 10, minGpuPercent: 10, preferredConcurrent: 2 },
    renderQuality: { minTier: 'preview', preferredTier: 'preview' },
    assetComplexity: { minPolygonBudget: 10000, minTextureRes: 512, minRigTier: 'standard' },
    time: { estimatedMinutes: 5, maxMinutes: 10 },
  };

  private currentStep = 0;
  private totalSteps = 3;

  protected async run(input: any, config: AnimationPlannerConfig, budgets: AllocatedBudgets): Promise<AnimationPlan[]> {
    this.reportProgress(0, 'Analyzing animation requirements...');

    const shots = input.shots || input.directorPlan?.shotList || [];
    const easePreset = config.easePreset || 'ease_in_out';

    this.reportProgress(0.33, 'Planning character animations...');

    const plans: AnimationPlan[] = shots.map((shot: any, idx: number) => {
      this.reportProgress(0.33 + (0.34 * idx / shots.length), `Planning shot ${shot.shotNumber || idx + 1}...`);

      return this.createAnimationPlan(shot, easePreset);
    });

    this.reportProgress(1.0, 'Animation planning complete');
    return plans;
  }

  private createAnimationPlan(shot: any, easePreset: string): AnimationPlan {
    const characterAnims = new Map<string, any>();
    const propAnims = new Map<string, any>();
    const effects: any[] = [];

    (shot.layers || []).forEach((layer: any) => {
      characterAnims.set(layer.layer_id, {
        characterId: layer.layer_id,
        stateMachine: this.createStateMachine(layer.layer_id, easePreset),
        tracks: this.createTracks(layer.layer_id, easePreset),
        lipSync: this.createLipSyncTrack(layer.layer_id),
      });

      propAnims.set(layer.layer_id, {
        propId: layer.layer_id,
        tracks: [],
      });
    });

    return {
      shotId: shot.shot_id,
      characterAnimations: characterAnims,
      cameraAnimation: this.createCameraAnimation(shot),
      propAnimations: propAnims,
      effectsAnimations: effects,
    };
  }

  private createStateMachine(characterId: string, easePreset: string): AnimationStateMachine {
    return {
      states: [
        { name: 'idle', tracks: [], duration: 60, loop: true },
        { name: 'speak', tracks: [], duration: 30, loop: true },
        { name: 'gesture', tracks: [], duration: 20, loop: false },
        { name: 'enter', tracks: [], duration: 15, loop: false },
        { name: 'exit', tracks: [], duration: 15, loop: false },
      ],
      transitions: [
        { from: 'idle', to: 'speak', condition: 'dialogue_start', blendFrames: 6, easing: easePreset },
        { from: 'speak', to: 'idle', condition: 'dialogue_end', blendFrames: 6, easing: easePreset },
        { from: 'idle', to: 'gesture', condition: 'action', blendFrames: 4, easing: easePreset },
        { from: 'gesture', to: 'idle', condition: 'action_end', blendFrames: 4, easing: easePreset },
        { from: 'idle', to: 'enter', condition: 'scene_start', blendFrames: 8, easing: easePreset },
        { from: 'exit', to: 'idle', condition: 'scene_end', blendFrames: 8, easing: easePreset },
      ],
      initialState: 'idle',
    };
  }

  private createTracks(characterId: string, easePreset: string): AnimationTrack[] {
    return [
      {
        property: 'transform.position.x',
        keyframes: [
          { frame: 0, value: 0, easing: easePreset },
          { frame: 30, value: 50, easing: easePreset },
          { frame: 60, value: 0, easing: easePreset },
        ],
        loop: false,
        easing: easePreset,
      },
      {
        property: 'transform.position.y',
        keyframes: [
          { frame: 0, value: 0, easing: easePreset },
          { frame: 30, value: 20, easing: easePreset },
          { frame: 60, value: 0, easing: easePreset },
        ],
        loop: false,
        easing: easePreset,
      },
      {
        property: 'transform.rotation',
        keyframes: [
          { frame: 0, value: 0, easing: easePreset },
          { frame: 30, value: 10, easing: easePreset },
          { frame: 60, value: 0, easing: easePreset },
        ],
        loop: false,
        easing: easePreset,
      },
      {
        property: 'opacity',
        keyframes: [
          { frame: 0, value: 1, easing: easePreset },
          { frame: 60, value: 1, easing: easePreset },
        ],
        loop: false,
        easing: easePreset,
      },
    ];
  }

  private createLipSyncTrack(characterId: string): any {
    return {
      characterId,
      visemeTrack: [],
      emotionTrack: [],
    };
  }

  private createCameraAnimation(shot: any): any {
    return {
      tracks: [
        {
          property: 'transform.position.z',
          keyframes: [
            { frame: 0, value: 0, easing: 'linear' },
            { frame: shot.duration_frames || 90, value: 0, easing: 'linear' },
          ],
          loop: false,
        },
      ],
    };
  }

  protected getCurrentProgress(): number {
    return (this.currentStep / this.totalSteps) * 1.0;
  }

  protected getCurrentTask(): string {
    const tasks = [
      'Analyzing shots...',
      'Planning character animations...',
      'Creating camera animation...',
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