"""Curated non-medical verified comfort tips engine for cancer symptom support."""

from functools import lru_cache
from typing import Literal

ComfortTopic = Literal["nausea", "fatigue", "pain", "mouth_sores", "radiation_throat", "neuropathy", "dehydration", "appetite", "general"]

_VERIFIED_TIPS: dict[str, dict[str, object]] = {
    "nausea": {
        "title": "Nausea Comfort Tips",
        "tips": [
            "Take small, frequent sips of cool water, ginger tea, or clear broth instead of large glasses at once.",
            "Try 5-6 small bland meals (toast, crackers, rice, banana) rather than 2-3 heavy meals.",
            "Avoid strong cooking odors and greasy/fried foods; sit upright for 30 minutes after eating.",
        ],
        "warning": "Contact your care team promptly if you cannot keep fluids down for more than 24 hours.",
    },
    "fatigue": {
        "title": "Chemo Fatigue & Energy Pacing",
        "tips": [
            "Pace your day: prioritize 1-2 essential tasks during your highest-energy window and schedule short 20-minute rests.",
            "Gentle 5-10 minute indoor stretching or a slow walk can ease fatigue without draining reserves.",
            "Stay hydrated and accept Help Board offers from family for errands or groceries.",
        ],
        "warning": "If fatigue is paired with dizziness, fainting, or shortness of breath, report it immediately.",
    },
    "mouth_sores": {
        "title": "Gentle Mouth Care (Mucositis Relief)",
        "tips": [
            "Rinse gently 3-4 times daily with a baking-soda and salt water rinse (avoid alcohol-based mouthwashes).",
            "Choose soft, cool or room-temperature foods (yogurt, smoothies, mashed potatoes) and avoid spicy or acidic items.",
        ],
        "warning": "Alert your nurse if painful mouth ulcers prevent drinking fluids or cause bleeding.",
    },
    "radiation_throat": {
        "title": "Radiation Throat & Esophagus Irritation Relief",
        "tips": [
            "Sip cool or room-temperature water, honey-warm herbal tea (if permitted), or soothing electrolyte drinks gently throughout the day.",
            "Choose soft, moist foods (oatmeal, yogurt, mashed potatoes, dal soup) and avoid hot, spicy, crunchy, or acidic foods.",
            "Use a prescribed soothing throat rinse before meals and run a clean cool-mist humidifier at night if dry cough irritates your throat.",
        ],
        "warning": "Call your oncology clinic promptly if swallowing liquids becomes painful, you develop a fever >= 38.0°C, or a dry cough worsens with shortness of breath.",
    },
    "neuropathy": {
        "title": "Neuropathy Safety & Hand/Foot Comfort",
        "tips": [
            "Use Voice-to-Text dictation in Care Rooms whenever finger tingling makes typing uncomfortable.",
            "Wear supportive non-slip footwear indoors and test bath water temperature with your elbow or thermometer.",
        ],
        "warning": "Tell your oncologist before your next infusion if numbness worsens or affects walking/buttoning clothes.",
    },
    "dehydration": {
        "title": "Hydration Recovery Tips",
        "tips": [
            "Keep a measured water bottle nearby and tap +250 ml in your chat quick-bar every hour while awake.",
            "Mix oral electrolyte solution, popsicles, or diluted broth if plain water feels hard to swallow.",
        ],
        "warning": "Dark urine, dizziness on standing, or dry mouth signals urgent need for extra fluids or clinic review.",
    },
    "pain": {
        "title": "Non-Medical Pain Comfort Measures",
        "tips": [
            "Use slow paced breathing (4s inhale, 6s exhale) and gentle pillow positioning to reduce muscle tension.",
            "Keep a log of when pain peaks relative to your scheduled medications so your doctor can fine-tune timing.",
        ],
        "warning": "Never adjust prescribed pain medication doses without confirming with your oncology team.",
    },
    "appetite": {
        "title": "Low Appetite Nutrition Support",
        "tips": [
            "Focus on calorie- and protein-dense mini-bites (nut butter, smoothies, eggs, dal/lentil soup).",
            "Eat slowly by the clock rather than waiting to feel hungry.",
        ],
        "warning": "Share persistent weight loss or swallowing trouble with your dietitian and oncologist.",
    },
    "general": {
        "title": "Daily Supportive Wellness",
        "tips": [
            "Track hydration, gentle rest, and daily temperature so small changes are caught early.",
            "Update your Care Room Status Banner when resting so visitors and callers know your energy level.",
        ],
        "warning": "Informational supportive guidance only — always follow your oncologist's specific instructions.",
    },
}


class ComfortService:
    """Provides safe, non-medical comfort tips grounded in oncology supportive-care guidance."""

    @staticmethod
    @lru_cache(maxsize=32)
    def get_tips(topic: str = "general") -> dict[str, object]:
        key = topic.strip().lower()
        entry = _VERIFIED_TIPS.get(key, _VERIFIED_TIPS["general"])
        return {
            "topic": key if key in _VERIFIED_TIPS else "general",
            "title": entry["title"],
            "tips": entry["tips"],
            "warning": entry["warning"],
            "source_note": "Supportive non-medical wellness guidance. Always confirm clinical decisions with your care team.",
        }
