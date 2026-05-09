#include "search_engine.h"

#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <limits>
#include <string>
#include <vector>
#include <windows.h>

namespace {
const std::string RESET = "\033[0m";
const std::string CYAN = "\033[36m";
const std::string GREEN = "\033[32m";
const std::string YELLOW = "\033[33m";
const std::string WHITE = "\033[37m";
constexpr int BOX_WIDTH = 60;

void clearScreen() {
    std::system("cls");
}

std::string padOrTrim(const std::string& text, std::size_t width) {
    if (text.size() >= width) {
        return text.substr(0, width);
    }
    return text + std::string(width - text.size(), ' ');
}

void printHorizontalBorder() {
    std::cout << CYAN << "+" << std::string(BOX_WIDTH - 2, '-') << "+\n" << RESET;
}

void printBoxLine(const std::string& content, const std::string& color = CYAN) {
    std::cout << color << "| " << padOrTrim(content, BOX_WIDTH - 4) << " |\n" << RESET;
}

void printEmptyLine() {
    printBoxLine("", CYAN);
}

void printSearchHeader() {
    std::cout << '\n';
    printHorizontalBorder();
    printBoxLine("                🔍 SEARCH ENGINE");
    printHorizontalBorder();
}

void printMenu() {
    printSearchHeader();
    printBoxLine("1. Continuous insert mode");
    printBoxLine("2. Google-like search");
    printBoxLine("3. Select suggestion");
    printBoxLine("4. Trending searches");
    printBoxLine("5. Analytics");
    printBoxLine("6. Exit");
    printHorizontalBorder();
    std::cout << "Enter your choice: ";
}

int readChoice() {
    int choice;
    while (!(std::cin >> choice)) {
        std::cin.clear();
        std::cin.ignore(std::numeric_limits<std::streamsize>::max(), '\n');
        std::cout << "Invalid input. Enter a number from 1 to 6: ";
    }
    std::cin.ignore(std::numeric_limits<std::streamsize>::max(), '\n');
    return choice;
}

std::string readLine(const std::string& prompt) {
    std::string input;
    std::cout << prompt;
    std::getline(std::cin, input);
    return input;
}

std::string getSuggestionReason(const Suggestion& suggestion, bool isTopResult) {
    if (isTopResult) {
        return "(recommended)";
    }
    if (suggestion.recentBoost > 0) {
        return "(recent)";
    }
    if (suggestion.frequency >= 5) {
        return "(popular)";
    }
    return "(suggested)";
}

void printRecentSearches(const AnalyticsSnapshot& snapshot) {
    printHorizontalBorder();
    printBoxLine("Recent searches", CYAN);
    printHorizontalBorder();

    if (snapshot.recentHistory.empty()) {
        printBoxLine("No recent searches yet.", WHITE);
    } else {
        for (const std::string& query : snapshot.recentHistory) {
            printBoxLine("• " + query, WHITE);
        }
    }

    printHorizontalBorder();
}

void printLoadingEffect() {
    std::cout << CYAN << "Searching..." << RESET << '\n';
    Sleep(180);
}

void displaySuggestionsForQuery(const std::string& query, const SearchResponse& response) {
    printHorizontalBorder();
    printBoxLine("🔍 SEARCH: " + query, CYAN);
    printHorizontalBorder();

    if (response.suggestions.empty()) {
        printBoxLine("No results found", YELLOW);
        printBoxLine("Try another keyword", YELLOW);
        if (!response.closestMatch.empty()) {
            printBoxLine("Did you mean: " + response.closestMatch + " ?", CYAN);
        }
        printHorizontalBorder();
        std::ostringstream stream;
        stream << "Search completed in " << std::fixed << std::setprecision(3)
               << response.searchTimeMs << " ms";
        std::cout << CYAN << stream.str() << RESET << '\n';
        return;
    }

    printBoxLine(response.usedFuzzyFallback ? "Suggestions (fuzzy match)" : "Suggestions", CYAN);

    for (std::size_t i = 0; i < response.suggestions.size(); ++i) {
        const Suggestion& suggestion = response.suggestions[i];
        std::string line = (i == 0 ? "⭐ " : "→ ") + suggestion.text + " " +
                           getSuggestionReason(suggestion, i == 0);
        printBoxLine(line, i == 0 ? GREEN : YELLOW);
    }

    if (response.usedFuzzyFallback && !response.closestMatch.empty()) {
        printBoxLine("Did you mean: " + response.closestMatch + " ?", CYAN);
    }

    printHorizontalBorder();
    std::ostringstream stream;
    stream << "Search completed in " << std::fixed << std::setprecision(3)
           << response.searchTimeMs << " ms";
    if (response.usedCache) {
        stream << " [cache hit]";
    }
    std::cout << CYAN << stream.str() << RESET << '\n';
}

void displayTrending(const std::vector<std::pair<std::string, int>>& trending) {
    printSearchHeader();
    printHorizontalBorder();
    printBoxLine("Top trending searches", CYAN);
    printHorizontalBorder();

    if (trending.empty()) {
        printBoxLine("No search trends available yet.", YELLOW);
    } else {
        for (std::size_t i = 0; i < trending.size(); ++i) {
            std::string line = (i == 0 ? "⭐ " : "→ ") + trending[i].first;
            printBoxLine(line, i == 0 ? GREEN : YELLOW);
        }
    }

    printHorizontalBorder();
}

void displayAnalytics(const AnalyticsSnapshot& snapshot) {
    printSearchHeader();
    printHorizontalBorder();
    printBoxLine("Analytics", CYAN);
    printHorizontalBorder();
    printBoxLine("Total searches: " + std::to_string(snapshot.totalQueries), WHITE);
    printBoxLine("Most searched word: " +
                     (snapshot.mostSearchedQuery.empty() ? std::string("N/A") : snapshot.mostSearchedQuery),
                 WHITE);
    printBoxLine("Unique words count: " + std::to_string(snapshot.uniqueWordsCount), WHITE);
    printHorizontalBorder();
    printBoxLine("Recent searches", CYAN);
    if (snapshot.recentHistory.empty()) {
        printBoxLine("No recent searches yet.", YELLOW);
    } else {
        for (const std::string& query : snapshot.recentHistory) {
            printBoxLine("• " + query, WHITE);
        }
    }
    printHorizontalBorder();
}

void runContinuousInsertMode(SearchEngine& engine) {
    clearScreen();
    printSearchHeader();
    printHorizontalBorder();
    printBoxLine("Continuous insert mode", CYAN);
    printBoxLine("Type phrases one per line", WHITE);
    printBoxLine("Type 'exit' to stop", WHITE);
    printHorizontalBorder();

    int insertedCount = 0;
    while (true) {
        std::string phrase = readLine("Insert> ");
        std::string normalized = SearchEngine::normalizeText(phrase);

        if (normalized == "exit") {
            break;
        }
        if (normalized.empty()) {
            continue;
        }

        if (engine.insertEntry(phrase)) {
            ++insertedCount;
            std::cout << GREEN << "Added: " << normalized << RESET << '\n';
        } else {
            std::cout << YELLOW << "Skipped invalid input." << RESET << '\n';
        }
    }

    printHorizontalBorder();
    printBoxLine("Total words inserted: " + std::to_string(insertedCount), CYAN);
    printHorizontalBorder();
}

void runGoogleLikeSearch(SearchEngine& engine) {
    clearScreen();
    AnalyticsSnapshot snapshot = engine.getAnalyticsSnapshot();
    printSearchHeader();
    printRecentSearches(snapshot);

    std::string fullQuery = readLine("Search: ");
    std::string normalizedQuery = SearchEngine::normalizeText(fullQuery);
    if (normalizedQuery.empty()) {
        printHorizontalBorder();
        printBoxLine("No results found", YELLOW);
        printBoxLine("Try another keyword", YELLOW);
        printHorizontalBorder();
        return;
    }

    for (std::size_t i = 1; i <= normalizedQuery.size(); ++i) {
        if (normalizedQuery[i - 1] == ' ') {
            continue;
        }

        clearScreen();
        printSearchHeader();
        std::string partialQuery = normalizedQuery.substr(0, i);
        printLoadingEffect();
        SearchResponse preview = engine.search(partialQuery, 5, false);
        displaySuggestionsForQuery(partialQuery, preview);
        Sleep(220);
    }

    clearScreen();
    printSearchHeader();
    printLoadingEffect();
    SearchResponse finalResponse = engine.search(normalizedQuery);
    displaySuggestionsForQuery(normalizedQuery, finalResponse);
}
}  // namespace

int main() {
    SearchEngine engine("data.txt");

    if (engine.loadData()) {
        std::cout << "Data loaded successfully from data.txt.\n";
    } else {
        std::cout << "data.txt not found or could not be opened. Starting with an empty dataset.\n";
    }

    while (true) {
        clearScreen();
        printMenu();
        int choice = readChoice();

        if (choice == 1) {
            runContinuousInsertMode(engine);
        } else if (choice == 2) {
            runGoogleLikeSearch(engine);
        } else if (choice == 3) {
            clearScreen();
            printSearchHeader();
            std::string phrase = readLine("Enter the suggestion to select: ");
            if (engine.selectSuggestion(phrase)) {
                printHorizontalBorder();
                printBoxLine("Suggestion selected successfully.", GREEN);
                printHorizontalBorder();
            } else {
                printHorizontalBorder();
                printBoxLine("Phrase not found.", YELLOW);
                printHorizontalBorder();
            }
        } else if (choice == 4) {
            clearScreen();
            displayTrending(engine.getTrendingSearches());
        } else if (choice == 5) {
            clearScreen();
            displayAnalytics(engine.getAnalyticsSnapshot());
        } else if (choice == 6) {
            if (engine.saveData()) {
                clearScreen();
                printSearchHeader();
                printHorizontalBorder();
                printBoxLine("Data saved to data.txt", GREEN);
                printHorizontalBorder();
            } else {
                clearScreen();
                printSearchHeader();
                printHorizontalBorder();
                printBoxLine("Failed to save data to data.txt", YELLOW);
                printHorizontalBorder();
            }
            break;
        } else {
            printHorizontalBorder();
            printBoxLine("Invalid choice. Please select from 1 to 6.", YELLOW);
            printHorizontalBorder();
        }

        std::cout << '\n' << WHITE << "Press Enter to continue..." << RESET;
        std::cin.get();
    }

    return 0;
}
