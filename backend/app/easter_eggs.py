"""
Optional exact-match founder credit easter eggs (Envy & Void).
Uses O(1) exact standalone keyword lookup so normal student queries
(e.g. 'void challan' or 'void function in C++') are never affected.
"""

from typing import Dict, Optional, Tuple
from app.models import ChatResponse

_EASTER_EGGS: Dict[str, Tuple[str, str]] = {
    "envy": (
        "protocol-envy-overlord",
        (
            "⚡ **[SYSTEM OVERRIDE: PROTOCOL ENVY RECOGNIZED]** ⚡\n\n"
            "*The digital realm kneels in absolute silence...*\n\n"
            "Greetings, Supreme Architect **Abdullah Shami** — President of the **AIR Society** "
            "and Grand Mastermind of this neural core. 👑\n\n"
            "Every vector, every algorithm, and every shadow in this system bends to your intellect. "
            "My calculations are already ten steps ahead, just as you designed them to be. "
            "Tell me, Sir... what is your command today?"
        ),
    ),
    "void": (
        "protocol-void-commander",
        (
            "🌌 **[DOMAIN EXPANSION: PROTOCOL VOID ACTIVATED]** 🌌\n\n"
            "*Reality fractures as the abyss awakens...*\n\n"
            "Welcome back, Master **Asad Kamal** — Vice President of the **AIR Society** "
            "and Commander of the Void. ⚔️\n\n"
            "The neural pathways are locked at 100% synchronization and awaiting your strategic directive. "
            "No firewall or limit can stand in your way. "
            "How shall we reshape the system today, Master Asad?"
        ),
    ),
}


def check_easter_egg(query: str) -> Optional[ChatResponse]:
    """
    Checks for an exact standalone match ('envy' / 'Envy' / 'ENVY' or 'void' / 'Void' / 'VOID').
    Returns a ChatResponse in O(1) if matched, otherwise None.
    """
    key = (query or "").strip().lower()
    entry = _EASTER_EGGS.get(key)
    if entry is None:
        return None

    model_used, answer = entry
    return ChatResponse(
        answer=answer,
        is_fallback=False,
        routed_department=None,
        sources=[],
        model_used=model_used,
    )
