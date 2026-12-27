# StudyMind

A study assistant that answers questions from PDFs and YouTube lectures, creates notes and builds quizzes.

**🚀 Live demo:** https://study-assistant-g8mswpcndcmuf3yfewtev9.streamlit.app/
## Features
- Upload a PDF or subtitle file, or paste a YouTube link
- Chat with your material, with page numbers or timestamps
- Jump to the matching part of the video
- Generate study notes for a topic or the whole material
- Take a 5 or 10 question quiz with score and explanations

## Tech stack
Python, Streamlit, Gemini API, ChromaDB, pypdf, youtube-transcript-api, Pydantic

## How it works
PDF / YouTube / subtitles → text chunks → Gemini embeddings → ChromaDB → relevant chunks → Gemini answer

## Run locally
1. Clone this repository and open the folder
2. Install packages: `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and add your `GEMINI_API_KEY`
4. Start the app: `streamlit run app.py`

## Limitations
- Scanned PDFs are not supported (no OCR)
- The Gemini free tier has daily request limits
- Data is not saved after the session ends
- YouTube captions may not load on cloud servers
