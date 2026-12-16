import React, { createContext, useContext, useState, useEffect } from 'react';
import {
  WeatherSnapshot,
  ForecastResponse,
  AppSettings,
  SavedLocation,
  ChatMessage,
  LocationInfo
} from '../types';
import {
  fetchForecast,
  postChatQuery,
  fetchConversationMessages,
  createConversationApi,
  fetchPreferences,
  updatePreferencesApi,
} from '../services/api';
import { getTranslation, TranslationKeys } from '../localization/translations';

interface AppContextType {
  settings: AppSettings;
  updateSettings: (newSettings: Partial<AppSettings>) => void;
  updateAccessibility: (newAcc: Partial<AppSettings['accessibility']>) => void;
  location: LocationInfo | null;
  setLocation: (loc: LocationInfo | null) => void;
  weather: WeatherSnapshot | null;
  forecast: ForecastResponse | null;
  isLoadingWeather: boolean;
  weatherError: string | null;
  refreshWeather: (queryOrPincode?: string, lat?: number, lon?: number) => Promise<void>;
  useDeviceLocation: () => Promise<void>;
  savedLocations: SavedLocation[];
  addSavedLocation: (loc: Omit<SavedLocation, 'id'>) => void;
  removeSavedLocation: (id: string) => void;
  replaceSavedLocations: (locations: SavedLocation[]) => void;
  chatHistory: ChatMessage[];
  currentSessionId: string;
  addChatMessage: (msg: ChatMessage) => void;
  sendChatQuery: (queryText: string) => Promise<void>;
  emergencyMode: boolean;
  toggleEmergencyMode: () => void;
  speakText: (text: string) => void;
  clearChat: () => void;
  loadChatHistory: (sessionId: string) => Promise<void>;
  t: (key: keyof TranslationKeys) => string;
}

const DEFAULT_SETTINGS: AppSettings = {
  theme: 'light',
  language: 'en',
  accessibility: {
    textSize: 'normal',
    lineSpacing: 'normal',
    contentWidth: 'standard',
    highContrast: false,
    reducedMotion: false,
    readAloud: false
  },
  occupation: 'general',
  notificationsEnabled: true,
  notificationCategories: {
    severeWeather: true,
    rainAlerts: true,
    thunderstorms: true,
    heatwaves: true,
    savedLocations: true
  }
};

const LOCATION_KEY = 'weathergpt_last_location';
const SESSION_KEY = 'weathergpt_session_id';

function loadLastLocation(): LocationInfo | null {
  try {
    const raw = localStorage.getItem(LOCATION_KEY);
    return raw ? (JSON.parse(raw) as LocationInfo) : null;
  } catch {
    return null;
  }
}

const SPEECH_LANG: Record<string, string> = { en: 'en-IN', hinglish: 'hi-IN', hi: 'hi-IN', bn: 'bn-IN', ta: 'ta-IN', te: 'te-IN', mr: 'mr-IN', gu: 'gu-IN', kn: 'kn-IN', ml: 'ml-IN', pa: 'pa-IN' };

const WELCOME: ChatMessage = {
  id: 'welcome',
  sender: 'assistant',
  text: "Namaste! I'm WeatherGPT. Pick a location, then ask about the weather, rain, or what to wear or carry.",
  timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
};

const AppContext = createContext<AppContextType | undefined>(undefined);

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  // Load persisted settings from localStorage
  const [settings, setSettings] = useState<AppSettings>(() => {
    const saved = localStorage.getItem('weathergpt_settings');
    if (saved) {
      try { return JSON.parse(saved); } catch (e) {}
    }
    return DEFAULT_SETTINGS;
  });

  const [location, setLocationState] = useState<LocationInfo | null>(loadLastLocation);
  const [weather, setWeather] = useState<WeatherSnapshot | null>(null);
  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [isLoadingWeather, setIsLoadingWeather] = useState<boolean>(false);
  const [weatherError, setWeatherError] = useState<string | null>(null);
  const [emergencyMode, setEmergencyMode] = useState<boolean>(false);
  // Load saved locations from localStorage
  const [savedLocations, setSavedLocations] = useState<SavedLocation[]>(() => {
    const saved = localStorage.getItem('weathergpt_saved_locations');
    if (saved) {
      try { return JSON.parse(saved); } catch (e) {}
    }
    return [];
  });

  // Chat state
  const [chatHistory, setChatHistory] = useState<ChatMessage[]>([WELCOME]);
  const [sessionId, setSessionId] = useState<string>(() => {
    const saved = localStorage.getItem(SESSION_KEY);
    if (saved) return saved;
    const created = `sess_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
    localStorage.setItem(SESSION_KEY, created);
    return created;
  });

  // Persist settings
  useEffect(() => {
    localStorage.setItem('weathergpt_settings', JSON.stringify(settings));
    
    // Apply Theme to document.documentElement
    const root = document.documentElement;
    root.classList.remove('dark', 'light', 'high-contrast');
    if (settings.theme === 'dark' || (settings.theme === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches)) {
      root.classList.add('dark');
    } else {
      root.classList.add('light');
    }

    // Apply High Contrast
    if (settings.accessibility.highContrast) {
      root.classList.add('high-contrast');
    }

    // Apply Text Scaling to --font-scale
    const fontScaleMap = { small: '0.875', normal: '1', large: '1.15', xlarge: '1.3' };
    root.style.setProperty('--font-scale', fontScaleMap[settings.accessibility.textSize] || '1');

    // Apply Line Spacing
    const lineSpacingMap = { normal: '1.5', comfortable: '1.75', expanded: '2.0' };
    root.style.setProperty('--line-height-scale', lineSpacingMap[settings.accessibility.lineSpacing] || '1.5');
  }, [settings]);

  useEffect(() => {
    fetchPreferences()
      .then((preferences) => {
        setSettings((prev) => ({
          ...prev,
          language: preferences.language ?? prev.language,
          occupation: preferences.occupation ?? prev.occupation,
          theme: preferences.theme ?? prev.theme,
        }));
      })
      .catch(() => undefined);
  }, []);

  // Persist saved locations
  useEffect(() => {
    localStorage.setItem('weathergpt_saved_locations', JSON.stringify(savedLocations));
  }, [savedLocations]);

  // Persist last used location
  useEffect(() => {
    try {
      if (location) localStorage.setItem(LOCATION_KEY, JSON.stringify(location));
    } catch { /* storage unavailable */ }
  }, [location]);

  // Initial fetch only if the user already chose a location before. No default city is assumed.
  useEffect(() => {
    if (location) refreshWeather(location.pincode ?? location.name, location.latitude, location.longitude);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /** The backend resolves PIN / place name / coordinates and returns location + current + forecast in one call. */
  const refreshWeather = async (query?: string, lat?: number, lon?: number) => {
    const hasCoords = lat !== undefined && lon !== undefined;
    if (!query?.trim() && !hasCoords) {
      setWeatherError('Enter a PIN code or place name, or use your device location.');
      return;
    }
    setIsLoadingWeather(true);
    setWeatherError(null);
    try {
      // coordinates win when given (GPS / map click); otherwise let the server resolve the text
      const data = await fetchForecast(hasCoords ? undefined : query?.trim(), hasCoords ? lat : undefined, hasCoords ? lon : undefined);
      setForecast(data);
      setWeather(data.current);
      setLocationState(data.location);
    } catch (err: any) {
      setWeatherError(err?.message || 'Could not update weather data.');
    } finally {
      setIsLoadingWeather(false);
    }
  };

  const useDeviceLocation = async () => {
    if (!navigator.geolocation) {
      setWeatherError('Your browser does not support device location. Search by PIN code or place name instead.');
      return;
    }
    setIsLoadingWeather(true);
    setWeatherError(null);
    navigator.geolocation.getCurrentPosition(
      (pos) => { void refreshWeather(undefined, pos.coords.latitude, pos.coords.longitude); },
      (err) => {
        setIsLoadingWeather(false);
        setWeatherError(
          err.code === err.PERMISSION_DENIED
            ? 'Location permission was denied. Allow it in your browser, or search by PIN code / place name.'
            : `Could not get your location (${err.message}). Search by PIN code or place name instead.`
        );
      },
      { timeout: 10000, enableHighAccuracy: false, maximumAge: 5 * 60 * 1000 }
    );
  };

  const updateSettings = (newSettings: Partial<AppSettings>) => {
    setSettings(prev => {
      const next = { ...prev, ...newSettings };
      void updatePreferencesApi({
        language: next.language,
        occupation: next.occupation,
        theme: next.theme,
      }).catch(() => undefined);
      return next;
    });
  };

  const updateAccessibility = (newAcc: Partial<AppSettings['accessibility']>) => {
    setSettings(prev => ({
      ...prev,
      accessibility: { ...prev.accessibility, ...newAcc }
    }));
  };

  const addSavedLocation = (loc: Omit<SavedLocation, 'id'>) => {
    const newLoc: SavedLocation = { ...loc, id: Date.now().toString() };
    setSavedLocations(prev => [...prev, newLoc]);
  };

  const removeSavedLocation = (id: string) => {
    setSavedLocations(prev => prev.filter(l => l.id !== id));
  };

  const replaceSavedLocations = (locations: SavedLocation[]) => {
    setSavedLocations(locations);
  };

  const addChatMessage = (msg: ChatMessage) => {
    setChatHistory(prev => [...prev, msg]);
  };

  const sendChatQuery = async (queryText: string) => {
    if (!queryText.trim()) return;

    const userMsg: ChatMessage = {
      id: Date.now().toString(),
      sender: 'user',
      text: queryText,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    };
    addChatMessage(userMsg);

    if (!location) {
      addChatMessage({
        id: (Date.now() + 1).toString(), sender: 'assistant', isError: true,
        text: 'Please choose a location first (PIN code, place name, or device location), then ask again.',
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      });
      return;
    }

    try {
      const response = await postChatQuery(
        queryText,
        location.pincode ?? location.name,
        location.latitude,
        location.longitude,
        settings.occupation,
        settings.language,
        sessionId
      );
      if (response.session_id) {
        setSessionId(response.session_id);
        localStorage.setItem(SESSION_KEY, response.session_id);
      }

      addChatMessage({
        id: (Date.now() + 1).toString(),
        sender: 'assistant',
        text: response.answer,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        whyDetails: response.why_explainability ?? undefined,
        detectedEvents: response.detected_events,
        recommendedActions: response.recommended_actions,
        weatherSnapshot: response.weather_snapshot ?? undefined
      });

      if (settings.accessibility.readAloud) speakText(response.answer);
    } catch (err: any) {
      // Never invent weather on failure: show the real error.
      addChatMessage({
        id: (Date.now() + 1).toString(), sender: 'assistant', isError: true,
        text: `I couldn't get weather data for that: ${err?.message || 'unknown error'}`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      });
    }
  };

  const clearChat = () => {
    const nextId = `sess_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
    setSessionId(nextId);
    localStorage.setItem(SESSION_KEY, nextId);
    void createConversationApi(nextId, settings.language);
    setChatHistory([WELCOME]);
  };

  const loadChatHistory = async (targetSessionId: string) => {
    try {
      const messages = await fetchConversationMessages(targetSessionId);
      setSessionId(targetSessionId);
      localStorage.setItem(SESSION_KEY, targetSessionId);
      setChatHistory(messages.map((message: any, index: number) => ({
        id: String(message.id ?? index),
        sender: message.role === 'assistant' ? 'assistant' : 'user',
        text: message.content,
        timestamp: message.created_at
          ? new Date(message.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
          : '',
      })));
    } catch {
      setChatHistory([WELCOME]);
    }
  };

  const toggleEmergencyMode = () => setEmergencyMode(prev => !prev);

  const speakText = (text: string) => {
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = SPEECH_LANG[settings.language] ?? 'en-IN';
      utterance.rate = 0.95;
      window.speechSynthesis.speak(utterance);
    }
  };

  const t = (key: keyof TranslationKeys) => getTranslation(settings.language, key);

  return (
    <AppContext.Provider
      value={{
        settings,
        updateSettings,
        updateAccessibility,
        location,
        setLocation: setLocationState,
        weather,
        forecast,
        isLoadingWeather,
        weatherError,
        refreshWeather,
        useDeviceLocation,
        savedLocations,
        addSavedLocation,
        removeSavedLocation,
        replaceSavedLocations,
        chatHistory,
        currentSessionId: sessionId,
        addChatMessage,
        sendChatQuery,
        emergencyMode,
        toggleEmergencyMode,
        speakText,
        clearChat,
        loadChatHistory,
        t
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export const useApp = () => {
  const context = useContext(AppContext);
  if (!context) {
    throw new Error('useApp must be used within an AppProvider');
  }
  return context;
};
