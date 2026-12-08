# Ved Vishwakarma portfolio

The FastAPI application serves the desktop portfolio and its resume assistant together.

1. Install the dependencies with `uv sync`.
2. Set `GROQ_API_KEY` in the project-root `.env`. Leave it empty to browse without the assistant.
3. Run `uv run uvicorn backend.main:app --reload` and open http://localhost:8000. Restart the server after changing the key.

The profile windows are HTML templates in `frontend/index.html`. Desktop interactions are in `frontend/script.js`, and the wallpaper artwork lives in `frontend/wallpapers/`.
