import React, { useState } from 'react';
import { AppProvider } from './context/AppContext';
import { AppShell } from './components/layout/AppShell';
import { WeatherHero } from './components/weather/WeatherHero';
import { HourlyForecastTimeline } from './components/weather/HourlyForecastTimeline';
import { DailyForecastList } from './components/weather/DailyForecastList';
import { TemperatureChart } from './components/weather/TemperatureChart';
import { WeatherIntelligence } from './components/weather/WeatherIntelligence';
import { AuthScreen } from './components/auth/AuthScreen';
import { logoutAuth } from './services/api';
import { WeatherGPTChat } from './components/chat/WeatherGPTChat';
import { GISMap } from './components/map/GISMap';
import { AlertCenter } from './components/alerts/AlertCenter';
import { ClimateAnalytics } from './components/climate/ClimateAnalytics';
import { SavedLocations } from './components/locations/SavedLocations';
import { SettingsPanel } from './components/settings/SettingsPanel';

export const MainContent: React.FC<{ onLogout: () => void }> = ({ onLogout }) => {
  const [activeTab, setActiveTab] = useState<string>('home');

  const renderActiveTab = () => {
    switch (activeTab) {
      case 'home':
        return (
          <div className="space-y-6">
            <WeatherHero />
            <HourlyForecastTimeline />
            <TemperatureChart />
            <WeatherIntelligence />
            <DailyForecastList />
          </div>
        );
      case 'map':
        return <GISMap />;
      case 'forecast':
        return (
          <div className="space-y-6">
            <DailyForecastList />
            <HourlyForecastTimeline />
            <TemperatureChart />
          </div>
        );
      case 'alerts':
        return <AlertCenter />;
      case 'chat':
        return <WeatherGPTChat />;
      case 'climate':
        return <ClimateAnalytics />;
      case 'saved':
        return <SavedLocations />;
      case 'settings':
        return <SettingsPanel />;
      default:
        return (
          <div className="space-y-6">
            <WeatherHero />
            <HourlyForecastTimeline />
          </div>
        );
    }
  };

  return (
    <AppShell activeTab={activeTab} setActiveTab={setActiveTab} onLogout={onLogout}>
      {renderActiveTab()}
    </AppShell>
  );
};

export function App() {
  const [token, setToken] = React.useState<string | null>(() => {
    if (new URLSearchParams(window.location.search).has('reset_token')) {
      localStorage.removeItem('weathergpt_auth_token');
      return null;
    }
    return localStorage.getItem('weathergpt_auth_token');
  });

  const handleAuthenticated = (nextToken: string) => {
    localStorage.setItem('weathergpt_auth_token', nextToken);
    setToken(nextToken);
  };

  const handleLogout = () => {
    void logoutAuth().finally(() => {
      localStorage.removeItem('weathergpt_auth_token');
      setToken(null);
    });
  };

  if (!token) return <AuthScreen onAuthenticated={handleAuthenticated} />;

  return (
    <AppProvider>
      <MainContent onLogout={handleLogout} />
    </AppProvider>
  );
}

export default App;
