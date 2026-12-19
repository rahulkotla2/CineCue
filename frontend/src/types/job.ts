export interface ShowRecord {
  show_key: string;
  movie_title: string;
  language: string;
  format: string;
  show_time_label: string;
  show_date_time?: string;
  screen_name: string;
  booking_url: string;
  movie_booking_url?: string;
  avail_status: number;
  date_code?: string;
}

export interface SeatSection {
  name: string;
  monitor_key: string;
  price_label?: string;
  price?: string | number;
  status_label?: string | null;
  available?: boolean | null;
  area_cat_code?: string;
}

export interface SeatAlertRecord {
  seat_key: string;
  row: string;
  seat: string;
  section_name: string;
  section_monitor_key: string;
  area_code: string;
  price: string;
  booking_url: string;
  event_title?: string;
  show_time_label?: string;
}

export interface JobNotification {
  id: number;
  message: string;
  success: boolean;
  error: string | null;
  created_at: string;
}

export interface JobEvent {
  id: number;
  phase: string;
  message: string;
  detail: Record<string, unknown> | null;
  created_at: string;
}

export interface Job {
  id: string;
  label: string;
  source_url: string;
  status: string;
  status_label: string;
  interval_seconds: number;
  can_schedule: boolean;
  created_at: string;
  last_check_at: string | null;
  last_error: string | null;
  last_result: LastResult | null;
  discovered_movies: string[];
  discovered_sections: SeatSection[];
  tracker_type: "venue" | "seat_layout" | string;
  notifications: JobNotification[];
  discovery?: DiscoveryPayload;
  config: Record<string, unknown>;
}

export interface DiscoveryPayload {
  shows?: ShowRecord[];
  movies?: string[];
  show_count?: number;
  sections?: SeatSection[];
  show_context?: Record<string, string>;
  section_count?: number;
  tracker_type?: string;
}

export interface CheckResultPayload {
  date_code: string;
  fetched_at?: string;
  shows: ShowRecord[];
  added: ShowRecord[];
  baseline_established: boolean;
  fetch_failed: boolean;
  fetch_error: string | null;
  shows_from_cache?: boolean;
}

export interface SeatCheckResultPayload {
  monitor_name: string;
  scope: string;
  fetched_at: string;
  available_count: number;
  available_seats: SeatAlertRecord[];
  added: SeatAlertRecord[];
  layout_seats?: LayoutSeat[];
  layout_area_order?: string[];
  baseline_established: boolean;
  fetch_failed: boolean;
  fetch_error: string | null;
  consecutive_failures?: number;
  notified_seat_keys?: string[];
  notification_errors?: string[];
}

export interface LayoutSeat {
  row: string;
  seat: string;
  available: boolean;
  area_code: string;
  section_monitor_key: string;
  section_name?: string;
  seat_key: string;
  /** False for price sections you are not watching (still shown on hall map). */
  monitored?: boolean;
}

export type LastResult =
  | {
      phase: "discovery";
      tracker_type?: string;
      shows?: ShowRecord[];
      movies?: string[];
      show_count?: number;
      sections?: SeatSection[];
      show_context?: Record<string, string>;
      section_count?: number;
    }
  | {
      phase: "monitor";
      tracker_type?: string;
      results: CheckResultPayload[] | SeatCheckResultPayload[];
    };

export interface CreateJobBody {
  url: string;
  interval_seconds: number;
}

export interface ScheduleJobBody {
  movie_title_contains?: string;
  section_monitor_keys?: string[];
}
