# Jungle Viewer - Project Plan

## Project Overview

**Goal:** Create a CLI-based tool with optional web UI to browse, organize, tag, and export conversations from multiple sources (ChatGPT, Google Drive/Docs, Bear notes).

**Location:** `~/python/jungle-viewer/`

**Output:** `~/python/jungle-viewer/data/` (supports multiple conversation sources)

**Interfaces:**

- **CLI**: Click-based command-line interface for imports, analysis, and automation
- **Web UI**: Streamlit-based web interface for interactive browsing (optional)

## Key Features

1. **Multi-Source Import** - Import from ChatGPT, Google Drive/Docs, and Bear notes
2. **CLI Interface** - Command-line tool for all operations (import, sync, search, tag, export)
3. **YAML Configuration** - Flexible configuration with environment variable substitution
4. **Parse & Convert** - Parse various formats → Markdown files with YAML frontmatter
5. **Auto-Tagging** - Automatic topic extraction and categorization using TF-IDF
6. **Similarity Analysis** - Find related conversations using OpenAI embeddings
7. **Interactive Browser** - Streamlit web UI for browsing, filtering, searching
8. **Tag Management** - Add/edit/remove tags, bulk operations (CLI + UI)
9. **Visualizations** - Timeline, topic clusters, tag clouds, activity heatmap
10. **Export** - Export to Obsidian, Bear, or generic Markdown

## Architecture

```
jungle-viewer/
├── cli.py                # Click CLI entry point ✅
├── config.yaml           # YAML configuration ✅
├── config_loader.py      # Load/validate YAML config ✅
├── parsers/              # Parse various formats → structured data
│   ├── __init__.py       ✅
│   ├── base_parser.py    # Abstract base for all parsers ✅
│   ├── chatgpt_parser.py # Parse ChatGPT conversations.json
│   ├── google_drive_parser.py  # Parse Google Drive/Docs ✅
│   └── bear_parser.py    # Parse Bear notes ✅
├── exporters/            # Export to various MD formats
│   ├── __init__.py       ✅
│   ├── markdown_exporter.py   # Generic MD with YAML frontmatter
│   ├── obsidian_exporter.py   # Obsidian-specific formatting
│   └── bear_exporter.py       # Bear-specific formatting
├── analysis/             # Topic extraction, similarity, stats
│   ├── __init__.py       ✅
│   ├── topic_analyzer.py      # TF-IDF keyword extraction & categorization
│   ├── similarity.py          # OpenAI embeddings + cosine similarity
│   └── stats.py               # Generate statistics
├── storage/              # Data persistence
│   ├── __init__.py       ✅
│   ├── database.py            # SQLite interface for tags/metadata
│   └── file_manager.py        # Manage MD files, sync with DB
├── data/                 # Output directory (gitignored)
│   ├── conversations/         # Individual MD files
│   ├── exports/               # Exported collections
│   ├── backups/               # Database backups
│   └── metadata.db            # SQLite database
├── app.py                # Streamlit web UI
├── convert.py            # Legacy conversion script (deprecated)
├── config.py             # Old config (deprecated - use config.yaml)
├── requirements.txt      # Python dependencies ✅
├── PLAN.md              # This file
└── README.md            # Setup and usage instructions
```

## Current Status

### ✅ Completed (Phase 0: CLI & Configuration)

1. **Project Structure** - Created directory structure
2. **YAML Configuration** - Created `config.yaml` with multi-source settings
3. **Config Loader** - Created `config_loader.py` with environment variable substitution
4. **CLI Framework** - Created `cli.py` with Click command structure
5. **Requirements** - Updated `requirements.txt` with all dependencies
6. **Base Parser** - Created `base_parser.py` with multi-source support
7. **Google Drive Parser** - Created `google_drive_parser.py` for Google Docs import
8. **Bear Parser** - Created `bear_parser.py` for Bear notes import

### 🚧 In Progress

- Setting up database schema for multi-source support

### ⏳ To Do

1. **Parser Module**
   - ChatGPT parser (`parsers/chatgpt_parser.py`)
   - Update parser `__init__.py` to export all parsers
2. **Database Schema**
   - Update `storage/database.py` with multi-source support
   - Add `sources` table
   - Add `source` and `source_id` columns to conversations
3. **Exporters**
   - Markdown exporter (generic)
   - Obsidian exporter
   - Bear exporter
4. **Analysis Module**
   - Topic analyzer with auto-tagging
   - Similarity engine with embeddings
   - Statistics generator
5. **CLI Implementation**
   - Implement import commands (chatgpt, google-drive, bear)
   - Implement sync commands
   - Implement search/tag/export commands
6. **Streamlit App** (`app.py`)
   - Update to use YAML config
   - Add source filtering
   - Dashboard page
   - Browse & Search page
   - Visualizations page
   - Tag Management page
   - Export page
7. **Testing & Documentation**
   - Test imports from all sources
   - Create README with usage examples
   - Test CLI commands

## Data Sources

### ChatGPT Export

**Location:** `/Users/zach/Downloads/extracted/`

**Key Files:**

- `conversations.json` (97MB) - All 1,205 conversations in JSON format
- `chat.html` (99MB) - Pre-built HTML interface (reference)
- `user.json` - User profile metadata
- Various image attachments and audio directories

**Conversation Statistics:**

- Total: 1,205 conversations
- Date range: Dec 25, 2022 - Oct 31, 2025
- Average length: 18.5 messages
- Longest: 995 messages ("Wizardry Integration Stack")
- Models: gpt-4o (54%), gpt-5 (7%), gpt-4 (5%), o1-preview, o3, others

### Google Drive

**Setup:** Configure in `config.yaml`

- Requires Google Drive API credentials
- Can import Google Docs, .txt, and .md files
- Specify folder IDs to monitor
- Supports continuous sync

### Bear Notes

**Database:** `~/Library/Group Containers/9K33E3U3T4.net.shinyfrog.bear/Application Data/database.sqlite`

**Features:**

- Direct SQLite access to Bear's database
- Preserves Bear's #tag format
- Filter by tags or import all notes
- Exclude archived/trashed notes

## Technical Specifications

### Auto-Tagging Strategy

1. **Keyword Extraction** - Use TF-IDF to extract top keywords per conversation
2. **Topic Categorization** - Map keywords to predefined categories:
   - technical, research, neuroscience, philosophy, writing, personal, work, education
3. **Metadata Tags** - Add temporal (year/month), model, length category
4. **Output** - 3-7 auto-generated tags per conversation
5. **User Editable** - All tags can be modified via UI

### Embeddings Approach

**Model:** OpenAI `text-embedding-3-small` (1536 dimensions)

**Strategy:**
- Embed conversation summaries (title + first/last messages, ~200 tokens each)
- Store embeddings in SQLite for fast retrieval
- Compute cosine similarity for relatedness
- Cache to avoid regeneration

**Cost Estimate:**
- 1,205 conversations × 200 tokens ≈ 240K tokens
- At $0.02 per 1M tokens ≈ $0.005 one-time cost

**Similarity Features:**
- Find N most similar conversations (default: 10)
- Minimum similarity threshold (default: 0.5)
- Group related conversations
- Visualize similarity network

### Markdown Format

**Frontmatter (YAML):**
```yaml
---
title: "Conversation Title"
conversation_id: "uuid-here"
create_time: "2025-01-15T10:30:00Z"
update_time: "2025-01-15T12:45:00Z"
model: "gpt-4o"
message_count: 42
tags:
  - technical
  - python
  - 2025
  - medium-length
---
```

**Body Format:**
```markdown
## User (2025-01-15 10:30)

Message content here...

## Assistant (2025-01-15 10:31)

Response content here...
```

### Database Schema

**Tables:**

1. **conversations**
   - id (PRIMARY KEY)
   - conversation_id (UNIQUE, from ChatGPT)
   - title
   - create_time
   - update_time
   - model
   - message_count
   - file_path
   - is_archived
   - is_starred (user-added)
   - is_favorite (user-added)

2. **tags**
   - id (PRIMARY KEY)
   - name (UNIQUE)
   - color (optional, for UI)
   - is_auto_generated (boolean)

3. **conversation_tags**
   - conversation_id (FK)
   - tag_id (FK)
   - PRIMARY KEY (conversation_id, tag_id)

4. **embeddings**
   - conversation_id (FK, PRIMARY KEY)
   - embedding (BLOB, pickled numpy array)
   - generated_at (timestamp)

### Streamlit App Pages

#### 1. 📊 Dashboard
- Overview statistics cards
- Timeline chart (conversations per month)
- Model usage pie chart
- Tag cloud visualization
- Activity heatmap

#### 2. 🔍 Browse & Search
**Sidebar Filters:**
- Date range slider
- Message count range
- Model multi-select
- Tag multi-select
- Full-text search box
- Archived toggle
- Favorites toggle

**Main Area:**
- Sortable table (title, date, length, model, tags)
- Pagination (50 per page)
- Row selection for bulk operations
- Click to preview conversation

**Preview Pane:**
- Full conversation display
- Tag editor (add/remove tags)
- Similar conversations list
- Star/favorite button
- Export button

#### 3. 🎯 Visualizations
- Topic clusters (2D scatter plot from embeddings using UMAP/t-SNE)
- Length distribution histogram
- Activity heatmap (month × year)
- Model usage over time (line chart)
- Tag co-occurrence network graph

#### 4. 🏷️ Tag Management
- All tags with counts
- Rename/merge/delete operations
- Bulk tagging interface
- Auto-tag suggestions for untagged conversations
- Tag statistics and distribution

#### 5. 🔗 Relatedness Explorer
- Select a conversation
- Display similarity scores
- Interactive network graph
- Create collections of related conversations

#### 6. 📤 Export
- Filter/select conversations to export
- Choose format (Obsidian/Bear/Generic)
- Preview export
- Download as ZIP or save to directory
- Batch export by tag/date/etc.

## Configuration Settings

**File:** `config.yaml` (YAML format with environment variable substitution)

**Key Settings:**

- **Sources**: Enable/disable ChatGPT, Google Drive, Bear
- **Storage**: Data directories and database location
- **OpenAI**: API key (from `$OPENAI_API_KEY`), embedding model
- **Analysis**: Auto-tagging settings, similarity thresholds
- **Topics**: Predefined keyword mappings for categorization
- **UI**: Streamlit port, theme, display settings
- **Export**: Default formats, output options

**Environment Variables:**

- `OPENAI_API_KEY` - Required for embeddings
- `GOOGLE_DRIVE_CREDENTIALS` - For Google Drive import

**Configuration Management:**

```bash
jungle config show              # View current config
jungle config validate          # Check config validity
jungle config edit             # Open in editor
```

## CLI Usage

### Import Commands

```bash
# Import ChatGPT conversations
jungle import chatgpt /path/to/conversations.json

# Import from Google Drive
jungle import google-drive --folder-id <FOLDER_ID>

# Import from Bear (all notes)
jungle import bear --all

# Import specific Bear tags
jungle import bear --tags "journal,research,notes"
```

### Sync Commands

```bash
# Sync all enabled sources
jungle sync all

# Sync specific source
jungle sync chatgpt /path/to/conversations.json
jungle sync google-drive
jungle sync bear
```

### Search & Discovery

```bash
# Search conversations
jungle search "machine learning" --tag technical --limit 20

# Find similar conversations
jungle similar <conversation-id> --top-n 10
```

### Tag Management

```bash
# List all tags
jungle tag list --sort count

# Add tags to conversation
jungle tag add <conversation-id> python research

# Auto-generate tags for all conversations
jungle tag auto --dry-run
jungle tag auto  # Actually generate
```

### Export

```bash
# Export single conversation
jungle export --conversation-id <id> --format obsidian

# Export by tag
jungle export --tag research --format bear --output ~/exports

# Export all
jungle export --all --format generic --output ~/exports
```

### Statistics

```bash
# General stats
jungle stats

# Stats by source
jungle stats --by-source

# Stats by tag
jungle stats --by-tag

# Timeline view
jungle stats --timeline
```

### Database Management

```bash
# Initialize database
jungle db init

# Backup database
jungle db backup

# Restore from backup
jungle db restore backup.db
```

### Launch Web UI

```bash
# Launch Streamlit interface
jungle ui

# Custom port
jungle ui --port 8080

# Headless mode
jungle ui --no-browser
```

## Implementation Order

### Phase 0: CLI & Configuration ✅ COMPLETED

1. Create `config.yaml` with YAML configuration
2. Create `config_loader.py` for parsing and validation
3. Create `cli.py` with Click command structure
4. Update `requirements.txt` with new dependencies
5. Create `base_parser.py` with multi-source support
6. Create `google_drive_parser.py` for Google Drive import
7. Create `bear_parser.py` for Bear notes import

### Phase 1: Core Infrastructure (3-4 hours)

1. Create `parsers/chatgpt_parser.py`
   - Parse conversations.json
   - Extract all metadata
   - Handle edge cases
2. Update `storage/database.py`
   - Multi-source SQLite schema
   - Add `sources` table
   - Add source fields to conversations
   - CRUD operations
   - Query helpers
3. Create `exporters/markdown_exporter.py`
   - Generate YAML frontmatter
   - Format conversation content
   - Save to file

### Phase 2: Analysis (2-3 hours)

1. Create `analysis/topic_analyzer.py`
   - TF-IDF keyword extraction
   - Topic categorization
   - Auto-tag generation
2. Create `analysis/similarity.py`
   - OpenAI API integration
   - Embedding generation
   - Similarity computation
3. Create `analysis/stats.py`
   - Aggregate statistics
   - Time series data
   - Tag frequency

### Phase 3: CLI Implementation (3-4 hours)

1. Implement import commands
   - `jungle import chatgpt`
   - `jungle import google-drive`
   - `jungle import bear`
2. Implement sync commands
3. Implement search/tag/export commands
4. Add progress bars with Rich
5. Error handling and logging

### Phase 4: Streamlit UI (3-4 hours)

1. Update `app.py` to use `config.yaml`
2. Add source filtering throughout UI
3. Implement Dashboard page
4. Implement Browse & Search page
5. Implement Tag Management page
6. Implement Visualizations page
7. Implement Export page

### Phase 5: Testing & Documentation (2-3 hours)

1. Test ChatGPT import
2. Test Google Drive import (if credentials available)
3. Test Bear import
4. Test all CLI commands
5. Create comprehensive README.md
6. Add usage examples
7. Document setup for each data source

**Total Estimated Time:** 13-18 hours

## Dependencies

**Python Packages:**

- **Web UI**: `streamlit`
- **CLI**: `click`, `click-log`, `rich` (beautiful terminal output)
- **AI & Analysis**: `openai`, `scikit-learn`, `nltk`
- **Data Processing**: `pandas`, `numpy`, `python-dateutil`
- **Visualization**: `plotly`
- **Configuration**: `pyyaml`, `python-dotenv`
- **Google Drive**: `google-auth`, `google-auth-oauthlib`, `google-api-python-client`
- **Database**: `sqlalchemy` (optional, for better DB management)

**External Services:**

- **OpenAI API** (embeddings) - Requires `OPENAI_API_KEY` environment variable
- **Google Drive API** (optional) - Requires credentials for Google Drive import
- **Bear App** (optional) - Direct SQLite access, no API needed

## Environment Setup

```bash
cd ~/python/jungle-viewer

# Create conda environment
conda create -n jungle-viewer python=3.11
conda activate jungle-viewer

# Install dependencies
pip install -r requirements.txt

# Set up environment variables (add to ~/.secrets or .env)
export OPENAI_API_KEY="sk-..."

# (Optional) Set up Google Drive credentials
export GOOGLE_DRIVE_CREDENTIALS="path/to/credentials.json"

# Test configuration
python cli.py config validate

# Initialize database
python cli.py db init
```

## Usage Workflow

### Initial Setup (One-time)

```bash
# 1. Configure sources in config.yaml
vim config.yaml  # or use: python cli.py config edit

# 2. Import from ChatGPT
python cli.py import chatgpt /Users/zach/Downloads/extracted/conversations.json
# This will:
# - Parse 1,205 conversations
# - Generate auto-tags
# - Create embeddings (~$0.01 cost)
# - Export to markdown files
# - Populate SQLite database

# 3. (Optional) Import from Google Drive
python cli.py import google-drive --folder-id <YOUR_FOLDER_ID>

# 4. (Optional) Import from Bear
python cli.py import bear --all
```

### Daily CLI Usage

```bash
# Search conversations
python cli.py search "machine learning"

# Find similar conversations
python cli.py similar <conversation-id>

# View statistics
python cli.py stats

# Export conversations
python cli.py export --tag research --format obsidian
```

### Web UI Usage

```bash
# Launch Streamlit interface
python cli.py ui

# Or directly
streamlit run app.py

# Opens browser at http://localhost:8501
# Browse, search, tag, and export conversations
```

## Export Formats

### Generic Markdown
- Standard YAML frontmatter
- Clean markdown formatting
- Portable to any system

### Obsidian
- Dataview-compatible frontmatter
- Wikilink cross-references [[conversation]]
- Tag format: #tag
- Automatic backlinks

### Bear
- Inline #tags
- Bear-specific formatting
- X-callback-url for import

## Future Enhancements

**Possible additions:**
- Support for other chat exports (Claude, Notion, etc.)
- AI-powered conversation summarization
- Semantic search using embeddings
- Conversation threading/grouping
- Export to Notion database
- React frontend (if Streamlit limitations found)
- Multi-user support
- Cloud deployment option

## Notes for Resuming Work

**Next Steps:**
1. Activate conda environment: `conda activate markdown-viewer` (or create it)
2. Install dependencies: `pip install -r requirements.txt`
3. Start with Phase 1: Create the parser module
4. Work through phases sequentially
5. Test after each major component

**Important Files to Reference:**
- Data source: `/Users/zach/Downloads/extracted/conversations.json`
- Config: `~/python/markdown-viewer/config.py`
- This plan: `~/python/markdown-viewer/PLAN.md`

**Quick Start Command:**
```bash
cd ~/python/markdown-viewer
# Continue implementation from Phase 1...
```

## Cost Estimates

**OpenAI API:**
- Embeddings (one-time): ~$0.01
- Future re-embedding (if needed): ~$0.01 per run

**Development Time:** 10-12 hours total

**Total Cost:** < $0.05

---

**Last Updated:** 2025-11-02
**Status:** Project structure created, ready for Phase 1 implementation
