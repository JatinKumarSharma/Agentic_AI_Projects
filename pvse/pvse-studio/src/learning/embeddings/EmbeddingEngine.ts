/**
 * PVSE Studio - Local Embedding Engine
 * Uses ONNX Runtime with all-MiniLM-L6-v2 for 384-dim embeddings
 */

import * as ort from 'onnxruntime-node';
import * as path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

export interface EmbeddingConfig {
  modelPath: string;
  maxLength: number;
  pooling: 'mean' | 'cls' | 'max';
  normalize: boolean;
}

export const DEFAULT_EMBEDDING_CONFIG: EmbeddingConfig = {
  modelPath: path.join(__dirname, '..', '..', '..', 'models', 'all-MiniLM-L6-v2.onnx'),
  maxLength: 256,
  pooling: 'mean',
  normalize: true,
};

export class EmbeddingEngine {
  private session: ort.InferenceSession | null = null;
  private tokenizer: Tokenizer;
  private config: EmbeddingConfig;
  private initialized = false;

  constructor(config: Partial<EmbeddingConfig> = {}) {
    this.config = { ...DEFAULT_EMBEDDING_CONFIG, ...config };
    this.tokenizer = new Tokenizer();
  }

  async initialize(): Promise<void> {
    if (this.initialized) return;

    try {
      this.session = await ort.InferenceSession.create(this.config.modelPath, {
        executionProviders: ['cpu'],
        graphOptimizationLevel: 'all',
      });
      this.initialized = true;
      console.log('[EmbeddingEngine] Initialized successfully');
    } catch (e) {
      console.error('[EmbeddingEngine] Failed to initialize:', e);
      throw new Error(`Failed to load embedding model: ${e}`);
    }
  }

  async embed(text: string): Promise<number[]> {
    if (!this.initialized) await this.initialize();
    if (!this.session) throw new Error('Session not initialized');

    const tokens = this.tokenizer.encode(text, this.config.maxLength);
    const inputIds = new ort.Tensor('int64', BigInt64Array.from(tokens.map((t: number) => BigInt(t))), [1, tokens.length]);
    const attentionMask = new ort.Tensor('int64', new BigInt64Array(tokens.length).fill(1n), [1, tokens.length]);

    const feeds = { input_ids: inputIds, attention_mask: attentionMask };
    const results = await this.session!.run(feeds);

    // Get last hidden state: [1, seq_len, hidden_dim]
    const lastHiddenState = results.last_hidden_state as ort.Tensor;
    const embeddings = this.pool(lastHiddenState, attentionMask);

    if (this.config.normalize) {
      return this.normalize(embeddings);
    }
    return embeddings;
  }

  async embedBatch(texts: string[]): Promise<number[][]> {
    if (!this.initialized) await this.initialize();
    if (!this.session) throw new Error('Session not initialized');

    const batchSize = texts.length;
    const allTokens = texts.map(t => this.tokenizer.encode(t, this.config.maxLength));
    const maxLen = Math.max(...allTokens.map(t => t.length));
    
    const paddedTokens = allTokens.map(t => {
      const padded = [...t];
      while (padded.length < maxLen) padded.push(0);
      return padded;
    });

    const inputIds = new ort.Tensor('int64', BigInt64Array.from(paddedTokens.flat().map((t: number) => BigInt(t))), [batchSize, maxLen]);
    const attentionMask = new ort.Tensor('int64',
      new BigInt64Array(batchSize * maxLen).fill(1n),
      [batchSize, maxLen]
    );

    const feeds = { input_ids: inputIds, attention_mask: attentionMask };
    const results = await this.session!.run(feeds);

    const lastHiddenState = results.last_hidden_state as ort.Tensor;
    const embeddings: number[][] = [];

    for (let i = 0; i < batchSize; i++) {
      const tokenEmbeddings = (lastHiddenState.data as Float32Array).slice(i * maxLen * 384, (i + 1) * maxLen * 384);
      const mask = allTokens[i].map(() => 1);
      const pooled = this.poolTensor(tokenEmbeddings, mask, maxLen);
      embeddings.push(this.config.normalize ? this.normalize(pooled) : pooled);
    }

    return embeddings;
  }

  private pool(tensor: ort.Tensor, attentionMask: ort.Tensor): number[] {
    const data = tensor.data as Float32Array;
    const mask = attentionMask.data as BigInt64Array;
    const [batch, seqLen, hiddenDim] = tensor.dims;
    
    const pooled = new Float32Array(hiddenDim);
    let validTokens = 0;

    for (let i = 0; i < seqLen; i++) {
      if (mask[i] === 0n) continue;
      validTokens++;
      for (let j = 0; j < hiddenDim; j++) {
        pooled[j] += data[i * hiddenDim + j];
      }
    }

    if (validTokens > 0) {
      for (let j = 0; j < hiddenDim; j++) {
        pooled[j] /= validTokens;
      }
    }

    return Array.from(pooled);
  }

  private poolTensor(data: Float32Array, mask: number[], maxLen: number, hiddenDim = 384): number[] {
    const pooled = new Float32Array(hiddenDim);
    let validTokens = 0;

    for (let i = 0; i < maxLen; i++) {
      if (mask[i] === 0) continue;
      validTokens++;
      for (let j = 0; j < hiddenDim; j++) {
        pooled[j] += data[i * hiddenDim + j];
      }
    }

    if (validTokens > 0) {
      for (let j = 0; j < hiddenDim; j++) {
        pooled[j] /= validTokens;
      }
    }

    return Array.from(pooled);
  }

  private normalize(vec: number[]): number[] {
    let norm = 0;
    for (const v of vec) norm += v * v;
    norm = Math.sqrt(norm);
    if (norm === 0) return vec;
    return vec.map(v => v / norm);
  }

  async similarity(a: number[], b: number[]): Promise<number> {
    if (a.length !== b.length) throw new Error('Vector dimension mismatch');
    let dot = 0, normA = 0, normB = 0;
    for (let i = 0; i < a.length; i++) {
      dot += a[i] * b[i];
      normA += a[i] * a[i];
      normB += b[i] * b[i];
    }
    return dot / (Math.sqrt(normA) * Math.sqrt(normB));
  }

  async cosineDistance(a: number[], b: number[]): Promise<number> {
    return 1 - await this.similarity(a, b);
  }

  dispose(): void {
    if (this.session) {
      (this.session as any).release?.();
      this.session = null;
      this.initialized = false;
    }
  }
}

// ============================================================================
// Simple Tokenizer (BERT-style WordPiece approximation)
// In production, use @xenova/transformers or proper tokenizer
// ============================================================================

class Tokenizer {
  private vocab: Map<string, number> = new Map();
  private unkToken = '[UNK]';
  private clsToken = '[CLS]';
  private sepToken = '[SEP]';
  private padToken = '[PAD]';

  constructor() {
    // Load minimal vocab - in production load from file
    this.loadBasicVocab();
  }

  private loadBasicVocab(): void {
    // Minimal vocab for demo - production loads from vocab.txt
    const basicTokens = [
      this.padToken, this.unkToken, this.clsToken, this.sepToken,
      'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by',
      'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did',
      'i', 'you', 'he', 'she', 'it', 'we', 'they', 'me', 'him', 'her', 'us', 'them',
      'this', 'that', 'these', 'those', 'my', 'your', 'his', 'her', 'its', 'our', 'their',
      'character', 'scene', 'shot', 'camera', 'light', 'color', 'sound', 'music', 'voice',
      'happy', 'sad', 'angry', 'excited', 'calm', 'serious', 'funny', 'dramatic',
      'indoor', 'outdoor', 'day', 'night', 'morning', 'evening', 'bright', 'dark',
      'cut', 'dissolve', 'fade', 'pan', 'zoom', 'tilt', 'dolly', 'crane',
      'approve', 'reject', 'modify', 'change', 'create', 'update', 'delete',
    ];

    basicTokens.forEach((token, idx) => {
      this.vocab.set(token, idx);
    });
  }

  encode(text: string, maxLength: number): number[] {
    const tokens = this.tokenize(text.toLowerCase());
    const ids = [this.vocab.get(this.clsToken)!];
    
    for (const token of tokens) {
      if (ids.length >= maxLength - 1) break;
      ids.push(this.vocab.get(token) ?? this.vocab.get(this.unkToken)!);
    }
    
    ids.push(this.vocab.get(this.sepToken)!);
    
    // Pad to maxLength
    while (ids.length < maxLength) {
      ids.push(this.vocab.get(this.padToken)!);
    }
    
    return ids.slice(0, maxLength);
  }

  private tokenize(text: string): string[] {
    // Simple whitespace + punctuation tokenization
    // Production: use proper WordPiece/BPE tokenizer
    return text
      .replace(/[.,!?;:()\[\]{}"]/g, ' $& ')
      .split(/\s+/)
      .filter(t => t.length > 0);
  }

  decode(ids: number[]): string {
    const reverseVocab = new Map(Array.from(this.vocab.entries()).map(([k, v]) => [v, k]));
    return ids
      .map(id => reverseVocab.get(id) ?? this.unkToken)
      .filter(t => ![this.clsToken, this.sepToken, this.padToken].includes(t))
      .join(' ');
  }
}

// ============================================================================
// Singleton Instance
// ============================================================================

let embeddingEngineInstance: EmbeddingEngine | null = null;

export function getEmbeddingEngine(config?: Partial<EmbeddingConfig>): EmbeddingEngine {
  if (!embeddingEngineInstance) {
    embeddingEngineInstance = new EmbeddingEngine(config);
  }
  return embeddingEngineInstance;
}

export async function initializeEmbeddingEngine(config?: Partial<EmbeddingConfig>): Promise<EmbeddingEngine> {
  const engine = getEmbeddingEngine(config);
  await engine.initialize();
  return engine;
}