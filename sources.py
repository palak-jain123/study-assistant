"""Same output from PDF, YouTube and subtitles: {text, label, start}."""
import io, re
from google.genai import types
from pypdf import PdfReader
from youtube_transcript_api import YouTubeTranscriptApi


def clock(seconds):
    h, rest = divmod(int(seconds), 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02}:{s:02}"


def video_id(url):
    match = re.search(r"(?:v=|youtu\.be/|shorts/|live/|embed/)([\w-]{11})", url)
    return match.group(1) if match else None


def from_pdf(data, size=1200, overlap=200):
    pages = PdfReader(io.BytesIO(data)).pages
    if len(pages) > 30:
        raise ValueError(f"This PDF has {len(pages)} pages. Please upload up to 30 pages.")
    chunks = []
    for number, page in enumerate(pages, 1):
        text = (page.extract_text() or "").strip()
        for i in range(0, len(text), size - overlap):
            chunks.append({"text": text[i:i + size], "label": f"Page {number}", "start": None})
    if not chunks:
        raise ValueError("No text found in the PDF. Run OCR on scanned PDFs first.")
    return chunks


def _group(lines, size=1200):
    if not lines:
        raise ValueError("The transcript is empty.")
    chunks, current = [], []
    for line in lines:
        current.append(line)
        if sum(len(t) for _, t in current) >= size:
            chunks.append(current)
            current = current[-2:]
    chunks.append(current)
    return [{"text": " ".join(t for _, t in c), "label": clock(c[0][0]), "start": c[0][0]}
            for c in chunks]


def from_subtitles(data):
    lines = []
    for block in re.split(r"\n\s*\n", data.decode("utf-8-sig").replace("\r", "")):
        m = re.search(r"(?:(\d+):)?(\d{2}):(\d{2})[.,]\d+\s*-->.*\n", block)
        if m:
            h, mins, s = (int(x or 0) for x in m.groups())
            lines.append((h * 3600 + mins * 60 + s, " ".join(block[m.end():].split())))
    return _group(lines)


def from_youtube(url, client, model):
    vid = video_id(url)
    if not vid:
        raise ValueError("Enter a valid YouTube link.")
    try:
        found = YouTubeTranscriptApi().fetch(vid, languages=["en", "hi"])
        return _group([(int(s.start), s.text) for s in found])
    except Exception as e:
        # If there are no captions, Gemini creates a transcript from the video
        print("Could not get captions:", e)
        video = types.Part(file_data=types.FileData(
            file_uri=f"https://www.youtube.com/watch?v={vid}"))
        res = client.models.generate_content(model=model, contents=[
            video, "Transcribe in English. One line about every 30 seconds: [MM:SS] text"])
        return _group([(int(h or 0) * 3600 + int(m) * 60 + int(s), t) for h, m, s, t in
                       re.findall(r"\[(?:(\d+):)?(\d+):(\d{2})\]\s*(.+)", res.text or "")])