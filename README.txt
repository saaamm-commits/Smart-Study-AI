SmartStudy AI — local Flask dashboard

1. Stop Flask in VS Code using Ctrl+C.
2. Extract the ZIP. Copy app.py, templates, static, requirements.txt and README.txt into your existing SmartStudyAI folder, alongside venv. Replace app.py if Windows asks.
3. Open that folder in VS Code. In PowerShell run:

   .\venv\Scripts\python.exe app.py

4. Open http://127.0.0.1:5000

Features: Dashboard, PDF and text import, passage retrieval, extractive summaries,
definition quizzes, flashcards and retrieval evaluation with CSV export.
The prototype stores data in the browser and uses PDF.js for extraction.
It does not yet use a server-side database, secure user accounts or a language
model. The Flask route serves the dashboard; those backend features are future
development steps.
