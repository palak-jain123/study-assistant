"""Gemini, search, notes and quiz."""
import os, time, uuid
from concurrent.futures import ThreadPoolExecutor
import chromadb
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
EMBED_MODEL = os.getenv("EMBED_MODEL", "gemini-embedding-2")
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
db = chromadb.Client()


class Question(BaseModel):
    question: str
    options: list[str] = Field(min_length=4, max_length=4)
    correct_answer: str
    explanation: str


class Quiz(BaseModel):
    questions: list[Question]


def retry(call, attempts=5):
    for n in range(attempts):
        try:
            return call()
        except Exception as e:
            if n == attempts - 1 or "PerDay" in str(e) or not any(c in str(e) for c in ("429", "503")):
                raise
            time.sleep(5 * 2 ** n)


def generate(prompt, config=None):
    text = retry(lambda: client.models.generate_content(
        model=MODEL, contents=prompt, config=config)).text
    if not text:
        raise ValueError("The AI returned an empty response. Please try again.")
    return text


def embed(text):
    return retry(lambda: client.models.embed_content(
        model=EMBED_MODEL, contents=text)).embeddings[0].values


def build_index(chunks, progress):
    col = db.create_collection(f"s_{uuid.uuid4().hex}")
    with ThreadPoolExecutor(max_workers=5) as pool:
        vectors = pool.map(embed, [c["text"] for c in chunks])
        for i, (c, v) in enumerate(zip(chunks, vectors)):
            col.add(ids=[str(i)], embeddings=[v], documents=[c["text"]],
                    metadatas=[{"i": i}])
            progress((i + 1) / len(chunks))
    return col


def search(col, chunks, query, k=6):
    res = col.query(query_embeddings=[embed(query)], n_results=min(k, col.count()))
    return [chunks[m["i"]] for m in res["metadatas"][0]]


def as_text(chunks):
    return "\n\n".join(f"[{c['label']}] {c['text']}" for c in chunks)


def answer(col, chunks, question, history):
    past = "\n".join(f"{m['role']}: {m['text']}" for m in history[-6:])
    last = next((m["text"] for m in reversed(history) if m["role"] == "user"), "")
    found = search(col, chunks, f"{last}\n{question}")
    reply = generate("Answer only from the context, in the user's language. Cite the [labels]. "
                     "If it is missing, say so.\n\n"
                     f"CONTEXT:\n{as_text(found)}\n\nCHAT:\n{past}\n\nQUESTION: {question}")
    return reply, found


def notes(chunks, subject):
    prompt = (f"Write student-friendly study notes on {subject}: headings, key points, "
              "definitions and exam tips. Cite the [labels]. Use only this content.\n\n")
    # Process long files in parts so nothing is skipped
    return "\n\n".join(generate(prompt + as_text(chunks[i:i + 25]))
                       for i in range(0, len(chunks), 25))


def quiz(chunks, count):
    text = generate(f"Create exactly {count} conceptual MCQs. correct_answer must match one "
                    f"option exactly.\n\n{as_text(chunks)}",
                    types.GenerateContentConfig(response_mime_type="application/json",
                                                response_schema=Quiz))
    return Quiz.model_validate_json(text).questions