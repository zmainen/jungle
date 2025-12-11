"""Database layer for Jungle Viewer.

Manages SQLite database for storing conversation metadata, tags, and embeddings.
Supports multiple conversation sources (ChatGPT, Google Drive, Bear).
"""
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import json
import pickle

from parsers.base_parser import Conversation


class Database:
    """SQLite database interface for conversation storage."""

    def __init__(self, db_path: str):
        """Initialize database connection.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = None

    def connect(self):
        """Open database connection."""
        if self.conn is None:
            self.conn = sqlite3.connect(str(self.db_path))
            self.conn.row_factory = sqlite3.Row
            # Enable foreign keys
            self.conn.execute("PRAGMA foreign_keys = ON")

    def disconnect(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
            self.conn = None

    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        if exc_type is None:
            self.conn.commit()
        self.disconnect()

    def init_schema(self):
        """Initialize database schema."""
        self.connect()

        cursor = self.conn.cursor()

        # Sources table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                last_sync TIMESTAMP,
                total_imported INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Conversations table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                source_id TEXT,
                url TEXT,
                title TEXT NOT NULL,
                create_time TIMESTAMP,
                update_time TIMESTAMP,
                model TEXT,
                message_count INTEGER DEFAULT 0,
                word_count INTEGER DEFAULT 0,
                file_path TEXT,
                is_archived BOOLEAN DEFAULT 0,
                is_starred BOOLEAN DEFAULT 0,
                is_favorite BOOLEAN DEFAULT 0,
                imported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(source, source_id)
            )
        """)

        # Create indexes
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_conversations_source
            ON conversations(source)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_conversations_create_time
            ON conversations(create_time)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_conversations_title
            ON conversations(title)
        """)

        # Tags table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                color TEXT,
                is_auto_generated BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Conversation-Tag junction table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversation_tags (
                conversation_id INTEGER NOT NULL,
                tag_id INTEGER NOT NULL,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (conversation_id, tag_id),
                FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE,
                FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE
            )
        """)

        # Embeddings table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS embeddings (
                conversation_id INTEGER PRIMARY KEY,
                embedding BLOB NOT NULL,
                model TEXT DEFAULT 'text-embedding-3-small',
                generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
            )
        """)

        # Metadata table for key-value storage
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS metadata (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Full-Text Search (FTS5) table for conversation content
        cursor.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS conversations_fts USING fts5(
                conversation_id UNINDEXED,
                title,
                content,
                tokenize='porter unicode61'
            )
        """)

        self.conn.commit()
        print(f"Database schema initialized at {self.db_path}")

    # ========================================================================
    # Source operations
    # ========================================================================

    def add_source(self, name: str) -> int:
        """Add or get a source.

        Args:
            name: Source name (chatgpt, google_drive, bear)

        Returns:
            Source ID
        """
        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT OR IGNORE INTO sources (name) VALUES (?)",
            (name,)
        )
        cursor.execute("SELECT id FROM sources WHERE name = ?", (name,))
        return cursor.fetchone()[0]

    def update_source_sync(self, name: str, count: int):
        """Update source last sync time and count.

        Args:
            name: Source name
            count: Number of conversations imported
        """
        cursor = self.conn.cursor()
        cursor.execute("""
            UPDATE sources
            SET last_sync = ?, total_imported = total_imported + ?
            WHERE name = ?
        """, (datetime.now(), count, name))
        self.conn.commit()

    def get_sources(self) -> List[Dict[str, Any]]:
        """Get all sources.

        Returns:
            List of source dictionaries
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM sources ORDER BY name")
        return [dict(row) for row in cursor.fetchall()]

    # ========================================================================
    # Conversation operations
    # ========================================================================

    def add_conversation(self, conversation: Conversation, file_path: Optional[str] = None) -> int:
        """Add a conversation to database.

        Args:
            conversation: Conversation object
            file_path: Path to markdown file (optional)

        Returns:
            Conversation ID
        """
        cursor = self.conn.cursor()

        cursor.execute("""
            INSERT INTO conversations (
                source, source_id, url, title, create_time, update_time,
                model, message_count, word_count, file_path, is_archived
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            conversation.source,
            conversation.source_id,
            conversation.url,
            conversation.title,
            conversation.create_time,
            conversation.update_time,
            conversation.model,
            conversation.message_count,
            conversation.word_count,
            file_path,
            conversation.metadata.get('is_archived', False)
        ))

        conv_id = cursor.lastrowid

        # Add tags
        if conversation.tags:
            self.add_tags_to_conversation(conv_id, conversation.tags, is_auto_generated=True)

        # Index content for full-text search (auto-index)
        if file_path:
            self.index_conversation_content(conv_id, file_path, conversation.title)

        self.conn.commit()
        return conv_id

    def get_conversation(self, conversation_id: int) -> Optional[Dict[str, Any]]:
        """Get conversation by ID.

        Args:
            conversation_id: Conversation ID

        Returns:
            Conversation dictionary or None
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,))
        row = cursor.fetchone()

        if not row:
            return None

        conv = dict(row)
        # Add tags
        conv['tags'] = self.get_conversation_tags(conversation_id)
        return conv

    def get_conversation_by_source_id(self, source: str, source_id: str) -> Optional[Dict[str, Any]]:
        """Get conversation by source and source ID.

        Args:
            source: Source name
            source_id: External ID

        Returns:
            Conversation dictionary or None
        """
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT * FROM conversations WHERE source = ? AND source_id = ?",
            (source, source_id)
        )
        row = cursor.fetchone()

        if not row:
            return None

        conv = dict(row)
        conv['tags'] = self.get_conversation_tags(conv['id'])
        return conv

    def update_conversation(self, conversation_id: int, **kwargs):
        """Update conversation fields.

        Args:
            conversation_id: Conversation ID
            **kwargs: Fields to update
        """
        if not kwargs:
            return

        fields = ', '.join(f"{k} = ?" for k in kwargs.keys())
        values = list(kwargs.values()) + [conversation_id]

        cursor = self.conn.cursor()
        cursor.execute(f"UPDATE conversations SET {fields} WHERE id = ?", values)
        self.conn.commit()

    def delete_conversation(self, conversation_id: int):
        """Delete conversation and associated data.

        Args:
            conversation_id: Conversation ID
        """
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
        self.conn.commit()

    def search_conversations(
        self,
        query: Optional[str] = None,
        source: Optional[str] = None,
        tags: Optional[List[str]] = None,
        model: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        is_archived: Optional[bool] = None,
        is_starred: Optional[bool] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """Search conversations with filters.

        Args:
            query: Search query (searches title)
            source: Filter by source
            tags: Filter by tags (conversations must have all tags)
            model: Filter by model
            date_from: Filter by create date (from)
            date_to: Filter by create date (to)
            is_archived: Filter by archived status
            is_starred: Filter by starred status
            limit: Maximum results
            offset: Offset for pagination

        Returns:
            List of conversation dictionaries
        """
        conditions = []
        params = []

        if query:
            conditions.append("title LIKE ?")
            params.append(f"%{query}%")

        if source:
            conditions.append("source = ?")
            params.append(source)

        if model:
            conditions.append("model = ?")
            params.append(model)

        if date_from:
            conditions.append("create_time >= ?")
            params.append(date_from)

        if date_to:
            conditions.append("create_time <= ?")
            params.append(date_to)

        if is_archived is not None:
            conditions.append("is_archived = ?")
            params.append(1 if is_archived else 0)

        if is_starred is not None:
            conditions.append("is_starred = ?")
            params.append(1 if is_starred else 0)

        where_clause = " AND ".join(conditions) if conditions else "1=1"

        # Base query
        sql = f"SELECT * FROM conversations WHERE {where_clause}"

        # Tag filtering (if specified)
        if tags:
            tag_placeholders = ','.join('?' * len(tags))
            sql = f"""
                SELECT c.* FROM conversations c
                INNER JOIN conversation_tags ct ON c.id = ct.conversation_id
                INNER JOIN tags t ON ct.tag_id = t.id
                WHERE {where_clause} AND t.name IN ({tag_placeholders})
                GROUP BY c.id
                HAVING COUNT(DISTINCT t.name) = ?
            """
            params.extend(tags)
            params.append(len(tags))

        sql += f" ORDER BY create_time DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        cursor = self.conn.cursor()
        cursor.execute(sql, params)

        conversations = []
        for row in cursor.fetchall():
            conv = dict(row)
            conv['tags'] = self.get_conversation_tags(conv['id'])
            conversations.append(conv)

        return conversations

    def get_conversation_count(self, source: Optional[str] = None) -> int:
        """Get total conversation count.

        Args:
            source: Optional source filter

        Returns:
            Count
        """
        cursor = self.conn.cursor()

        if source:
            cursor.execute(
                "SELECT COUNT(*) FROM conversations WHERE source = ?",
                (source,)
            )
        else:
            cursor.execute("SELECT COUNT(*) FROM conversations")

        return cursor.fetchone()[0]

    # ========================================================================
    # Tag operations
    # ========================================================================

    def add_tag(self, name: str, color: Optional[str] = None, is_auto_generated: bool = False) -> int:
        """Add or get a tag.

        Args:
            name: Tag name
            color: Optional color
            is_auto_generated: Whether tag was auto-generated

        Returns:
            Tag ID
        """
        cursor = self.conn.cursor()

        cursor.execute(
            "INSERT OR IGNORE INTO tags (name, color, is_auto_generated) VALUES (?, ?, ?)",
            (name, color, is_auto_generated)
        )

        cursor.execute("SELECT id FROM tags WHERE name = ?", (name,))
        return cursor.fetchone()[0]

    def get_tags(self) -> List[Dict[str, Any]]:
        """Get all tags with usage counts.

        Returns:
            List of tag dictionaries with counts
        """
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT t.*, COUNT(ct.conversation_id) as count
            FROM tags t
            LEFT JOIN conversation_tags ct ON t.id = ct.tag_id
            GROUP BY t.id
            ORDER BY count DESC, t.name
        """)

        return [dict(row) for row in cursor.fetchall()]

    def add_tags_to_conversation(self, conversation_id: int, tags: List[str], is_auto_generated: bool = False):
        """Add tags to a conversation.

        Args:
            conversation_id: Conversation ID
            tags: List of tag names
            is_auto_generated: Whether tags are auto-generated
        """
        cursor = self.conn.cursor()

        for tag_name in tags:
            tag_id = self.add_tag(tag_name, is_auto_generated=is_auto_generated)
            cursor.execute(
                "INSERT OR IGNORE INTO conversation_tags (conversation_id, tag_id) VALUES (?, ?)",
                (conversation_id, tag_id)
            )

        self.conn.commit()

    def remove_tags_from_conversation(self, conversation_id: int, tags: List[str]):
        """Remove tags from a conversation.

        Args:
            conversation_id: Conversation ID
            tags: List of tag names
        """
        cursor = self.conn.cursor()

        for tag_name in tags:
            cursor.execute("""
                DELETE FROM conversation_tags
                WHERE conversation_id = ?
                AND tag_id = (SELECT id FROM tags WHERE name = ?)
            """, (conversation_id, tag_name))

        self.conn.commit()

    def get_conversation_tags(self, conversation_id: int) -> List[str]:
        """Get tags for a conversation.

        Args:
            conversation_id: Conversation ID

        Returns:
            List of tag names
        """
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT t.name
            FROM tags t
            INNER JOIN conversation_tags ct ON t.id = ct.tag_id
            WHERE ct.conversation_id = ?
            ORDER BY t.name
        """, (conversation_id,))

        return [row[0] for row in cursor.fetchall()]

    # ========================================================================
    # Embedding operations
    # ========================================================================

    def add_embedding(self, conversation_id: int, embedding: Any, model: str = 'text-embedding-3-small'):
        """Add embedding for a conversation.

        Args:
            conversation_id: Conversation ID
            embedding: Embedding vector (will be pickled)
            model: Model used to generate embedding
        """
        import numpy as np

        # Convert to numpy array if not already
        if not isinstance(embedding, np.ndarray):
            embedding = np.array(embedding)

        # Pickle the embedding
        embedding_blob = pickle.dumps(embedding)

        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO embeddings (conversation_id, embedding, model)
            VALUES (?, ?, ?)
        """, (conversation_id, embedding_blob, model))
        self.conn.commit()

    def get_embedding(self, conversation_id: int) -> Optional[Any]:
        """Get embedding for a conversation.

        Args:
            conversation_id: Conversation ID

        Returns:
            Embedding vector or None
        """
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT embedding FROM embeddings WHERE conversation_id = ?",
            (conversation_id,)
        )

        row = cursor.fetchone()
        if row:
            return pickle.loads(row[0])
        return None

    def get_all_embeddings(self) -> Dict[int, Any]:
        """Get all embeddings.

        Returns:
            Dictionary mapping conversation_id to embedding
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT conversation_id, embedding FROM embeddings")

        embeddings = {}
        for row in cursor.fetchall():
            embeddings[row[0]] = pickle.loads(row[1])

        return embeddings

    # ========================================================================
    # Full-Text Search (FTS5) operations
    # ========================================================================

    def _extract_content_from_markdown(self, file_path: str) -> str:
        """Extract searchable content from markdown file.

        Args:
            file_path: Path to markdown file

        Returns:
            Extracted content (without YAML frontmatter and headings)
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            # Remove YAML frontmatter
            if content.startswith('---'):
                parts = content.split('---', 2)
                if len(parts) >= 3:
                    content = parts[2].strip()

            # Remove message headings (## User, ## Assistant) but keep content
            import re
            # Remove lines that are just role headers
            content = re.sub(r'^## (User|Assistant|System)( \([^)]+\))?\s*$', '', content, flags=re.MULTILINE)

            # Clean up extra whitespace
            content = re.sub(r'\n{3,}', '\n\n', content)

            return content.strip()

        except Exception as e:
            print(f"Warning: Could not extract content from {file_path}: {e}")
            return ""

    def index_conversation_content(self, conversation_id: int, file_path: str, title: str):
        """Index conversation content for full-text search.

        Args:
            conversation_id: Conversation ID
            file_path: Path to markdown file
            title: Conversation title
        """
        if not file_path or not Path(file_path).exists():
            return

        content = self._extract_content_from_markdown(file_path)

        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO conversations_fts (conversation_id, title, content)
            VALUES (?, ?, ?)
        """, (conversation_id, title, content))

        self.conn.commit()

    def search_full_text(self, query: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Search conversations using full-text search.

        Args:
            query: Search query
            limit: Maximum results to return

        Returns:
            List of conversation dictionaries with search snippets
        """
        if not query:
            return []

        cursor = self.conn.cursor()

        # FTS5 search with snippet extraction
        cursor.execute("""
            SELECT
                c.*,
                snippet(conversations_fts, 2, '<mark>', '</mark>', '...', 50) as snippet,
                rank
            FROM conversations_fts fts
            JOIN conversations c ON fts.conversation_id = c.id
            WHERE conversations_fts MATCH ?
            ORDER BY rank
            LIMIT ?
        """, (query, limit))

        results = []
        for row in cursor.fetchall():
            conv = dict(row)
            # Get tags
            conv['tags'] = self.get_conversation_tags(conv['id'])
            results.append(conv)

        return results

    def reindex_all_content(self):
        """Reindex all conversations for full-text search.

        Returns:
            Number of conversations indexed
        """
        cursor = self.conn.cursor()

        # Get all conversations with file paths
        cursor.execute("SELECT id, file_path, title FROM conversations WHERE file_path IS NOT NULL")
        conversations = cursor.fetchall()

        indexed_count = 0
        for conv_id, file_path, title in conversations:
            try:
                self.index_conversation_content(conv_id, file_path, title)
                indexed_count += 1
            except Exception as e:
                print(f"Warning: Failed to index conversation {conv_id}: {e}")

        return indexed_count

    # ========================================================================
    # Statistics
    # ========================================================================

    def get_stats(self) -> Dict[str, Any]:
        """Get database statistics.

        Returns:
            Dictionary of statistics
        """
        cursor = self.conn.cursor()

        stats = {}

        # Total conversations
        cursor.execute("SELECT COUNT(*) FROM conversations")
        stats['total_conversations'] = cursor.fetchone()[0]

        # By source
        cursor.execute("""
            SELECT source, COUNT(*) as count
            FROM conversations
            GROUP BY source
            ORDER BY count DESC
        """)
        stats['by_source'] = {row[0]: row[1] for row in cursor.fetchall()}

        # By model
        cursor.execute("""
            SELECT model, COUNT(*) as count
            FROM conversations
            WHERE model IS NOT NULL
            GROUP BY model
            ORDER BY count DESC
        """)
        stats['by_model'] = {row[0]: row[1] for row in cursor.fetchall()}

        # Total tags
        cursor.execute("SELECT COUNT(*) FROM tags")
        stats['total_tags'] = cursor.fetchone()[0]

        # Total embeddings
        cursor.execute("SELECT COUNT(*) FROM embeddings")
        stats['total_embeddings'] = cursor.fetchone()[0]

        # Date range
        cursor.execute("""
            SELECT MIN(create_time), MAX(create_time)
            FROM conversations
            WHERE create_time IS NOT NULL
        """)
        row = cursor.fetchone()
        stats['date_range'] = {
            'earliest': row[0],
            'latest': row[1]
        }

        return stats


if __name__ == "__main__":
    # Test database
    import sys

    db_path = sys.argv[1] if len(sys.argv) > 1 else "test.db"

    print(f"Initializing database at {db_path}...")

    with Database(db_path) as db:
        db.init_schema()

        # Add test source
        db.add_source('chatgpt')

        # Get stats
        stats = db.get_stats()
        print(f"\nDatabase Stats:")
        print(f"  Conversations: {stats['total_conversations']}")
        print(f"  Tags: {stats['total_tags']}")
        print(f"  Embeddings: {stats['total_embeddings']}")

        print("\n✓ Database initialized successfully!")
