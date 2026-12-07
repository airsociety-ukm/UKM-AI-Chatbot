from collections import OrderedDict
from io import BytesIO
import heapq
import re
import threading
import time
import uuid
from pathlib import Path
from typing import List, Dict, Any, Optional
import chromadb
from chromadb.utils import embedding_functions
import httpx
from openai import OpenAI
import pypdf

from app.config import (
    GEMINI_BASE_URL,
    GROQ_BASE_URL,
    OPENAI_DEFAULT_BASE_URL,
    settings,
)
from app.models import SourceCitation, ChatResponse
from app.directory_router import directory_router
from app.easter_eggs import check_easter_egg
from app.persona_manager import persona_manager

# Precompiled patterns and constant lookup sets for zero-allocation hot paths
_SEPARATOR_RE = re.compile(r"={5,}")
_SPLIT_RE = re.compile(
    r"(?=(?:^|\n)(?:#{1,4}\s+|SECTION\s+\d+:|[A-Z\s]{4,}\s*202\d+:|\d+\.\s+[A-Z][A-Za-z\s]+(?:\(|$)|[A-Z][A-Za-z\s\']{3,30}:))"
)
_HEADER_RE = re.compile(r"^(?:#{1,4}\s+|SECTION\s+\d+:|[A-Z\s]{4,}\s*202\d+:)([^\n]+)")
_HEADER_PREFIX_RE = re.compile(r"^[#\s]+")
_SUB_ITEM_RE = re.compile(r"^\d+\.\s+")
_WORD_RE = re.compile(r"\b\w+\b")
_THINK_TAG_RE = re.compile(r"<think>.*?</think>", flags=re.DOTALL)

_STOPWORDS = frozenset({
    "what", "is", "the", "are", "and", "for", "in", "of", "a", "an", "to",
    "how", "much", "does", "do", "can", "you", "tell", "me", "about", "with",
    "from", "on", "at", "by", "this", "that", "there", "some", "any", "please",
})

_API_KEY_PLACEHOLDERS = frozenset({
    "your_openai_api_key_here", "your_groq_api_key_here", "your_gemini_api_key_here",
    "your_api_key_here", "your_production_openai_api_key_here",
    "your_production_api_key_here", "dummy", "dummy_key", "none", "test", "placeholder",
})


_PROVIDER_FALLBACK_MODELS = {
    "groq": ("llama-3.3-70b-versatile", "llama-3.1-8b-instant"),
    "gemini": ("gemini-flash-lite-latest", "gemini-flash-latest"),
    "openai": ("gpt-4o-mini", "gpt-4o"),
    "local": (),
}


def _is_real_key(key: str) -> bool:
    clean = (key or "").strip()
    return bool(clean and len(clean) >= 6 and clean.lower() not in _API_KEY_PLACEHOLDERS)


class RAGEngine:
    """
    Core RAG Engine handling ChromaDB vector storage, document ingestion,
    similarity search, strict zero-hallucination prompting, and smart directory fallback.
    """

    def __init__(self):
        self.persist_dir = Path(settings.chroma_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)

        self.chroma_client = chromadb.PersistentClient(
            path=str(self.persist_dir),
            settings=chromadb.config.Settings(anonymized_telemetry=False),
        )
        self.embedding_function = self._get_embedding_function()
        self.collection = self.chroma_client.get_or_create_collection(
            name=settings.COLLECTION_NAME,
            embedding_function=self.embedding_function,
            metadata={"description": "Official University Knowledge Base"},
        )

        # Lazily cached OpenAI-compatible clients + pooled httpx transport and circuit breaker
        self._llm_clients: Dict[str, tuple] = {}
        self._provider_cooldowns: Dict[str, float] = {}
        self._client_lock = threading.Lock()

        # In-memory cached collection count, document summary, and bounded LRU query cache
        self._count_lock = threading.Lock()
        self._cached_count: Optional[int] = None
        self._cached_docs_list: Optional[List[Dict[str, Any]]] = None
        self._query_cache: OrderedDict = OrderedDict()
        self._max_query_cache = 256

    def get_cached_count(self) -> int:
        """Returns in-memory cached count of collection in O(1) without hitting SQLite on every query."""
        with self._count_lock:
            if self._cached_count is None:
                try:
                    self._cached_count = self.collection.count()
                except Exception:
                    return 0
            return self._cached_count

    def _invalidate_count_cache(self) -> None:
        """Invalidates document summary, query cache, and refreshes count after collection mutations."""
        with self._count_lock:
            self._cached_docs_list = None
            self._query_cache.clear()
            try:
                self._cached_count = self.collection.count()
            except Exception:
                self._cached_count = None

    def _get_embedding_function(self):
        """
        Returns embedding function. Defaults to Chroma's built-in ONNX all-MiniLM-L6-v2
        for local offline execution with zero API fees, or OpenAI if configured.
        """
        if settings.EMBEDDING_PROVIDER == "openai" and _is_real_key(settings.OPENAI_API_KEY):
            try:
                return embedding_functions.OpenAIEmbeddingFunction(
                    api_key=settings.OPENAI_API_KEY.strip(),
                    model_name=settings.EMBEDDING_MODEL,
                    api_base=(settings.OPENAI_BASE_URL or OPENAI_DEFAULT_BASE_URL).strip(),
                )
            except Exception as e:
                print(f"Warning: Failed to initialize OpenAI embedding function ({e}). Falling back to local Chroma default.")

        return embedding_functions.DefaultEmbeddingFunction()

    def _build_provider_spec(self, provider: str, force_local: bool = False) -> Optional[tuple]:
        """Resolves (provider, api_key, base_url, model) if enabled and valid, else None."""
        p = provider.strip().lower()
        if p == "groq":
            if _is_real_key(settings.GROQ_API_KEY):
                model = settings.GROQ_MODEL.strip() or _PROVIDER_FALLBACK_MODELS["groq"][0]
                return ("groq", settings.GROQ_API_KEY.strip(), GROQ_BASE_URL, model)
            return None
        if p == "gemini":
            if _is_real_key(settings.GEMINI_API_KEY):
                model = settings.GEMINI_MODEL.strip() or _PROVIDER_FALLBACK_MODELS["gemini"][0]
                return ("gemini", settings.GEMINI_API_KEY.strip(), GEMINI_BASE_URL, model)
            return None
        if p == "openai":
            if _is_real_key(settings.OPENAI_API_KEY):
                base_url = (settings.OPENAI_BASE_URL or OPENAI_DEFAULT_BASE_URL).strip()
                model = (settings.LLM_MODEL or settings.OPENAI_MODEL).strip() or _PROVIDER_FALLBACK_MODELS["openai"][0]
                return ("openai", settings.OPENAI_API_KEY.strip(), base_url, model)
            return None
        if p == "local":
            if (force_local or settings.LOCAL_LLM_ENABLED) and (settings.LOCAL_LLM_BASE_URL or "").strip():
                api_key = (settings.LOCAL_LLM_API_KEY or "ollama").strip()
                model = settings.LOCAL_LLM_MODEL.strip() or "llama3.2"
                return ("local", api_key, settings.LOCAL_LLM_BASE_URL.strip(), model)
            return None
        return None

    def get_configured_providers(self) -> List[tuple]:
        """Returns ordered list of configured (provider, api_key, base_url, model) specs."""
        mode = (settings.LLM_PROVIDER or "auto").strip().lower()
        if mode != "auto":
            spec = self._build_provider_spec(mode, force_local=(mode == "local"))
            return [spec] if spec else []

        specs = []
        seen = set()
        for raw_name in settings.LLM_PRIORITY.split(","):
            name = raw_name.strip().lower()
            if not name or name in seen:
                continue
            seen.add(name)
            spec = self._build_provider_spec(name, force_local=False)
            if spec:
                specs.append(spec)
        return specs

    def get_active_model_name(self) -> str:
        """Returns the primary configured provider/model name for stats and health responses."""
        providers = self.get_configured_providers()
        if providers:
            prov, _key, _url, model = providers[0]
            return f"{prov}:{model}"
        return (settings.LLM_MODEL or settings.GROQ_MODEL or "none").strip()

    def _get_llm_client(self, provider: str, api_key: str, base_url: str) -> Optional[OpenAI]:
        """Returns a cached OpenAI-compatible client with pooled HTTP connections."""
        connect_t = settings.LLM_CONNECT_TIMEOUT
        req_t = settings.LLM_REQUEST_TIMEOUT
        cred_key = (api_key, base_url, connect_t, req_t)
        with self._client_lock:
            cached = self._llm_clients.get(provider)
            if cached is not None and cached[0] == cred_key:
                return cached[1]
            if cached is not None:
                try:
                    cached[2].close()
                except Exception:
                    pass
            try:
                http_client = httpx.Client(
                    timeout=httpx.Timeout(req_t, connect=connect_t),
                    limits=httpx.Limits(max_connections=100, max_keepalive_connections=25),
                )
                client = OpenAI(
                    api_key=api_key,
                    base_url=base_url,
                    http_client=http_client,
                    max_retries=0,
                )
                self._llm_clients[provider] = (cred_key, client, http_client)
                return client
            except Exception as e:
                print(f"Warning: Could not initialize {provider} LLM client: {e}")
                return None

    def close(self) -> None:
        """Closes pooled HTTP clients cleanly on shutdown."""
        with self._client_lock:
            for _cred, _client, http_client in self._llm_clients.values():
                try:
                    http_client.close()
                except Exception:
                    pass
            self._llm_clients.clear()

    def _order_providers_by_health(self, providers: List[tuple], now: float) -> List[tuple]:
        """Orders healthy providers first, skipping providers currently in cooldown."""
        if not providers:
            return []
        with self._client_lock:
            healthy = []
            cooling = []
            for spec in providers:
                until = self._provider_cooldowns.get(spec[0], 0.0)
                if until <= now:
                    healthy.append(spec)
                else:
                    cooling.append((until, spec))
        if healthy:
            return healthy
        # If every configured provider is cooling down, probe the one closest to expiry
        cooling.sort(key=lambda item: item[0])
        return [cooling[0][1]]

    def _mark_provider_failed(self, provider: str, now: float) -> None:
        cooldown = settings.LLM_CIRCUIT_COOLDOWN_SECONDS
        if cooldown <= 0:
            return
        with self._client_lock:
            self._provider_cooldowns[provider] = now + cooldown

    def _mark_provider_healthy(self, provider: str) -> None:
        with self._client_lock:
            self._provider_cooldowns.pop(provider, None)

    def chunk_text(self, text: str, chunk_size: int = 450, filename: str = "") -> List[str]:
        """Splits text into high-precision, granular semantic chunks (~400-500 chars)."""
        if not text or not text.strip():
            return []

        text = _SEPARATOR_RE.sub("", text.replace("\r\n", "\n").strip())
        raw_sections = [s.strip() for s in _SPLIT_RE.split(text) if s.strip()]
        if len(raw_sections) <= 1:
            raw_sections = [p.strip() for p in text.split("\n\n") if p.strip()]

        chunks: List[str] = []
        current_section_title = Path(filename).stem.replace("_", " ").title() if filename else "General Policy"

        for sec in raw_sections:
            if _HEADER_RE.match(sec):
                first_line = sec.split("\n", 1)[0].strip()
                current_section_title = _HEADER_PREFIX_RE.sub("", first_line).strip()

            is_sub_item = bool(_SUB_ITEM_RE.match(sec)) or (
                ":" in sec[:40] and not sec.startswith("SECTION") and not sec.startswith("#")
            )
            if is_sub_item and current_section_title and not sec.startswith(f"[{current_section_title}]"):
                sec = f"[{current_section_title}]\n{sec}"

            if len(sec) <= chunk_size:
                chunks.append(sec)
                continue

            sub_parts = [p.strip() for p in sec.split("\n\n") if p.strip()]
            current = ""
            for p in sub_parts:
                if len(current) + len(p) + 2 <= chunk_size:
                    current = f"{current}\n\n{p}".strip() if current else p
                else:
                    if current:
                        chunks.append(current)
                    if len(p) <= chunk_size:
                        current = p
                    else:
                        line_acc = ""
                        for line in p.split("\n"):
                            if len(line_acc) + len(line) + 1 <= chunk_size:
                                line_acc = f"{line_acc}\n{line}".strip() if line_acc else line
                            else:
                                if line_acc:
                                    chunks.append(line_acc)
                                line_acc = line
                        current = line_acc
            if current:
                chunks.append(current)

        return [c for c in chunks if len(c.strip()) > 30 and not c.strip().startswith("=====")]

    def extract_text_from_pdf(self, file_path_or_bytes) -> str:
        """Extracts text content from a PDF file."""
        reader = pypdf.PdfReader(file_path_or_bytes)
        full_text = []
        for i, page in enumerate(reader.pages):
            page_text = page.extract_text() or ""
            if page_text.strip():
                full_text.append(f"--- [Page {i + 1}] ---\n{page_text}")
        return "\n\n".join(full_text)

    def ingest_document(self, filename: str, content_bytes: bytes) -> int:
        """Ingests a document (PDF, TXT, or MD), chunks it, and adds to ChromaDB."""
        ext = Path(filename).suffix.lower()
        if ext == ".pdf":
            raw_text = self.extract_text_from_pdf(BytesIO(content_bytes))
        else:
            raw_text = content_bytes.decode("utf-8", errors="replace")

        chunks = self.chunk_text(raw_text, filename=filename)
        if not chunks:
            return 0

        doc_id = str(uuid.uuid4())[:8]
        total_chunks = len(chunks)
        ids = [f"{filename}_{doc_id}_{i}" for i in range(total_chunks)]
        metadatas = [
            {
                "source": filename,
                "chunk_index": i,
                "doc_id": doc_id,
                "total_chunks": total_chunks,
            }
            for i in range(total_chunks)
        ]

        self.collection.add(ids=ids, documents=chunks, metadatas=metadatas)
        self._invalidate_count_cache()
        return total_chunks

    def retrieve_context(self, query: str, top_k: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Executes Hybrid Retrieval combining Chroma vector semantic similarity
        with keyword re-ranking in O(P log K) selection time.
        """
        k = top_k or settings.TOP_K
        total_count = self.get_cached_count()
        if total_count == 0:
            return []

        clean_query = query.strip().lower()
        cache_key = (clean_query, k)
        with self._count_lock:
            cached_hits = self._query_cache.get(cache_key)
            if cached_hits is not None:
                self._query_cache.move_to_end(cache_key)
                return [dict(item) for item in cached_hits]

        terms = list(dict.fromkeys(
            w for w in _WORD_RE.findall(clean_query) if len(w) >= 3 and w not in _STOPWORDS
        ))
        num_terms = len(terms)
        phrase = " ".join(terms) if num_terms >= 2 else ""

        pool_size = min(max(k * 3, 10), total_count)
        results = self.collection.query(
            query_texts=[query],
            n_results=pool_size,
            include=["documents", "metadatas", "distances"],
        )

        documents = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]
        ids = results.get("ids", [[]])[0]

        candidates = []
        for i, doc in enumerate(documents):
            doc_lower = doc.lower()
            meta = metadatas[i] if i < len(metadatas) else {}
            dist = distances[i] if i < len(distances) else 1.0
            chunk_id = ids[i] if i < len(ids) else f"chunk_{i}"

            base_sim = 1.0 / (1.0 + max(0.0, dist))
            term_matches = sum(1 for t in terms if t in doc_lower) if num_terms else 0
            term_ratio = (term_matches / num_terms) if num_terms else 0.0
            phrase_bonus = 0.15 if (phrase and phrase in doc_lower) else 0.0

            hybrid_score = round(min(1.0, (base_sim * 0.60) + (term_ratio * 0.35) + phrase_bonus), 3)
            is_relevant = (dist <= 1.45) or (term_matches >= 1) or (hybrid_score >= 0.35)

            candidates.append({
                "chunk_id": chunk_id,
                "document": meta.get("source", "University Document"),
                "content": doc,
                "similarity": hybrid_score,
                "distance": dist,
                "term_matches": term_matches,
                "is_relevant": is_relevant,
                "metadata": meta,
            })

        top_hits = heapq.nlargest(k, candidates, key=lambda x: x["similarity"])
        with self._count_lock:
            self._query_cache[cache_key] = [dict(item) for item in top_hits]
            self._query_cache.move_to_end(cache_key)
            if len(self._query_cache) > self._max_query_cache:
                self._query_cache.popitem(last=False)
        return top_hits

    def is_api_key_valid(self) -> bool:
        """Checks if at least one LLM provider (Groq, Gemini, OpenAI, or Local LLM) is configured."""
        return bool(self.get_configured_providers())

    def answer_query(self, query: str, history: Optional[List[Any]] = None) -> ChatResponse:
        """Executes conversational RAG pipeline with grounded excerpt and directory fallbacks."""
        clean_query = query.strip()

        easter_egg = check_easter_egg(clean_query)
        if easter_egg is not None:
            return easter_egg

        retrieved = self.retrieve_context(clean_query)
        relevant_chunks = [c for c in retrieved if c.get("is_relevant") or c["similarity"] >= 0.35]
        has_context = bool(relevant_chunks)

        source_citations = []
        if has_context:
            context_snippets = []
            for i, item in enumerate(relevant_chunks):
                content = item["content"]
                context_snippets.append(f"--- Document: {item['document']} (Section {i + 1}) ---\n{content}")
                source_citations.append(SourceCitation(
                    document=item["document"],
                    chunk_id=item["chunk_id"],
                    similarity=item["similarity"],
                    snippet=f"{content[:150]}..." if len(content) > 150 else content,
                ))
            user_prompt = (
                "[OFFICIAL UNIVERSITY CONTEXT]\n"
                + "\n\n".join(context_snippets)
                + f"\n[END OF CONTEXT]\n\nStudent Question / Message: {clean_query}"
            )
        else:
            user_prompt = clean_query

        system_prompt = persona_manager.build_system_prompt(has_context=has_context, query=clean_query)
        max_tokens = persona_manager.get_max_tokens()

        messages = [{"role": "system", "content": system_prompt}]
        if history:
            for h in history[-6:]:
                if isinstance(h, dict):
                    role = h.get("role", "user")
                    content = h.get("content", "")
                else:
                    role = getattr(h, "role", "user")
                    content = getattr(h, "content", "")
                if role in ("user", "assistant") and content:
                    messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": user_prompt})

        response_text = None
        model_used = None

        if self.is_api_key_valid():
            temp = 0.2 if has_context else 0.7
            capped_tokens = min(max_tokens or 350, 700)
            deadline = time.monotonic() + settings.LLM_TOTAL_BUDGET_SECONDS
            ordered_providers = self._order_providers_by_health(
                self.get_configured_providers(), time.monotonic()
            )
            for provider, api_key, base_url, model in ordered_providers:
                remaining = deadline - time.monotonic()
                if remaining <= 0.5:
                    break
                client = self._get_llm_client(provider, api_key, base_url)
                if client is None:
                    continue
                candidate_models = [model] if model else []
                for fb_model in _PROVIDER_FALLBACK_MODELS.get(provider, ()):
                    if fb_model not in candidate_models:
                        candidate_models.append(fb_model)

                provider_succeeded = False
                for candidate_model in candidate_models:
                    rem = deadline - time.monotonic()
                    if rem <= 0.5:
                        break
                    try:
                        call_timeout = min(settings.LLM_REQUEST_TIMEOUT, rem)
                        resp = client.chat.completions.create(
                            model=candidate_model,
                            messages=messages,
                            temperature=temp,
                            max_tokens=capped_tokens,
                            timeout=call_timeout,
                        )
                        choices = getattr(resp, "choices", None) or []
                        content = (getattr(choices[0].message, "content", "") or "").strip() if choices else ""
                        if content:
                            cleaned = _THINK_TAG_RE.sub("", content).strip()
                            response_text = cleaned or content
                            model_used = f"{provider}:{candidate_model}"
                            self._mark_provider_healthy(provider)
                            provider_succeeded = True
                            break
                    except Exception as e:
                        err_msg = str(e)
                        err_lower = err_msg.lower()
                        print(f"LLM generation failed ({provider}/{candidate_model}): {err_msg}")
                        # Try fallback model on deprecated/missing model (404) or transient overload (503)
                        if any(tok in err_lower for tok in ("404", "not_found", "model_not_found", "does not exist", "503")):
                            continue
                        break

                if provider_succeeded:
                    break
                self._mark_provider_failed(provider, time.monotonic())

        # Only run department directory lookup when no vector context matched
        dept_match = None if has_context else directory_router.match_department(clean_query)
        dept_info = directory_router.to_department_info(*dept_match) if dept_match else None

        if response_text and response_text.strip():
            return ChatResponse(
                answer=response_text.strip(),
                is_fallback=False,
                routed_department=dept_info,
                sources=source_citations,
                model_used=model_used or self.get_active_model_name(),
            )

        if has_context:
            top_chunk = relevant_chunks[0]
            clean_doc_name = top_chunk["document"].replace(".txt", "").replace("_", " ").title()
            direct_answer = (
                f"According to official University of Kamalia records ({clean_doc_name}):\n\n"
                f"{top_chunk['content'].strip()}\n\n"
                "(For additional questions, please contact the UKM Student Facilitation Desk at info@ukm.edu.pk or 0321-2274792)"
            )
            return ChatResponse(
                answer=direct_answer,
                is_fallback=False,
                routed_department=None,
                sources=source_citations,
                model_used="ukm-vector-grounding-engine",
            )

        fallback_text, dept_info = directory_router.route_query(clean_query, precomputed_match=dept_match)
        return ChatResponse(
            answer=fallback_text,
            is_fallback=True,
            routed_department=dept_info,
            sources=[],
            model_used="system-directory-router",
        )

    def get_stats(self) -> Dict[str, Any]:
        """Returns cached knowledge base statistics without scanning SQLite on every call."""
        count = self.get_cached_count()
        with self._count_lock:
            docs_list = self._cached_docs_list

        if docs_list is None:
            all_meta = self.collection.get(include=["metadatas"]).get("metadatas", [])
            doc_counts: Dict[str, int] = {}
            for m in all_meta:
                source = m.get("source", "Unknown")
                doc_counts[source] = doc_counts.get(source, 0) + 1
            docs_list = [{"source_name": k, "chunk_count": v} for k, v in doc_counts.items()]
            with self._count_lock:
                self._cached_docs_list = docs_list

        return {
            "total_chunks": count,
            "unique_documents": len(docs_list),
            "documents": docs_list,
            "collection_name": settings.COLLECTION_NAME,
            "embedding_provider": settings.EMBEDDING_PROVIDER,
            "llm_model": self.get_active_model_name(),
        }

    def delete_document(self, filename: str) -> int:
        """Deletes all chunks associated with a specific document source."""
        try:
            all_matches = self.collection.get(where={"source": filename})
            ids_to_del = list(all_matches.get("ids", []))

            if not ids_to_del:
                data = self.collection.get(include=["metadatas"])
                ids = data.get("ids", [])
                metadatas = data.get("metadatas", [])
                target_clean = filename.strip().lower()
                target_name = Path(target_clean).name
                for i, m in enumerate(metadatas):
                    src = (m.get("source") or "").strip().lower()
                    if src == target_clean or Path(src).name == target_name:
                        ids_to_del.append(ids[i])

            if ids_to_del:
                self.collection.delete(ids=ids_to_del)
                self._invalidate_count_cache()
            return len(ids_to_del)
        except Exception as e:
            print(f"Error deleting document {filename}: {e}")
            return 0

    def reset_collection(self) -> None:
        """Clears all stored documents from ChromaDB."""
        self.chroma_client.delete_collection(settings.COLLECTION_NAME)
        self.collection = self.chroma_client.get_or_create_collection(
            name=settings.COLLECTION_NAME,
            embedding_function=self.embedding_function,
            metadata={"description": "Official University Knowledge Base"},
        )
        self._invalidate_count_cache()


rag_engine = RAGEngine()
