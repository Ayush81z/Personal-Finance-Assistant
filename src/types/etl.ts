/**
 * Typed frontend preparation interfaces for the future PySpark / Airflow ETL pipeline.
 * Not executed in Stage 1; used to align import job metadata and provenance.
 */
export type EtlStageName =
  | 'document_ingestion'
  | 'document_extraction'
  | 'data_transformation'
  | 'validation'
  | 'deduplication'
  | 'reconciliation'
  | 'financial_record_loading';

export interface EtlStageMetadata {
  stage: EtlStageName;
  label: string;
  status: 'simulated_ready' | 'not_connected';
}

export const PLANNED_ETL_STAGES: EtlStageMetadata[] = [
  { stage: 'document_ingestion', label: 'Document ingestion', status: 'simulated_ready' },
  { stage: 'document_extraction', label: 'Document extraction', status: 'not_connected' },
  { stage: 'data_transformation', label: 'Data transformation', status: 'simulated_ready' },
  { stage: 'validation', label: 'Validation', status: 'simulated_ready' },
  { stage: 'deduplication', label: 'Deduplication', status: 'simulated_ready' },
  { stage: 'reconciliation', label: 'Reconciliation', status: 'simulated_ready' },
  { stage: 'financial_record_loading', label: 'Financial record loading', status: 'simulated_ready' },
];
