// Models with a real ETL + BigQuery pipeline behind them. The "Añadir datos"
// dropdown lists these (not the mock catalogue): the upload is tagged with the
// chosen id so the backend knows which model's transformations to run.

export interface InferenceModel {
  /** Id sent to the API; matches the ETL --dataset / inbound model id. */
  id: 'credit' | 'telco' | 'paysim';
  label: string;
}

export const INFERENCE_MODELS: InferenceModel[] = [
  { id: 'credit', label: 'Riesgo de Crédito' },
  { id: 'telco', label: 'Churn Telco' },
  { id: 'paysim', label: 'Fraude PaySim' },
];

// Best-effort default when the modal is opened from a mock catalogue card.
const CARD_TO_MODEL: Record<string, InferenceModel['id']> = {
  'credit-risk': 'credit',
  'fraud-detection': 'paysim',
  'churn-bancario': 'telco',
};

/** Pre-selected inference model for a given catalogue card id (falls back to the first). */
export function defaultModelForCard(cardId: string): InferenceModel['id'] {
  return CARD_TO_MODEL[cardId] ?? INFERENCE_MODELS[0].id;
}
