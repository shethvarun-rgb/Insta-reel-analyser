export type Mode = "ai" | "code" | "blank";

export interface Param {
  key: string;
  name: string;
  meaning: string;
  allowed: string;
  mode: Mode;
  list: boolean;
  selected: boolean;
}

export interface Settings {
  believability_many: number;
  believability_some: number;
  min_comments: number;
  known_products: string[];
  skincare_brands: string[];
}

export type LinkStatus = "Pending" | "Running" | "Complete" | "Partial" | "Failed" | "Not a reel";

export interface LinkItem {
  shortcode: string;
  url: string;
  original: string;
  status: LinkStatus;
  error?: string;
}

export interface Result {
  shortcode: string;
  link: string;
  status: string;
  confidence: string;
  notes: string;
  collected_on: string;
  values: Record<string, string | number>;
  evidence: [string, string, string][];
  transcript: string;
  cost_usd: number;
  tokens?: number;
  model?: string;
}

export interface JobItem {
  idx: number;
  shortcode: string;
  original: string;
  status: LinkStatus;
  step: string;
  result: Result | null;
}

export interface Job {
  id: string;
  status: "queued" | "running" | "paused" | "done";
  message: string;
  total: number;
  done: number;
  current: string | null;
  current_index: number | null;
  step: string;
  cost_usd: number;
  temp_empty: boolean;
  mock: boolean;
  items: JobItem[];
}

export interface BackendStatus {
  api_key: boolean;
  cookies: boolean;
  ffmpeg: boolean;
  whisper_model: string;
  whisper_loaded: boolean;
  claude_model: string;
  mock: boolean;
  temp_empty: boolean;
}
