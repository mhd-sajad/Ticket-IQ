/* ──────────────────────────────────────────
   Offline copy of the Model Lab results.
   data/metrics.json is an exact copy of backend/artifacts/metrics.json
   (backend/tests/test_metrics_copy.py fails if they differ).
   ────────────────────────────────────────── */
import metrics from '../data/metrics.json';
import type { ModelsResponse } from '../types';

export function getSavedModels(): ModelsResponse {
  return {
    models: metrics.models,
    confusion_matrices: metrics.confusion_matrices,
    per_class: metrics.per_class,
  };
}
