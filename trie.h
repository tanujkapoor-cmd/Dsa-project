#ifndef TRIE_H
#define TRIE_H

#include <array>
#include <memory>
#include <string>
#include <utility>
#include <vector>

class TrieNode {
public:
    std::array<std::unique_ptr<TrieNode>, 27> children;
    bool isEndOfWord;
    int frequency;
    int maxSubtreeFrequency;

    TrieNode();
};

class Trie {
public:
    Trie();

    void insert(const std::string& phrase, int count = 1);
    bool contains(const std::string& phrase) const;
    bool hasPrefix(const std::string& prefix) const;
    std::vector<std::pair<std::string, int>> searchPrefix(const std::string& prefix) const;

private:
    std::unique_ptr<TrieNode> root;

    static int getIndex(char ch);
    static char getCharacter(int index);
    void collectWords(const TrieNode* node,
                      std::string& currentPhrase,
                      std::vector<std::pair<std::string, int>>& results) const;
};

#endif
