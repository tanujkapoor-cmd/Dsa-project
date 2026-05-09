cmake_minimum_required(VERSION 3.16)
project(trie_search_engine)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_executable(trie_search_demo
    main.cpp
    trie.cpp
    search_engine.cpp
)
