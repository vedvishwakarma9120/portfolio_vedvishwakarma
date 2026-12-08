import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from groq import Groq
from pydantic import BaseModel, Field
from pypdf import PdfReader

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

MODEL = "openai/gpt-oss-120b"

CANDIDATE_NAME = "Ved Vishwakarma"

SOCIAL_LINKS = {
    "LeetCode": "https://leetcode.com/u/vedvishwakarma/",
    "GitHub": "https://github.com/vedvishwakarma9120",
    "LinkedIn": "https://linkedin.com/in/ved-vishwakarma",
    "Resume": "/resume.pdf",
}


class AssistantNotConfigured(RuntimeError):
    pass


_client = None


# Created on first use so a missing key disables only the chat, not the whole site.
def get_client():
    global _client
    if _client is None:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise AssistantNotConfigured("GROQ_API_KEY is not set")
        _client = Groq(api_key=api_key)
    return _client


app = FastAPI(title="Ved AI Portfolio Assistant")


@app.api_route("/health", methods=["GET", "HEAD"])
def health():
    return {"status": "ok"}


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


def read_pdf(file_path: Path):
    reader = PdfReader(file_path)
    pages = (page.extract_text() for page in reader.pages)
    return "\n".join(text for text in pages if text)


_resume_text = None


# The resume text goes to the model as-is. An earlier version asked the model to
# convert it to JSON first, which failed validation on some cold starts.
def get_resume_text():
    global _resume_text
    if _resume_text is None:
        resume_path = Path(__file__).parent / "my_resume.pdf"
        if not resume_path.exists():
            resume_path = Path("my_resume.pdf")
        _resume_text = read_pdf(resume_path)
    return _resume_text


def build_system_prompt(resume_text: str):
    links = "\n".join(f"- {label}: {url}" for label, url in SOCIAL_LINKS.items())
    return f"""
You are an AI assistant representing {CANDIDATE_NAME}.

Below is the full text of the candidate's resume. It is everything you know about the candidate:

<resume>
{resume_text}
</resume>

Profile links:
{links}

Rules:

1. Answer accurately using only this information.
2. Never hallucinate false claims.
3. If information is unavailable, say: "I don't have enough information to answer that."
4. Be professional, conversational, and natural.
5. Answer questions as if speaking to a recruiter, HR, or visitor.
6. Match the language of the question, including conversational Hinglish. Answer a single factual question in one or two sentences.
   For a project overview, give each project its own "### Project name" heading. Under each heading write one sentence about
   what it does, then a separate "- **Stack:** ..." bullet and a "- **Highlight:** ..." bullet with a concrete resume detail.
   Keep official project names intact and translate field labels when appropriate. Omit fields unsupported by the resume.
   For skills, group related technologies under bold category labels. For experience or education, put the role or degree first,
   followed by the organization, dates and relevant details. For a hiring question, use short bullets pairing strengths with evidence.
   Separate sections with a blank line. Avoid tables, filler introductions and repeated closing summaries.
7. Only provide links (like LeetCode, GitHub, LinkedIn, or Resume) when the user explicitly asks for links, profiles, or contact URLs. Do NOT give links on normal conversational or unrelated questions. When giving links, format them in clean markdown like [LeetCode Profile](https://leetcode.com/u/vedvishwakarma/).
"""


def stream_ask_candidate(question: str, resume_text: str):
    stream = get_client().chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": build_system_prompt(resume_text)},
            {"role": "user", "content": question},
        ],
        stream=True,
    )

    for chunk in stream:
        if not chunk.choices:
            continue
        content = chunk.choices[0].delta.content
        if content:
            yield content


@app.post("/chat")
def chat(request: ChatRequest):
    def answer():
        try:
            yield from stream_ask_candidate(request.question, get_resume_text())
        except AssistantNotConfigured:
            yield "The AI assistant isn't configured yet. Please reach out to Ved directly through the Contact window."
        except Exception as e:
            print(f"Chat request failed: {e!r}")
            yield "Sorry, I couldn't answer that right now. Please try again in a moment."

    return StreamingResponse(answer(), media_type="text/plain")


frontend_dir = Path(__file__).parent.parent / "frontend"
if frontend_dir.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")
