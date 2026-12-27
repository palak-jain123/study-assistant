import os
import streamlit as st
import core, sources

st.set_page_config(page_title="StudyMind", page_icon="🎓", layout="wide")
st.markdown("""<style>
.block-container{max-width:1080px}
.hero{background:#143524;color:#fff;border-radius:16px;padding:28px;margin-bottom:18px}
.hero h1{color:#fff;margin:0;padding:0}.hero p{margin:6px 0 0;color:#D5EBDA}
</style><div class="hero"><h1>StudyMind</h1>
<p>Add a PDF or a YouTube lecture, then ask questions, study and test yourself.</p></div>""",
            unsafe_allow_html=True)

if not os.getenv("GEMINI_API_KEY"):
    st.error("Add GEMINI_API_KEY to your .env file.")
    st.stop()
s = st.session_state


def load(chunks, url=None):
    bar = st.progress(0.0, text="Preparing your material...")
    col = core.build_index(chunks, lambda p: bar.progress(p, text="Preparing your material..."))
    s.clear()
    s.update(chunks=chunks, col=col, url=url, chat=[], notes="", quiz=None, start=0, run=0)
    st.rerun()


with st.expander("Choose study material", expanded="chunks" not in s):
    st.caption(" upload PDFs of up to 30 pages.")
    kind = st.radio("Source", ["PDF", "YouTube link", "Subtitle file"], horizontal=True)
    if kind == "YouTube link":
        source = st.text_input("YouTube link")
    else:
        source = st.file_uploader(kind, type=["pdf"] if kind == "PDF" else ["srt", "vtt"])
    if st.button("Start studying", type="primary", disabled=not source):
        try:
            with st.spinner("Reading the content..."):
                if kind == "PDF":
                    load(sources.from_pdf(source.getvalue()))
                elif kind == "YouTube link":
                    load(sources.from_youtube(source, core.client, core.MODEL), source)
                else:
                    load(sources.from_subtitles(source.getvalue()))
        except Exception as e:
            st.error(f"Could not load the material: {e}")

if "chunks" not in s:
    st.stop()
if s.url:
    st.video(s.url, start_time=s.start)

chat, notes, quiz = st.tabs(["💬 Ask", "📝 Notes", "🎯 Quiz"])

with chat:
    box = st.container(height=420)
    picked = st.pills("Suggestions", ["Give me a summary", "What are the main points?",
                                      "Explain it in simple words"],
                      label_visibility="collapsed", key=f"pill{len(s.chat)}")
    question = st.chat_input("Type your question") or picked
    if question:
        try:
            with st.spinner("Searching..."):
                reply, found = core.answer(s.col, s.chunks, question, s.chat)
            s.chat += [{"role": "user", "text": question},
                       {"role": "assistant", "text": reply, "found": found}]
            st.rerun()
        except Exception as e:
            st.error(f"Could not answer: {e}")
    with box:
        for n, m in enumerate(s.chat):
            with st.chat_message(m["role"]):
                st.markdown(m["text"])
                found = m.get("found", [])
                if s.url and found:
                    for col, c in zip(st.columns(6), found):
                        if col.button(f"▶ {c['label']}", key=f"j{n}_{c['label']}_{id(c)}"):
                            s.start = c["start"]
                            st.rerun()
                elif found:
                    st.caption("Sources: " + ", ".join(dict.fromkeys(c["label"] for c in found)))

with notes:
    topic = st.text_input("Topic (leave blank for all the material)", key="nt")
    if st.button("Create notes", type="primary"):
        try:
            with st.spinner("Writing notes..."):
                use = core.search(s.col, s.chunks, topic, 10) if topic else s.chunks
                s.notes = core.notes(use, topic or "the whole material")
        except Exception as e:
            st.error(f"Could not create notes: {e}")
    if s.notes:
        st.download_button("Download notes", s.notes, "notes.md")
        st.markdown(s.notes)

with quiz:
    topic = st.text_input("Quiz topic (optional)", key="qt")
    count = st.segmented_control("How many questions?", [5, 10], default=5) or 5
    if st.button("Create quiz", type="primary"):
        try:
            with st.spinner("Preparing questions..."):
                step = max(1, len(s.chunks) // 15)
                use = core.search(s.col, s.chunks, topic, 10) if topic else s.chunks[::step]
                s.quiz = core.quiz(use, count)
                s.run += 1
        except Exception as e:
            st.error(f"Could not create the quiz: {e}")
    if s.quiz:
        with st.form("quiz_form"):
            picks = [st.radio(f"{i}. {q.question}", q.options, index=None, key=f"q{s.run}_{i}")
                     for i, q in enumerate(s.quiz, 1)]
            check = st.form_submit_button("Check score")
        if check and None in picks:
            st.warning("Answer all the questions first.")
        elif check:
            score = sum(p == q.correct_answer for p, q in zip(picks, s.quiz))
            st.progress(score / len(s.quiz), text=f"Score: {score}/{len(s.quiz)}")
            for p, q in zip(picks, s.quiz):
                (st.success if p == q.correct_answer else st.error)(
                    f"**{q.correct_answer}**: {q.explanation}")