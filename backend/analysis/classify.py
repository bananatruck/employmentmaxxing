"""What kind of job this is, read from its title and description."""

import re


def _any(words: list[str]) -> re.Pattern[str]:
    return re.compile(r"(?<!\w)(?:" + "|".join(words) + r")(?!\w)", re.IGNORECASE)


_TYPES = [
    ("Quantum", _any(["quantum", "qiskit", "cirq", "pennylane", "qubits?"])),
    ("AI/ML", _any([
        "machine learning", "deep learning", "ai", "ai/ml", "artificial intelligence", "nlp",
        "natural language processing", "computer vision", "ml", "neural networks?", "llms?", "genai",
        "generative ai", "reinforcement learning", "mlops", "applied scientist", "research scientist",
    ])),
    ("Data Science", _any(["data science", "data scientist", "data engineer(?:ing)?", "data analysts?", "analytics engineer", "data analytics", "business intelligence"])),
    ("SWE", _any([
        "software", "swe", "sde", "full[ -]?stack", "back[ -]?end", "front[ -]?end", "devops", "developer",
        "(?:cloud|platform|infrastructure|security|firmware|mobile|web|ios|android|embedded|network) engineer(?:s|ing)?",
        "cyber ?security", "applications? development", "computer science", "site reliability", "sre", "programmer", "forward deployed engineer",
    ])),
]

_INTERN = _any(["interns?", "internships?", "trainee", "student (?:researcher|developer|worker)", "working student"])
_COOP = _any(["co-?ops?"])
_NEW_GRAD = _any([
    r"new[ -]?grad(?:uate)?s?", "entry[ -]level", "junior", "jr", "early[ -]career", "university grad(?:uate)?",
    "recent graduates?",
])
# Entry level on their own, but not after "Senior": some companies have a "Senior Software Engineer I".
_FIRST_LEVEL = _any([
    "(?:software|data|ml|ai) (?:engineer|scientist|analyst) i",
    "associate (?:software|data|ml|ai|machine learning|systems) (?:engineer|scientist|analyst|developer)",
])
_REMOTE = _any(["remote", "work from home", "wfh"])


def classify_job_type(title: str, description: str = "") -> str:
    """The title decides. Company blurbs mention AI on every posting, so they do not."""
    for name, pattern in _TYPES:
        if pattern.search(title or ""):
            return name
    return "Other"


def says_early_career(title: str) -> bool:
    """The title says internship, co-op or new graduate in so many words."""
    return any(pattern.search(title or "") for pattern in (_COOP, _INTERN, _NEW_GRAD))


def detect_experience_level(title: str, description: str = "") -> str:
    """intern, co-op, new_grad or full_time. A posting's title is where employers say it."""
    title = title or ""
    if _COOP.search(title):
        return "co-op"
    if _INTERN.search(title):
        return "intern"
    if _NEW_GRAD.search(title) or _FIRST_LEVEL.search(title):
        return "new_grad"
    return "full_time"


def is_remote(title: str, location: str = "", description: str = "") -> bool:
    return bool(_REMOTE.search(f"{title} {location}"))
