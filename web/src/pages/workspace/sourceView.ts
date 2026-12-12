import type { Source } from '../../types/source';

export interface SourceView {
  id: string;
  name: string;
  format: string;
  status: Source['status'];
  chunkCount: number | null;
  addedDate: string;
}

const FILE_EXT = /\.(pdf|docx|xlsx|md|markdown|txt|csv)$/i;

export function toSourceView(source: Source): SourceView {
  const ext = [source.title, source.domain, source.url]
    .map((v) => (v ? FILE_EXT.exec(v)?.[1] : undefined))
    .find(Boolean);
  return {
    id: source.documentId || source.id,
    name: source.title || source.url,
    format: ext ? ext.toUpperCase() : source.domain ? 'URL' : 'DOC',
    status: source.status,
    chunkCount: source.chunkCount,
    addedDate: source.addedDate,
  };
}

export function sourceMetaById(views: SourceView[]): Record<string, { name: string; format: string }> {
  return Object.fromEntries(views.map((v) => [v.id, { name: v.name, format: v.format }]));
}
