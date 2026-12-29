/**
 * PVSE Studio - Input Processor Agent
 * Normalizes various input types (screenplay, synopsis, bullet points) into structured narrative
 */

import { BaseAgent, AgentConfig } from '@core/AgentBase';
import {
  RawInput,
  NormalizedNarrative,
  BudgetRequirements,
  AllocatedBudgets,
  StageName,
  AgentName,
} from '@types';

interface InputProcessorConfig extends AgentConfig {
  llmEndpoint?: string;
  llmModel?: string;
  maxRetries?: number;
}

interface ParsedScreenplay {
  title: string;
  logline: string;
  genre: string;
  acts: any[];
  scenes: any[];
  characters: any[];
  settings: any[];
}

interface ParsedSynopsis {
  title: string;
  logline: string;
  genre: string;
  narrativeArc: any;
  characters: any[];
  settings: any[];
}

interface ParsedBullets {
  title: string;
  logline: string;
  genre: string;
  keyPoints: string[];
  inferredStructure: any;
}

export class InputProcessorAgent extends BaseAgent<RawInput, NormalizedNarrative, InputProcessorConfig> {
  public name: AgentName = 'InputProcessor';
  public stage: StageName = 'input_processing';
  public requiredBudgets: BudgetRequirements = {
    compute: { minCpuPercent: 5, minGpuPercent: 0, preferredConcurrent: 1 },
    renderQuality: { minTier: 'draft', preferredTier: 'draft' },
    assetComplexity: { minPolygonBudget: 0, minTextureRes: 0, minRigTier: 'proxy' },
    time: { estimatedMinutes: 1, maxMinutes: 2 },
  };

  private currentStep = 0;
  private totalSteps = 4;

  protected async run(input: RawInput, config: InputProcessorConfig, budgets: AllocatedBudgets): Promise<NormalizedNarrative> {
    this.reportProgress(0, 'Analyzing input type...');
    
    // Step 1: Parse based on input type
    this.currentStep = 1;
    this.reportProgress(0.2, `Parsing ${input.type}...`);
    
    let parsed: any;
    switch (input.type) {
      case 'screenplay':
        parsed = await this.parseScreenplay(input.content);
        break;
      case 'synopsis':
        parsed = await this.parseSynopsis(input.content);
        break;
      case 'bullet_points':
        parsed = await this.parseBullets(input.content);
        break;
      default:
        throw new Error(`Unknown input type: ${input.type}`);
    }

    // Step 2: Extract narrative structure
    this.currentStep = 2;
    this.reportProgress(0.4, 'Extracting narrative structure...');
    const structure = this.extractStructure(parsed, input.type);

    // Step 3: Analyze visual intent
    this.currentStep = 3;
    this.reportProgress(0.7, 'Analyzing visual intent...');
    const visualIntent = await this.analyzeVisualIntent(structure);

    // Step 4: Apply constraints and finalize
    this.currentStep = 4;
    this.reportProgress(0.9, 'Applying constraints...');
    const narrative = this.finalizeNarrative(structure, visualIntent, input);

    this.reportProgress(1.0, 'Input processing complete');
    return narrative;
  }

  private async parseScreenplay(content: string): Promise<ParsedScreenplay> {
    // Parse Fountain format or similar
    // In production, use a proper Fountain parser
    const lines = content.split('\n');
    const result: ParsedScreenplay = {
      title: '',
      logline: '',
      genre: 'drama',
      acts: [],
      scenes: [],
      characters: [],
      settings: [],
    };

    let currentAct = 0;
    let currentScene: any = null;

    for (const line of lines) {
      const trimmed = line.trim();
      
      // Title
      if (trimmed.startsWith('Title:')) {
        result.title = trimmed.replace('Title:', '').trim();
        continue;
      }
      
      // Scene headings
      if (trimmed.match(/^(INT|EXT|INT\/EXT)\./i)) {
        if (currentScene) result.scenes.push(currentScene);
        
        currentScene = {
          sceneId: crypto.randomUUID(),
          slugline: trimmed,
          description: '',
          characters: [],
          settingId: crypto.randomUUID(),
          estimatedDurationSeconds: 60,
          emotionalBeats: [],
          visualCues: [],
          cameraSuggestions: [],
        };
        
        // Extract setting
        const settingMatch = trimmed.match(/(INT|EXT|INT\/EXT)\.\s+([^-]+)\s*-\s*(\w+)/i);
        if (settingMatch) {
          result.settings.push({
            settingId: currentScene.settingId,
            name: settingMatch[2].trim(),
            type: settingMatch[1].toLowerCase().includes('int') ? 'interior' : 'exterior',
            description: settingMatch[2].trim(),
            timeOfDay: settingMatch[3],
          });
        }
        continue;
      }

      // Character names (centered, uppercase)
      if (trimmed === trimmed.toUpperCase() && trimmed.length > 1 && trimmed.length < 30) {
        if (currentScene) currentScene.characters.push(trimmed);
        if (!result.characters.some(c => c.name === trimmed)) {
          result.characters.push({
            characterId: crypto.randomUUID(),
            name: trimmed,
            role: 'supporting',
            description: '',
            visualTraits: [],
          });
        }
        continue;
      }

      // Dialogue and action
      if (currentScene && trimmed) {
        currentScene.description += (currentScene.description ? '\n' : '') + trimmed;
      }
    }

    if (currentScene) result.scenes.push(currentScene);

    // Generate acts from scenes
    const scenesPerAct = Math.ceil(result.scenes.length / 3);
    for (let i = 0; i < 3; i++) {
      const actScenes = result.scenes.slice(i * scenesPerAct, (i + 1) * scenesPerAct);
      if (actScenes.length > 0) {
        result.acts.push({
          actNumber: i + 1,
          title: `Act ${i + 1}`,
          description: '',
          sceneIds: actScenes.map(s => s.sceneId),
        });
      }
    }

    // Set defaults if missing
    if (!result.title) result.title = 'Untitled';
    if (!result.logline) result.logline = 'A story about ' + result.characters[0]?.name || 'characters';

    return result;
  }

  private async parseSynopsis(content: string): Promise<ParsedSynopsis> {
    // Parse narrative synopsis into structured format
    const paragraphs = content.split('\n\n').filter(p => p.trim());
    
    return {
      title: 'Untitled',
      logline: content.slice(0, 200),
      genre: 'drama',
      narrativeArc: {
        setup: paragraphs[0] || '',
        confrontation: paragraphs.slice(1, -1).join('\n\n') || '',
        resolution: paragraphs[paragraphs.length - 1] || '',
      },
      characters: this.extractCharactersFromText(content),
      settings: this.extractSettingsFromText(content),
    };
  }

  private async parseBullets(content: string): Promise<ParsedBullets> {
    const lines = content.split('\n')
      .map(l => l.trim())
      .filter(l => l.length > 0 && /^[-*•]\s/.test(l))
      .map(l => l.replace(/^[-*•]\s*/, ''));

    return {
      title: 'Untitled',
      logline: lines.slice(0, 3).join('; '),
      genre: 'educational',
      keyPoints: lines,
      inferredStructure: this.inferStructureFromBullets(lines),
    };
  }

  private extractCharactersFromText(text: string): any[] {
    // Simple name extraction - production would use NER
    const names = new Set<string>();
    const words = text.match(/\b[A-Z][a-z]+\b/g) || [];
    for (const word of words) {
      if (word.length > 2 && word.length < 20) {
        names.add(word);
      }
    }
    return Array.from(names).slice(0, 5).map(name => ({
      characterId: crypto.randomUUID(),
      name,
      role: 'supporting',
      description: '',
      visualTraits: [],
    }));
  }

  private extractSettingsFromText(text: string): any[] {
    const settings = new Set<string>();
    const locationWords = ['room', 'house', 'office', 'street', 'park', 'city', 'forest', 'beach', 'mountain', 'space'];
    for (const word of locationWords) {
      if (text.toLowerCase().includes(word)) {
        settings.add(word);
      }
    }
    return Array.from(settings).slice(0, 3).map(setting => ({
      settingId: crypto.randomUUID(),
      name: setting,
      type: 'interior' as const,
      description: setting,
    }));
  }

  private inferStructureFromBullets(bullets: string[]): any {
    // Group bullets into acts
    const perAct = Math.ceil(bullets.length / 3);
    const acts = [];
    for (let i = 0; i < 3; i++) {
      const actBullets = bullets.slice(i * perAct, (i + 1) * perAct);
      if (actBullets.length > 0) {
        acts.push({
          actNumber: i + 1,
          title: `Act ${i + 1}`,
          description: actBullets.join('; '),
          sceneIds: [],
        });
      }
    }
    return { acts };
  }

  private extractStructure(parsed: any, inputType: string): any {
    if (inputType === 'screenplay') {
      return parsed;
    }

    // Convert synopsis/bullets to screenplay structure
    const scenes = this.generateScenesFromParsed(parsed);
    const acts = this.groupScenesIntoActs(scenes);

    return {
      ...parsed,
      scenes,
      acts,
    };
  }

  private generateScenesFromParsed(parsed: any): any[] {
    const scenes = [];
    const source = parsed.narrativeArc || parsed.inferredStructure || { acts: [] };

    for (const act of source.acts || []) {
      const points = act.description.split(';').filter((p: string) => p.trim());
      
      for (let i = 0; i < points.length; i++) {
        scenes.push({
          sceneId: crypto.randomUUID(),
          actNumber: act.actNumber,
          sceneNumber: i + 1,
          slugline: `INT. LOCATION - DAY`,
          description: points[i].trim(),
          characters: [],
          settingId: crypto.randomUUID(),
          estimatedDurationSeconds: 60,
          emotionalBeats: [],
          visualCues: [],
          cameraSuggestions: [],
        });
      }
    }

    return scenes.length > 0 ? scenes : [{
      sceneId: crypto.randomUUID(),
      actNumber: 1,
      sceneNumber: 1,
      slugline: 'INT. LOCATION - DAY',
      description: 'Opening scene',
      characters: [],
      settingId: crypto.randomUUID(),
      estimatedDurationSeconds: 60,
      emotionalBeats: [],
      visualCues: [],
      cameraSuggestions: [],
    }];
  }

  private groupScenesIntoActs(scenes: any[]): any[] {
    const acts = [];
    const scenesPerAct = Math.ceil(scenes.length / 3);
    
    for (let i = 0; i < 3; i++) {
      const actScenes = scenes.slice(i * 3, (i + 1) * 3);
      if (actScenes.length > 0) {
        acts.push({
          actNumber: i + 1,
          title: `Act ${i + 1}`,
          description: '',
          sceneIds: actScenes.map(s => s.sceneId),
        });
      }
    }
    return acts;
  }

  private async analyzeVisualIntent(structure: any): Promise<Map<string, any>> {
    const visualIntent = new Map();

    for (const scene of structure.scenes || []) {
      // Analyze scene for visual intent
      const intent = {
        mood: this.inferMood(scene.description),
        palette: this.inferPalette(scene.description),
        compositionHints: this.inferComposition(scene.description),
        lightingMood: this.inferLighting(scene.description),
      };
      visualIntent.set(scene.sceneId, intent);
    }

    return visualIntent;
  }

  private inferMood(description: string): string {
    const moods = {
      tense: ['tension', 'suspense', 'danger', 'threat', 'fear'],
      joyful: ['happy', 'joy', 'celebration', 'laugh', 'smile'],
      sad: ['sad', 'grief', 'loss', 'tear', 'mourn'],
      mysterious: ['mystery', 'secret', 'unknown', 'shadow', 'hidden'],
      peaceful: ['calm', 'peace', 'quiet', 'serene', 'gentle'],
      epic: ['battle', 'war', 'massive', 'huge', 'grand'],
    };

    const lower = description.toLowerCase();
    for (const [mood, keywords] of Object.entries(moods)) {
      if (keywords.some(k => lower.includes(k))) return mood;
    }
    return 'neutral';
  }

  private inferPalette(description: string): string[] {
    const palettes: Record<string, string[]> = {
      warm: ['warm', 'sunset', 'golden', 'fire', 'candle', 'autumn'],
      cool: ['cold', 'winter', 'ice', 'blue', 'night', 'moon'],
      vibrant: ['colorful', 'bright', 'vivid', 'rainbow', 'neon'],
      muted: ['gray', 'dull', 'fade', 'pale', 'washed'],
      monochrome: ['black', 'white', 'noir', 'silhouette'],
    };

    const lower = description.toLowerCase();
    for (const [palette, keywords] of Object.entries(palettes)) {
      if (keywords.some(k => lower.includes(k))) {
        return this.getPaletteColors(palette);
      }
    }
    return ['#333333', '#666666', '#999999', '#CCCCCC', '#FFFFFF'];
  }

  private getPaletteColors(palette: string): string[] {
    const palettes: Record<string, string[]> = {
      warm: ['#FF6B35', '#F7931E', '#FFD23F', '#FFFFFF', '#1A1A1A'],
      cool: ['#1B2A4A', '#2E4A6A', '#4A7C9C', '#89B4D4', '#FFFFFF'],
      vibrant: ['#FF006E', '#FB5607', '#FFBE0B', '#8338EC', '#3A86FF'],
      muted: ['#6D6875', '#9D9AA5', '#C5C0C8', '#E8E4E9', '#2D2D2D'],
      monochrome: ['#000000', '#333333', '#666666', '#999999', '#FFFFFF'],
    };
    return palettes[palette] || palettes.muted;
  }

  private inferComposition(description: string): string[] {
    const hints = [];
    const lower = description.toLowerCase();
    
    if (lower.includes('close') || lower.includes('face') || lower.includes('eye')) {
      hints.push('close_up');
    }
    if (lower.includes('wide') || lower.includes('landscape') || lower.includes('establishing')) {
      hints.push('wide_shot');
    }
    if (lower.includes('action') || lower.includes('movement') || lower.includes('run')) {
      hints.push('dynamic_composition');
    }
    if (lower.includes('dialogue') || lower.includes('conversation') || lower.includes('talk')) {
      hints.push('over_the_shoulder');
    }
    return hints.length > 0 ? hints : ['medium_shot'];
  }

  private inferLighting(description: string): string {
    const lower = description.toLowerCase();
    if (lower.includes('dark') || lower.includes('night') || lower.includes('shadow')) return 'low_key';
    if (lower.includes('bright') || lower.includes('sun') || lower.includes('day')) return 'high_key';
    if (lower.includes('dramatic') || lower.includes('contrast') || lower.includes('shadow')) return 'chiaroscuro';
    return 'natural';
  }

  private finalizeNarrative(
    structure: any,
    visualIntent: Map<string, any>,
    rawInput: RawInput
  ): NormalizedNarrative {
    // Extract characters and settings from structure
    const characters = this.extractAllCharacters(structure);
    const settings = this.extractAllSettings(structure);

    return {
      goal: this.inferGoal(rawInput.content),
      targetAudience: 'general',
      tone: this.inferTone(rawInput.content),
      informationDensity: 'medium',
      visualMetaphors: this.extractVisualMetaphors(rawInput.content),
      structure: {
        acts: structure.acts || [],
        scenes: structure.scenes || [],
        characters,
        settings,
      },
      constraints: {
        maxDurationSeconds: this.config.maxDurationSeconds,
        stylePreset: this.config.style?.preset,
        styleMix: this.config.style?.mix,
        characterContinuity: this.config.continuity?.seriesMode || false,
      },
    };
  }

  private extractAllCharacters(structure: any): any[] {
    const chars = new Map<string, any>();
    
    for (const scene of structure.scenes || []) {
      for (const charName of scene.characters || []) {
        if (!chars.has(charName)) {
          chars.set(charName, {
            characterId: crypto.randomUUID(),
            name: charName,
            role: 'supporting',
            description: '',
            visualTraits: [],
          });
        }
      }
    }
    return Array.from(chars.values());
  }

  private extractAllSettings(structure: any): any[] {
    const settings = new Map<string, any>();
    
    for (const scene of structure.scenes || []) {
      if (scene.settingId && scene.slugline) {
        if (!settings.has(scene.settingId)) {
          const match = scene.slugline.match(/(INT|EXT|INT\/EXT)\.\s+([^-]+)/i);
          settings.set(scene.settingId, {
            settingId: scene.settingId,
            name: match ? match[2].trim() : 'Unknown Location',
            type: scene.slugline.startsWith('INT') ? 'interior' : 'exterior',
            description: match ? match[2].trim() : '',
          });
        }
      }
    }
    return Array.from(settings.values());
  }

  private inferGoal(content: string): NormalizedNarrative['goal'] {
    const lower = content.toLowerCase();
    if (lower.includes('explain') || lower.includes('teach') || lower.includes('concept')) return 'explain_concept';
    if (lower.includes('sell') || lower.includes('promote') || lower.includes('market')) return 'marketing';
    if (lower.includes('story') || lower.includes('tale') || lower.includes('narrative')) return 'tell_story';
    if (lower.includes('educat') || lower.includes('lesson') || lower.includes('course')) return 'educational_series';
    if (lower.includes('tiktok') || lower.includes('reel') || lower.includes('short')) return 'social_short';
    return 'tell_story';
  }

  private inferTone(content: string): NormalizedNarrative['tone'] {
    const lower = content.toLowerCase();
    if (lower.includes('funny') || lower.includes('humor') || lower.includes('comedy')) return 'playful';
    if (lower.includes('serious') || lower.includes('dramatic') || lower.includes('intense')) return 'cinematic';
    if (lower.includes('technical') || lower.includes('precise') || lower.includes('accurate')) return 'technical';
    if (lower.includes('simple') || lower.includes('minimal') || lower.includes('clean')) return 'minimalist';
    return 'serious';
  }

  private extractVisualMetaphors(content: string): string[] {
    const metaphors = [
      'lightbulb', 'puzzle', 'journey', 'mountain', 'bridge', 'key', 'door',
      'mirror', 'lens', 'compass', 'map', 'seed', 'tree', 'river', 'storm',
      'anchor', 'wing', 'flame', 'spark', 'shadow', 'light', 'voice', 'echo',
    ];
    
    const lower = content.toLowerCase();
    return metaphors.filter(m => lower.includes(m));
  }

  // ============================================================================
  // Checkpointing
  // ============================================================================

  protected getCurrentProgress(): number {
    return (this.currentStep / this.totalSteps) * 1.0;
  }

  protected getCurrentTask(): string {
    const tasks = [
      'Analyzing input...',
      'Parsing content...',
      'Extracting structure...',
      'Analyzing visual intent...',
      'Finalizing narrative...',
    ];
    return tasks[this.currentStep - 1] || 'Processing...';
  }

  protected getStateForCheckpoint(): any {
    return {
      currentStep: this.currentStep,
      totalSteps: this.totalSteps,
    };
  }

  protected restoreState(state: any): void {
    this.currentStep = state.currentStep || 0;
  }

  protected getCurrentOutput(): any {
    return null; // Output only available at completion
  }

  protected hashOutput(output: any): string {
    return 'pending';
  }
}