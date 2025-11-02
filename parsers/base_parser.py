"""Base parser for all data sources.

Defines the interface and common functionality for parsing conversations
from various sources (ChatGPT, Google Drive, Bear, etc.).
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path


@dataclass
class Message:
    """Represents a single message in a conversation."""
    role: str  # 'user', 'assistant', 'system'
    content: str
    timestamp: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        """Validate message fields."""
        if self.role not in ['user', 'assistant', 'system']:
            raise ValueError(f"Invalid role: {self.role}")


@dataclass
class Conversation:
    """Represents a conversation from any source."""
    # Required fields
    title: str
    messages: List[Message]
    source: str  # 'chatgpt', 'google_drive', 'bear'

    # Optional metadata
    source_id: Optional[str] = None  # External ID (conversation_id, doc_id, note_id)
    url: Optional[str] = None  # External URL if applicable
    create_time: Optional[datetime] = None
    update_time: Optional[datetime] = None
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    # ChatGPT-specific
    model: Optional[str] = None
    conversation_id: Optional[str] = None  # Alias for source_id

    # Bear-specific
    bear_tags: List[str] = field(default_factory=list)  # Original Bear tags with #

    @property
    def message_count(self) -> int:
        """Get number of messages in conversation."""
        return len(self.messages)

    @property
    def word_count(self) -> int:
        """Get approximate word count."""
        return sum(len(msg.content.split()) for msg in self.messages)

    def to_dict(self) -> Dict[str, Any]:
        """Convert conversation to dictionary for storage."""
        return {
            'title': self.title,
            'source': self.source,
            'source_id': self.source_id,
            'url': self.url,
            'create_time': self.create_time.isoformat() if self.create_time else None,
            'update_time': self.update_time.isoformat() if self.update_time else None,
            'model': self.model,
            'message_count': self.message_count,
            'word_count': self.word_count,
            'tags': self.tags,
            'bear_tags': self.bear_tags,
            'metadata': self.metadata,
            'messages': [
                {
                    'role': msg.role,
                    'content': msg.content,
                    'timestamp': msg.timestamp.isoformat() if msg.timestamp else None,
                    'metadata': msg.metadata
                }
                for msg in self.messages
            ]
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Conversation':
        """Create conversation from dictionary."""
        messages = [
            Message(
                role=msg['role'],
                content=msg['content'],
                timestamp=datetime.fromisoformat(msg['timestamp']) if msg.get('timestamp') else None,
                metadata=msg.get('metadata', {})
            )
            for msg in data.get('messages', [])
        ]

        return cls(
            title=data['title'],
            source=data['source'],
            source_id=data.get('source_id'),
            url=data.get('url'),
            create_time=datetime.fromisoformat(data['create_time']) if data.get('create_time') else None,
            update_time=datetime.fromisoformat(data['update_time']) if data.get('update_time') else None,
            model=data.get('model'),
            tags=data.get('tags', []),
            bear_tags=data.get('bear_tags', []),
            metadata=data.get('metadata', {}),
            messages=messages
        )


class BaseParser(ABC):
    """Abstract base class for all parsers."""

    def __init__(self, source_name: str):
        """Initialize parser.

        Args:
            source_name: Name of the source ('chatgpt', 'google_drive', 'bear')
        """
        self.source_name = source_name

    @abstractmethod
    def parse(self, input_data: Any) -> List[Conversation]:
        """Parse input data into conversations.

        Args:
            input_data: Source-specific input (file path, connection, etc.)

        Returns:
            List of parsed conversations

        Raises:
            ValueError: If input data is invalid
            IOError: If there are file/connection issues
        """
        pass

    @abstractmethod
    def validate_input(self, input_data: Any) -> bool:
        """Validate that input data is in correct format.

        Args:
            input_data: Input to validate

        Returns:
            True if valid

        Raises:
            ValueError: If validation fails
        """
        pass

    def sanitize_title(self, title: str, max_length: int = 100) -> str:
        """Sanitize title for use as filename.

        Args:
            title: Original title
            max_length: Maximum length

        Returns:
            Sanitized title
        """
        if not title:
            return "untitled"

        # Remove or replace invalid filename characters
        invalid_chars = '<>:"/\\|?*'
        for char in invalid_chars:
            title = title.replace(char, '-')

        # Truncate and strip
        title = title[:max_length].strip()

        # Remove multiple spaces/dashes
        while '  ' in title:
            title = title.replace('  ', ' ')
        while '--' in title:
            title = title.replace('--', '-')

        return title or "untitled"

    def extract_summary(self, conversation: Conversation, max_tokens: int = 200) -> str:
        """Extract a summary from conversation for embeddings.

        Args:
            conversation: Conversation to summarize
            max_tokens: Approximate max tokens (words)

        Returns:
            Summary string
        """
        parts = [conversation.title]

        # Add first message
        if conversation.messages:
            first_msg = conversation.messages[0].content[:200]
            parts.append(f"Start: {first_msg}")

        # Add last message if conversation is long enough
        if len(conversation.messages) > 2:
            last_msg = conversation.messages[-1].content[:200]
            parts.append(f"End: {last_msg}")

        summary = " | ".join(parts)

        # Truncate to approximate token count
        words = summary.split()[:max_tokens]
        return " ".join(words)

    def parse_batch(self, input_data_list: List[Any],
                   progress_callback: Optional[callable] = None) -> List[Conversation]:
        """Parse multiple inputs with progress tracking.

        Args:
            input_data_list: List of inputs to parse
            progress_callback: Optional callback(current, total, conversation)

        Returns:
            List of all parsed conversations
        """
        all_conversations = []

        for i, input_data in enumerate(input_data_list):
            try:
                conversations = self.parse(input_data)
                all_conversations.extend(conversations)

                if progress_callback:
                    for conv in conversations:
                        progress_callback(i + 1, len(input_data_list), conv)

            except Exception as e:
                # Log error but continue processing
                print(f"Error parsing input {i}: {e}")
                continue

        return all_conversations


class ParserRegistry:
    """Registry for managing available parsers."""

    _parsers: Dict[str, type] = {}

    @classmethod
    def register(cls, source_name: str):
        """Decorator to register a parser class.

        Usage:
            @ParserRegistry.register('chatgpt')
            class ChatGPTParser(BaseParser):
                ...
        """
        def decorator(parser_class):
            cls._parsers[source_name] = parser_class
            return parser_class
        return decorator

    @classmethod
    def get_parser(cls, source_name: str) -> Optional[type]:
        """Get parser class for a source.

        Args:
            source_name: Name of source

        Returns:
            Parser class or None if not found
        """
        return cls._parsers.get(source_name)

    @classmethod
    def list_sources(cls) -> List[str]:
        """Get list of registered source names.

        Returns:
            List of source names
        """
        return list(cls._parsers.keys())

    @classmethod
    def create_parser(cls, source_name: str, **kwargs) -> BaseParser:
        """Create parser instance for a source.

        Args:
            source_name: Name of source
            **kwargs: Additional arguments for parser

        Returns:
            Parser instance

        Raises:
            ValueError: If source not registered
        """
        parser_class = cls.get_parser(source_name)
        if parser_class is None:
            raise ValueError(f"No parser registered for source: {source_name}")

        return parser_class(**kwargs)
