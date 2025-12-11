"""Migration: Add FTS5 full-text search index.

This migration:
1. Creates the conversations_fts virtual table
2. Indexes all existing conversations
3. Provides progress feedback
"""
from pathlib import Path
from rich.progress import Progress
from rich.console import Console

console = Console()


def run_migration(db):
    """Run the migration.

    Args:
        db: Database instance
    """
    console.print("\n[bold blue]Migration 002: Adding FTS5 full-text search index[/bold blue]")

    # Check if FTS table already exists
    cursor = db.conn.cursor()
    cursor.execute("""
        SELECT name FROM sqlite_master
        WHERE type='table' AND name='conversations_fts'
    """)

    if cursor.fetchone():
        console.print("[yellow]FTS table already exists, checking if reindex is needed...[/yellow]")

        # Check if FTS table is empty
        cursor.execute("SELECT COUNT(*) FROM conversations_fts")
        fts_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM conversations")
        conv_count = cursor.fetchone()[0]

        if fts_count == conv_count:
            console.print(f"[green]✓ FTS index is up to date ({fts_count} entries indexed)[/green]")
            return
        else:
            console.print(f"[yellow]FTS index needs updating ({fts_count}/{conv_count} indexed)[/yellow]")

    # Create FTS table (if not exists)
    console.print("Creating FTS5 virtual table...")
    cursor.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS conversations_fts USING fts5(
            conversation_id UNINDEXED,
            title,
            content,
            tokenize='porter unicode61'
        )
    """)
    db.conn.commit()

    # Get all conversations
    cursor.execute("SELECT COUNT(*) FROM conversations WHERE file_path IS NOT NULL")
    total_count = cursor.fetchone()[0]

    if total_count == 0:
        console.print("[yellow]No conversations with file paths found to index[/yellow]")
        return

    console.print(f"Indexing {total_count} conversations...")

    # Index all conversations
    indexed_count = db.reindex_all_content()

    console.print(f"[green]✓ Successfully indexed {indexed_count}/{total_count} conversations[/green]")


def rollback_migration(db):
    """Rollback the migration.

    Args:
        db: Database instance
    """
    console.print("\n[bold yellow]Rolling back migration 002...[/bold yellow]")

    cursor = db.conn.cursor()
    cursor.execute("DROP TABLE IF EXISTS conversations_fts")
    db.conn.commit()

    console.print("[green]✓ FTS table removed[/green]")


if __name__ == "__main__":
    # Test migration
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent))

    from storage.database import Database

    db_path = sys.argv[1] if len(sys.argv) > 1 else "data/metadata.db"

    console.print(f"Testing migration on: {db_path}")

    with Database(db_path) as db:
        run_migration(db)
