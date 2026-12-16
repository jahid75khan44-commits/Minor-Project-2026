import React, { useState } from 'react';
import { MapContainer, TileLayer, Marker, Popup, CircleMarker, useMap } from 'react-leaflet';
import L from 'leaflet';
import { fmtRound } from '../../utils/format';
import { useApp } from '../../context/AppContext';
import { Layers, MapPin, Navigation, Eye, Droplets, Thermometer, Wind } from 'lucide-react';

// Fix Leaflet marker icon URL issue in React bundlers
delete (L.Icon.Default.prototype as any)._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
  iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png'
});

const MapRecenter: React.FC<{ lat: number; lon: number }> = ({ lat, lon }) => {
  const map = useMap();
  React.useEffect(() => {
    map.setView([lat, lon], map.getZoom());
  }, [lat, lon, map]);
  return null;
};

export const GISMap: React.FC = () => {
  const { location, weather, useDeviceLocation, settings, isLoadingWeather, weatherError } = useApp();

  const [mapTileStyle, setMapTileStyle] = useState<'dark' | 'streets' | 'satellite'>(
    settings.theme === 'dark' ? 'dark' : 'streets'
  );
  const [currentPosition, setCurrentPosition] = useState<{ lat: number; lon: number } | null>(null);

  // India-wide default view only when no location is chosen yet (centre of India, zoomed out).
  const lat = location?.latitude ?? 22.9;
  const lon = location?.longitude ?? 79.0;

  const tileUrls = {
    dark: 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png',
    streets: 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
    satellite: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'
  };

  const locateCurrentPosition = () => {
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setCurrentPosition({ lat: position.coords.latitude, lon: position.coords.longitude });
        useDeviceLocation();
      },
      () => undefined,
      { timeout: 10000, maximumAge: 300000 }
    );
  };

  return (
    <div className="glass-panel rounded-3xl p-4 md:p-6 border border-slate-200 dark:border-slate-800 space-y-4 flex flex-col h-[calc(100vh-140px)] min-h-[550px] transition-colors duration-200">
      {/* Top Map Controls Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 dark:border-slate-800 pb-3 shrink-0">
        <div className="flex items-center space-x-3">
          <div className="p-2.5 rounded-2xl bg-saffron-500/10 text-saffron-600 dark:text-saffron-500 border border-saffron-500/20">
            <Layers className="w-5 h-5" />
          </div>
          <div>
            <h2 className="font-bold text-base md:text-lg text-slate-900 dark:text-white">India GIS Weather Map</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">Base map with your selected location. Weather overlay layers (rain, temperature, wind) are not available yet.</p>
          </div>
        </div>

        {/* Layer Controls & Tile Switchers */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-1 text-xs">
            <button
              onClick={() => setMapTileStyle('dark')}
              className={`px-2.5 py-1 rounded-lg font-semibold ${
                mapTileStyle === 'dark' ? 'bg-slate-800 text-white' : 'text-slate-600 dark:text-slate-400'
              }`}
            >
              Dark
            </button>
            <button
              onClick={() => setMapTileStyle('streets')}
              className={`px-2.5 py-1 rounded-lg font-semibold ${
                mapTileStyle === 'streets' ? 'bg-slate-800 text-white' : 'text-slate-600 dark:text-slate-400'
              }`}
            >
              Streets
            </button>
            <button
              onClick={() => setMapTileStyle('satellite')}
              className={`px-2.5 py-1 rounded-lg font-semibold ${
                mapTileStyle === 'satellite' ? 'bg-slate-800 text-white' : 'text-slate-600 dark:text-slate-400'
              }`}
            >
              Satellite
            </button>
          </div>

          <button
            onClick={locateCurrentPosition}
            className="p-2 rounded-xl bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-saffron-600 dark:text-saffron-400 border border-slate-200 dark:border-slate-700 transition-colors"
            title="Recenter to my location"
          >
            <Navigation className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Map Display Container */}
      <div className="flex-1 relative rounded-2xl overflow-hidden border border-slate-800">
        {isLoadingWeather && (
          <div className="absolute inset-0 z-[1000] bg-slate-900/40 flex items-center justify-center text-xs text-white">
            Loading weather map data…
          </div>
        )}
        {weatherError && !isLoadingWeather && (
          <div className="absolute top-3 left-3 z-[1000] rounded-xl bg-red-950/90 text-red-100 px-3 py-2 text-xs">
            {weatherError}
          </div>
        )}
        <MapContainer center={[lat, lon]} zoom={6} scrollWheelZoom={true} className="w-full h-full">
          <TileLayer
            attribution='&copy; <a href="https://carto.com/">CARTO</a> & OpenStreetMap'
            url={tileUrls[mapTileStyle]}
          />
          <MapRecenter lat={lat} lon={lon} />

          {location && (
          <Marker position={[lat, lon]}>
            <Popup>
              <div className="p-1 space-y-1 text-slate-100">
                <h4 className="font-bold text-sm text-saffron-400">{location.name}</h4>
                <p className="text-xs text-slate-300">Temp: <strong>{fmtRound(weather?.temperature, '°C')}</strong></p>
                <p className="text-xs text-slate-300">Rain chance: <strong>{fmtRound(weather?.rain_probability, '%')}</strong></p>
                <p className="text-xs text-slate-300">Condition: {weather?.weather_desc ?? '—'}</p>
              </div>
            </Popup>
          </Marker>
          )}
          {currentPosition && (
            <CircleMarker
              center={[currentPosition.lat, currentPosition.lon]}
              radius={8}
              pathOptions={{ color: '#22c55e', fillColor: '#22c55e', fillOpacity: 0.8 }}
            >
              <Popup>Current device location</Popup>
            </CircleMarker>
          )}
        </MapContainer>

        <div className="absolute bottom-3 right-3 z-[1000] rounded-xl bg-white/95 dark:bg-slate-900/95 border border-slate-300 dark:border-slate-700 p-3 text-[11px] shadow-lg">
          <p className="font-bold mb-2">Map legend</p>
          <p>● Selected city marker</p>
          <p>● Current device location</p>
          <p className="mt-2 text-slate-500">Base map only · no unsupported live weather overlay</p>
        </div>
      </div>
    </div>
  );
};
