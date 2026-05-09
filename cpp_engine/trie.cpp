#include "trie.h"

#include <algorithm>

TrieNode::TrieNode() : isEndOfWord(false), frequency(0), maxSubtreeFrequency(0) {}

Trie::Trie() : root(std::make_unique<TrieNode>()) {}

void Trie::insert(const std::string& phrase, int count) {
    if (phrase.empty() || count <= 0) {
        return;
    }

    TrieNode* current = root.get();
    current->maxSubtreeFrequency = std::max(current->maxSubtreeFrequency, count);

    for (char ch : phrase) {
        int index = getIndex(ch);
        if (index == -1) {
            return;
        }

        if (!current->children[index]) {
            current->children[index] = std::make_unique<TrieNode>();
        }

        current = current->children[index].get();
        current->maxSubtreeFrequency = std::max(current->maxSubtreeFrequency, current->frequency + count);
    }

    current->isEndOfWord = true;
    current->frequency += count;
    current->maxSubtreeFrequency = std::max(current->maxSubtreeFrequency, current->frequency);
}

bool Trie::contains(const std::string& phrase) const {
    if (phrase.empty()) {
        return false;
    }

    const TrieNode* current = root.get();
    for (char ch : phrase) {
        int index = getIndex(ch);
        if (index == -1 || !current->children[index]) {
            return false;
        }
        current = current->children[index].get();
    }

    return current->isEndOfWord;
}

bool Trie::hasPrefix(const std::string& prefix) const {
    if (prefix.empty()) {
        return false;
    }

    const TrieNode* current = root.get();
    for (char ch : prefix) {
        int index = getIndex(ch);
        if (index == -1 || !current->children[index]) {
            return false;
        }
        current = current->children[index].get();
    }

    return true;
}

std::vector<std::pair<std::string, int>> Trie::searchPrefix(const std::string& prefix) const {
    std::vector<std::pair<std::string, int>> results;
    const TrieNode* current = root.get();

    for (char ch : prefix) {
        int index = getIndex(ch);
        if (index == -1 || !current->children[index]) {
            return results;
        }
        current = current->children[index].get();
    }

    std::string currentPhrase = prefix;
    collectWords(current, currentPhrase, results);
    return results;
}

int Trie::getIndex(char ch) {
    if (ch >= 'a' && ch <= 'z') {
        return ch - 'a';
    }
    if (ch == ' ') {
        return 26;
    }
    return -1;
}

char Trie::getCharacter(int index) {
    if (index >= 0 && index < 26) {
        return static_cast<char>('a' + index);
    }
    return ' ';
}

void Trie::collectWords(const TrieNode* node,
                        std::string& currentPhrase,
                        std::vector<std::pair<std::string, int>>& results) const {
    if (!node) {
        return;
    }

    if (node->isEndOfWord) {
        results.push_back({currentPhrase, node->frequency});
    }

    std::vector<std::pair<int, const TrieNode*>> orderedChildren;
    orderedChildren.reserve(27);

    for (int i = 0; i < 27; ++i) {
        if (node->children[i]) {
            orderedChildren.push_back({i, node->children[i].get()});
        }
    }

    std::sort(orderedChildren.begin(), orderedChildren.end(), [](const auto& left, const auto& right) {
        if (left.second->maxSubtreeFrequency != right.second->maxSubtreeFrequency) {
            return left.second->maxSubtreeFrequency > right.second->maxSubtreeFrequency;
        }
        return left.first < right.first;
    });

    for (const auto& entry : orderedChildren) {
        currentPhrase.push_back(getCharacter(entry.first));
        collectWords(entry.second, currentPhrase, results);
        currentPhrase.pop_back();
    }
}
