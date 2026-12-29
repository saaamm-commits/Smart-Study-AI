SmartStudy AI — Ollama RAG update

1. Ensure Ollama is installed and you successfully ran:
   ollama run qwen2.5:1.5b
   Type /bye to exit the chat. Keep Ollama running in the background.
2. Stop your Flask server with Ctrl+C.
3. Extract the ZIP and copy its contents into your existing SmartStudyAI folder.
   Replace app.py, templates/index.html and static/app.js when prompted.
   Keep your existing venv, instance directory (database and session key),
   templates/auth.html, static/style.css, static/auth.css and PDF.js files.
4. Run:
   .\venv\Scripts\python.exe app.py
5. Open http://127.0.0.1:5000 and sign in.
6. In Study chat, choose your uploaded notes and ask a specific question in
   AI + notes (RAG) mode. A CPU may take several seconds or minutes to respond.
7. In Research lab, type a question and expected answer, then run the comparison.
   Rate each answer manually and export the results to CSV.

Technical design: PDF.js extracts text; SQLite stores per-account extracted text;
Python splits text into sentence-based chunks, uses TF-IDF cosine similarity and
selects the top four matching chunks. The local model generates text from the
question and evidence. Baseline uses the same model and generation settings
without the notes. The experiment alternates run order to reduce ordering bias.
Latency is measured server-side (includes generation; RAG includes retrieval).
Warm up the model before timing a formal experiment. Rate answers with the same
rubric and reference answer. Record observations only; do not invent results.
Summaries, quizzes and flashcards retain the existing extractive methods.
This prototype uses lexical TF-IDF, not FAISS or dense embeddings.
