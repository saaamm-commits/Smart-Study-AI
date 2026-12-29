SmartStudy AI — Authentication and SQLite update

1. Stop the Flask server with Ctrl+C.
2. Extract this ZIP, and copy its contents (app.py, templates, static, README_AUTH.txt)
   into your EXISTING SmartStudyAI project. Replace files when prompted.
   Keep all other existing files, especially static/style.css, both PDF.js files and venv.
3. Run in the VS Code terminal:
   .\venv\Scripts\python.exe app.py
4. Open http://127.0.0.1:5000 and create a student account.
5. Upload the sample PDF again. Test quiz, sign out, then sign back in to see saved data.
6. Create a second account and verify that the first account's documents are not visible.

SQLite is created automatically at instance/smartstudy.db. Passwords are hashed.
The instance/session.key file is used to sign sessions. Keep it and the DB private.
This update saves extracted text and progress per account; original PDF binaries
are not stored. Old browser-only data is not imported automatically.
This is a local HTTP development prototype, not a production-ready login.
Do not expose it to the internet. AI/LLM integration remains a later step.
