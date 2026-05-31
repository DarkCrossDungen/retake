export interface CellStyle {
  background?: string;
  color?: string;
  fontWeight?: string;
  align?: 'left' | 'center' | 'right';
}

export interface Cell {
  value: string;
  formula?: string | null;
  style?: CellStyle;
}

export interface GridPreview {
  title: string;
  headers: string[];
  rows: Cell[][];
  columnWidths: number[];
  rowHeights?: number[];
}

export interface Config {
  provider: string;
  model: string;
  openai_key: string;
  anthropic_key: string;
}

export const STAGE_NAMES = ['Skeleton', 'Structure', 'Design', 'Enrichment', 'Export'];
