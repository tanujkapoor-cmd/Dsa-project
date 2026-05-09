const searchInput = document.getElementById("searchInput");
const suggestionsList = document.getElementById("suggestionsList");
const statusText = document.getElementById("statusText");
const voiceButton = document.getElementById("voiceButton");
const userId = localStorage.getItem("searchUserId") || "student-demo";
const sessionId = localStorage.getItem("searchSessionId") || `session-${Math.random().toString(36).slice(2, 12)}`;

localStorage.setItem("searchUserId", userId);
localStorage.setItem("searchSessionId", sessionId);

function renderSuggestions(items) {
    suggestionsList.innerHTML = "";

    if (!items.length) {
        statusText.textContent = "No suggestions found.";
        return;
    }

    statusText.textContent = `${items.length} suggestion(s) found.`;

    for (const item of items) {
        const li = document.createElement("li");
        const button = document.createElement("button");
        button.className = "suggestion-item";
        button.type = "button";
        button.innerHTML = `
            <span class="suggestion-text">${item.text}</span>
            <span class="suggestion-meta">score ${item.score} • freq ${item.frequency}</span>
        `;
        button.addEventListener("click", async () => {
            searchInput.value = item.text;
            await fetch("http://127.0.0.1:5000/click", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ text: item.text, userId, sessionId }),
            });
            statusText.textContent = `Selected "${item.text}". Ranking updated.`;
        });
        li.appendChild(button);
        suggestionsList.appendChild(li);
    }
}

async function fetchSuggestions(query) {
    if (!query.trim()) {
        suggestionsList.innerHTML = "";
        statusText.textContent = "Start typing to see live suggestions.";
        return;
    }

    const response = await fetch(
        `http://127.0.0.1:5000/search?q=${encodeURIComponent(query)}&userId=${encodeURIComponent(userId)}&sessionId=${encodeURIComponent(sessionId)}`
    );
    const data = await response.json();
    renderSuggestions(data.suggestions || []);
}

searchInput.addEventListener("input", (event) => {
    fetchSuggestions(event.target.value);
});

if ("webkitSpeechRecognition" in window) {
    const recognition = new webkitSpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.lang = "en-IN";

    voiceButton.addEventListener("click", () => recognition.start());
    recognition.onresult = (event) => {
        const transcript = event.results[0][0].transcript;
        searchInput.value = transcript;
        fetchSuggestions(transcript);
    };
    recognition.onerror = () => {
        statusText.textContent = "Voice search could not understand the audio.";
    };
} else {
    voiceButton.disabled = true;
    voiceButton.textContent = "N/A";
}
