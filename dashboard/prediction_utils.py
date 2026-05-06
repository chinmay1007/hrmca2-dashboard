import os
import joblib
import pandas as pd
from django.conf import settings

MODEL_PATH = os.path.join(settings.BASE_DIR, 'dashboard', 'ml_models', 'model.pkl')

try:
    _rf_classifier = joblib.load(MODEL_PATH)
except:
    _rf_classifier = None

def predict_reward_eligibility_util(experience, rating, thresholds=None):
    """Predict reward eligibility using ML + custom thresholds."""
    if thresholds:
        if experience < thresholds.get('experience', 0):
            return 0, "Below experience threshold."
        if rating < thresholds.get('rating', 0):
            return 0, "Below performance rating threshold."

    if _rf_classifier is None:
        return -1, "Model not loaded."

    input_data = pd.DataFrame([[experience, rating]],
                              columns=['Experience_Years', 'Performance_Rating'])
    prediction = _rf_classifier.predict(input_data)[0]

    if prediction == 1:
        if rating >= 4.5: return 1, "Strategic Excellence Award"
        if rating >= 4.2: return 1, "Outstanding Performer"
        if rating >= 4.0: return 1, "High Achiever"
        return 1, "Rising Star"
    return 0, "None"
