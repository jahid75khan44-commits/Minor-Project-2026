import json
import os
import pickle
from datetime import date, timedelta
from typing import Any, Dict, List, Optional
import numpy as np
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from app.providers.open_meteo_provider import OpenMeteoProvider
from app.core.logging import logger

ARTIFACT_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "ml_models"))


class WeatherRiskMLModel:
    """
    Statistical Severe-Weather Risk Classifier trained strictly on real Open-Meteo ERA5
    historical daily weather observations (never on fabricated datasets).
    Target label: severe_weather_day = 1 if (
        precip_sum >= 35.0 mm OR temp_max >= 40.0 C OR temp_min <= 4.0 C OR wind_max >= 35.0 km/h
    ) else 0.
    Limitations:
      - Uses ERA5 daily reanalysis features (temp_max, temp_min, temp_mean, wind_max, prior-day precip)
        to estimate elevated risk likelihood, NOT official IMD warnings.
      - Threshold-derived labels from reanalysis grid cells may smooth localized convective extremes.
    """

    def __init__(self, artifact_dir: str = ARTIFACT_DIR):
        self.artifact_dir = artifact_dir
        self.model_path = os.path.join(self.artifact_dir, "risk_classifier.pkl")
        self.meta_path = os.path.join(self.artifact_dir, "risk_model_metrics.json")
        self.model = None
        self.metadata: Optional[Dict[str, Any]] = None
        self._load_if_exists()

    def _load_if_exists(self) -> None:
        if os.path.exists(self.model_path) and os.path.exists(self.meta_path):
            try:
                with open(self.model_path, "rb") as f:
                    self.model = pickle.load(f)
                with open(self.meta_path, "r", encoding="utf-8") as f:
                    self.metadata = json.load(f)
            except Exception as exc:
                logger.debug("Could not load ML risk model: %s", exc)

    async def train_and_evaluate(
        self, locations: Optional[List[tuple[str, float, float]]] = None
    ) -> Dict[str, Any]:
        locs = locations or [
            ("Mumbai", 19.0760, 72.8777),
            ("Delhi", 28.6139, 77.2090),
            ("Indore", 22.7196, 75.8577),
            ("Kolkata", 22.5726, 88.3639),
        ]
        provider = OpenMeteoProvider()
        end_dt = (date.today() - timedelta(days=5)).isoformat()
        start_dt = (date.today() - timedelta(days=365 * 3 + 5)).isoformat()

        X_rows: List[List[float]] = []
        y_rows: List[int] = []

        for _, lat, lon in locs:
            archive = await provider.get_historical_daily(lat, lon, start_dt, end_dt)
            daily = archive.get("daily", {})
            tmax = daily.get("temperature_2m_max", [])
            tmin = daily.get("temperature_2m_min", [])
            tmean = daily.get("temperature_2m_mean", [])
            precip = daily.get("precipitation_sum", [])
            wind = daily.get("wind_speed_10m_max", [])

            for i in range(1, len(tmax)):
                if None in (tmax[i], tmin[i], tmean[i], precip[i], wind[i], tmax[i - 1], precip[i - 1]):
                    continue
                is_severe = int(
                    float(precip[i]) >= 35.0
                    or float(tmax[i]) >= 40.0
                    or float(tmin[i]) <= 4.0
                    or float(wind[i]) >= 35.0
                )
                X_rows.append(
                    [
                        float(tmax[i]),
                        float(tmin[i]),
                        float(tmean[i]),
                        float(tmax[i]) - float(tmin[i]),
                        float(wind[i]),
                        float(precip[i - 1]),
                        float(tmax[i - 1]),
                    ]
                )
                y_rows.append(is_severe)

        X = np.array(X_rows, dtype=np.float32)
        y = np.array(y_rows, dtype=np.int32)

        if len(X) < 100 or len(np.unique(y)) < 2:
            raise ValueError("Insufficient historical ERA5 class diversity to train classifier.")

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=42, stratify=y)

        candidates = {
            "random_forest": RandomForestClassifier(n_estimators=120, max_depth=8, class_weight="balanced", random_state=42),
            "gradient_boosting": GradientBoostingClassifier(n_estimators=100, max_depth=3, random_state=42),
        }

        eval_results: Dict[str, Dict[str, float]] = {}
        best_name = ""
        best_f1 = -1.0
        best_clf = None

        for name, clf in candidates.items():
            clf.fit(X_train, y_train)
            preds = clf.predict(X_test)
            f1 = float(f1_score(y_test, preds, zero_division=0))
            eval_results[name] = {
                "accuracy": round(float(accuracy_score(y_test, preds)), 4),
                "precision": round(float(precision_score(y_test, preds, zero_division=0)), 4),
                "recall": round(float(recall_score(y_test, preds, zero_division=0)), 4),
                "f1": round(f1, 4),
            }
            if f1 >= best_f1:
                best_f1 = f1
                best_name = name
                best_clf = clf

        os.makedirs(self.artifact_dir, exist_ok=True)
        self.model = best_clf
        self.metadata = {
            "dataset_source": "Open-Meteo Historical Weather Archive (ERA5 Reanalysis)",
            "locations": [name for name, _, _ in locs],
            "date_range": f"{start_dt} to {end_dt}",
            "sample_count": int(len(X)),
            "positive_severe_days": int(y.sum()),
            "selected_model": best_name,
            "evaluation_metrics": eval_results,
            "features": ["temp_max", "temp_min", "temp_mean", "diurnal_range", "wind_max", "prev_day_precip", "prev_day_tmax"],
            "limitations": [
                "Statistical risk indicator trained on ERA5 reanalysis grid cells; not an official IMD warning.",
                "Localized micro-scale cloudbursts or lightning may not appear in daily grid averages.",
            ],
        }
        with open(self.model_path, "wb") as f:
            pickle.dump(self.model, f)
        with open(self.meta_path, "w", encoding="utf-8") as f:
            json.dump(self.metadata, f, indent=2)

        return self.metadata

    def predict_risk_probability(
        self, temp_max: float, temp_min: float, temp_mean: float, wind_max: float, prev_precip: float = 0.0, prev_tmax: Optional[float] = None
    ) -> Optional[Dict[str, Any]]:
        if self.model is None or self.metadata is None:
            return None
        ptmax = temp_max if prev_tmax is None else prev_tmax
        features = np.array([[temp_max, temp_min, temp_mean, temp_max - temp_min, wind_max, prev_precip, ptmax]], dtype=np.float32)
        prob = float(self.model.predict_proba(features)[0][1])
        return {
            "model_type": self.metadata["selected_model"],
            "severe_weather_probability": round(prob, 3),
            "is_experimental_estimate": True,
            "dataset_source": self.metadata["dataset_source"],
        }


ml_risk_model = WeatherRiskMLModel()
