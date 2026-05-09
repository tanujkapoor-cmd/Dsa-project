#include "search_engine.h"

#include <algorithm>
#include <cctype>
#include <chrono>
#include <fstream>
#include <limits>
#include <queue>
#include <sstream>

SearchEngine::SearchEngine(const std::string& dataFile)
    : dataFilePath(dataFile), rankingVersion(0), totalQueries(0), cacheHits(0), searchSequence(0) {}

bool SearchEngine::loadData() {
    std::ifstream inputFile(dataFilePath);
    if (!inputFile.is_open()) {
        return false;
    }

    std::string line;
    while (std::getline(inputFile, line)) {
        if (line.empty()) {
            continue;
        }

        std::string phrase;
        int frequency = 1;
        std::size_t separator = line.find('\t');

        if (separator != std::string::npos) {
            phrase = line.substr(0, separator);
            std::istringstream(line.substr(separator + 1)) >> frequency;
        } else {
            std::istringstream legacyStream(line);
            legacyStream >> phrase;
            if (!(legacyStream >> frequency)) {
                frequency = 1;
            }
        }

        insertEntry(phrase, frequency);
    }

    return true;
}

bool SearchEngine::saveData() const {
    std::ofstream outputFile(dataFilePath);
    if (!outputFile.is_open()) {
        return false;
    }

    std::vector<std::pair<std::string, int>> entries(phraseFrequency.begin(), phraseFrequency.end());
    std::sort(entries.begin(), entries.end(), [](const auto& left, const auto& right) {
        return left.first < right.first;
    });

    for (const auto& entry : entries) {
        outputFile << entry.first << '\t' << entry.second << '\n';
    }

    return true;
}

bool SearchEngine::insertEntry(const std::string& phrase, int count) {
    std::string normalized = normalizeText(phrase);
    if (normalized.empty() || count <= 0) {
        return false;
    }

    trie.insert(normalized, count);
    phraseFrequency[normalized] += count;
    invalidateCache();
    return true;
}

SearchResponse SearchEngine::search(const std::string& query, std::size_t topK, bool trackAnalytics) {
    auto startTime = std::chrono::high_resolution_clock::now();
    SearchResponse response{{}, false, false, "", 0.0};
    std::string normalizedQuery = normalizeText(query);
    if (normalizedQuery.empty()) {
        auto endTime = std::chrono::high_resolution_clock::now();
        response.searchTimeMs = std::chrono::duration<double, std::milli>(endTime - startTime).count();
        return response;
    }

    if (trackAnalytics) {
        ++totalQueries;
        ++searchSequence;
        ++queryAnalytics[normalizedQuery];
        queryLastSeenOrder[normalizedQuery] = searchSequence;
        recordHistory(normalizedQuery);
    }

    auto cacheVersionIt = cachedVersions.find(normalizedQuery);
    if (cacheVersionIt != cachedVersions.end() && cacheVersionIt->second == rankingVersion) {
        ++cacheHits;
        response.usedCache = true;
        response.closestMatch = cachedClosestMatches[normalizedQuery];
        response.usedFuzzyFallback = cachedFuzzyFlags[normalizedQuery];

        const std::vector<std::string>& cachedTexts = cachedSuggestionTexts[normalizedQuery];
        std::vector<std::pair<std::string, int>> cachedMatches;
        cachedMatches.reserve(cachedTexts.size());
        for (const std::string& text : cachedTexts) {
            int editDistance = response.usedFuzzyFallback ? computeEditDistance(normalizedQuery, text) : 0;
            cachedMatches.push_back({text, editDistance});
        }
        response.suggestions = rankCandidates(cachedMatches, topK, response.usedFuzzyFallback);
        auto endTime = std::chrono::high_resolution_clock::now();
        response.searchTimeMs = std::chrono::duration<double, std::milli>(endTime - startTime).count();
        return response;
    }

    std::vector<std::pair<std::string, int>> matches = trie.searchPrefix(normalizedQuery);
    if (!matches.empty()) {
        response.suggestions = rankCandidates(matches, topK, false);
    } else {
        response.usedFuzzyFallback = true;
        response.suggestions = fuzzySearch(normalizedQuery, topK, response.closestMatch);
    }

    std::vector<std::string> cachedTexts;
    cachedTexts.reserve(response.suggestions.size());
    for (const Suggestion& suggestion : response.suggestions) {
        cachedTexts.push_back(suggestion.text);
    }

    cachedSuggestionTexts[normalizedQuery] = cachedTexts;
    cachedClosestMatches[normalizedQuery] = response.closestMatch;
    cachedFuzzyFlags[normalizedQuery] = response.usedFuzzyFallback;
    cachedVersions[normalizedQuery] = rankingVersion;
    auto endTime = std::chrono::high_resolution_clock::now();
    response.searchTimeMs = std::chrono::duration<double, std::milli>(endTime - startTime).count();
    return response;
}

bool SearchEngine::selectSuggestion(const std::string& phrase) {
    std::string normalized = normalizeText(phrase);
    if (normalized.empty() || !trie.contains(normalized)) {
        return false;
    }

    recentSearchBoost[normalized] += 1;
    trendingBoost[normalized] += 1;
    invalidateCache();
    return true;
}

bool SearchEngine::containsEntry(const std::string& phrase) const {
    std::string normalized = normalizeText(phrase);
    if (normalized.empty()) {
        return false;
    }

    return trie.contains(normalized);
}

std::vector<std::pair<std::string, int>> SearchEngine::getTrendingSearches(std::size_t topK) const {
    std::vector<std::pair<std::string, int>> items(queryAnalytics.begin(), queryAnalytics.end());
    std::sort(items.begin(), items.end(), [this](const auto& left, const auto& right) {
        int leftScore = this->computeTrendingScore(left.first);
        int rightScore = this->computeTrendingScore(right.first);
        if (leftScore != rightScore) {
            return leftScore > rightScore;
        }
        return left.first < right.first;
    });

    if (items.size() > topK) {
        items.resize(topK);
    }

    for (auto& item : items) {
        item.second = computeTrendingScore(item.first);
    }

    return items;
}

AnalyticsSnapshot SearchEngine::getAnalyticsSnapshot(std::size_t topK) const {
    std::string mostSearchedQuery;
    int mostSearchedCount = 0;

    for (const auto& entry : queryAnalytics) {
        if (entry.second > mostSearchedCount ||
            (entry.second == mostSearchedCount && entry.first < mostSearchedQuery)) {
            mostSearchedQuery = entry.first;
            mostSearchedCount = entry.second;
        }
    }

    std::vector<std::string> historySnapshot(recentHistory.begin(), recentHistory.end());
    return {totalQueries,
            cacheHits,
            mostSearchedQuery,
            mostSearchedCount,
            phraseFrequency.size(),
            getTrendingSearches(topK),
            historySnapshot};
}

std::string SearchEngine::normalizeText(const std::string& text) {
    std::string normalized;
    bool previousWasSpace = true;

    for (char ch : text) {
        unsigned char value = static_cast<unsigned char>(ch);
        if (std::isalpha(value)) {
            normalized.push_back(static_cast<char>(std::tolower(value)));
            previousWasSpace = false;
        } else if (std::isspace(value)) {
            if (!previousWasSpace && !normalized.empty()) {
                normalized.push_back(' ');
                previousWasSpace = true;
            }
        }
    }

    if (!normalized.empty() && normalized.back() == ' ') {
        normalized.pop_back();
    }

    return normalized;
}

int SearchEngine::computeEditDistance(const std::string& left, const std::string& right) {
    std::vector<int> previous(right.size() + 1);
    std::vector<int> current(right.size() + 1);

    for (std::size_t j = 0; j <= right.size(); ++j) {
        previous[j] = static_cast<int>(j);
    }

    for (std::size_t i = 1; i <= left.size(); ++i) {
        current[0] = static_cast<int>(i);
        for (std::size_t j = 1; j <= right.size(); ++j) {
            int substitutionCost = (left[i - 1] == right[j - 1]) ? 0 : 1;
            current[j] = std::min({previous[j] + 1, current[j - 1] + 1, previous[j - 1] + substitutionCost});
        }
        previous.swap(current);
    }

    return previous[right.size()];
}

bool SearchEngine::isBetterSuggestion(const Suggestion& left, const Suggestion& right) {
    if (left.score != right.score) {
        return left.score > right.score;
    }
    if (left.editDistance != right.editDistance) {
        return left.editDistance < right.editDistance;
    }
    return left.text < right.text;
}

void SearchEngine::invalidateCache() {
    ++rankingVersion;
    cachedSuggestionTexts.clear();
    cachedClosestMatches.clear();
    cachedFuzzyFlags.clear();
    cachedVersions.clear();
}

int SearchEngine::computeTrendingScore(const std::string& query) const {
    int frequencyScore = 0;
    int recencyScore = 0;

    auto analyticsIt = queryAnalytics.find(query);
    if (analyticsIt != queryAnalytics.end()) {
        frequencyScore = analyticsIt->second * 2;
    }

    auto lastSeenIt = queryLastSeenOrder.find(query);
    if (lastSeenIt != queryLastSeenOrder.end()) {
        recencyScore = std::max(0, 6 - (searchSequence - lastSeenIt->second));
    }

    return frequencyScore + recencyScore;
}

void SearchEngine::recordHistory(const std::string& query) {
    recentHistory.push_front(query);
    if (recentHistory.size() > 5) {
        recentHistory.pop_back();
    }
}

Suggestion SearchEngine::buildSuggestion(const std::string& phrase, bool fuzzyMatch, int editDistance) const {
    int frequency = 0;
    int recent = 0;
    int trending = 0;

    auto frequencyIt = phraseFrequency.find(phrase);
    if (frequencyIt != phraseFrequency.end()) {
        frequency = frequencyIt->second;
    }

    auto recentIt = recentSearchBoost.find(phrase);
    if (recentIt != recentSearchBoost.end()) {
        recent = recentIt->second;
    }

    auto trendingIt = trendingBoost.find(phrase);
    if (trendingIt != trendingBoost.end()) {
        trending = trendingIt->second;
    }

    Suggestion suggestion;
    suggestion.text = phrase;
    suggestion.frequency = frequency;
    suggestion.recentBoost = recent;
    suggestion.trendingBoost = trending;
    suggestion.score = (frequency * 2) + (recent * 3) + trending;
    suggestion.editDistance = editDistance;
    suggestion.fuzzyMatch = fuzzyMatch;
    suggestion.reason = "freq: " + std::to_string(frequency * 2) +
                        " + recent: " + std::to_string(recent * 3) +
                        " + trend: " + std::to_string(trending);
    return suggestion;
}

std::vector<Suggestion> SearchEngine::rankCandidates(const std::vector<std::pair<std::string, int>>& matches,
                                                     std::size_t topK,
                                                     bool fuzzyMode) const {
    if (topK == 0) {
        return {};
    }

    auto heapComparator = [](const Suggestion& left, const Suggestion& right) {
        if (left.score != right.score) {
            return left.score > right.score;
        }
        if (left.editDistance != right.editDistance) {
            return left.editDistance < right.editDistance;
        }
        return left.text < right.text;
    };

    std::priority_queue<Suggestion, std::vector<Suggestion>, decltype(heapComparator)> heap(heapComparator);

    for (const auto& match : matches) {
        Suggestion suggestion = buildSuggestion(match.first, fuzzyMode, fuzzyMode ? match.second : 0);

        if (heap.size() < topK) {
            heap.push(suggestion);
        } else if (isBetterSuggestion(suggestion, heap.top())) {
            heap.pop();
            heap.push(suggestion);
        }
    }

    std::vector<Suggestion> results;
    results.reserve(heap.size());
    while (!heap.empty()) {
        results.push_back(heap.top());
        heap.pop();
    }

    std::sort(results.begin(), results.end(), [](const Suggestion& left, const Suggestion& right) {
        return isBetterSuggestion(left, right);
    });

    return results;
}

std::vector<Suggestion> SearchEngine::fuzzySearch(const std::string& query,
                                                  std::size_t topK,
                                                  std::string& closestMatch) const {
    std::vector<std::pair<std::string, int>> candidates;
    int bestDistance = std::numeric_limits<int>::max();

    for (const auto& entry : phraseFrequency) {
        int distance = computeEditDistance(query, entry.first);
        if (distance < bestDistance) {
            bestDistance = distance;
            closestMatch = entry.first;
        }

        if (distance <= 2) {
            candidates.push_back({entry.first, distance});
        }
    }

    if (candidates.empty() && !closestMatch.empty()) {
        candidates.push_back({closestMatch, bestDistance});
    }

    return rankCandidates(candidates, topK, true);
}
