#!/usr/bin/env python3
"""
Jungle Viewer CLI

Command-line interface for managing and analyzing conversations from multiple sources.
"""
import click
from pathlib import Path
from typing import Optional
from rich.console import Console
from rich.table import Table
from rich.progress import Progress
import sys

from config_loader import get_config

console = Console()


# ============================================================================
# Main CLI Group
# ============================================================================

@click.group()
@click.version_option(version='0.1.0')
@click.option('--config', type=click.Path(exists=True), help='Path to config.yaml')
@click.option('--verbose', is_flag=True, help='Enable verbose output')
@click.pass_context
def cli(ctx, config, verbose):
    """Jungle Viewer - Multi-source conversation browser and analyzer.

    Import, analyze, and browse conversations from ChatGPT, Google Drive, and Bear.
    """
    ctx.ensure_object(dict)

    # Load configuration
    try:
        ctx.obj['config'] = get_config(config)
        ctx.obj['verbose'] = verbose
    except Exception as e:
        console.print(f"[red]Error loading configuration:[/red] {e}")
        sys.exit(1)


# ============================================================================
# Import Commands
# ============================================================================

@cli.group(name='import')
def import_():
    """Import conversations from various sources."""
    pass


@import_.command('chatgpt')
@click.argument('json_file', type=click.Path(exists=True))
@click.option('--auto-tag', is_flag=True, default=True, help='Generate auto-tags')
@click.option('--embeddings', is_flag=True, default=False, help='Generate embeddings')
@click.pass_context
def import_chatgpt(ctx, json_file, auto_tag, embeddings):
    """Import conversations from ChatGPT JSON export."""
    from parsers import ChatGPTParser
    from storage import Database
    from exporters import MarkdownExporter
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

    config = ctx.obj['config']

    console.print(f"[bold blue]Importing ChatGPT conversations from:[/bold blue] {json_file}")
    console.print()

    try:
        # Initialize components
        parser = ChatGPTParser()
        db = Database(str(config.database_path))
        exporter = MarkdownExporter(str(config.conversations_dir))

        # Get statistics first
        console.print("[cyan]Analyzing export file...[/cyan]")
        stats = parser.get_conversation_stats(json_file)

        console.print(f"[green]Found:[/green]")
        console.print(f"  • {stats['total_conversations']} conversations")
        console.print(f"  • {stats['total_messages']} total messages")
        console.print(f"  • {stats['archived_count']} archived")
        console.print(f"  • Date range: {stats['date_range']['earliest']} to {stats['date_range']['latest']}")
        console.print()

        # Parse conversations
        console.print("[cyan]Parsing conversations...[/cyan]")
        conversations = parser.parse(json_file)
        console.print(f"[green]Parsed {len(conversations)} conversations[/green]")
        console.print()

        # Initialize database
        with db:
            db.init_schema()
            db.add_source('chatgpt')

            # Import with progress bar
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                console=console
            ) as progress:

                task = progress.add_task("[cyan]Importing conversations...", total=len(conversations))

                imported_count = 0
                skipped_count = 0

                for conv in conversations:
                    try:
                        # Check if already exists
                        existing = db.get_conversation_by_source_id('chatgpt', conv.source_id)
                        if existing:
                            skipped_count += 1
                            progress.update(task, advance=1)
                            continue

                        # Export to markdown
                        md_path = exporter.export(conv)

                        # Add to database
                        conv_id = db.add_conversation(conv, str(md_path))

                        imported_count += 1

                    except Exception as e:
                        console.print(f"[yellow]Error importing {conv.title}: {e}[/yellow]")

                    progress.update(task, advance=1)

            # Update source stats
            db.update_source_sync('chatgpt', imported_count)

        console.print()
        console.print(f"[bold green]✓ Import complete![/bold green]")
        console.print(f"  • Imported: {imported_count} conversations")
        if skipped_count > 0:
            console.print(f"  • Skipped: {skipped_count} (already in database)")
        console.print(f"  • Markdown files: {config.conversations_dir}")
        console.print(f"  • Database: {config.database_path}")

        if embeddings:
            console.print()
            console.print("[yellow]Note: Embedding generation not yet implemented[/yellow]")

    except Exception as e:
        console.print(f"[red]Error importing:[/red] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


@import_.command('google-drive')
@click.option('--folder-id', multiple=True, help='Google Drive folder ID(s) to import')
@click.option('--sync', is_flag=True, help='Enable continuous sync')
@click.option('--auto-tag', is_flag=True, default=True, help='Generate auto-tags')
@click.pass_context
def import_google_drive(ctx, folder_id, sync, auto_tag):
    """Import documents from Google Drive."""
    config = ctx.obj['config']

    if not config.is_source_enabled('google_drive'):
        console.print("[yellow]Warning:[/yellow] Google Drive is not enabled in config")
        if not click.confirm("Enable it now?"):
            return

    console.print("[bold blue]Importing from Google Drive[/bold blue]")

    try:
        # TODO: Implement Google Drive parser
        console.print("[yellow]Google Drive import not yet implemented[/yellow]")
        console.print("This will:")
        console.print("  • Authenticate with Google Drive API")
        console.print("  • Search specified folders")
        console.print("  • Export Google Docs to markdown")
        console.print("  • Import text and markdown files")
        if auto_tag:
            console.print("  • Generate auto-tags")
        if sync:
            console.print("  • Set up continuous sync")

    except Exception as e:
        console.print(f"[red]Error importing:[/red] {e}")
        sys.exit(1)


@import_.command('bear')
@click.option('--tags', help='Comma-separated list of tags to import')
@click.option('--all', 'import_all', is_flag=True, help='Import all notes')
@click.option('--auto-tag', is_flag=True, default=True, help='Generate auto-tags')
@click.pass_context
def import_bear(ctx, tags, import_all, auto_tag):
    """Import notes from Bear app."""
    config = ctx.obj['config']

    if not config.is_source_enabled('bear'):
        console.print("[yellow]Warning:[/yellow] Bear is not enabled in config")
        if not click.confirm("Enable it now?"):
            return

    console.print("[bold blue]Importing from Bear[/bold blue]")

    try:
        # TODO: Implement Bear parser
        console.print("[yellow]Bear import not yet implemented[/yellow]")
        console.print("This will:")
        console.print("  • Read Bear SQLite database")
        console.print("  • Extract notes and metadata")
        if tags:
            console.print(f"  • Filter by tags: {tags}")
        console.print("  • Convert to standard format")
        if auto_tag:
            console.print("  • Generate additional auto-tags")

    except Exception as e:
        console.print(f"[red]Error importing:[/red] {e}")
        sys.exit(1)


# ============================================================================
# Sync Commands
# ============================================================================

@cli.group()
def sync():
    """Sync data from configured sources."""
    pass


@sync.command('all')
@click.pass_context
def sync_all(ctx):
    """Sync all enabled sources."""
    config = ctx.obj['config']
    enabled = config.get_enabled_sources()

    if not enabled:
        console.print("[yellow]No sources enabled[/yellow]")
        return

    console.print(f"[bold blue]Syncing {len(enabled)} source(s)[/bold blue]")

    for source in enabled:
        console.print(f"\n[cyan]Syncing {source}...[/cyan]")
        # TODO: Implement sync logic


@sync.command('chatgpt')
@click.argument('json_file', type=click.Path(exists=True))
@click.pass_context
def sync_chatgpt(ctx, json_file):
    """Sync ChatGPT conversations (update existing, add new)."""
    console.print("[yellow]ChatGPT sync not yet implemented[/yellow]")


@sync.command('google-drive')
@click.pass_context
def sync_google_drive(ctx):
    """Sync Google Drive documents."""
    console.print("[yellow]Google Drive sync not yet implemented[/yellow]")


@sync.command('bear')
@click.pass_context
def sync_bear(ctx):
    """Sync Bear notes."""
    console.print("[yellow]Bear sync not yet implemented[/yellow]")


# ============================================================================
# Search Commands
# ============================================================================

@cli.command()
@click.argument('query')
@click.option('--tag', multiple=True, help='Filter by tag')
@click.option('--source', type=click.Choice(['chatgpt', 'google_drive', 'bear']), help='Filter by source')
@click.option('--limit', default=10, help='Maximum results')
@click.pass_context
def search(ctx, query, tag, source, limit):
    """Search conversations by keyword."""
    console.print(f"[bold blue]Searching for:[/bold blue] {query}")

    # TODO: Implement search
    console.print("[yellow]Search not yet implemented[/yellow]")


@cli.command()
@click.argument('conversation_id')
@click.option('--top-n', default=10, help='Number of similar conversations')
@click.pass_context
def similar(ctx, conversation_id, top_n):
    """Find similar conversations using embeddings."""
    console.print(f"[bold blue]Finding conversations similar to:[/bold blue] {conversation_id}")

    # TODO: Implement similarity search
    console.print("[yellow]Similarity search not yet implemented[/yellow]")


# ============================================================================
# Tag Commands
# ============================================================================

@cli.group()
def tag():
    """Manage conversation tags."""
    pass


@tag.command('list')
@click.option('--sort', type=click.Choice(['name', 'count']), default='count')
@click.pass_context
def tag_list(ctx, sort):
    """List all tags."""
    console.print("[bold blue]All Tags[/bold blue]")

    # TODO: Query database
    console.print("[yellow]Tag listing not yet implemented[/yellow]")


@tag.command('add')
@click.argument('conversation_id')
@click.argument('tags', nargs=-1, required=True)
@click.pass_context
def tag_add(ctx, conversation_id, tags):
    """Add tags to a conversation."""
    console.print(f"Adding tags to {conversation_id}: {', '.join(tags)}")

    # TODO: Implement tag addition
    console.print("[yellow]Tag management not yet implemented[/yellow]")


@tag.command('remove')
@click.argument('conversation_id')
@click.argument('tags', nargs=-1, required=True)
@click.pass_context
def tag_remove(ctx, conversation_id, tags):
    """Remove tags from a conversation."""
    console.print(f"Removing tags from {conversation_id}: {', '.join(tags)}")

    # TODO: Implement tag removal
    console.print("[yellow]Tag management not yet implemented[/yellow]")


@tag.command('auto')
@click.option('--dry-run', is_flag=True, help='Show what would be done')
@click.option('--force', is_flag=True, help='Regenerate existing tags')
@click.pass_context
def tag_auto(ctx, dry_run, force):
    """Auto-generate tags for all conversations."""
    console.print("[bold blue]Auto-generating tags[/bold blue]")

    if dry_run:
        console.print("[yellow](Dry run - no changes will be made)[/yellow]")

    # TODO: Implement auto-tagging
    console.print("[yellow]Auto-tagging not yet implemented[/yellow]")


# ============================================================================
# Export Commands
# ============================================================================

@cli.command()
@click.option('--conversation-id', help='Export specific conversation')
@click.option('--tag', multiple=True, help='Export conversations with tag')
@click.option('--source', type=click.Choice(['chatgpt', 'google_drive', 'bear']), help='Export from source')
@click.option('--format', type=click.Choice(['generic', 'obsidian', 'bear']), default='generic')
@click.option('--output', type=click.Path(), help='Output directory or file')
@click.option('--all', 'export_all', is_flag=True, help='Export all conversations')
@click.pass_context
def export(ctx, conversation_id, tag, source, format, output, export_all):
    """Export conversations to markdown."""
    config = ctx.obj['config']

    console.print(f"[bold blue]Exporting conversations (format: {format})[/bold blue]")

    # TODO: Implement export
    console.print("[yellow]Export not yet implemented[/yellow]")


# ============================================================================
# Stats Commands
# ============================================================================

@cli.command()
@click.option('--by-tag', is_flag=True, help='Show statistics by tag')
@click.option('--by-source', is_flag=True, help='Show statistics by source')
@click.option('--by-model', is_flag=True, help='Show statistics by model')
@click.option('--timeline', is_flag=True, help='Show timeline')
@click.pass_context
def stats(ctx, by_tag, by_source, by_model, timeline):
    """Show conversation statistics."""
    from storage import Database

    config = ctx.obj['config']

    console.print("[bold blue]Conversation Statistics[/bold blue]\n")

    try:
        db = Database(str(config.database_path))

        with db:
            stats_data = db.get_stats()

            # Overview table
            table = Table(title="Overview")
            table.add_column("Metric", style="cyan")
            table.add_column("Value", style="green")

            table.add_row("Total Conversations", str(stats_data['total_conversations']))
            table.add_row("Total Tags", str(stats_data['total_tags']))
            table.add_row("Total Embeddings", str(stats_data['total_embeddings']))

            if stats_data['date_range']['earliest']:
                table.add_row("Earliest Conversation", str(stats_data['date_range']['earliest']))
            if stats_data['date_range']['latest']:
                table.add_row("Latest Conversation", str(stats_data['date_range']['latest']))

            console.print(table)
            console.print()

            # By source
            if by_source or not (by_tag or by_model or timeline):
                if stats_data['by_source']:
                    source_table = Table(title="By Source")
                    source_table.add_column("Source", style="cyan")
                    source_table.add_column("Count", style="green")

                    for source, count in stats_data['by_source'].items():
                        source_table.add_row(source, str(count))

                    console.print(source_table)
                    console.print()

            # By model
            if by_model:
                if stats_data['by_model']:
                    model_table = Table(title="By Model")
                    model_table.add_column("Model", style="cyan")
                    model_table.add_column("Count", style="green")

                    for model, count in sorted(stats_data['by_model'].items(), key=lambda x: x[1], reverse=True):
                        model_table.add_row(model or "(none)", str(count))

                    console.print(model_table)
                    console.print()

            # By tag
            if by_tag:
                tags = db.get_tags()
                if tags:
                    tag_table = Table(title="Top Tags")
                    tag_table.add_column("Tag", style="cyan")
                    tag_table.add_column("Count", style="green")

                    for tag in tags[:20]:  # Top 20
                        tag_table.add_row(tag['name'], str(tag['count']))

                    console.print(tag_table)
                    console.print()

    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        console.print("[yellow]Hint: Database may not be initialized. Run 'jungle db init' first.[/yellow]")
        sys.exit(1)


# ============================================================================
# Analysis Commands
# ============================================================================

@cli.group()
def analyze():
    """Run analysis on conversations."""
    pass


@analyze.command('topics')
@click.option('--regenerate', is_flag=True, help='Regenerate all topics')
@click.pass_context
def analyze_topics(ctx, regenerate):
    """Analyze and extract topics."""
    console.print("[bold blue]Analyzing topics[/bold blue]")

    # TODO: Implement topic analysis
    console.print("[yellow]Topic analysis not yet implemented[/yellow]")


@analyze.command('embeddings')
@click.option('--regenerate', is_flag=True, help='Regenerate all embeddings')
@click.pass_context
def analyze_embeddings(ctx, regenerate):
    """Generate or update embeddings."""
    config = ctx.obj['config']

    if not config.openai_api_key:
        console.print("[red]Error:[/red] OPENAI_API_KEY not configured")
        return

    console.print("[bold blue]Generating embeddings[/bold blue]")

    # TODO: Implement embedding generation
    console.print("[yellow]Embedding generation not yet implemented[/yellow]")


# ============================================================================
# Database Commands
# ============================================================================

@cli.group()
def db():
    """Database management commands."""
    pass


@db.command('init')
@click.pass_context
def db_init(ctx):
    """Initialize database schema."""
    config = ctx.obj['config']

    console.print("[bold blue]Initializing database[/bold blue]")
    console.print(f"Location: {config.database_path}")

    # TODO: Implement database initialization
    console.print("[yellow]Database initialization not yet implemented[/yellow]")


@db.command('backup')
@click.option('--output', type=click.Path(), help='Backup file path')
@click.pass_context
def db_backup(ctx, output):
    """Backup database."""
    config = ctx.obj['config']

    console.print("[bold blue]Backing up database[/bold blue]")

    # TODO: Implement backup
    console.print("[yellow]Database backup not yet implemented[/yellow]")


@db.command('restore')
@click.argument('backup_file', type=click.Path(exists=True))
@click.pass_context
def db_restore(ctx, backup_file):
    """Restore database from backup."""
    console.print(f"[bold blue]Restoring database from:[/bold blue] {backup_file}")

    if not click.confirm("This will overwrite the current database. Continue?"):
        return

    # TODO: Implement restore
    console.print("[yellow]Database restore not yet implemented[/yellow]")


@db.command('reindex')
@click.pass_context
def db_reindex(ctx):
    """Reindex all conversations for full-text search."""
    config = ctx.obj['config']

    from storage.database import Database

    console.print("[bold blue]Reindexing all conversations for full-text search[/bold blue]")
    console.print(f"Database: {config.database_path}")

    try:
        with Database(str(config.database_path)) as db:
            # Run migration
            from migrations.add_fts_index import run_migration
            run_migration(db)

        console.print("\n[bold green]✓ Reindexing complete![/bold green]")

    except Exception as e:
        console.print(f"\n[bold red]Error during reindexing:[/bold red] {e}")
        if ctx.obj.get('verbose'):
            import traceback
            console.print(traceback.format_exc())
        sys.exit(1)


# ============================================================================
# Config Commands
# ============================================================================

@cli.group()
def config():
    """Configuration management."""
    pass


@config.command('show')
@click.option('--key', help='Show specific config key (dot notation)')
@click.pass_context
def config_show(ctx, key):
    """Show current configuration."""
    cfg = ctx.obj['config']

    if key:
        value = cfg.get(key)
        console.print(f"[cyan]{key}:[/cyan] {value}")
    else:
        console.print("[bold blue]Current Configuration[/bold blue]\n")

        # Show key settings
        console.print(f"[cyan]Config file:[/cyan] {cfg.config_path}")
        console.print(f"[cyan]Data directory:[/cyan] {cfg.data_dir}")
        console.print(f"[cyan]Database:[/cyan] {cfg.database_path}")
        console.print(f"[cyan]Enabled sources:[/cyan] {', '.join(cfg.get_enabled_sources()) or 'none'}")
        console.print(f"[cyan]OpenAI API configured:[/cyan] {'Yes' if cfg.openai_api_key else 'No'}")


@config.command('validate')
@click.pass_context
def config_validate(ctx):
    """Validate configuration file."""
    cfg = ctx.obj['config']

    console.print("[bold blue]Validating configuration[/bold blue]")

    try:
        # Configuration is validated on load
        console.print("[green]✓[/green] Configuration is valid")

        # Check for warnings
        if not cfg.openai_api_key:
            console.print("[yellow]⚠[/yellow] OPENAI_API_KEY not set (embeddings disabled)")

        enabled = cfg.get_enabled_sources()
        if not enabled:
            console.print("[yellow]⚠[/yellow] No data sources enabled")
        else:
            console.print(f"[green]✓[/green] {len(enabled)} source(s) enabled")

    except Exception as e:
        console.print(f"[red]✗[/red] Configuration error: {e}")


@config.command('edit')
@click.pass_context
def config_edit(ctx):
    """Open configuration file in editor."""
    cfg = ctx.obj['config']

    import os
    editor = os.environ.get('EDITOR', 'nano')
    os.system(f"{editor} {cfg.config_path}")


# ============================================================================
# UI Command
# ============================================================================

@cli.command()
@click.option('--port', default=8501, help='Port for Streamlit server')
@click.option('--no-browser', is_flag=True, help="Don't open browser")
@click.pass_context
def ui(ctx, port, no_browser):
    """Launch Streamlit web interface."""
    config = ctx.obj['config']

    console.print(f"[bold blue]Launching Streamlit UI on port {port}[/bold blue]")

    import subprocess
    import os

    # Change to project directory
    project_dir = Path(__file__).parent

    cmd = ['streamlit', 'run', 'app.py', '--server.port', str(port)]

    if no_browser:
        cmd.extend(['--server.headless', 'true'])

    try:
        subprocess.run(cmd, cwd=project_dir)
    except KeyboardInterrupt:
        console.print("\n[yellow]Shutting down...[/yellow]")
    except FileNotFoundError:
        console.print("[red]Error:[/red] Streamlit not installed")
        console.print("Install with: pip install streamlit")


# ============================================================================
# Main Entry Point
# ============================================================================

if __name__ == '__main__':
    cli(obj={})
