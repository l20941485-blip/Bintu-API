export type IngestTab = 'files' | 'urls' | 'raw';

export interface UploadQueueItem {
  id: string;
  name: string;
  format: string;
  sizeBytes: number;
  progress: number;
  status: string;
  error: boolean;
}
