"""Curated interview question bank used by the Interview Preparation Agent.

Questions are role/category-tagged with sample answers.  When an LLM is
configured, the agent can additionally generate role-specific questions;
otherwise this bank (clearly a fixed dataset) is used.
"""
from __future__ import annotations

import random

QUESTION_BANK: list[dict] = [
    # --- Programming concepts ---
    {"question": "What is the difference between a list and a tuple in Python?",
     "category": "technical", "difficulty": "easy",
     "sample_answer": "Lists are mutable and defined with square brackets; tuples are immutable and defined with parentheses. Tuples can be used as dict keys (if containing only hashables) and are slightly faster to create."},
    {"question": "Explain the difference between concurrency and parallelism.",
     "category": "technical", "difficulty": "medium",
     "sample_answer": "Concurrency is dealing with many things at once (structure), while parallelism is doing many things at once (simultaneous execution on multiple cores)."},
    {"question": "What is a closure in programming?",
     "category": "technical", "difficulty": "medium",
     "sample_answer": "A closure is a function that remembers variables from its enclosing scope even after that scope has exited, enabling patterns like callbacks and data privacy."},
    {"question": "What is the time complexity of binary search and why?",
     "category": "technical", "difficulty": "easy",
     "sample_answer": "O(log n) because each step halves the search space of a sorted array."},
    {"question": "Explain object-oriented programming's four main pillars.",
     "category": "technical", "difficulty": "easy",
     "sample_answer": "Encapsulation (bundling data with methods), inheritance (reusing parent class behavior), polymorphism (same interface, different implementations), and abstraction (hiding complex internals behind simple interfaces)."},
    # --- Databases ---
    {"question": "What is database normalization and why is it used?",
     "category": "database", "difficulty": "medium",
     "sample_answer": "Normalization organizes tables to reduce redundancy and dependency, typically through 1NF (atomic values), 2NF (no partial keys dependency) and 3NF (no transitive dependency)."},
    {"question": "What is the difference between INNER JOIN and LEFT JOIN?",
     "category": "database", "difficulty": "easy",
     "sample_answer": "INNER JOIN returns only rows with matches in both tables; LEFT JOIN returns all rows from the left table plus matched rows from the right, with NULLs where no match exists."},
    {"question": "What is an index in a database and what are its trade-offs?",
     "category": "database", "difficulty": "medium",
     "sample_answer": "An index is a data structure (often a B-tree) that speeds up reads on a column, at the cost of extra storage and slower writes because indexes must be maintained."},
    {"question": "What are ACID properties?",
     "category": "database", "difficulty": "medium",
     "sample_answer": "Atomicity (all-or-nothing transactions), Consistency (valid state transitions), Isolation (concurrent transactions don't interfere), Durability (committed data survives crashes)."},
    # --- OS / Networks / CS fundamentals ---
    {"question": "What is the difference between a process and a thread?",
     "category": "fundamentals", "difficulty": "easy",
     "sample_answer": "A process has its own memory space; threads within a process share memory. Context switching between threads is cheaper than between processes."},
    {"question": "Explain how HTTP works and the difference between GET and POST.",
     "category": "fundamentals", "difficulty": "easy",
     "sample_answer": "HTTP is a request-response protocol. GET retrieves data and parameters go in the URL; POST submits data, typically in the request body, and is not considered safe/idempotent."},
    {"question": "What is deadlocking and how can it be prevented?",
     "category": "fundamentals", "difficulty": "hard",
     "sample_answer": "Deadlock happens when two or more processes wait on each other's resources forever. Prevention includes lock ordering, timeouts, and deadlock detection with rollback."},
    {"question": "What is caching and name one caching strategy.",
     "category": "fundamentals", "difficulty": "medium",
     "sample_answer": "Caching stores frequently accessed data in fast storage to reduce latency. Strategies include LRU (evict least recently used), TTL-based expiry, and write-through/write-back."},
    # --- HR ---
    {"question": "Tell me about yourself.",
     "category": "hr", "difficulty": "easy",
     "sample_answer": "A 60-90 second structured answer: present (what you do/study), past (relevant experience/projects), future (why this role)."},
    {"question": "Why do you want to work here?",
     "category": "hr", "difficulty": "easy",
     "sample_answer": "Connect the company's mission/products to your skills and career goals with specific, researched details."},
    {"question": "Describe a challenge you faced and how you overcame it.",
     "category": "hr", "difficulty": "medium",
     "sample_answer": "Use the STAR method (Situation, Task, Action, Result) with a concrete example and measurable outcome."},
    {"question": "Where do you see yourself in five years?",
     "category": "hr", "difficulty": "easy",
     "sample_answer": "Show ambition aligned with growth within the role, e.g. deepening expertise and taking on mentorship or ownership."},
    # --- Machine learning (for data/AI roles) ---
    {"question": "What is the bias-variance tradeoff?",
     "category": "technical", "difficulty": "hard",
     "sample_answer": "High bias models underfit (wrong assumptions); high variance models overfit (noise). The goal is total error minimization, usually by regularization or more/better data."},
    {"question": "Explain TF-IDF and where it is used.",
     "category": "technical", "difficulty": "medium",
     "sample_answer": "TF-IDF weights a term by its frequency in a document multiplied by the inverse document frequency across the corpus; used for search ranking and text similarity like cosine-similarity matching."},
    {"question": "How do you handle an imbalanced classification dataset?",
     "category": "technical", "difficulty": "hard",
     "sample_answer": "Resampling (SMOTE/undersampling), class weights, appropriate metrics (precision/recall/F1, PR-AUC instead of accuracy), and threshold tuning."},
]

ROLE_CATEGORY_HINTS = {
    "data": ["technical", "database", "fundamentals", "hr"],
    "backend": ["technical", "database", "fundamentals", "hr"],
    "frontend": ["technical", "fundamentals", "hr"],
}

# --- Multiple-choice questions (options + correct index) -------------------
MCQ_BANK: list[dict] = [
    {"question": "Which data structure follows the First-In-First-Out (FIFO) principle?",
     "options": ["Stack", "Queue", "Binary Tree", "Hash Map"], "answer_index": 1,
     "category": "fundamentals",
     "explanation": "Queues process elements in the order they were added (FIFO); stacks are LIFO."},
    {"question": "What is the time complexity of looking up a key in a hash map (average case)?",
     "options": ["O(n)", "O(log n)", "O(1)", "O(n log n)"], "answer_index": 2,
     "category": "fundamentals",
     "explanation": "Hash maps use a hash function to locate buckets directly, giving average O(1) lookup."},
    {"question": "Which SQL clause is used to filter groups returned by GROUP BY?",
     "options": ["WHERE", "HAVING", "ORDER BY", "LIMIT"], "answer_index": 1,
     "category": "database",
     "explanation": "WHERE filters rows before grouping; HAVING filters groups after aggregation."},
    {"question": "In REST, which HTTP method should be idempotent and used to update a resource completely?",
     "options": ["POST", "PUT", "PATCH semantics aside: GET", "HEAD"], "answer_index": 1,
     "category": "fundamentals",
     "explanation": "PUT is idempotent: repeating the same request yields the same server state."},
    {"question": "Which Python object is immutable and can be used as a dictionary key?",
     "options": ["list", "dict", "tuple", "set"], "answer_index": 2,
     "category": "technical",
     "explanation": "Tuples are immutable and hashable (when containing hashables), so they can be dict keys."},
    {"question": "What does ACID 'I' stand for in database transactions?",
     "options": ["Integrity", "Isolation", "Indexing", "Inheritance"], "answer_index": 1,
     "category": "database",
     "explanation": "Isolation means concurrent transactions do not interfere with each other."},
    {"question": "Which tool is primarily used for TF-IDF vectorization in Python?",
     "options": ["pandas", "scikit-learn", "matplotlib", "requests"], "answer_index": 1,
     "category": "technical",
     "explanation": "scikit-learn's TfidfVectorizer builds TF-IDF matrices from text corpora."},
]


def pick_mcqs(count: int = 5, seed: int | None = None) -> list[dict]:
    """Select multiple-choice questions from the bank."""
    rng = random.Random(seed)
    pool = list(MCQ_BANK)
    rng.shuffle(pool)
    return pool[:count]


def _hint_categories(role: str) -> list[str]:
    role_lower = (role or "").lower()
    for key, categories in ROLE_CATEGORY_HINTS.items():
        if key in role_lower:
            return categories
    return []


def pick_questions(role: str = "", category: str = "mixed", count: int = 5,
                   seed: int | None = None) -> list[dict]:
    """Select questions relevant to a role/category from the bank.

    ``category`` may be 'technical', 'hr', 'database', 'fundamentals' or
    'mixed' (role-aware default).  A ``seed`` makes results reproducible
    for tests.
    """
    rng = random.Random(seed)
    pool = list(QUESTION_BANK)

    if category == "technical":
        preferred = ["technical", "database", "fundamentals"]
    elif category == "hr":
        preferred = ["hr"]
    elif category in {"database", "fundamentals"}:
        preferred = [category]
    else:
        preferred = _hint_categories(role) or ["technical", "database", "fundamentals", "hr"]

    prioritized = [q for q in pool if q["category"] in preferred]
    rest = [q for q in pool if q["category"] not in preferred]
    pool = prioritized + rest
    rng.shuffle(pool)
    return pool[:count]