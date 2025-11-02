"""Bear notes parser for importing notes.

Reads from Bear's SQLite database and converts notes to conversation format.
"""
import os
import sqlite3
import re
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any, Set

from .base_parser import BaseParser, Conversation, Message, ParserRegistry


@ParserRegistry.register('bear')
class BearParser(BaseParser):
    """Parser for Bear notes app."""

    # Default Bear database location
    DEFAULT_DB_PATH = (
        "~/Library/Group Containers/"
        "9K33E3U3T4.net.shinyfrog.bear/Application Data/database.sqlite"
    )

    def __init__(self, database_path: Optional[str] = None,
                 tags_to_import: Optional[List[str]] = None,
                 exclude_tags: Optional[List[str]] = None,
                 include_archived: bool = False,
                 include_trashed: bool = False):
        """Initialize Bear parser.

        Args:
            database_path: Path to Bear database (uses default if None)
            tags_to_import: List of tags to filter (None = all)
            exclude_tags: List of tags to exclude
            include_archived: Include archived notes
            include_trashed: Include trashed notes
        """
        super().__init__('bear')

        self.database_path = os.path.expanduser(
            database_path or self.DEFAULT_DB_PATH
        )

        self.tags_to_import = set(tags_to_import) if tags_to_import else None
        self.exclude_tags = set(exclude_tags) if exclude_tags else set()
        self.include_archived = include_archived
        self.include_trashed = include_trashed

        self.conn = None

    def _connect(self):
        """Connect to Bear database."""
        if self.conn is None:
            if not os.path.exists(self.database_path):
                raise FileNotFoundError(f"Bear database not found: {self.database_path}")

            self.conn = sqlite3.connect(self.database_path)
            self.conn.row_factory = sqlite3.Row  # Access columns by name

    def _disconnect(self):
        """Disconnect from database."""
        if self.conn:
            self.conn.close()
            self.conn = None

    def validate_input(self, input_data: Any = None) -> bool:
        """Validate that Bear database is accessible.

        Returns:
            True if valid

        Raises:
            ValueError: If database not accessible
        """
        if not os.path.exists(self.database_path):
            raise ValueError(f"Bear database not found at: {self.database_path}")

        try:
            self._connect()
            # Test query
            cursor = self.conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM ZSFNOTE")
            cursor.fetchone()
            return True
        except sqlite3.Error as e:
            raise ValueError(f"Cannot access Bear database: {e}")
        finally:
            self._disconnect()

    def parse(self, input_data: Any = None) -> List[Conversation]:
        """Parse notes from Bear database.

        Args:
            input_data: Not used (database path set in __init__)

        Returns:
            List of conversations from Bear notes
        """
        self.validate_input()
        self._connect()

        try:
            notes = self._query_notes()
            conversations = []

            for note in notes:
                conversation = self._parse_note(note)
                if conversation:
                    conversations.append(conversation)

            return conversations

        finally:
            self._disconnect()

    def _query_notes(self) -> List[sqlite3.Row]:
        """Query notes from Bear database.

        Returns:
            List of note rows
        """
        cursor = self.conn.cursor()

        # Build query
        query = """
            SELECT
                ZUNIQUEIDENTIFIER as id,
                ZTITLE as title,
                ZTEXT as text,
                ZCREATIONDATE as created,
                ZMODIFICATIONDATE as modified,
                ZARCHIVED as archived,
                ZTRASHED as trashed
            FROM ZSFNOTE
            WHERE 1=1
        """

        # Filter archived
        if not self.include_archived:
            query += " AND (ZARCHIVED = 0 OR ZARCHIVED IS NULL)"

        # Filter trashed
        if not self.include_trashed:
            query += " AND (ZTRASHED = 0 OR ZTRASHED IS NULL)"

        query += " ORDER BY ZMODIFICATIONDATE DESC"

        cursor.execute(query)
        return cursor.fetchall()

    def _parse_note(self, note: sqlite3.Row) -> Optional[Conversation]:
        """Parse a single Bear note into a conversation.

        Args:
            note: Note row from database

        Returns:
            Conversation or None if filtered out
        """
        note_id = note['id']
        title = note['title'] or 'Untitled'
        text = note['text'] or ''

        # Extract tags from text
        tags = self._extract_tags(text)

        # Apply tag filtering
        if self.tags_to_import:
            if not any(tag in self.tags_to_import for tag in tags):
                return None  # Skip: doesn't have required tags

        if self.exclude_tags:
            if any(tag in self.exclude_tags for tag in tags):
                return None  # Skip: has excluded tag

        # Remove tags from content for cleaner text
        content = self._remove_tags_from_text(text)

        # Parse timestamps
        # Bear uses Apple's Core Data timestamps (seconds since 2001-01-01)
        APPLE_EPOCH = datetime(2001, 1, 1)

        created = APPLE_EPOCH.timestamp() + note['created']
        modified = APPLE_EPOCH.timestamp() + note['modified']

        create_time = datetime.fromtimestamp(created)
        update_time = datetime.fromtimestamp(modified)

        # Create message
        # For notes, treat as single user message (note content)
        messages = [Message(
            role='user',
            content=content.strip(),
            timestamp=create_time
        )]

        # Create conversation
        conversation = Conversation(
            title=self.sanitize_title(title),
            source='bear',
            source_id=note_id,
            url=f"bear://x-callback-url/open-note?id={note_id}",
            create_time=create_time,
            update_time=update_time,
            messages=messages,
            tags=list(tags),  # Normalized tags (without #)
            bear_tags=[f"#{tag}" for tag in tags],  # Original Bear tags with #
            metadata={
                'archived': bool(note['archived']),
                'trashed': bool(note['trashed']),
                'word_count': len(content.split())
            }
        )

        return conversation

    def _extract_tags(self, text: str) -> Set[str]:
        """Extract Bear tags from text.

        Bear tags are in format: #tag or #multi-word-tag#

        Args:
            text: Note text

        Returns:
            Set of tag names (without #)
        """
        # Pattern for Bear tags
        # Matches #tag or #multi-word-tag#
        pattern = r'#([\w-]+(?:\s+[\w-]+)*?)(?=#|$|\s)'

        tags = set()
        for match in re.finditer(pattern, text):
            tag = match.group(1).strip()
            if tag:
                tags.add(tag)

        return tags

    def _remove_tags_from_text(self, text: str) -> str:
        """Remove Bear tags from text content.

        Args:
            text: Note text with tags

        Returns:
            Text without tags
        """
        # Remove tags but keep the rest of the text
        # Pattern for Bear tags
        pattern = r'#[\w-]+(?:\s+[\w-]+)*?(?=#|(?=\s)|$)'

        # Replace tags with empty string
        clean_text = re.sub(pattern, '', text)

        # Clean up multiple newlines and spaces
        clean_text = re.sub(r'\n{3,}', '\n\n', clean_text)
        clean_text = re.sub(r' {2,}', ' ', clean_text)

        return clean_text.strip()

    def get_all_tags(self) -> List[Dict[str, Any]]:
        """Get all tags from Bear database.

        Returns:
            List of tag info dicts with name and count
        """
        self._connect()

        try:
            cursor = self.conn.cursor()

            # Get all notes to count tag occurrences
            cursor.execute("SELECT ZTEXT FROM ZSFNOTE WHERE ZTRASHED = 0")
            notes = cursor.fetchall()

            tag_counts = {}
            for note in notes:
                text = note[0] or ''
                tags = self._extract_tags(text)
                for tag in tags:
                    tag_counts[tag] = tag_counts.get(tag, 0) + 1

            # Sort by count
            tags = [
                {'name': tag, 'count': count}
                for tag, count in sorted(
                    tag_counts.items(),
                    key=lambda x: x[1],
                    reverse=True
                )
            ]

            return tags

        finally:
            self._disconnect()

    def get_note_count(self) -> Dict[str, int]:
        """Get note counts by status.

        Returns:
            Dict with total, archived, trashed counts
        """
        self._connect()

        try:
            cursor = self.conn.cursor()

            # Total notes
            cursor.execute("SELECT COUNT(*) FROM ZSFNOTE WHERE ZTRASHED = 0")
            total = cursor.fetchone()[0]

            # Archived
            cursor.execute(
                "SELECT COUNT(*) FROM ZSFNOTE WHERE ZARCHIVED = 1 AND ZTRASHED = 0"
            )
            archived = cursor.fetchone()[0]

            # Trashed
            cursor.execute("SELECT COUNT(*) FROM ZSFNOTE WHERE ZTRASHED = 1")
            trashed = cursor.fetchone()[0]

            return {
                'total': total,
                'active': total - archived,
                'archived': archived,
                'trashed': trashed
            }

        finally:
            self._disconnect()

    def search_notes(self, query: str) -> List[Dict[str, str]]:
        """Search notes by title or content.

        Args:
            query: Search query

        Returns:
            List of matching note metadata
        """
        self._connect()

        try:
            cursor = self.conn.cursor()

            sql = """
                SELECT
                    ZUNIQUEIDENTIFIER as id,
                    ZTITLE as title,
                    substr(ZTEXT, 1, 200) as preview
                FROM ZSFNOTE
                WHERE (ZTITLE LIKE ? OR ZTEXT LIKE ?)
                    AND ZTRASHED = 0
                ORDER BY ZMODIFICATIONDATE DESC
                LIMIT 50
            """

            search_pattern = f"%{query}%"
            cursor.execute(sql, (search_pattern, search_pattern))

            results = []
            for row in cursor.fetchall():
                results.append({
                    'id': row[0],
                    'title': row[1] or 'Untitled',
                    'preview': (row[2] or '')[:200]
                })

            return results

        finally:
            self._disconnect()

    def __enter__(self):
        """Context manager entry."""
        self._connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self._disconnect()
