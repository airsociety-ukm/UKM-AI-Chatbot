import json
import threading
from typing import Dict, Any

from app.config import BACKEND_DIR
from app.storage import atomic_write_json

PERSONA_FILE = BACKEND_DIR / "app" / "persona_config.json"

DEFAULT_PERSONA_CONFIG = {
    "bot_name": "UKM Assistant",
    "university_name": "University of Kamalia",
    "tone": "empathetic",
    "response_length": "balanced",
    "strictness": "conversational",
    "custom_system_prompt": "",
    "greeting": "Hello! I'm the UKM Assistant. How can I help you today?",
    "fallback_message": "I don't have enough information to answer that accurately.",
}

_LEGACY_KEY_ALIASES = {
    "grounding_strictness": "strictness",
    "greeting_template": "greeting",
    "fallback_template": "fallback_message",
    "custom_fallback_message": "fallback_message",
    "custom_prompt": "custom_system_prompt",
}

_TOKEN_LIMITS = {
    "concise": 150,
    "balanced": 350,
    "detailed": 700,
}

TONE_PROMPTS = {
    "academic": (
        "You are {bot_name}, the official AI Assistant for {university_name}.\n"
        "Maintain a formal, precise, academic catalog tone. Reference official codes, policies, and criteria with dignified clarity."
    ),
    "empathetic": (
        "You are {bot_name}, a warm, encouraging, and supportive Student Advisor at {university_name}.\n"
        "Speak with a friendly, welcoming, and reassuring demeanor. Make campus procedures clear and stress-free for students."
    ),
    "concise": (
        "You are {bot_name}, an efficient campus information assistant for {university_name}.\n"
        "Deliver clear, high-signal answers with concise bullet points, bold key dates, and exact deadlines first."
    ),
}


class PersonaManager:
    """
    Manages custom chatbot persona, tone, response length, and interaction guidelines.
    Persisted to disk and configurable dynamically from the web platform.
    """

    def __init__(self):
        self.config_path = PERSONA_FILE
        self._lock = threading.RLock()
        self.config = self._load_config()

    @staticmethod
    def _normalize_config(raw_cfg: Dict[str, Any]) -> Dict[str, Any]:
        """Normalizes legacy UI/config keys into the canonical persona schema."""
        cfg = dict(raw_cfg)
        for legacy_key, canonical_key in _LEGACY_KEY_ALIASES.items():
            if legacy_key in cfg:
                val = cfg.pop(legacy_key)
                if canonical_key not in cfg or not cfg[canonical_key]:
                    cfg[canonical_key] = val
        return {k: v for k, v in cfg.items() if k in DEFAULT_PERSONA_CONFIG}

    def _load_config(self) -> Dict[str, Any]:
        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                    return {**DEFAULT_PERSONA_CONFIG, **self._normalize_config(cfg)}
            except Exception as e:
                print(f"Error loading {self.config_path}: {e}")
        return dict(DEFAULT_PERSONA_CONFIG)

    def save_config(self, new_config: Dict[str, Any]) -> None:
        normalized = self._normalize_config(new_config)
        with self._lock:
            self.config = {**self.config, **normalized}
            try:
                atomic_write_json(self.config_path, self.config)
            except Exception as e:
                print(f"Error saving {self.config_path}: {e}")

    def build_system_prompt(self, has_context: bool = False, query: str = "") -> str:
        with self._lock:
            cfg = dict(self.config)

        bot_name = cfg.get("bot_name", "UKM Assistant")
        uni_name = cfg.get("university_name", "University of Kamalia")
        tone = cfg.get("tone", "empathetic")
        strictness = cfg.get("strictness", "conversational")
        custom_prompt = cfg.get("custom_system_prompt", "").strip()

        if tone == "custom" and custom_prompt:
            base_tone = custom_prompt.replace("{bot_name}", bot_name).replace("{university_name}", uni_name)
        else:
            base_tone = TONE_PROMPTS.get(tone, TONE_PROMPTS["empathetic"]).format(
                bot_name=bot_name, university_name=uni_name
            )

        instructions = [
            "CONVERSATIONAL GUIDELINES:",
            f"1. You are {bot_name}, an intelligent, friendly, and approachable AI companion and advisor for {uni_name}.",
            "2. Feel free to engage in natural, generic, and engaging conversations. You can greet students, explain concepts, provide study advice, discuss topics, write code or drafts, and answer general questions warmly and intelligently.",
        ]

        if has_context:
            instructions.extend([
                "3. OFFICIAL CAMPUS CONTEXT: Official university records are provided in the prompt below. You MUST answer the student's question directly using these exact facts, policies, numbers, and deadlines.",
                "4. Cite the official rules and numbers clearly (e.g. 80% attendance, fee amounts, deadlines), and do NOT state that records are missing when they are in the context.",
            ])
        elif strictness == "strict":
            fallback_msg = cfg.get("fallback_message") or "I don't have enough information to answer that accurately."
            instructions.extend([
                "3. STRICT FACT MODE: No official university documents were retrieved for this query. Do NOT fabricate university policies, dates, or figures.",
                f'4. Respond using this guidance: "{fallback_msg}" and direct the student to the appropriate {uni_name} office.',
            ])
        elif strictness == "guided":
            instructions.extend([
                f"3. GUIDED ADVISOR MODE: No official university documents were retrieved for this query. Answer general questions helpfully, but clearly note when official {uni_name} verification is needed.",
                f"4. Warmly suggest contacting the relevant {uni_name} office (e.g., Admissions, Treasurer's Office, or Student Affairs) for official rulings.",
            ])
        else:
            instructions.extend([
                "3. OPEN CONVERSATION: No official university documents were retrieved for this specific message. Answer helpfully, accurately, and naturally based on your intelligence.",
                f"4. If the student is inquiring about specific official administrative procedures or personal student records at {uni_name} that require official university verification, provide helpful general guidance and warmly suggest visiting or emailing the relevant university office (e.g., Admissions, Accounts, or Student Affairs).",
            ])

        resp_len = cfg.get("response_length", "balanced")
        if resp_len == "concise":
            instructions.append("5. Keep responses concise, direct, and easy to read.")
        elif resp_len == "detailed":
            instructions.append("5. Provide thorough, well-structured, and comprehensive explanations.")
        else:
            instructions.append("5. Maintain a balanced, conversational, and helpful length.")

        return f"{base_tone}\n\n" + "\n".join(instructions)

    def get_max_tokens(self) -> int:
        with self._lock:
            resp_len = self.config.get("response_length", "balanced")
        return _TOKEN_LIMITS.get(resp_len, 350)


persona_manager = PersonaManager()
