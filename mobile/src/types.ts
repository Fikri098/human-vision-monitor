/** Tipe data bersama antara UI, engine visi, dan API. */

export type EyeState = "open" | "closed" | "squint";
export type AlertLevel = "NONE" | "WARN" | "ALARM";

export interface HeadPose {
  yaw: number;
  pitch: number;
  roll: number;
}

/** Satu baris metrik turunan yang dikirim ke backend. Tidak ada gambar mentah. */
export interface FramePayload {
  frame_seq: number;
  eye_state: EyeState;
  face_detected: boolean;
  head_pose: HeadPose | null;
  expression: string | null;
  expression_confidence: number | null;
  /** ML Kit tidak menghasilkan 6 landmark mata; EAR sengaja null. */
  eye_aspect_ratio: null;
  captured_at: string;
}

export interface Session {
  id: number;
  title: string;
  description?: string | null;
  start_time: string;
  end_time: string | null;
  owner_id: number;
}

export interface DrowsinessEvent {
  id: number;
  session_id: number;
  event_type: AlertLevel;
  level: AlertLevel;
  ear: number | null;
  acknowledged: boolean;
  started_at: string;
}

export interface DrowsinessSummary {
  total_events: number;
  level_counts: Record<string, number>;
  type_counts: Record<string, number>;
  acknowledged_count: number;
  sessions_covered: number;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  refresh_expires_in: number;
}

export interface AuthUser {
  username: string;
  is_admin: boolean;
}

export interface LoginResponse extends TokenPair {
  status: string;
  username: string;
  is_admin: boolean;
}
