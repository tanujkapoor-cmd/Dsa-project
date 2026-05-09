#include "search_engine.h"

#include <iostream>

int main() {
    SearchEngine engine("../data.txt");

    if (!engine.loadData()) {
        std::cout << "Could not load sample data.\n";
    }

    SearchResponse response = engine.search("ap");
    std::cout << "Suggestions for 'ap':\n";
    for (const Suggestion& suggestion : response.suggestions) {
        std::cout << "- " << suggestion.text << " (score " << suggestion.score << ")\n";
    }

    return 0;
}
