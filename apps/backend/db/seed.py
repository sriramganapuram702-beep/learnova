import json
import os
from pathlib import Path
from dotenv import load_dotenv
import psycopg

ROOT_DIR = Path(__file__).resolve().parents[3]
load_dotenv(ROOT_DIR / ".env.local")
load_dotenv(ROOT_DIR / ".env")

LANGUAGES = [
    (
        "python",
        "Python 3 (3.13)",
        109,
        "py",
        'def solve():\n    # Read input from stdin\n    print("Hello from Learnova Python!")\n\nif __name__ == "__main__":\n    solve()\n',
    ),
    (
        "c",
        "C (GCC 14.1)",
        103,
        "c",
        '#include <stdio.h>\n\nint main(void) {\n    printf("Hello from Learnova C!\\n");\n    return 0;\n}\n',
    ),
    (
        "cpp",
        "C++ (GCC 14.1)",
        105,
        "cpp",
        '#include <iostream>\nusing namespace std;\n\nint main() {\n    cout << "Hello from Learnova C++!" << endl;\n    return 0;\n}\n',
    ),
    (
        "java",
        "Java (JDK 17)",
        91,
        "java",
        'import java.util.*;\n\npublic class Main {\n    public static void main(String[] args) {\n        System.out.println("Hello from Learnova Java!");\n    }\n}\n',
    ),
]

ACHIEVEMENTS = [
    ("first_login", "Welcome Scholar", "Created your Learnova account and started your learning journey.", "onboarding", 25, "sparkles"),
    ("first_document", "Knowledge Collector", "Uploaded and indexed your first study document into RAG memory.", "documents", 50, "file-text"),
    ("five_documents", "Digital Library", "Processed 5 study documents with semantic embeddings.", "documents", 150, "library"),
    ("first_tutor_chat", "Curious Mind", "Asked your first question to the Learnova AI Tutor.", "tutor", 40, "bot"),
    ("first_quiz", "Quiz Challenger", "Completed your first AI-generated assessment.", "quizzes", 60, "check-circle"),
    ("quiz_master_90", "Precision Thinker", "Scored 90% or higher on an assessment.", "quizzes", 120, "target"),
    ("first_code_run", "Hello Compiler", "Executed your first program in the isolated Coding Lab sandbox.", "coding", 40, "terminal"),
    ("code_solver_5", "Algorithm Builder", "Solved 5 coding problems across all test cases.", "coding", 200, "code"),
    ("polyglot_coder", "Polyglot Programmer", "Executed programs in at least 2 different programming languages.", "coding", 150, "cpu"),
    ("flashcard_streak_10", "Memory Architect", "Reviewed 10 spaced-repetition flashcards.", "revision", 75, "layers"),
    ("exam_finisher", "Exam Ready", "Completed a full timed Mock Examination.", "exams", 150, "award"),
    ("streak_7", "7-Day Consistency", "Maintained a 7-day daily learning streak.", "streak", 250, "flame"),
]

# Curated Coding Problems spanning all 24 required categories and 5 difficulty tiers
CODING_PROBLEMS = [
    {
        "slug": "swap-and-sum-variables",
        "title": "Swap & Weighted Sum",
        "category": "Variables",
        "difficulty": "Beginner",
        "statement": "Read two integers `a` and `b`. Swap their values conceptually and print `(b * 2) + a`.",
        "input_format": "Two space-separated integers `a` and `b`.",
        "output_format": "A single integer representing `(b * 2) + a`.",
        "constraints": "-10^6 <= a, b <= 10^6",
        "sample_input": "3 7",
        "sample_output": "17",
        "explanation": "7 * 2 + 3 = 17.",
        "expected_complexity": "O(1) time, O(1) space",
        "tests": [("3 7", "17", False), ("0 0", "0", False), ("-4 10", "16", True), ("100 250", "600", True)],
    },
    {
        "slug": "temperature-precision-converter",
        "title": "Celsius to Fahrenheit Precision",
        "category": "Data types",
        "difficulty": "Beginner",
        "statement": "Given a floating-point temperature `C` in Celsius, convert it to Fahrenheit using `F = C * 9.0 / 5.0 + 32.0` and print it rounded to 2 decimal places.",
        "input_format": "A single floating-point number `C`.",
        "output_format": "Fahrenheit value formatted to exactly 2 decimal places.",
        "constraints": "-273.15 <= C <= 10000",
        "sample_input": "37.5",
        "sample_output": "99.50",
        "explanation": "37.5 * 1.8 + 32 = 99.50.",
        "expected_complexity": "O(1) time, O(1) space",
        "tests": [("37.5", "99.50", False), ("0", "32.00", False), ("-40", "-40.00", True), ("100", "212.00", True)],
    },
    {
        "slug": "bitwise-parity-and-power",
        "title": "Bitwise Power of Two Check",
        "category": "Operators",
        "difficulty": "Beginner",
        "statement": "Given a positive integer `n`, print `YES` if `n` is an exact power of 2 using bitwise operators, otherwise print `NO`.",
        "input_format": "A single integer `n`.",
        "output_format": "`YES` or `NO`.",
        "constraints": "1 <= n <= 10^9",
        "sample_input": "16",
        "sample_output": "YES",
        "explanation": "16 & 15 == 0, so 16 is a power of 2.",
        "expected_complexity": "O(1) time, O(1) space",
        "tests": [("16", "YES", False), ("18", "NO", False), ("1", "YES", True), ("1024", "YES", True), ("1023", "NO", True)],
    },
    {
        "slug": "leap-year-validator",
        "title": "Gregorian Leap Year Validator",
        "category": "Conditional statements",
        "difficulty": "Beginner",
        "statement": "Given a year `Y`, determine if it is a leap year. A year is a leap year if divisible by 400, OR divisible by 4 and not by 100. Print `LEAP` or `COMMON`.",
        "input_format": "Single integer `Y`.",
        "output_format": "`LEAP` or `COMMON`.",
        "constraints": "1 <= Y <= 9999",
        "sample_input": "2024",
        "sample_output": "LEAP",
        "explanation": "2024 is divisible by 4 and not 100.",
        "expected_complexity": "O(1) time, O(1) space",
        "tests": [("2024", "LEAP", False), ("1900", "COMMON", False), ("2000", "LEAP", True), ("2023", "COMMON", True)],
    },
    {
        "slug": "collatz-steps-counter",
        "title": "Collatz Sequence Step Count",
        "category": "Loops",
        "difficulty": "Beginner",
        "statement": "Starting from positive integer `n`, repeatedly apply: if `n` is even `n = n / 2`, else `n = 3 * n + 1`, until `n == 1`. Print total steps taken.",
        "input_format": "A single integer `n`.",
        "output_format": "Number of steps to reach 1.",
        "constraints": "1 <= n <= 10^5",
        "sample_input": "6",
        "sample_output": "8",
        "explanation": "6 -> 3 -> 10 -> 5 -> 16 -> 8 -> 4 -> 2 -> 1 (8 steps).",
        "expected_complexity": "O(steps) time, O(1) space",
        "tests": [("6", "8", False), ("1", "0", False), ("27", "111", True), ("12", "9", True)],
    },
    {
        "slug": "gcd-and-lcm-pair",
        "title": "GCD and LCM Calculator",
        "category": "Functions",
        "difficulty": "Easy",
        "statement": "Write helper functions for GCD (Euclidean algorithm) and LCM. Given two integers `a` and `b`, print `GCD LCM` on one line.",
        "input_format": "Two positive integers `a` and `b`.",
        "output_format": "Two space-separated integers: `gcd lcm`.",
        "constraints": "1 <= a, b <= 10^7",
        "sample_input": "12 18",
        "sample_output": "6 36",
        "explanation": "GCD(12, 18) = 6 and LCM(12, 18) = 36.",
        "expected_complexity": "O(log(min(a,b))) time, O(1) space",
        "tests": [("12 18", "6 36", False), ("7 13", "1 91", False), ("100 25", "25 100", True), ("48 180", "12 720", True)],
    },
    {
        "slug": "fast-modular-exponentiation",
        "title": "Recursive Modular Power",
        "category": "Recursion",
        "difficulty": "Medium",
        "statement": "Compute `(base ^ exp) mod 1000000007` using recursive divide-and-conquer exponentiation.",
        "input_format": "Two space-separated integers `base` and `exp`.",
        "output_format": "Single integer result modulo 1000000007.",
        "constraints": "0 <= base <= 10^9, 0 <= exp <= 10^9",
        "sample_input": "2 10",
        "sample_output": "1024",
        "explanation": "2^10 = 1024.",
        "expected_complexity": "O(log exp) time, O(log exp) recursion stack",
        "tests": [("2 10", "1024", False), ("3 0", "1", False), ("2 30", "73741817", True), ("5 123456", "948359072", True)],
    },
    {
        "slug": "array-kadane-max-subarray",
        "title": "Maximum Subarray Sum (Kadane)",
        "category": "Arrays",
        "difficulty": "Medium",
        "statement": "Given `n` integers in an array, find the contiguous subarray (containing at least one number) which has the largest sum and print that sum.",
        "input_format": "First line `n`. Second line `n` space-separated integers.",
        "output_format": "Maximum subarray sum.",
        "constraints": "1 <= n <= 10^5, -10^4 <= a[i] <= 10^4",
        "sample_input": "9\n-2 1 -3 4 -1 2 1 -5 4",
        "sample_output": "6",
        "explanation": "Subarray [4, -1, 2, 1] has sum 6.",
        "expected_complexity": "O(n) time, O(1) space",
        "tests": [("9\n-2 1 -3 4 -1 2 1 -5 4", "6", False), ("3\n-5 -2 -9", "-2", False), ("5\n1 2 3 4 5", "15", True), ("4\n-1 5 -2 6", "9", True)],
    },
    {
        "slug": "remove-duplicates-preserve-order",
        "title": "Deduplicate List Preserving Order",
        "category": "Lists",
        "difficulty": "Easy",
        "statement": "Given `n` integers, print the unique elements in the exact order of their first appearance.",
        "input_format": "First line `n`. Second line `n` integers.",
        "output_format": "Space-separated unique integers.",
        "constraints": "1 <= n <= 10^5",
        "sample_input": "7\n4 2 4 5 2 3 1",
        "sample_output": "4 2 5 3 1",
        "explanation": "Each element appears once in original first-seen order.",
        "expected_complexity": "O(n) average time, O(n) space",
        "tests": [("7\n4 2 4 5 2 3 1", "4 2 5 3 1", False), ("4\n9 9 9 9", "9", False), ("5\n1 2 3 4 5", "1 2 3 4 5", True)],
    },
    {
        "slug": "anagram-frequency-check",
        "title": "Case-Insensitive Anagram Detector",
        "category": "Strings",
        "difficulty": "Easy",
        "statement": "Given two strings on separate lines (lowercase/uppercase letters only, no spaces), determine whether they are anagrams ignoring case. Print `YES` or `NO`.",
        "input_format": "Line 1: string `s`. Line 2: string `t`.",
        "output_format": "`YES` or `NO`.",
        "constraints": "1 <= |s|, |t| <= 10^5",
        "sample_input": "Listen\nSilent",
        "sample_output": "YES",
        "explanation": "Both have identical letter frequencies ignoring case.",
        "expected_complexity": "O(n) time, O(1) alphabet space",
        "tests": [("Listen\nSilent", "YES", False), ("Hello\nWorld", "NO", False), ("Triangle\nIntegral", "YES", True), ("aaab\naabb", "NO", True)],
    },
    {
        "slug": "matrix-spiral-traversal",
        "title": "Spiral Matrix Traversal",
        "category": "Matrices",
        "difficulty": "Medium",
        "statement": "Given an `R x C` integer matrix, print all elements in clockwise spiral order separated by spaces.",
        "input_format": "First line `R C`. Next `R` lines each contain `C` integers.",
        "output_format": "Space-separated elements in spiral order.",
        "constraints": "1 <= R, C <= 100",
        "sample_input": "3 3\n1 2 3\n4 5 6\n7 8 9",
        "sample_output": "1 2 3 6 9 8 7 4 5",
        "explanation": "Traverse outer ring clockwise then inner element 5.",
        "expected_complexity": "O(R*C) time, O(1) extra space",
        "tests": [("3 3\n1 2 3\n4 5 6\n7 8 9", "1 2 3 6 9 8 7 4 5", False), ("2 4\n1 2 3 4\n5 6 7 8", "1 2 3 4 8 7 6 5", True), ("1 3\n10 20 30", "10 20 30", True)],
    },
    {
        "slug": "binary-search-first-occurrence",
        "title": "Lower Bound Binary Search",
        "category": "Searching",
        "difficulty": "Easy",
        "statement": "Given a sorted array of `n` integers and a target `x`, print the 0-based index of the first occurrence of `x`, or `-1` if not found.",
        "input_format": "Line 1: `n x`. Line 2: `n` sorted integers.",
        "output_format": "0-based index or `-1`.",
        "constraints": "1 <= n <= 10^5",
        "sample_input": "6 4\n1 2 4 4 4 9",
        "sample_output": "2",
        "explanation": "First occurrence of 4 is at index 2.",
        "expected_complexity": "O(log n) time, O(1) space",
        "tests": [("6 4\n1 2 4 4 4 9", "2", False), ("5 7\n1 3 5 8 10", "-1", False), ("4 1\n1 1 1 1", "0", True), ("5 10\n2 4 6 8 10", "4", True)],
    },
    {
        "slug": "merge-intervals-sorting",
        "title": "Merge Overlapping Intervals",
        "category": "Sorting",
        "difficulty": "Medium",
        "statement": "Given `n` intervals `[start, end]`, sort and merge all overlapping intervals. Print each merged interval `start end` on a new line.",
        "input_format": "Line 1: `n`. Next `n` lines: `start end`.",
        "output_format": "Merged intervals sorted by start, one per line.",
        "constraints": "1 <= n <= 10^4",
        "sample_input": "4\n1 3\n2 6\n8 10\n15 18",
        "sample_output": "1 6\n8 10\n15 18",
        "explanation": "[1,3] and [2,6] overlap and merge into [1,6].",
        "expected_complexity": "O(n log n) time, O(n) space",
        "tests": [("4\n1 3\n2 6\n8 10\n15 18", "1 6\n8 10\n15 18", False), ("2\n1 4\n4 5", "1 5", True), ("3\n6 8\n1 9\n2 4", "1 9", True)],
    },
    {
        "slug": "two-sum-indices-hashing",
        "title": "Two Sum Pair Indices",
        "category": "Hashing",
        "difficulty": "Easy",
        "statement": "Given `n` integers and a `target`, find two distinct indices `i < j` such that `a[i] + a[j] == target` and print `i j`. Guaranteed one valid pair.",
        "input_format": "Line 1: `n target`. Line 2: `n` integers.",
        "output_format": "Two 0-based indices `i j`.",
        "constraints": "2 <= n <= 10^5",
        "sample_input": "4 9\n2 7 11 15",
        "sample_output": "0 1",
        "explanation": "a[0] + a[1] = 2 + 7 = 9.",
        "expected_complexity": "O(n) time, O(n) space",
        "tests": [("4 9\n2 7 11 15", "0 1", False), ("3 6\n3 2 4", "1 2", False), ("4 10\n5 1 9 5", "0 3", True)],
    },
    {
        "slug": "valid-balanced-parentheses",
        "title": "Balanced Brackets Validator",
        "category": "Stack",
        "difficulty": "Easy",
        "statement": "Given a string containing `()[]{}`, determine if the brackets are validly nested and balanced. Print `VALID` or `INVALID`.",
        "input_format": "Single string of brackets.",
        "output_format": "`VALID` or `INVALID`.",
        "constraints": "1 <= len <= 10^5",
        "sample_input": "{[()]}",
        "sample_output": "VALID",
        "explanation": "Every opening bracket closes in correct LIFO order.",
        "expected_complexity": "O(n) time, O(n) space",
        "tests": [("{[()]}", "VALID", False), ("([)]", "INVALID", False), ("((()))[]{}", "VALID", True), ("(((", "INVALID", True)],
    },
    {
        "slug": "sliding-window-max-queue",
        "title": "Sliding Window Maximum",
        "category": "Queue",
        "difficulty": "Hard",
        "statement": "Given an array of `n` integers and window size `k`, use a monotonic deque/queue to output the maximum value in each contiguous window of size `k`.",
        "input_format": "Line 1: `n k`. Line 2: `n` integers.",
        "output_format": "Space-separated window maximums.",
        "constraints": "1 <= k <= n <= 10^5",
        "sample_input": "8 3\n1 3 -1 -3 5 3 6 7",
        "sample_output": "3 3 5 5 6 7",
        "explanation": "Window maximums of size 3.",
        "expected_complexity": "O(n) time, O(k) space",
        "tests": [("8 3\n1 3 -1 -3 5 3 6 7", "3 3 5 5 6 7", False), ("3 1\n4 2 9", "4 2 9", True), ("5 5\n2 8 1 4 3", "8", True)],
    },
    {
        "slug": "reverse-linked-list-k-group",
        "title": "Reverse Singly Linked List in Pairs",
        "category": "Linked lists",
        "difficulty": "Medium",
        "statement": "Build a singly linked list from `n` integers, swap/reverse every adjacent pair of nodes (1->2->3->4->5 becomes 2->1->4->3->5), and print the resulting list.",
        "input_format": "Line 1: `n`. Line 2: `n` space-separated integers.",
        "output_format": "Space-separated integers after pairwise reversal.",
        "constraints": "1 <= n <= 10^4",
        "sample_input": "5\n1 2 3 4 5",
        "sample_output": "2 1 4 3 5",
        "explanation": "(1,2) -> (2,1), (3,4) -> (4,3), 5 stays.",
        "expected_complexity": "O(n) time, O(1) extra space",
        "tests": [("5\n1 2 3 4 5", "2 1 4 3 5", False), ("4\n10 20 30 40", "20 10 40 30", True), ("1\n7", "7", True)],
    },
    {
        "slug": "bst-level-order-traversal",
        "title": "Binary Search Tree Level-Order",
        "category": "Trees",
        "difficulty": "Medium",
        "statement": "Insert `n` integers sequentially into a Binary Search Tree (BST), then print the BFS level-order traversal.",
        "input_format": "Line 1: `n`. Line 2: `n` distinct integers.",
        "output_format": "Space-separated level-order values.",
        "constraints": "1 <= n <= 1000",
        "sample_input": "7\n4 2 6 1 3 5 7",
        "sample_output": "4 2 6 1 3 5 7",
        "explanation": "Root 4, level 1: 2 6, level 2: 1 3 5 7.",
        "expected_complexity": "O(n log n) avg build, O(n) BFS",
        "tests": [("7\n4 2 6 1 3 5 7", "4 2 6 1 3 5 7", False), ("5\n10 5 15 2 8", "10 5 15 2 8", True), ("4\n1 2 3 4", "1 2 3 4", True)],
    },
    {
        "slug": "shortest-path-unweighted-bfs",
        "title": "Shortest Path in Unweighted Graph",
        "category": "Graphs",
        "difficulty": "Medium",
        "statement": "Given `V` vertices (0 to V-1), `E` undirected edges, a source `S` and target `T`, find the minimum number of edges from `S` to `T` using BFS. Print `-1` if unreachable.",
        "input_format": "Line 1: `V E S T`. Next `E` lines: `u v`.",
        "output_format": "Shortest edge distance or `-1`.",
        "constraints": "1 <= V <= 10^4, 0 <= E <= 5*10^4",
        "sample_input": "5 5 0 4\n0 1\n1 2\n0 3\n3 4\n2 4",
        "sample_output": "2",
        "explanation": "0 -> 3 -> 4 has length 2.",
        "expected_complexity": "O(V + E) time, O(V + E) space",
        "tests": [("5 5 0 4\n0 1\n1 2\n0 3\n3 4\n2 4", "2", False), ("4 2 0 3\n0 1\n1 2", "-1", False), ("3 2 0 0\n0 1\n1 2", "0", True)],
    },
    {
        "slug": "coin-change-min-coins",
        "title": "Minimum Coin Change (DP)",
        "category": "Dynamic programming",
        "difficulty": "Medium",
        "statement": "Given `n` coin denominations and a target `amount`, find the minimum number of coins required to make `amount`. Print `-1` if impossible.",
        "input_format": "Line 1: `n amount`. Line 2: `n` coin values.",
        "output_format": "Minimum coin count or `-1`.",
        "constraints": "1 <= n <= 20, 0 <= amount <= 10000",
        "sample_input": "3 11\n1 2 5",
        "sample_output": "3",
        "explanation": "5 + 5 + 1 = 11 uses 3 coins.",
        "expected_complexity": "O(n * amount) time, O(amount) space",
        "tests": [("3 11\n1 2 5", "3", False), ("1 3\n2", "-1", False), ("3 0\n1 2 5", "0", True), ("4 27\n1 5 10 25", "3", True)],
    },
    {
        "slug": "oop-bank-account-ledger",
        "title": "Bank Account Class Simulation",
        "category": "Object-oriented programming",
        "difficulty": "Easy",
        "statement": "Design a `BankAccount` class initialized with balance `B`, supporting `DEPOSIT X` and `WITHDRAW X` (ignore withdrawal if `X > balance`). After `q` operations, print the final balance.",
        "input_format": "Line 1: `B q`. Next `q` lines: `DEPOSIT X` or `WITHDRAW X`.",
        "output_format": "Final integer balance.",
        "constraints": "0 <= B, X <= 10^6, 1 <= q <= 1000",
        "sample_input": "100 3\nDEPOSIT 50\nWITHDRAW 200\nWITHDRAW 40",
        "sample_output": "110",
        "explanation": "100 + 50 = 150; 200 rejected; 150 - 40 = 110.",
        "expected_complexity": "O(q) time, O(1) space",
        "tests": [("100 3\nDEPOSIT 50\nWITHDRAW 200\nWITHDRAW 40", "110", False), ("0 2\nWITHDRAW 10\nDEPOSIT 25", "25", True)],
    },
    {
        "slug": "csv-record-parser-file-handling",
        "title": "Structured Record Parser (File Stream)",
        "category": "File handling",
        "difficulty": "Easy",
        "statement": "Simulate reading `n` CSV lines of `name,score` from standard input stream (or temp file) and print the student name with the highest score.",
        "input_format": "Line 1: `n`. Next `n` lines: `name,score`.",
        "output_format": "Name of highest scoring student.",
        "constraints": "1 <= n <= 1000, scores are distinct integers",
        "sample_input": "3\nAsha,88\nRavi,95\nMaya,91",
        "sample_output": "Ravi",
        "explanation": "Ravi has the top score 95.",
        "expected_complexity": "O(n) time, O(1) space",
        "tests": [("3\nAsha,88\nRavi,95\nMaya,91", "Ravi", False), ("2\nLiam,72\nNoah,81", "Noah", True)],
    },
    {
        "slug": "in-memory-sql-groupby-aggregate",
        "title": "Relational Group-By Sum Query",
        "category": "Database programming",
        "difficulty": "Medium",
        "statement": "Simulate a SQL `SELECT dept, SUM(salary) FROM employees GROUP BY dept ORDER BY dept ASC` query on `n` rows of `dept salary`.",
        "input_format": "Line 1: `n`. Next `n` lines: `dept salary`.",
        "output_format": "Sorted `dept total_salary` lines.",
        "constraints": "1 <= n <= 1000",
        "sample_input": "4\nEng 100\nSales 80\nEng 120\nHR 70",
        "sample_output": "Eng 220\nHR 70\nSales 80",
        "explanation": "Grouped by department and sorted alphabetically.",
        "expected_complexity": "O(n log k) time, O(k) space",
        "tests": [("4\nEng 100\nSales 80\nEng 120\nHR 70", "Eng 220\nHR 70\nSales 80", False), ("2\nAI 300\nAI 200", "AI 500", True)],
    },
    {
        "slug": "dijkstra-weighted-shortest-path",
        "title": "Dijkstra Weighted Shortest Path",
        "category": "Data structures and algorithms",
        "difficulty": "Hard",
        "statement": "Given a weighted directed graph with `V` nodes (`0..V-1`), `E` edges `(u, v, w)`, find shortest path distances from node `0` to all nodes using Dijkstra's algorithm (`INF` if unreachable).",
        "input_format": "Line 1: `V E`. Next `E` lines: `u v w`.",
        "output_format": "Space-separated distances from 0 to `0..V-1`.",
        "constraints": "1 <= V <= 5000, 0 <= w <= 10^5",
        "sample_input": "4 5\n0 1 4\n0 2 1\n2 1 2\n1 3 1\n2 3 5",
        "sample_output": "0 3 1 4",
        "explanation": "0->2=1, 0->2->1=3, 0->2->1->3=4.",
        "expected_complexity": "O((V + E) log V) time",
        "tests": [("4 5\n0 1 4\n0 2 1\n2 1 2\n1 3 1\n2 3 5", "0 3 1 4", False), ("3 1\n0 1 10", "0 10 INF", True)],
    },
    {
        "slug": "longest-increasing-subsequence-nlogn",
        "title": "Longest Increasing Subsequence (LIS)",
        "category": "Dynamic programming",
        "difficulty": "Advanced",
        "statement": "Given `n` integers, compute the length of the strictly Longest Increasing Subsequence in `O(n log n)` time using patience sorting / binary search.",
        "input_format": "Line 1: `n`. Line 2: `n` integers.",
        "output_format": "Length of LIS.",
        "constraints": "1 <= n <= 10^5",
        "sample_input": "8\n10 9 2 5 3 7 101 18",
        "sample_output": "4",
        "explanation": "[2, 3, 7, 101] has length 4.",
        "expected_complexity": "O(n log n) time, O(n) space",
        "tests": [("8\n10 9 2 5 3 7 101 18", "4", False), ("6\n0 1 0 3 2 3", "4", True), ("5\n5 4 3 2 1", "1", True)],
    },
    {
        "slug": "lru-cache-operations",
        "title": "LRU Cache Design",
        "category": "Data structures and algorithms",
        "difficulty": "Advanced",
        "statement": "Implement an LRU Cache of capacity `C`. Process `q` commands: `PUT k v` or `GET k` (print value or `-1` on miss). Output each `GET` result on a new line.",
        "input_format": "Line 1: `C q`. Next `q` lines: `PUT k v` or `GET k`.",
        "output_format": "One line per `GET` command.",
        "constraints": "1 <= C <= 1000, 1 <= q <= 5000",
        "sample_input": "2 6\nPUT 1 10\nPUT 2 20\nGET 1\nPUT 3 30\nGET 2\nGET 3",
        "sample_output": "10\n-1\n30",
        "explanation": "GET 1 marks key 1 recent; PUT 3 evicts key 2.",
        "expected_complexity": "O(1) per GET/PUT",
        "tests": [("2 6\nPUT 1 10\nPUT 2 20\nGET 1\nPUT 3 30\nGET 2\nGET 3", "10\n-1\n30", False), ("1 4\nPUT 1 5\nPUT 2 6\nGET 1\nGET 2", "-1\n6", True)],
    },
]

def seed() -> None:
    url = os.getenv("DATABASE_URL_UNPOOLED") or os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not configured.")
    with psycopg.connect(url) as conn:
        with conn.cursor() as cur:
            # Roles
            roles = [
                ("student", "Learner with access to study tools, AI tutor, coding lab, exams, and analytics"),
                ("teacher", "Educator who creates courses, assignments, exams, and reviews student performance"),
                ("admin", "Platform administrator with user, moderation, usage, and system health controls"),
            ]
            for name, desc in roles:
                cur.execute(
                    "INSERT INTO roles (name, description) VALUES (%s, %s) ON CONFLICT (name) DO UPDATE SET description = EXCLUDED.description",
                    (name, desc),
                )

            # Coding languages
            for slug, name, jid, ext, template in LANGUAGES:
                cur.execute(
                    """
                    INSERT INTO coding_languages (slug, name, judge0_language_id, file_extension, starter_template)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (slug) DO UPDATE SET
                        name = EXCLUDED.name,
                        judge0_language_id = EXCLUDED.judge0_language_id,
                        file_extension = EXCLUDED.file_extension,
                        starter_template = EXCLUDED.starter_template
                    """,
                    (slug, name, jid, ext, template),
                )

            # Achievements
            for code, title, desc, cat, xp, icon in ACHIEVEMENTS:
                cur.execute(
                    """
                    INSERT INTO achievements (code, title, description, category, xp_reward, icon)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (code) DO UPDATE SET
                        title = EXCLUDED.title,
                        description = EXCLUDED.description,
                        xp_reward = EXCLUDED.xp_reward
                    """,
                    (code, title, desc, cat, xp, icon),
                )

            # Coding Problems + Test cases
            for prob in CODING_PROBLEMS:
                starter = {
                    "python": f"# {prob['title']}\nimport sys\n\ndef solve():\n    data = sys.stdin.read().strip()\n    # Write your solution here\n    pass\n\nif __name__ == '__main__':\n    solve()\n",
                    "c": f"// {prob['title']}\n#include <stdio.h>\n\nint main(void) {{\n    // Write your solution here\n    return 0;\n}}\n",
                    "cpp": f"// {prob['title']}\n#include <bits/stdc++.h>\nusing namespace std;\n\nint main() {{\n    ios::sync_with_stdio(false);\n    cin.tie(nullptr);\n    // Write your solution here\n    return 0;\n}}\n",
                    "java": f"// {prob['title']}\nimport java.util.*;\n\npublic class Main {{\n    public static void main(String[] args) {{\n        Scanner sc = new Scanner(System.in);\n        // Write your solution here\n    }}\n}}\n",
                }
                cur.execute(
                    """
                    INSERT INTO coding_problems
                        (slug, title, category, difficulty, statement, input_format, output_format, constraints, sample_input, sample_output, explanation, expected_complexity, starter_code)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                    ON CONFLICT (slug) DO UPDATE SET
                        title = EXCLUDED.title,
                        category = EXCLUDED.category,
                        difficulty = EXCLUDED.difficulty,
                        statement = EXCLUDED.statement,
                        input_format = EXCLUDED.input_format,
                        output_format = EXCLUDED.output_format,
                        constraints = EXCLUDED.constraints,
                        sample_input = EXCLUDED.sample_input,
                        sample_output = EXCLUDED.sample_output,
                        explanation = EXCLUDED.explanation,
                        expected_complexity = EXCLUDED.expected_complexity,
                        starter_code = EXCLUDED.starter_code
                    RETURNING id
                    """,
                    (
                        prob["slug"],
                        prob["title"],
                        prob["category"],
                        prob["difficulty"],
                        prob["statement"],
                        prob["input_format"],
                        prob["output_format"],
                        prob["constraints"],
                        prob["sample_input"],
                        prob["sample_output"],
                        prob["explanation"],
                        prob["expected_complexity"],
                        json.dumps(starter),
                    ),
                )
                prob_id = cur.fetchone()[0]
                cur.execute("DELETE FROM coding_test_cases WHERE problem_id = %s", (prob_id,))
                for idx, (inp, exp_out, hidden) in enumerate(prob["tests"]):
                    cur.execute(
                        """
                        INSERT INTO coding_test_cases (problem_id, input_data, expected_output, is_hidden, order_index)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (prob_id, inp, exp_out, hidden, idx),
                    )

            # Platform Config
            cur.execute(
                """
                INSERT INTO platform_config (key, value)
                VALUES ('plans', %s::jsonb)
                ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value
                """,
                (
                    json.dumps(
                        {
                            "free": {"docs_limit": 15, "ai_daily_limit": 50, "compiler_daily_limit": 40},
                            "premium": {"docs_limit": 500, "ai_daily_limit": 1000, "compiler_daily_limit": 500},
                            "admin": {"docs_limit": 99999, "ai_daily_limit": 99999, "compiler_daily_limit": 99999},
                        }
                    ),
                ),
            )
            # Optional Admin Seed (only when ADMIN_SEED_EMAIL and ADMIN_SEED_PASSWORD are set)
            admin_email = (os.getenv("ADMIN_SEED_EMAIL") or "").strip().lower()
            admin_pwd = os.getenv("ADMIN_SEED_PASSWORD") or ""
            if admin_email and len(admin_pwd) >= 8:
                import bcrypt
                pwd_hash = bcrypt.hashpw(admin_pwd.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")
                cur.execute(
                    """
                    INSERT INTO users (email, password_hash, full_name, role, is_email_verified, onboarding_completed, plan_tier)
                    VALUES (%s, %s, 'Learnova Admin', 'admin', TRUE, TRUE, 'admin')
                    ON CONFLICT (email) DO NOTHING
                    RETURNING id
                    """,
                    (admin_email, pwd_hash),
                )
                adm = cur.fetchone()
                if adm:
                    cur.execute("INSERT INTO user_profiles (user_id) VALUES (%s) ON CONFLICT DO NOTHING", (adm[0],))
                    cur.execute("INSERT INTO subscriptions (user_id, plan_tier, docs_limit, ai_daily_limit, compiler_daily_limit) VALUES (%s, 'admin', 99999, 99999, 99999) ON CONFLICT DO NOTHING", (adm[0],))
        conn.commit()
    print(f"Seeded {len(CODING_PROBLEMS)} coding problems, {len(ACHIEVEMENTS)} achievements, and {len(LANGUAGES)} languages.")


if __name__ == "__main__":
    seed()
