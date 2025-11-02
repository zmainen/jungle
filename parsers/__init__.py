"""Parsers for various conversation sources.

This module provides parsers for importing conversations from:
- ChatGPT (conversations.json export)
- Google Drive (Google Docs, .txt, .md files)
- Bear (notes from Bear app database)
"""

from .base_parser import (
    BaseParser,
    Conversation,
    Message,
    ParserRegistry
)

from .chatgpt_parser import ChatGPTParser, parse_chatgpt_file
from .google_drive_parser import GoogleDriveParser
from .bear_parser import BearParser

__all__ = [
    # Base classes
    'BaseParser',
    'Conversation',
    'Message',
    'ParserRegistry',

    # Parser implementations
    'ChatGPTParser',
    'GoogleDriveParser',
    'BearParser',

    # Convenience functions
    'parse_chatgpt_file',
]
