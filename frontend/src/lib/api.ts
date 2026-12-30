/* ──────────────────────────────────────────
   TicketIQ — Resilient Unified API Layer
   Calls real backend at VITE_API_BASE_URL.
   Gracefully falls back to mock data when backend
   is offline or unreachable (e.g. Failed to fetch).
   ────────────────────────────────────────── */
import type {
  PredictionResponse,
  InsightsResponse,
  ModelsResponse,
  ModelPredictResponse,
  FeedbackPayload,
  ReviewItem,
  RetrainResult,
  HealthResponse,
} from '../types';

import { getMockPrediction } from '../mocks/predict';
import { getMockInsights } from '../mocks/insights';
import { getSavedModels } from '../mocks/models';
import { getMockReviewQueue } from '../mocks/review';
import { startFirstCallTracking } from './serverStatus';

export const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '';
export const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true';

export type ApiMode = 'live' | 'mock-fallback' | 'mock';
type ApiModeListener = (mode: ApiMode) => void;
const apiModeListeners = new Set<ApiModeListener>();
let currentApiMode: ApiMode = USE_MOCK ? 'mock' : 'live';

export function getApiMode(): ApiMode {
  return currentApiMode;
}

export function subscribeApiMode(cb: ApiModeListener): () => void {
  apiModeListeners.add(cb);
  cb(currentApiMode);
  return () => {
    apiModeListeners.delete(cb);
  };
}

function setApiMode(mode: ApiMode) {
  if (currentApiMode !== mode) {
    currentApiMode = mode;
    apiModeListeners.forEach(cb => cb(currentApiMode));
  }
}

/** An error response from the API. The message is safe to show to the user. */
export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function errorMessage(status: number, body: string): string {
  if (status === 429) return 'Too many requests. Please wait a minute and try again.';
  try {
    const detail = JSON.parse(body).detail;
    if (typeof detail === 'string') return detail;
  } catch {
    // not JSON
  }
  return `API ${status}: ${body || 'request failed'}`;
}

function isNetworkError(err: unknown): boolean {
  if (err instanceof TypeError) return true;
  if (err instanceof Error) {
    const msg = err.message.toLowerCase();
    return (
      msg.includes('failed to fetch') ||
      msg.includes('networkerror') ||
      msg.includes('load failed') ||
      msg.includes('connection refused')
    );
  }
  return false;
}

const MODEL_TEST_OFFLINE = 'Model test unavailable: the backend is offline.';
const FEEDBACK_OFFLINE = 'Correction not saved: the backend is offline.';
const RETRAIN_OFFLINE = 'Retraining unavailable: the backend is offline.';

/* ── helpers ── */
async function delay(ms = 350): Promise<void> {
  return new Promise(r => setTimeout(r, ms + Math.random() * 200));
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const finishTracking = !USE_MOCK ? startFirstCallTracking(BASE_URL) : () => {};
  try {
    const res = await fetch(`${BASE_URL}${path}`, {
      ...init,
      headers: {
        'Content-Type': 'application/json',
        ...init?.headers,
      },
    });
    if (!res.ok) {
      const body = await res.text().catch(() => '');
      throw new ApiError(res.status, errorMessage(res.status, body));
    }
    return (await res.json()) as T;
  } finally {
    finishTracking();
  }
}

/* ── public API with auto-fallback ── */

export async function predictTicket(text: string): Promise<PredictionResponse> {
  if (USE_MOCK) {
    await delay(500);
    return getMockPrediction(text);
  }
  try {
    const res = await request<PredictionResponse>('/api/predict', {
      method: 'POST',
      body: JSON.stringify({ text }),
    });
    setApiMode('live');
    return res;
  } catch (err) {
    if (isNetworkError(err)) {
      setApiMode('mock-fallback');
      console.warn(`[TicketIQ API] Backend unreachable at ${BASE_URL || window.location.origin}. Using local mock prediction.`);
      await delay(400);
      return getMockPrediction(text);
    }
    throw err;
  }
}

/**
 * Prediction for the Live Stream page: real when the backend is up, otherwise marked
 * as simulated. store: false keeps the replayed samples out of Insights and the queue.
 */
export async function predictStreamTicket(
  text: string,
): Promise<{ prediction: PredictionResponse; latencyMs: number | null }> {
  if (!USE_MOCK) {
    const start = performance.now();
    try {
      const prediction = await request<PredictionResponse>('/api/predict', {
        method: 'POST',
        body: JSON.stringify({ text, store: false }),
      });
      setApiMode('live');
      return { prediction, latencyMs: Math.round(performance.now() - start) };
    } catch (err) {
      if (!isNetworkError(err)) throw err;
      setApiMode('mock-fallback');
    }
  }
  return { prediction: getMockPrediction(text), latencyMs: null };
}

export async function fetchInsights(): Promise<InsightsResponse> {
  if (USE_MOCK) {
    await delay(300);
    return getMockInsights();
  }
  try {
    const res = await request<InsightsResponse>('/api/insights');
    setApiMode('live');
    return res;
  } catch (err) {
    if (isNetworkError(err)) {
      setApiMode('mock-fallback');
      console.warn(`[TicketIQ API] Backend unreachable at ${BASE_URL || window.location.origin}. Using mock insights.`);
      await delay(200);
      return getMockInsights();
    }
    throw err;
  }
}

export async function fetchModels(): Promise<ModelsResponse> {
  if (USE_MOCK) {
    await delay(300);
    return getSavedModels();
  }
  try {
    const res = await request<ModelsResponse>('/api/models');
    setApiMode('live');
    return res;
  } catch (err) {
    if (isNetworkError(err)) {
      setApiMode('mock-fallback');
      console.warn(`[TicketIQ API] Backend unreachable at ${BASE_URL || window.location.origin}. Using the saved copy of the evaluation results.`);
      await delay(200);
      return getSavedModels();
    }
    throw err;
  }
}

export async function predictWithModel(model: string, text: string): Promise<ModelPredictResponse> {
  if (USE_MOCK) throw new Error(MODEL_TEST_OFFLINE);
  try {
    const res = await request<ModelPredictResponse>('/api/models/predict', {
      method: 'POST',
      body: JSON.stringify({ model, text }),
    });
    setApiMode('live');
    return res;
  } catch (err) {
    if (isNetworkError(err)) {
      setApiMode('mock-fallback');
      throw new Error(MODEL_TEST_OFFLINE, { cause: err });
    }
    throw err;
  }
}

/** Never simulated: the page must not say a correction was recorded when it was not. */
export async function submitFeedback(payload: FeedbackPayload): Promise<{ status: string }> {
  if (USE_MOCK) throw new Error(FEEDBACK_OFFLINE);
  try {
    const res = await request<{ status: string }>('/api/feedback', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    setApiMode('live');
    return res;
  } catch (err) {
    if (isNetworkError(err)) {
      setApiMode('mock-fallback');
      throw new Error(FEEDBACK_OFFLINE, { cause: err });
    }
    throw err;
  }
}

export async function fetchReviewQueue(): Promise<ReviewItem[]> {
  if (USE_MOCK) {
    await delay(300);
    return getMockReviewQueue();
  }
  try {
    const res = await request<ReviewItem[]>('/api/review');
    setApiMode('live');
    return res;
  } catch (err) {
    if (isNetworkError(err)) {
      setApiMode('mock-fallback');
      console.warn(`[TicketIQ API] Backend unreachable. Using mock review queue.`);
      await delay(200);
      return getMockReviewQueue();
    }
    throw err;
  }
}

export async function addToReviewQueue(ticket: {
  ticket_id: string;
  text: string;
  predicted_category: string;
  predicted_urgency: string;
  confidence: number;
}): Promise<{ status: string; id: string }> {
  if (USE_MOCK) {
    await delay(200);
    return { status: 'added', id: `RV-${ticket.ticket_id}` };
  }
  try {
    const res = await request<{ status: string; id: string }>('/api/review/add', {
      method: 'POST',
      body: JSON.stringify(ticket),
    });
    setApiMode('live');
    return res;
  } catch (err) {
    if (isNetworkError(err)) {
      setApiMode('mock-fallback');
      console.warn(`[TicketIQ API] Backend unreachable. Simulated review item added.`);
      await delay(200);
      return { status: 'added', id: `RV-${ticket.ticket_id}` };
    }
    throw err;
  }
}

/** Never simulated: a made-up retraining result would show invented scores. */
export async function triggerRetrain(adminToken: string): Promise<RetrainResult> {
  if (USE_MOCK) throw new Error(RETRAIN_OFFLINE);
  try {
    const res = await request<RetrainResult>('/api/retrain', {
      method: 'POST',
      headers: { 'X-Admin-Token': adminToken },
    });
    setApiMode('live');
    return res;
  } catch (err) {
    if (isNetworkError(err)) {
      setApiMode('mock-fallback');
      throw new Error(RETRAIN_OFFLINE, { cause: err });
    }
    throw err;
  }
}

export async function healthCheck(): Promise<HealthResponse> {
  if (USE_MOCK) {
    return { status: 'healthy', version: '1.0.0-mock' };
  }
  try {
    const res = await request<HealthResponse>('/api/health');
    setApiMode('live');
    return res;
  } catch (err) {
    if (isNetworkError(err)) {
      setApiMode('mock-fallback');
      return { status: 'offline-fallback', version: '1.0.0-mock-fallback' };
    }
    throw err;
  }
}
