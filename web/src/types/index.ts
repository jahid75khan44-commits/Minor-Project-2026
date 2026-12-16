export interface LocationInfo {
  name: string;
  pincode?: string | null;
  district?: string | null;
  state?: string | null;
  latitude: number;
  longitude: number;
  approximate?: boolean;
}

export interface WarningItem {
  level: 'GREEN' | 'YELLOW' | 'ORANGE' | 'RED';
  category: string;
  headline: string;
  description: string;
  issued_at?: string | null;
  source: string;
  /** "official" = issued by a government agency; "estimate" = computed by WeatherGPT from forecasts */
  kind?: 'official' | 'estimate';
}

/** null means the data provider did not supply the value. Never substitute a default in the UI. */
export interface ForecastHourlyItem {
  time: string;
  temperature: number | null;
  rain_probability: number | null;
  rain_mm: number | null;
  wind_speed: number | null;
  weather_code: number | null;
  weather_desc: string | null;
  uv_index: number | null;
}

export interface ForecastDailyItem {
  date: string;
  temp_max: number | null;
  temp_min: number | null;
  rain_probability: number | null;
  precipitation_sum: number | null;
  weather_code: number | null;
  weather_desc: string | null;
  uv_index_max: number | null;
  sunrise: string | null;
  sunset: string | null;
}

export type WarningsStatus = 'ok' | 'not_configured' | 'unavailable';

export interface WeatherSnapshot {
  location: LocationInfo;
  observed_at: string | null;
  timezone: string | null;
  temperature: number | null;
  feels_like: number | null;
  humidity: number | null;
  pressure: number | null;
  wind_speed: number | null;
  wind_direction: number | null;
  wind_gust: number | null;
  visibility: number | null;
  cloud_cover: number | null;
  rain: number | null;
  rain_probability: number | null;
  weather_code: number | null;
  weather_desc: string | null;
  uv_index: number | null;
  sunrise: string | null;
  sunset: string | null;
  warnings: WarningItem[];
  warnings_status: WarningsStatus;
  source: string;
  model: string;
}

export interface ForecastResponse {
  location: LocationInfo;
  current: WeatherSnapshot;
  hourly: ForecastHourlyItem[];
  daily: ForecastDailyItem[];
  source: string;
}

export interface WarningsResponse {
  location: LocationInfo;
  active_warnings: WarningItem[];
  highest_severity: string | null;
  total_warnings: number;
  warnings_status: WarningsStatus;
  note: string;
}

export interface ClimateTrend {
  location: string;
  latitude: number;
  longitude: number;
  baseline_period: string;
  baseline_mean_temp_c: number | null;
  latest_complete_year: number;
  trend_c_per_decade: number | null;
  trend_period: string | null;
  monthly: {
    month: string;
    normal_temp_c: number | null;
    normal_rainfall_mm: number | null;
    latest_year_temp_c: number | null;
    latest_year_rainfall_mm: number | null;
    temp_anomaly_c: number | null;
  }[];
  yearly: { year: number; mean_temp_c: number | null; anomaly_c: number | null }[];
  source: string;
}

export interface AqiResponse {
  available: boolean;
  observation_time?: string | null;
  us_aqi?: number | null;
  european_aqi?: number | null;
  category: string;
  health_guidance: string;
  pollutants: {
    pm2_5_ugm3?: number | null;
    pm10_ugm3?: number | null;
  };
  source: string;
}

export interface RiskResponse {
  risks: Record<string, { level: string; reason: string }>;
  detected_events: string[];
  recommended_actions: string[];
  source: string;
  basis: string;
}

export interface PincodeDetails {
  pincode: string;
  office_name: string;
  district: string;
  state: string;
  latitude?: number | null;
  longitude?: number | null;
  circle?: string;
  region?: string;
  coordinates_approximate?: boolean;
}

export interface ExplainabilityDetails {
  temperature: number | null;
  rain_probability: number | null;
  rain_mm: number | null;
  wind_kmh: number | null;
  uv_index: number | null;
  weather_code: number | null;
  weather_desc: string | null;
  data_source: string;
  nwp_model: string;
  updated_at: string | null;
  active_warnings: WarningItem[];
  matched_rules: string[];
}

export interface ChatMessage {
  id: string;
  sender: 'user' | 'assistant';
  text: string;
  timestamp: string;
  whyDetails?: ExplainabilityDetails;
  detectedEvents?: string[];
  recommendedActions?: string[];
  weatherSnapshot?: WeatherSnapshot;
  isError?: boolean;
}

export interface ChatResponse {
  query: string;
  intent: string;
  language: string;
  location_name?: string | null;
  answer: string;
  audio_url?: string;
  weather_snapshot?: WeatherSnapshot | null;
  detected_events: string[];
  recommended_actions: string[];
  why_explainability?: ExplainabilityDetails | null;
  answer_basis: string;
  target_date?: string | null;
  session_id?: string | null;
  llm_used: boolean;
}

export interface SavedLocation {
  id: string;
  label: string; // Home, Office, Farm, College, Custom
  pincode: string;
  name: string;
  district: string;
  state: string;
  latitude: number;
  longitude: number;
}

export type ThemeMode = 'dark' | 'light' | 'system';
export type FontSizeSetting = 'small' | 'normal' | 'large' | 'xlarge';
export type LineSpacingSetting = 'normal' | 'comfortable' | 'expanded';
export type ContentWidthSetting = 'standard' | 'wide';
export type OccupationSetting = 'general' | 'student' | 'farmer' | 'fisherman' | 'driver' | 'delivery_worker' | 'senior_citizen';

export interface AccessibilitySettings {
  textSize: FontSizeSetting;
  lineSpacing: LineSpacingSetting;
  contentWidth: ContentWidthSetting;
  highContrast: boolean;
  reducedMotion: boolean;
  readAloud: boolean;
}

export interface AppSettings {
  theme: ThemeMode;
  language: string; // ISO 639 code ('en', 'hi', 'bn', etc.)
  accessibility: AccessibilitySettings;
  occupation: OccupationSetting;
  notificationsEnabled: boolean;
  notificationCategories: {
    severeWeather: boolean;
    rainAlerts: boolean;
    thunderstorms: boolean;
    heatwaves: boolean;
    savedLocations: boolean;
  };
}
