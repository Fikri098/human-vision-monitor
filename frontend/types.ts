// Types derived from OpenAPI 3.0 spec (HumanVisionMonitor API)
// Exported directly for easy importing in the API client.

// ---------------------------------------------------------------------------
// Auth & User
// ---------------------------------------------------------------------------

export interface RegisterPayload {
  username: string; // minLength 3, maxLength 50
  email: string; // format email
  password: string; // minLength 8
}

export interface LoginPayload {
  identifier: string; // username or email
  password: string;
}

export interface LoginResponse {
  status: string;
  username: string;
}

export interface RefreshResponse {
  status: string;
  username: string;
}

export interface LogoutResponse {
  status: string;
}

export interface AuthStatus {
  authenticated: boolean;
  username?: string;
  is_admin?: boolean;
}

export interface UserInfo {
  username: string;
  email: string;
  is_active: boolean;
  is_admin?: boolean;
  created_at?: string;
}

// ---------------------------------------------------------------------------
// Session
// ---------------------------------------------------------------------------

export interface CreateSessionPayload {
  title?: string;
  description?: string;
}

export interface SessionInfo {
  id: number;
  title?: string;
  description?: string;
  start_time: string; // ISO datetime
  end_time?: string;
  owner_id?: number;
}

export interface ListSessionsResponse {
  sessions: SessionInfo[];
}

// ---------------------------------------------------------------------------
// Detection
// ---------------------------------------------------------------------------

export interface DetectionResult {
  id: number;
  session_id: number;
  frame_seq: number;
  eye_state?: "open" | "closed" | "squint";
  eye_aspect_ratio?: number;
  expression?: string;
  expression_confidence?: number;
  head_pose?: {
    yaw: number;
    pitch: number;
    roll: number;
  };
  head_pitch?: number;
  head_yaw?: number;
  head_roll?: number;
  face_detected?: boolean;
  captured_at: string; // ISO datetime
}

export interface SubmitDetectionPayload {
  session_id: number;
  frame_seq: number;
  eye_state: "open" | "closed" | "squint";
  eye_aspect_ratio?: number;
  expression?: string;
  face_detected?: boolean;
  head_pose?: {
    yaw: number;
    pitch: number;
    roll: number;
  };
}

export interface ListDetectionResultsResponse {
  results: DetectionResult[];
}

// ---------------------------------------------------------------------------
// Settings
// ---------------------------------------------------------------------------

export interface SettingsMap {
  ear_threshold?: string;
  yaw_threshold?: string;
  pitch_threshold_up?: string;
  pitch_threshold_down?: string;
  session_timeout_minutes?: string;
  save_interval_ms?: string;
  [key: string]: string | undefined;
}

export interface SettingsResponse {
  status: string;
  settings: SettingsMap;
}

// ---------------------------------------------------------------------------
// Reports
// ---------------------------------------------------------------------------

export interface ReportSummaryResponse {
  status: string;
  total_sessions: number;
  total_frames: number;
  attention_score: number;
  average_ear: number;
  eye_states: Record<string, number>;
  eye_percentages: Record<string, number>;
  expressions: Record<string, number>;
  expression_percentages: Record<string, number>;
  head_pose_avg: {
    yaw: number;
    pitch: number;
    roll: number;
  };
  sessions: Array<{
    id: number;
    title?: string;
    start_time: string;
    end_time?: string;
  }>;
}

// ---------------------------------------------------------------------------
// Standardized Error Response (Blueprint)
// ---------------------------------------------------------------------------

export interface ErrorResponse {
  status: "error";
  code: string;
  message: string;
  details: Record<string, unknown>;
  timestamp: string;
}

// ---------------------------------------------------------------------------
// Health & WebSocket
// ---------------------------------------------------------------------------

export interface HealthCheck {
  status: "ok";
}

export interface WsStatus {
  status: string;
  camera: string;
}
