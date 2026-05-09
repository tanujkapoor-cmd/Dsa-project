import { startTransition, useDeferredValue, useEffect, useRef, useState } from "react";

const DEFAULT_USER_ID = "student-demo";
const API_BASE = "/api";
const RECENT_SEARCHES_KEY = "recentSearches";
const EXAMPLE_QUERIES = [
  "cricket scores",
  "information retrieval",
  "react autocomplete",
  "machine learning basics",
];

function createSessionId() {
  return `session-${Math.random().toString(36).slice(2, 12)}`;
}

function getStoredIdentity() {
  const userId = localStorage.getItem("searchUserId") || DEFAULT_USER_ID;
  const sessionId = localStorage.getItem("searchSessionId") || createSessionId();
  localStorage.setItem("searchUserId", userId);
  localStorage.setItem("searchSessionId", sessionId);
  return { userId, sessionId };
}

function getRecentSearches() {
  try {
    const stored = JSON.parse(localStorage.getItem(RECENT_SEARCHES_KEY) || "[]");
    return Array.isArray(stored) ? stored.slice(0, 5) : [];
  } catch {
    return [];
  }
}

function saveRecentSearches(items) {
  localStorage.setItem(RECENT_SEARCHES_KEY, JSON.stringify(items.slice(0, 5)));
}

async function fetchJson(url, options) {
  try {
    const response = await fetch(url, options);
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(payload.error || payload.message || "Request failed.");
    }
    return response.json();
  } catch (error) {
    console.error("API request failed:", { url, options, error });
    throw new Error(error.message || "Could not connect to the backend.");
  }
}

function SearchIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="search-icon">
      <path
        d="M10.5 4a6.5 6.5 0 1 0 4.03 11.6l4.43 4.43 1.06-1.06-4.43-4.43A6.5 6.5 0 0 0 10.5 4Zm0 1.5a5 5 0 1 1 0 10 5 5 0 0 1 0-10Z"
        fill="currentColor"
      />
    </svg>
  );
}

export default function App() {
  const [{ userId, sessionId }] = useState(() => getStoredIdentity());
  const [query, setQuery] = useState("");
  const deferredQuery = useDeferredValue(query);
  const [suggestions, setSuggestions] = useState([]);
  const [recentSearches, setRecentSearches] = useState(() => getRecentSearches());
  const [trending, setTrending] = useState([]);
  const [statusText, setStatusText] = useState("");
  const [isSearching, setIsSearching] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [errorText, setErrorText] = useState("");
  const [activeIndex, setActiveIndex] = useState(-1);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const recognitionRef = useRef(null);
  const searchShellRef = useRef(null);

  async function loadTrending() {
    try {
      const response = await fetchJson(`${API_BASE}/trending?limit=6`);
      startTransition(() => {
        setTrending(response.items || []);
      });
    } catch (error) {
      console.error("Failed to load trending:", error);
    }
  }

  function updateRecentSearches(value) {
    const trimmed = value.trim();
    if (!trimmed) {
      return;
    }

    setRecentSearches((current) => {
      const next = [trimmed, ...current.filter((item) => item !== trimmed)].slice(0, 5);
      saveRecentSearches(next);
      return next;
    });
  }

  async function runSearch(activeQuery) {
    const trimmed = activeQuery.trim();
    if (!trimmed) {
      startTransition(() => {
        setSuggestions([]);
        setStatusText("");
        setErrorText("");
        setActiveIndex(-1);
        setShowSuggestions(false);
      });
      return;
    }

    setIsSearching(true);
    setErrorText("");

    try {
      const data = await fetchJson(
        `${API_BASE}/search?q=${encodeURIComponent(trimmed)}&userId=${encodeURIComponent(userId)}&sessionId=${encodeURIComponent(sessionId)}&fuzzy=0`
      );

      startTransition(() => {
        setSuggestions(data.suggestions || []);
        setShowSuggestions(true);
        setActiveIndex(-1);
        setStatusText(data.suggestions?.length ? "" : `No results for "${trimmed}"`);
      });
      updateRecentSearches(trimmed);
    } catch (error) {
      startTransition(() => {
        setSuggestions([]);
        setShowSuggestions(false);
        setErrorText(error.message || "Could not fetch suggestions from the backend.");
        setStatusText("Search is unavailable right now.");
      });
    } finally {
      setIsSearching(false);
    }
  }

  async function handleSuggestionClick(item) {
    setQuery(item.text);
    setShowSuggestions(false);
    setStatusText("");
    updateRecentSearches(item.text);

    try {
      await fetchJson(`${API_BASE}/click`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: item.text, userId, sessionId }),
      });
      await loadTrending();
    } catch (error) {
      setErrorText(error.message || "Could not record selection.");
    }
  }

  useEffect(() => {
    loadTrending();
  }, []);

  useEffect(() => {
    const timeoutId = setTimeout(() => {
      runSearch(deferredQuery);
    }, 140);

    return () => clearTimeout(timeoutId);
  }, [deferredQuery, userId, sessionId]);

  useEffect(() => {
    if (!("webkitSpeechRecognition" in window)) {
      return undefined;
    }

    const recognition = new window.webkitSpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.lang = "en-IN";

    recognition.onstart = () => setIsListening(true);
    recognition.onend = () => setIsListening(false);
    recognition.onerror = () => {
      setIsListening(false);
      setStatusText("Voice search could not understand the audio.");
    };
    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      setQuery(transcript);
      setShowSuggestions(true);
      setStatusText("");
    };

    recognitionRef.current = recognition;
    return () => {
      recognitionRef.current = null;
      recognition.stop();
    };
  }, []);

  useEffect(() => {
    function handleOutsideClick(event) {
      if (searchShellRef.current && !searchShellRef.current.contains(event.target)) {
        setShowSuggestions(false);
      }
    }

    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, []);

  function startVoiceSearch() {
    try {
      if (!recognitionRef.current) {
        setStatusText("Voice search is not supported in this browser.");
        return;
      }
      recognitionRef.current.start();
    } catch (error) {
      console.error("Voice search failed:", error);
      setStatusText("Voice search could not be started.");
    }
  }

  function handleKeyDown(event) {
    if (!suggestions.length) {
      return;
    }

    if (event.key === "ArrowDown") {
      event.preventDefault();
      setShowSuggestions(true);
      setActiveIndex((current) => (current + 1) % suggestions.length);
    }

    if (event.key === "ArrowUp") {
      event.preventDefault();
      setShowSuggestions(true);
      setActiveIndex((current) => (current <= 0 ? suggestions.length - 1 : current - 1));
    }

    if (event.key === "Enter" && activeIndex >= 0) {
      event.preventDefault();
      handleSuggestionClick(suggestions[activeIndex]);
    }

    if (event.key === "Escape") {
      setShowSuggestions(false);
      setActiveIndex(-1);
    }
  }

  return (
    <main className="search-page">
      <section className="search-layout">
        <header className="hero-header">
          <h1 className="search-title">QueryX</h1>
          <p className="search-subtitle">Discover. Search. Explore.</p>
        </header>

        <div className="search-block" ref={searchShellRef}>
          <div className={`search-bar ${showSuggestions && suggestions.length ? "open" : ""}`}>
            <SearchIcon />

            <input
              value={query}
              onChange={(event) => {
                setQuery(event.target.value);
                setShowSuggestions(true);
              }}
              onFocus={() => {
                if (suggestions.length) {
                  setShowSuggestions(true);
                }
              }}
              onKeyDown={handleKeyDown}
              className="search-input"
              placeholder="Search anything..."
            />

            <button type="button" className="voice-button" onClick={startVoiceSearch}>
              {isListening ? "Listening" : "Voice"}
            </button>
          </div>

          <div className="search-feedback">
            {isSearching ? "Searching..." : statusText}
            {errorText ? <span className="error-text">{errorText}</span> : null}
          </div>

          {showSuggestions && suggestions.length ? (
            <ul className="suggestions-dropdown">
              {suggestions.map((item, index) => (
                <li key={`${item.text}-${index}`}>
                  <button
                    type="button"
                    className={`suggestion-row ${index === activeIndex ? "active" : ""}`}
                    onMouseEnter={() => setActiveIndex(index)}
                    onClick={() => handleSuggestionClick(item)}
                  >
                    <SearchIcon />
                    <span>{item.text}</span>
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </div>

        <div className="section-divider" />

        {trending.length ? (
          <section className="meta-section">
            <div className="section-heading">Trending</div>
            <div className="trending-list">
              {trending.map((item) => (
                <button
                  key={item.query}
                  type="button"
                  className="trending-item"
                  onClick={() => {
                    setQuery(item.query);
                    setShowSuggestions(true);
                  }}
                >
                  {item.query}
                </button>
              ))}
            </div>
          </section>
        ) : null}

        {recentSearches.length ? (
          <>
            <div className="section-divider" />
            <section className="meta-section">
              <div className="section-heading">Recent searches</div>
              <div className="recent-list">
                {recentSearches.slice(0, 5).map((item) => (
                  <button
                    key={item}
                    type="button"
                    className="recent-item"
                    onClick={() => {
                      setQuery(item);
                      setShowSuggestions(true);
                    }}
                  >
                    {item}
                  </button>
                ))}
              </div>
            </section>
          </>
        ) : null}

        <div className="section-divider" />

        <section className="meta-section">
          <div className="section-heading">Try searching for</div>
          <div className="example-list">
            {EXAMPLE_QUERIES.map((item) => (
              <button
                key={item}
                type="button"
                className="example-item"
                onClick={() => {
                  setQuery(item);
                  setShowSuggestions(true);
                }}
              >
                {item}
              </button>
            ))}
          </div>
        </section>

        <div className="section-divider" />

        <footer className="footer-tagline">
          Powered by Smart Autocomplete Engine
        </footer>
      </section>
    </main>
  );
}
