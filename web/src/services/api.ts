import {
  WeatherSnapshot,
  ForecastResponse,
  PincodeDetails,
  ChatResponse,
  WarningsResponse,
  ClimateTrend
  , AqiResponse
  , RiskResponse
} from '../types';

const BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) || '/api/v1';

export class ApiError extends Error {
  status: number;
  code?: string;
  constructor(message: string, status: number, code?: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

/** fetch + JSON with readable errors (backend returns {error, detail}). */
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    const headers = new Headers(init?.headers);
    const token = localStorage.getItem('weathergpt_auth_token');
    if (token) headers.set('Authorization', `Bearer ${token}`);
    res = await fetch(`${BASE_URL}${path}`, { ...init, headers });
  } catch {
    throw new ApiError('Cannot reach the WeatherGPT server. Check that the backend is running.', 0, 'network');
  }
  if (!res.ok) {
    let detail = res.statusText;
    let code: string | undefined;
    try {
      const body = await res.json();
      if (typeof body.detail === 'string') detail = body.detail;
      else if (Array.isArray(body.detail)) detail = 'Invalid request: ' + body.detail.map((d: any) => d.msg).join('; ');
      code = body.error;
    } catch { /* non-JSON error body */ }
    throw new ApiError(detail || `Request failed (${res.status})`, res.status, code);
  }
  return res.json() as Promise<T>;
}

function qs(params: Record<string, string | number | undefined | null>): string {
  const p = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') p.append(k, String(v));
  });
  return p.toString();
}

export const fetchCurrentWeather = (location?: string, lat?: number, lon?: number) =>
  request<WeatherSnapshot>(`/weather/current?${qs({ location, lat, lon })}`);

export const fetchForecast = (location?: string, lat?: number, lon?: number) =>
  request<ForecastResponse>(`/weather/forecast?${qs({ location, lat, lon })}`);

export const fetchPincodeDetails = (pin: string) =>
  request<PincodeDetails>(`/location/pincode/${encodeURIComponent(pin)}`);

export const searchLocations = (query: string) =>
  request<PincodeDetails[]>(`/location/search?${qs({ q: query })}`);

export const resolveLocation = (query?: string, lat?: number, lon?: number) =>
  request<{
    query: string; resolved_name: string; pincode?: string | null; district?: string | null;
    state?: string | null; latitude: number; longitude: number; approximate: boolean;
  }>(`/location/resolve?${qs({ q: query, lat, lon })}`);

export const fetchWarnings = (location?: string, lat?: number, lon?: number) =>
  request<WarningsResponse>(`/warnings?${qs({ location, lat, lon })}`);

export const postChatQuery = (
  query: string,
  location?: string,
  latitude?: number,
  longitude?: number,
  occupation: string = 'general',
  language: string = 'en',
  sessionId?: string
) =>
  request<ChatResponse>('/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, location, latitude, longitude, occupation, language, session_id: sessionId }),
  });

export const fetchSupportedLanguages = () => request<any[]>('/language/supported');

export const translateText = (text: string, targetLanguage: string, sourceLanguage: string = 'en') =>
  request<any>('/language/translate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, target_language: targetLanguage, source_language: sourceLanguage }),
  });

export const fetchClimateTrend = (location?: string, lat?: number, lon?: number) =>
  request<ClimateTrend>(`/climate/trend?${qs({ location, lat, lon })}`);

export const fetchAqi = (location?: string, lat?: number, lon?: number) =>
  request<AqiResponse>(`/intelligence/aqi?${qs({ location, lat, lon })}`);

export const fetchRiskSummary = (location?: string, lat?: number, lon?: number) =>
  request<RiskResponse>(`/intelligence/risks?${qs({ location, lat, lon })}`);

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: { id: string; name: string; email: string };
}

export interface ConversationSummary {
  session_id: string;
  title: string;
  active_location?: string | null;
  active_pincode?: string | null;
  language: string;
  updated_at?: string | null;
}

export const signupAuth = (payload: {
  name: string; email: string; password: string; confirm_password: string;
}) => request<AuthResponse>('/auth/signup', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(payload),
});

export const loginAuth = (payload: { email: string; password: string }) =>
  request<AuthResponse>('/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  export const requestPasswordResetApi = (email: string) =>
    request<{ message: string }>('/auth/password-reset/request', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email }),
    });

  export const completePasswordResetApi = (payload: {
    token: string; password: string; confirm_password: string;
  }) => request<{ message: string }>('/auth/password-reset/complete', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

export const logoutAuth = () => request<{ status: string }>('/auth/logout', { method: 'POST' });

export const fetchSavedLocations = () => request<any[]>('/locations');

export const addSavedLocationApi = (payload: {
  label: string; name: string; pincode?: string; district?: string; state?: string;
  latitude: number; longitude: number;
}) => request<any>('/locations', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(payload),
});

export const deleteSavedLocationApi = (id: string) =>
  request<any>(`/locations/${encodeURIComponent(id)}`, { method: 'DELETE' });

export const fetchConversations = () => request<ConversationSummary[]>('/conversations');

export const createConversationApi = (sessionId?: string, language: string = 'en') =>
  request<any>('/conversations', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, language }),
  });

export const fetchConversationMessages = (sessionId: string) =>
  request<any[]>(`/conversations/${encodeURIComponent(sessionId)}/messages`);

export const deleteConversationApi = (sessionId: string) =>
  request<any>(`/conversations/${encodeURIComponent(sessionId)}`, { method: 'DELETE' });

export const deleteAllConversationsApi = () =>
  request<{ status: string; deleted_count: number }>('/conversations', { method: 'DELETE' });

export const fetchPreferences = () => request<any>('/preferences');

export const updatePreferencesApi = (payload: Record<string, unknown>) =>
  request<any>('/preferences', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
