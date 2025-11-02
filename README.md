# Jungle Viewer 🌴

Multi-source conversation browser and analyzer. Import, organize, tag, and export conversations from ChatGPT, Google Drive, and Bear notes.

## Features

- **Multi-Source Import**: Import from ChatGPT, Google Drive/Docs, and Bear notes
- **CLI Interface**: Powerful command-line tool for all operations
- **YAML Configuration**: Flexible configuration with environment variable substitution
- **Markdown Export**: Export to generic markdown, Obsidian, or Bear formats
- **SQLite Database**: Fast, local storage with full-text search
- **Auto-Tagging**: Automatic topic extraction and categorization (coming soon)
- **Similarity Search**: Find related conversations using embeddings (coming soon)
- **Web UI**: Optional Streamlit interface for browsing (coming soon)

## Installation

```bash
# Clone the repository
git clone https://github.com/zmainen/jungle.git
cd jungle

# Create conda environment
conda create -n jungle python=3.11
conda activate jungle

# Install dependencies
pip install -e .

# Set up environment variables
export OPENAI_API_KEY="sk-..."  # Optional, for embeddings

# Initialize database
jungle db init
```

## Quick Start

### Import ChatGPT Conversations

```bash
# Import from ChatGPT export
jungle import chatgpt /path/to/conversations.json
```

This will:
- Parse all conversations from the JSON export
- Export each to markdown with YAML frontmatter
- Store metadata in SQLite database
- Save files to `data/conversations/`

### View Statistics

```bash
# General statistics
jungle stats

# By model
jungle stats --by-model

# By tag
jungle stats --by-tag
```

### Configuration

```bash
# View current config
jungle config show

# Validate config
jungle config validate

# Edit config
jungle config edit
```

## Configuration

Edit `config.yaml` to configure:

- **Data sources**: Enable/disable ChatGPT, Google Drive, Bear
- **Storage paths**: Database location, output directories
- **OpenAI settings**: API key, embedding model
- **Topic categories**: Customize auto-tagging topics
- **UI preferences**: Streamlit port, theme, etc.

### Example: Enable Google Drive

```yaml
sources:
  google_drive:
    enabled: true
    credentials_path: "~/.secrets"
    folder_ids:
      - "your-folder-id-here"
```

## CLI Commands

### Import

```bash
jungle import chatgpt <json-file>       # Import ChatGPT conversations
jungle import google-drive --folder-id <ID>  # Import from Google Drive
jungle import bear --all                # Import all Bear notes
```

### Search & Discovery

```bash
jungle search "keyword"                 # Search conversations (coming soon)
jungle similar <conversation-id>       # Find similar conversations (coming soon)
```

### Tag Management

```bash
jungle tag list                        # List all tags (coming soon)
jungle tag add <id> <tag>             # Add tag to conversation (coming soon)
jungle tag auto                       # Auto-generate tags (coming soon)
```

### Export

```bash
jungle export --tag research --format obsidian  # Export by tag (coming soon)
jungle export --all --format bear               # Export all (coming soon)
```

### Database

```bash
jungle db init                        # Initialize database schema
jungle db backup                      # Backup database (coming soon)
jungle db restore <file>             # Restore from backup (coming soon)
```

### Launch UI

```bash
jungle ui                            # Launch Streamlit web interface (coming soon)
```

## Project Structure

```
jungle-viewer/
├── cli.py                 # Click CLI entry point
├── config.yaml           # YAML configuration
├── config_loader.py      # Configuration parser
├── setup.py              # Package setup
├── parsers/              # Source-specific parsers
│   ├── base_parser.py    # Abstract base
│   ├── chatgpt_parser.py # ChatGPT JSON parser
│   ├── google_drive_parser.py  # Google Drive API
│   └── bear_parser.py    # Bear SQLite parser
├── exporters/            # Markdown exporters
│   └── markdown_exporter.py  # Generic, Obsidian, Bear
├── storage/              # Data persistence
│   └── database.py       # SQLite interface
├── analysis/             # Analysis modules (coming soon)
│   ├── topic_analyzer.py
│   ├── similarity.py
│   └── stats.py
└── data/                 # Generated data (gitignored)
    ├── conversations/    # Markdown files
    ├── exports/         # Exported collections
    └── metadata.db      # SQLite database
```

## Data Format

Each conversation is exported as markdown with YAML frontmatter:

```markdown
---
title: "Conversation Title"
source: chatgpt
source_id: "uuid-here"
create_time: "2025-01-15T10:30:00Z"
model: "gpt-4o"
message_count: 42
tags:
  - technical
  - python
---

## User (2025-01-15 10:30)

Message content here...

## Assistant (2025-01-15 10:31)

Response content here...
```

## Development Status

### ✅ Completed (Phase 0 & 1)

- [x] YAML configuration system
- [x] Click-based CLI framework
- [x] Multi-source parser architecture
- [x] ChatGPT parser (tested with 1,200+ conversations)
- [x] Google Drive parser
- [x] Bear notes parser
- [x] SQLite database with multi-source support
- [x] Markdown exporters (generic, Obsidian, Bear)
- [x] ChatGPT import command
- [x] Statistics command
- [x] Package installation (`jungle` command)

### 🚧 In Progress (Phase 2 & 3)

- [ ] Topic analyzer with TF-IDF
- [ ] OpenAI embeddings for similarity
- [ ] Search commands
- [ ] Tag management commands
- [ ] Google Drive import implementation
- [ ] Bear import implementation

### 📋 Planned (Phase 4 & 5)

- [ ] Streamlit web UI
- [ ] Export commands
- [ ] Sync commands
- [ ] Full-text search
- [ ] Semantic search with embeddings
- [ ] Visualization pages

## Requirements

- Python 3.8+
- SQLite (included with Python)
- OpenAI API key (optional, for embeddings)
- Google Drive credentials (optional, for Google Drive import)
- Bear app (optional, for Bear import)

## Contributing

This is a personal project, but suggestions and improvements are welcome!

## License

MIT License

## Author

Zach Mainen
