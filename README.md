# Full-Stack Trie Search Engine

This project upgrades the original C++ Trie autocomplete mini-project into a modular full-stack search engine:

- `cpp_engine/` keeps the Trie-based core logic in C++.
- `backend/` exposes a Flask REST API.
- `database/` stores words, users, sessions, clicks, searches, and analytics in SQLite.
- `frontend/` is now a React + Vite frontend with live suggestions, analytics panels, and voice search.

## Project Structure

```text
backend/
frontend/
cpp_engine/
database/
```

## Run Locally

1. Seed the database:

```powershell
python database/seed_sample.py
```

For a larger demo dataset with multilingual phrases:

```powershell
python database/populate_large_dataset.py
```

For a much larger real word library using `wordfreq`:

```powershell
python database/import_wordfreq_dataset.py
```

Optional:

```powershell
$env:WORDFREQ_LIMIT="50000"
$env:WORDFREQ_LANGUAGE="en"
python database/import_wordfreq_dataset.py
```

2. Install frontend dependencies once:

```powershell
cd frontend
npm install
cd ..
```

3. Choose one frontend mode:

Development mode:

```powershell
cd frontend
npm run dev
```

Production build mode:

```powershell
cd frontend
npm run build
cd ..
```

4. Start the Flask app:

```powershell
python -m backend.app
```

5. Open the UI:

```text
Development: http://127.0.0.1:5173/
Production via Flask: http://127.0.0.1:5000/
```

## One-Command Launch

From the project root you can start both backend and frontend with:

```powershell
.\run_all.ps1
```

or

```powershell
run_all.bat
```

This opens two separate terminals:
- Flask backend on `http://127.0.0.1:5000`
- React frontend on `http://localhost:5173`

## Main Endpoints

- `GET /search?q=ap&userId=student-demo&sessionId=session-123`
- `POST /insert`
- `GET /trending`
- `GET /analytics?userId=student-demo`
- `POST /click`

## Step 2 Database Upgrade

The database layer is now more structured:

- `words` stores phrases, frequency, recent boost, clicks, and searches
- `users` stores each user id and language
- `user_preferences` stores ranking weights per user
- `search_sessions` groups activity in one browsing session
- `search_events` and `click_events` track analytics
- `user_history` stores personalization history
- `analytics_daily` stores daily aggregate metrics

This means the backend can now do:

- personalization by user id
- session-aware analytics
- daily reporting
- larger dataset loading
- Unicode search support in the Python Trie

## Step 3 React Frontend Upgrade

The frontend now uses React and Vite:

- `frontend/src/App.jsx` contains the main search experience
- `frontend/src/styles.css` contains the modern responsive UI styling
- `frontend/vite.config.js` proxies API requests to Flask during development
- `frontend/dist/` is generated for production and can be served by Flask

New frontend features:

- real React component structure
- live suggestions with deferred input updates
- trending queries panel
- analytics and user summary panel
- persistent session id and user id in local storage
- voice search button using browser speech recognition

## Sample Outputs

### Search

```json
{
  "query": "ap",
  "normalizedQuery": "ap",
  "userId": "student-demo",
  "sessionId": "session-123",
  "usedFuzzyFallback": false,
  "suggestions": [
    {
      "text": "apple",
      "frequency": 10,
      "recentBoost": 0,
      "clickRate": 0.0,
      "personalizationBoost": 0,
      "score": 14.0,
      "fuzzyMatch": false,
      "editDistance": 0
    },
    {
      "text": "application",
      "frequency": 8,
      "recentBoost": 0,
      "clickRate": 0.0,
      "personalizationBoost": 0,
      "score": 11.2,
      "fuzzyMatch": false,
      "editDistance": 0
    }
  ]
}
```

### Insert

Request body:

```json
{
  "text": "artificial intelligence",
  "frequency": 12,
  "userId": "student-demo"
}
```

Response:

```json
{
  "message": "Entry inserted successfully.",
  "word": {
    "text": "artificial intelligence",
    "frequency": 12,
    "recentBoost": 0,
    "clickRate": 0.0,
    "searchCount": 0,
    "clickCount": 0
  }
}
```

### Analytics

```json
{
  "totalSearches": 2,
  "totalClicks": 2,
  "activeUsers": 3,
  "mostSearched": {
    "query": "na",
    "count": 1
  },
  "userSummary": {
    "userId": "unicode-demo",
    "searches": 2,
    "clicks": 2,
    "favoriteSelections": [
      {
        "text": "नमस्ते दुनिया",
        "count": 2
      }
    ]
  }
}
```

## Next Increment

- Step 4: replace the Python adapter with a compiled C++ bridge for native engine reuse
