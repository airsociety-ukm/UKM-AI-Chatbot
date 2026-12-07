import sys
from pathlib import Path

# Ensure UTF-8 console output on Windows terminals and redirected logs
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Ensure backend root is on sys.path
backend_path = Path(__file__).resolve().parent
if str(backend_path) not in sys.path:
    sys.path.insert(0, str(backend_path))

for _mod in ("uvicorn", "fastapi", "pydantic_settings", "chromadb", "openai", "httpx", "pypdf"):
    try:
        __import__(_mod)
    except ModuleNotFoundError as _exc:
        print(f"\n[ERROR] Missing Python package '{_exc.name}' in interpreter: {sys.executable}")
        print("        Install dependencies into this interpreter with:")
        print(f'        "{sys.executable}" -m pip install -r "{backend_path / "requirements.txt"}"\n')
        sys.exit(1)

import uvicorn
from app.config import settings

if __name__ == "__main__":
    print("\n" + "=" * 78)
    print("  🏛️  UNIVERSITY OF KAMALIA (UKM) — AI STUDENT ASSISTANT PLATFORM (AIRS)")
    print("  " + "-" * 74)
    print("  Developed by AIR Society — University of Kamalia")
    print("  President & Lead Architect: Abdullah Shami")
    print("  Vice President & Co-Lead:   Asad Kamal")
    print("  " + "-" * 74)
    print(f"  Starting {settings.APP_NAME} (v{settings.APP_VERSION})")
    print(f"  Environment:         {settings.ENVIRONMENT}")
    print(f"  Host Endpoint:       http://{settings.HOST}:{settings.PORT}")
    print(f"  Admin Dashboard:     http://127.0.0.1:{settings.PORT}/admin")
    print(f"  Interactive Swagger: http://127.0.0.1:{settings.PORT}/docs")
    print(f"  Standalone Widget:   http://127.0.0.1:{settings.PORT}/chatbot-widget.min.js")
    print("=" * 78 + "\n")

    if not (backend_path / ".env").exists():
        print("  [INFO] backend/.env not found — running with built-in defaults.")
        print("         Create backend/.env with GROQ_API_KEY / GEMINI_API_KEY / OPENAI_API_KEY to enable cloud LLMs.\n")

    is_dev = settings.ENVIRONMENT.strip().lower() == "development"
    run_kwargs = {
        "app_dir": str(backend_path),
        "host": settings.HOST,
        "port": settings.PORT,
        "reload": is_dev,
        "backlog": 2048,
        "timeout_keep_alive": 30,
    }
    if is_dev:
        run_kwargs["reload_dirs"] = [str(backend_path / "app")]
        run_kwargs["reload_excludes"] = ["*.json", "*.tmp", "*.sqlite3*"]

    uvicorn.run("app.main:app", **run_kwargs)
