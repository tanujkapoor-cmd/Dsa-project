#ifndef SEARCH_ENGINE_H
#define SEARCH_ENGINE_H

#include "trie.h"

#include <cstddef>
#include <deque>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

struct Suggestion {
    std::string text;
    int score;
    int frequency;
    int recentBoost;
    int trendingBoost;
    int editDistance;
    bool fuzzyMatch;
    std::string reason;
};

struct SearchResponse {
    std::vector<Suggestion> suggestions;
    bool usedCache;
    bool usedFuzzyFallback;
    std::string closestMatch;
    double searchTimeMs;
};

struct AnalyticsSnapshot {
    int totalQueries;
    int cacheHits;
    std::string mostSearchedQuery;
    int mostSearchedCount;
    std::size_t uniqueWordsCount;
    std::vector<std::pair<std::string, int>> trendingQueries;
    std::vector<std::string> recentHistory;
};

class SearchEngine {
public:
    explicit SearchEngine(const std::string& dataFile);

    bool loadData();
    bool saveData() const;

    bool insertEntry(const std::string& phrase, int count = 1);
    SearchResponse search(const std::string& query, std::size_t topK = 5, bool trackAnalytics = true);
    bool selectSuggestion(const std::string& phrase);
    bool containsEntry(const std::string& phrase) const;
    std::vector<std::pair<std::string, int>> getTrendingSearches(std::size_t topK = 5) const;
    AnalyticsSnapshot getAnalyticsSnapshot(std::size_t topK = 5) const;

    static std::string normalizeText(const std::string& text);

private:
    Trie trie;
    std::unordered_map<std::string, int> phraseFrequency;
    std::unordered_map<std::string, int> recentSearchBoost;
    std::unordered_map<std::string, int> trendingBoost;
    std::unordered_map<std::string, int> queryAnalytics;
    std::unordered_map<std::string, int> queryLastSeenOrder;
    std::unordered_map<std::string, std::vector<std::string>> cachedSuggestionTexts;
    std::unordered_map<std::string, std::string> cachedClosestMatches;
    std::unordered_map<std::string, bool> cachedFuzzyFlags;
    std::unordered_map<std::string, int> cachedVersions;
    std::deque<std::string> recentHistory;
    std::string dataFilePath;
    int rankingVersion;
    int totalQueries;
    int cacheHits;
    int searchSequence;

    static int computeEditDistance(const std::string& left, const std::string& right);
    static bool isBetterSuggestion(const Suggestion& left, const Suggestion& right);

    int computeTrendingScore(const std::string& query) const;
    void invalidateCache();
    void recordHistory(const std::string& query);
    Suggestion buildSuggestion(const std::string& phrase, bool fuzzyMatch, int editDistance) const;
    std::vector<Suggestion> rankCandidates(const std::vector<std::pair<std::string, int>>& matches,
                                           std::size_t topK,
                                           bool fuzzyMode) const;
    std::vector<Suggestion> fuzzySearch(const std::string& query, std::size_t topK, std::string& closestMatch) const;
};

#endif
