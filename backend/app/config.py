from pathlib import Path
from typing import List, Optional, Set, Tuple
from pydantic import Field, PrivateAttr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Base backend directory and single canonical .env path
BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_FILE_PATH = BACKEND_DIR / ".env"

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
OPENAI_DEFAULT_BASE_URL = "https://api.openai.com/v1"


def _parse_csv(raw: str) -> List[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


class Settings(BaseSettings):
    # =========================================================================
    # 1. Server & Environment Configuration
    # =========================================================================
    ENVIRONMENT: str = Field(default="development", description="Environment mode: development, staging, or production")
    HOST: str = Field(default="0.0.0.0", description="Host address for ASGI server")
    PORT: int = Field(default=8000, ge=1, le=65535, description="Port number for ASGI server")
    DEBUG: bool = Field(default=False, description="Debug mode flag")
    APP_NAME: str = Field(default="University of Kamalia AI Assistant (UKM AIRS)", description="Public application name")
    APP_VERSION: str = Field(default="1.0.0", description="Semantic application version")

    # =========================================================================
    # 2. Widget Hardening & Rate Limiting Security
    # =========================================================================
    WIDGET_SITE_KEY: str = Field(
        default="ukm_live_widget_key_2026",
        description="Public site-key header (X-Site-Key) required for all widget API requests"
    )
    ALLOWED_WIDGET_ORIGIN: str = Field(
        default="*",
        description="Public widget allowed origins (comma-separated or '*' for all)"
    )
    WIDGET_ALLOWED_ORIGINS: str = Field(
        default="*",
        description="Fallback alias for ALLOWED_WIDGET_ORIGIN"
    )
    RATE_LIMIT_PER_MINUTE: int = Field(
        default=15,
        ge=1,
        le=120,
        description="Maximum allowed chat messages per minute per session/user"
    )
    RATE_LIMIT_BURST_PER_IP: int = Field(
        default=30,
        ge=1,
        le=300,
        description="Maximum allowed chat messages per minute per IP address (supports campus NAT)"
    )
    RATE_LIMIT_GLOBAL_PER_MINUTE: int = Field(
        default=300,
        ge=10,
        le=10000,
        description="Global fallback ceiling for chat requests per minute across all clients"
    )
    TRUST_PROXY_HEADERS: bool = Field(
        default=False,
        description="Only trust proxy IP headers when running behind a trusted local reverse proxy/tunnel"
    )
    TRUSTED_PROXY_IPS: str = Field(
        default="127.0.0.1,::1",
        description="Comma-separated socket IPs allowed to supply proxy forwarding headers"
    )
    MAX_PROMPT_LENGTH: int = Field(
        default=1000,
        ge=50,
        le=5000,
        description="Strict maximum character length allowed for user chat prompts"
    )
    MAX_HISTORY_TURNS: int = Field(
        default=10,
        ge=1,
        le=30,
        description="Maximum conversation history turns accepted per request"
    )

    # =========================================================================
    # 3. Multi-Provider LLM Configuration (Groq, Gemini, OpenAI, Local LLM)
    # =========================================================================
    LLM_PROVIDER: str = Field(
        default="auto",
        description="Active provider: 'auto' (failover chain), 'groq', 'gemini', 'openai', or 'local'"
    )
    LLM_PRIORITY: str = Field(
        default="groq,gemini,openai,local",
        description="Comma-separated failover priority order when LLM_PROVIDER=auto"
    )

    # Groq
    GROQ_API_KEY: str = Field(default="", description="Groq API key (gsk_...)")
    GROQ_MODEL: str = Field(default="llama-3.3-70b-versatile", description="Groq model identifier")

    # Google Gemini (OpenAI-compatible endpoint)
    GEMINI_API_KEY: str = Field(default="", description="Google Gemini API key (AIza...)")
    GEMINI_MODEL: str = Field(default="gemini-flash-lite-latest", description="Google Gemini model identifier")

    # OpenAI (and legacy LLM_MODEL fallback)
    OPENAI_API_KEY: str = Field(default="", description="OpenAI API key (sk-...)")
    OPENAI_BASE_URL: str = Field(default=OPENAI_DEFAULT_BASE_URL, description="OpenAI API base URL")
    OPENAI_MODEL: str = Field(default="gpt-4o-mini", description="OpenAI model identifier")
    LLM_MODEL: str = Field(default="", description="Optional override model identifier for OpenAI/custom endpoint")

    # Local LLM (Ollama / LM Studio / vLLM)
    LOCAL_LLM_ENABLED: bool = Field(default=False, description="Enable local OpenAI-compatible LLM server")
    LOCAL_LLM_BASE_URL: str = Field(default="http://localhost:11434/v1", description="Local LLM OpenAI-compatible base URL")
    LOCAL_LLM_API_KEY: str = Field(default="ollama", description="Local LLM API key (usually 'ollama' or 'lm-studio')")
    LOCAL_LLM_MODEL: str = Field(default="llama3.2", description="Local LLM model name")

    # Concurrency, Timeouts & Circuit Breaker (Multi-User Non-Timeout Protection)
    LLM_CONNECT_TIMEOUT: float = Field(default=3.5, ge=0.5, le=15.0, description="TCP/TLS connect timeout per provider (seconds)")
    LLM_REQUEST_TIMEOUT: float = Field(default=10.0, ge=1.0, le=30.0, description="Per-provider completion timeout (seconds)")
    LLM_TOTAL_BUDGET_SECONDS: float = Field(default=20.0, ge=2.0, le=45.0, description="Total LLM failover wall-clock budget per request (seconds)")
    LLM_CIRCUIT_COOLDOWN_SECONDS: float = Field(default=45.0, ge=0.0, le=300.0, description="Cooldown after provider failure before retrying it")
    THREAD_POOL_TOKENS: int = Field(default=100, ge=20, le=500, description="AnyIO worker thread pool size for concurrent requests")

    # =========================================================================
    # 4. Embeddings & Vector Database Settings
    # =========================================================================
    EMBEDDING_PROVIDER: str = Field(
        default="chroma_default",
        description="Vector embedding provider: 'chroma_default' (local zero-cost ONNX) or 'openai'"
    )
    EMBEDDING_MODEL: str = Field(default="text-embedding-3-small", description="Model name for embeddings")
    CHROMA_PERSIST_DIR: str = Field(
        default=str(BACKEND_DIR / "chroma_db"),
        description="Persistent disk storage directory for ChromaDB vector database"
    )
    COLLECTION_NAME: str = Field(default="university_knowledge", description="ChromaDB vector collection name")

    # =========================================================================
    # 5. RAG Retrieval & Routing Configuration
    # =========================================================================
    TOP_K: int = Field(default=3, ge=1, le=10, description="Top-K context chunks retrieved per query")
    SIMILARITY_THRESHOLD: float = Field(
        default=0.35,
        ge=0.0,
        le=1.0,
        description="Cosine distance threshold below which chunk context is considered grounded"
    )
    DIRECTORY_PATH: str = Field(
        default=str(Path(__file__).resolve().parent / "directory.json"),
        description="File path to university department routing directory JSON"
    )

    # Cached derived collections keyed by raw field values so monkeypatching in tests stays consistent
    _cached_widget_origins: Optional[Tuple[Tuple[str, str], List[str]]] = PrivateAttr(default=None)
    _cached_trusted_proxies: Optional[Tuple[str, Set[str]]] = PrivateAttr(default=None)

    @property
    def chroma_dir(self) -> Path:
        p = Path(self.CHROMA_PERSIST_DIR)
        return p if p.is_absolute() else BACKEND_DIR / p

    @property
    def widget_allowed_origins_list(self) -> List[str]:
        cache_key = (self.ALLOWED_WIDGET_ORIGIN, self.WIDGET_ALLOWED_ORIGINS)
        if self._cached_widget_origins is not None and self._cached_widget_origins[0] == cache_key:
            return self._cached_widget_origins[1]

        val = self.ALLOWED_WIDGET_ORIGIN
        if not val or val.strip() == "*":
            val = self.WIDGET_ALLOWED_ORIGINS
        parsed = ["*"] if (not val or val.strip() == "*") else (_parse_csv(val) or ["*"])
        self._cached_widget_origins = (cache_key, parsed)
        return parsed

    @property
    def trusted_proxy_ips_set(self) -> Set[str]:
        if self._cached_trusted_proxies is not None and self._cached_trusted_proxies[0] == self.TRUSTED_PROXY_IPS:
            return self._cached_trusted_proxies[1]

        parsed = set(_parse_csv(self.TRUSTED_PROXY_IPS))
        self._cached_trusted_proxies = (self.TRUSTED_PROXY_IPS, parsed)
        return parsed

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE_PATH),
        extra="ignore",
    )


settings = Settings()
