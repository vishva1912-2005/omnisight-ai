# OmniSight AI — Tanglish Guide

## Enna idhu?
Research papers search panni, AI summary paathu, reading list-la save panni,
progress track pandra website. Vishva-oda adutha project.

## Demo login
- Mobile: 9876543210
- PIN: 1234

## Features
1. Register / Login — mobile number + 4-digit PIN (PIN hash panni store aagum)
2. Dashboard — total saved, To Read, Reading, Completed counts + progress bar
3. Paper Search — Semantic Scholar free API (key thevai illa).
   Internet/API fail aana sample papers automatic-aa varum (offline mode).
4. AI Summary — extractive summary (word-frequency / TF-IDF style):
   abstract-la mukkiyamana sentences select pannum + keywords
5. Reading List — paper save, status (To Read / Reading / Completed) update
6. Notes — ovvoru paper-kum personal notes

## Local-la run pandradhu (laptop)
1. ZIP extract pannu
2. Folder open panni terminal-la:
   - `pip install -r requirements.txt`
   - `py app.py`  (Windows) / `python app.py`
3. Browser-la `http://127.0.0.1:5000` open pannu
4. Demo login vechu search panni paaru — "transformer" nu type pannu

## Online deploy (Render, Crop project maariye)
1. GitHub-la pudhu repo create panni indha folder files ellame upload pannu
   (`templates` + `static` folders folder-avey upload pannanum!)
2. Render → New Web Service → repo select pannu
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app`
5. Free plan select panni deploy pannu
6. Permanent database venumna Neon-la pudhu database create panni,
   Render Environment-la `DATABASE_URL` add pannu.
   Database link-a chat-la anuppadha — Render-la mattum paste pannu.
7. `SECRET_KEY` environment variable-um add pannu (edhavadhu secret text).

## Viva honest lines
- "Summary extractive method — abstract-la irundhu mukkiyamana sentences
  select pannuvom. Full paper-ku replacement ila, reading start panna help pannum."
- "Papers Semantic Scholar free API-la irundhu varum. API fail aana
  sample papers fallback iruku, demo break aagadhu."
- "PIN hash panni dhaan database-la store pannuvom, plain text ila."

## Future scope
PDF upload summary, Tamil summary, citation generator, paper recommendation, PWA app.
