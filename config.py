"""Configuration settings for Markdown Viewer"""
import os
from pathlib import Path

# Project paths
PROJECT_ROOT = Path(__file__).parent
DATA_DIR = PROJECT_ROOT / "data"
CONVERSATIONS_DIR = DATA_DIR / "conversations"
EXPORTS_DIR = DATA_DIR / "exports"
DB_PATH = DATA_DIR / "metadata.db"

# Ensure directories exist
CONVERSATIONS_DIR.mkdir(parents=True, exist_ok=True)
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

# OpenAI settings
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIMENSIONS = 1536

# Analysis settings
MAX_KEYWORDS_PER_CONVERSATION = 10
AUTO_TAGS_PER_CONVERSATION = 5
MIN_KEYWORD_FREQUENCY = 2

# Similarity settings
SIMILARITY_TOP_N = 10
SIMILARITY_THRESHOLD = 0.5

# UI settings
CONVERSATIONS_PER_PAGE = 50
PREVIEW_MESSAGE_COUNT = 5

# Export settings
EXPORT_FORMATS = ["generic", "obsidian", "bear"]
DEFAULT_EXPORT_FORMAT = "generic"

# Predefined topic categories for auto-tagging
TOPIC_CATEGORIES = {
    "technical": ["code", "programming", "python", "javascript", "api", "database", "server", "bug", "error", "debug", "git", "software", "development", "function", "class", "algorithm"],
    "research": ["study", "research", "analysis", "data", "science", "experiment", "hypothesis", "theory", "paper", "publication", "methodology"],
    "neuroscience": ["brain", "neuron", "cognitive", "neural", "consciousness", "psychology", "neuroscience", "perception", "memory", "learning"],
    "philosophy": ["philosophy", "ethics", "metaphysics", "epistemology", "logic", "ontology", "phenomenology", "existence", "consciousness", "meaning"],
    "writing": ["write", "article", "essay", "blog", "draft", "editing", "content", "story", "narrative", "publish"],
    "personal": ["personal", "life", "family", "health", "travel", "food", "hobby", "relationship"],
    "work": ["work", "job", "project", "meeting", "deadline", "client", "business", "professional", "career"],
    "education": ["learn", "tutorial", "course", "teaching", "education", "study", "lesson", "training"],
}

# Length categories for tagging
LENGTH_CATEGORIES = {
    "short": (0, 5),
    "medium": (6, 20),
    "long": (21, 50),
    "very-long": (51, 999999)
}

# Model friendly names
MODEL_NAMES = {
    "gpt-4o": "GPT-4o",
    "gpt-5": "GPT-5",
    "gpt-4": "GPT-4",
    "o1-preview": "o1-preview",
    "o3": "o3",
    "gpt-3.5-turbo": "GPT-3.5 Turbo",
}
