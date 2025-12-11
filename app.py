"""Jungle Viewer - Streamlit Web UI

Multi-source entry browser and analyzer.
Browse, search, tag, and export entries from ChatGPT, Google Drive, and Bear notes.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
from pathlib import Path
import sqlite3
from typing import List, Dict, Any, Optional

from config_loader import ConfigLoader
from storage.database import Database


# Page configuration
st.set_page_config(
    page_title="Jungle Viewer",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)


# Load configuration
@st.cache_resource
def load_config():
    """Load configuration from YAML."""
    return ConfigLoader()


config = load_config()


# Database connection
@st.cache_resource
def get_database():
    """Get database connection."""
    return Database(str(config.database_path))


db = get_database()


# Minimal CSS styling
st.markdown("""
<link href="https://fonts.googleapis.com/icon?family=Material+Icons" rel="stylesheet">
<style>
.material-icons { font-family: 'Material Icons'; vertical-align: middle; margin-right: 8px; }
.stButton > button { text-align: left !important; padding: 0.5rem !important; white-space: nowrap !important;
    overflow: hidden !important; text-overflow: ellipsis !important; }
</style>
""", unsafe_allow_html=True)


# Helper functions
def get_stats() -> Dict[str, Any]:
    """Get overall statistics from database."""
    with db:
        cursor = db.conn.cursor()

        # Total entries
        total = cursor.execute("SELECT COUNT(*) FROM conversations").fetchone()[0]

        # By source
        by_source = cursor.execute("""
            SELECT source, COUNT(*) as count
            FROM conversations
            GROUP BY source
        """).fetchall()

        # By model (for ChatGPT)
        by_model = cursor.execute("""
            SELECT model, COUNT(*) as count
            FROM conversations
            WHERE model IS NOT NULL AND model != ''
            GROUP BY model
            ORDER BY count DESC
        """).fetchall()

        # Date range
        date_range = cursor.execute("""
            SELECT MIN(create_time) as min_date, MAX(create_time) as max_date
            FROM conversations
            WHERE create_time IS NOT NULL
        """).fetchone()

        # Average message count
        avg_messages = cursor.execute("""
            SELECT AVG(message_count) as avg
            FROM conversations
            WHERE message_count > 0
        """).fetchone()[0] or 0

        # Tags
        tag_count = cursor.execute("SELECT COUNT(*) FROM tags").fetchone()[0]

        return {
            'total': total,
            'by_source': dict(by_source) if by_source else {},
            'by_model': dict(by_model) if by_model else {},
            'date_range': date_range,
            'avg_messages': round(avg_messages, 1),
            'tag_count': tag_count
        }


def get_timeline_data() -> pd.DataFrame:
    """Get timeline data for entries per month."""
    with db:
        cursor = db.conn.cursor()
        data = cursor.execute("""
            SELECT
                strftime('%Y-%m', create_time) as month,
                COUNT(*) as count
            FROM conversations
            WHERE create_time IS NOT NULL
            GROUP BY month
            ORDER BY month
        """).fetchall()

        if data:
            df = pd.DataFrame(data, columns=['month', 'count'])
            df['month'] = pd.to_datetime(df['month'])
            return df
        return pd.DataFrame(columns=['month', 'count'])


def get_entries(
    search: str = "",
    source_filter: List[str] = None,
    model_filter: List[str] = None,
    date_range: tuple = None,
    limit: int = 50,
    offset: int = 0
) -> List[Dict[str, Any]]:
    """Get entries with filters."""
    with db:
        # Use full-text search if search query provided
        if search:
            # Get FTS results
            fts_results = db.search_full_text(search, limit=limit * 2)  # Get more to filter

            # Apply additional filters
            filtered = []
            for entry in fts_results:
                # Source filter
                if source_filter and entry['source'] not in source_filter:
                    continue

                # Model filter
                if model_filter and entry.get('model') not in model_filter:
                    continue

                # Date range filter
                if date_range and entry.get('create_time'):
                    create_time = datetime.fromisoformat(entry['create_time'])
                    start, end = date_range
                    if not (start <= create_time <= end):
                        continue

                filtered.append(entry)

                if len(filtered) >= limit:
                    break

            return filtered

        # No search - use regular query with filters
        cursor = db.conn.cursor()

        query = "SELECT * FROM conversations WHERE 1=1"
        params = []

        if source_filter:
            placeholders = ','.join('?' * len(source_filter))
            query += f" AND source IN ({placeholders})"
            params.extend(source_filter)

        if model_filter:
            placeholders = ','.join('?' * len(model_filter))
            query += f" AND model IN ({placeholders})"
            params.extend(model_filter)

        if date_range:
            start, end = date_range
            query += " AND create_time BETWEEN ? AND ?"
            params.extend([start.isoformat(), end.isoformat()])

        query += " ORDER BY create_time DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        rows = cursor.execute(query, params).fetchall()

        return [dict(row) for row in rows]


def get_entry_content(file_path: str) -> str:
    """Read entry markdown content."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        return f"Error reading file: {e}"


def parse_markdown_messages(content: str) -> List[Dict[str, Any]]:
    """Parse markdown content into individual messages.

    Args:
        content: Markdown content with messages

    Returns:
        List of message dictionaries with role, content, timestamp
    """
    import re

    # Remove YAML frontmatter
    if content.startswith('---'):
        parts = content.split('---', 2)
        if len(parts) >= 3:
            content = parts[2].strip()

    # Split by message headings (## User, ## Assistant)
    # Pattern: ## Role (timestamp)
    pattern = r'^##\s+(User|Assistant|System)\s*(?:\(([^)]+)\))?\s*$'

    messages = []
    lines = content.split('\n')
    current_role = None
    current_timestamp = None
    current_content = []

    for line in lines:
        match = re.match(pattern, line)
        if match:
            # Save previous message
            if current_role is not None and current_content:
                messages.append({
                    'role': current_role.lower(),
                    'content': '\n'.join(current_content).strip(),
                    'timestamp': current_timestamp
                })

            # Start new message
            current_role = match.group(1)
            current_timestamp = match.group(2) if match.group(2) else None
            current_content = []
        else:
            # Add to current message content
            if current_role is not None:
                current_content.append(line)

    # Don't forget the last message
    if current_role is not None and current_content:
        messages.append({
            'role': current_role.lower(),
            'content': '\n'.join(current_content).strip(),
            'timestamp': current_timestamp
        })

    return messages


def render_chat_message(role: str, content: str, timestamp: str = None) -> str:
    """Render a single chat message as HTML.

    Args:
        role: Message role ('user', 'assistant', 'system')
        content: Message content (markdown)
        timestamp: Optional timestamp string

    Returns:
        HTML string for the message
    """
    # Convert markdown to HTML (simple approach - Streamlit will render it)
    # Choose icon based on role
    icons = {
        'user': 'account_circle',
        'assistant': 'smart_toy',
        'system': 'info'
    }
    icon = icons.get(role, 'chat')

    # Format timestamp
    time_str = f'<div class="message-timestamp">{timestamp}</div>' if timestamp else ''

    # Build HTML
    html = f'''
    <div class="message-container message-{role}">
        <div class="message-header">
            <span class="material-icons message-icon">{icon}</span>
            <span class="message-role">{role.capitalize()}</span>
        </div>
        <div class="message-bubble">
            {content}
        </div>
        {time_str}
    </div>
    '''

    return html


def render_source_badge(source: str) -> str:
    """Render source badge HTML with Material icon."""
    source_config = {
        'chatgpt': {'name': 'ChatGPT', 'icon': 'smart_toy'},
        'google_drive': {'name': 'Google Drive', 'icon': 'cloud'},
        'bear': {'name': 'Bear', 'icon': 'note'}
    }
    config = source_config.get(source, {'name': source, 'icon': 'source'})
    return f'''<span class="source-badge source-{source}">
        <span class="material-icons">{config['icon']}</span>
        {config['name']}
    </span>'''


def render_metadata_sidebar(entry: Dict[str, Any]):
    """Render metadata sidebar using Streamlit components.

    Args:
        entry: Entry dictionary with metadata
    """
    # Format dates
    create_date = ""
    if entry.get('create_time'):
        try:
            dt = datetime.fromisoformat(entry['create_time'])
            create_date = dt.strftime('%b %d, %Y at %I:%M %p')
        except:
            create_date = entry['create_time']

    update_date = ""
    if entry.get('update_time'):
        try:
            dt = datetime.fromisoformat(entry['update_time'])
            update_date = dt.strftime('%b %d, %Y at %I:%M %p')
        except:
            update_date = entry['update_time']

    # Container styling
    st.markdown("""
        <div style="position: sticky; top: 1rem; background: white; border: 1px solid #e2e8f0;
                    border-radius: 12px; padding: 1.5rem; box-shadow: 0 2px 8px rgba(0,0,0,0.08);">
    """, unsafe_allow_html=True)

    # Title
    st.markdown(f"### {entry.get('title', 'Untitled')}")

    # Source badge
    st.markdown(render_source_badge(entry.get('source', 'unknown')), unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)

    # Model
    if entry.get('model'):
        st.markdown(f"**Model:** {entry['model']}")

    # Created
    if create_date:
        st.markdown(f"**Created:** {create_date}")

    # Updated
    if update_date and update_date != create_date:
        st.markdown(f"**Updated:** {update_date}")

    # Message count
    if entry.get('message_count'):
        st.markdown(f"**Messages:** {entry['message_count']}")

    # Word count
    if entry.get('word_count'):
        st.markdown(f"**Words:** {entry['word_count']:,}")

    # Original URL
    if entry.get('url'):
        st.markdown(f"[View Original]({entry['url']})")

    # Close container
    st.markdown("</div>", unsafe_allow_html=True)


# Sidebar navigation
st.sidebar.markdown("""
    <h1 style='text-align: center; margin-bottom: 2rem; color: #667eea; font-size: 1.8rem;'>
        <span class="material-icons" style="font-size: 32px; vertical-align: middle;">article</span>
        Jungle Viewer
    </h1>
""", unsafe_allow_html=True)

page = st.sidebar.radio(
    "Navigation",
    ["Dashboard", "Browse & Search", "Tag Management", "Export"],
    label_visibility="collapsed",
    format_func=lambda x: {
        "Dashboard": "📈 Dashboard",
        "Browse & Search": "🔍 Browse & Search",
        "Tag Management": "🏷️  Tag Management",
        "Export": "📤 Export"
    }[x]
)


# ============================================================================
# DASHBOARD PAGE
# ============================================================================
if page == "Dashboard":
    st.markdown('<h1><span class="material-icons page-icon">dashboard</span>Dashboard</h1>', unsafe_allow_html=True)
    st.markdown("Overview of your entries across all sources")
    st.markdown("")

    # Get statistics
    stats = get_stats()

    # Top metrics
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Total Entries", f"{stats['total']:,}")

    with col2:
        st.metric("Avg Messages", stats['avg_messages'])

    with col3:
        st.metric("Tags", stats['tag_count'])

    with col4:
        sources_count = len(stats['by_source'])
        st.metric("Active Sources", sources_count)

    st.markdown("---")

    # Source breakdown
    if stats['by_source']:
        st.markdown('<h2><span class="material-icons" style="vertical-align: middle; margin-right: 8px; color: #667eea;">source</span>Entries by Source</h2>', unsafe_allow_html=True)
        col1, col2 = st.columns([2, 1])

        with col1:
            # Pie chart
            source_df = pd.DataFrame([
                {'Source': k.replace('_', ' ').title(), 'Count': v}
                for k, v in stats['by_source'].items()
            ])
            fig = px.pie(
                source_df,
                values='Count',
                names='Source',
                title="Source Distribution",
                color_discrete_sequence=px.colors.qualitative.Set3
            )
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            st.markdown("### Counts")
            for source, count in stats['by_source'].items():
                st.markdown(f"**{source.replace('_', ' ').title()}:** {count:,}")

    st.markdown("---")

    # Model distribution (for ChatGPT entries)
    if stats['by_model']:
        st.markdown('<h2><span class="material-icons" style="vertical-align: middle; margin-right: 8px; color: #667eea;">smart_toy</span>ChatGPT Model Distribution</h2>', unsafe_allow_html=True)
        col1, col2 = st.columns([2, 1])

        with col1:
            model_df = pd.DataFrame([
                {'Model': k, 'Count': v}
                for k, v in sorted(stats['by_model'].items(), key=lambda x: x[1], reverse=True)
            ])
            fig = px.bar(
                model_df,
                x='Model',
                y='Count',
                title="Entries by Model",
                color='Model',
                color_discrete_sequence=px.colors.qualitative.Pastel
            )
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            st.markdown("### Top Models")
            for i, (model, count) in enumerate(sorted(stats['by_model'].items(), key=lambda x: x[1], reverse=True)[:5], 1):
                pct = (count / stats['total']) * 100
                st.markdown(f"**{i}. {model}:** {count:,} ({pct:.1f}%)")

    st.markdown("---")

    # Timeline
    st.markdown('<h2><span class="material-icons" style="vertical-align: middle; margin-right: 8px; color: #667eea;">timeline</span>Entry Timeline</h2>', unsafe_allow_html=True)
    timeline_df = get_timeline_data()

    if not timeline_df.empty:
        fig = px.line(
            timeline_df,
            x='month',
            y='count',
            title="Entries Created Over Time",
            labels={'month': 'Month', 'count': 'Number of Entries'}
        )
        fig.update_traces(mode='lines+markers')
        st.plotly_chart(fig, use_container_width=True)

        # Date range info
        if stats['date_range'] and stats['date_range'][0]:
            min_date = stats['date_range'][0]
            max_date = stats['date_range'][1]
            st.info(f"Date range: {min_date} to {max_date}")
    else:
        st.info("No timeline data available")


# ============================================================================
# BROWSE & SEARCH PAGE
# ============================================================================
elif page == "Browse & Search":
    st.markdown('<h1><span class="material-icons page-icon">search</span>Browse & Search</h1>', unsafe_allow_html=True)

    # Sidebar filters
    st.sidebar.markdown('<h3 style="margin-top: 1rem;"><span class="material-icons" style="vertical-align: middle; font-size: 20px; margin-right: 8px;">filter_list</span>Filters</h3>', unsafe_allow_html=True)

    # Search box
    search_query = st.sidebar.text_input("Search", placeholder="Search titles...")

    # Source filter
    stats = get_stats()
    available_sources = list(stats['by_source'].keys())
    source_filter = st.sidebar.multiselect(
        "Source",
        options=available_sources,
        default=available_sources
    )

    # Model filter (if ChatGPT is selected)
    model_filter = None
    if 'chatgpt' in source_filter and stats['by_model']:
        available_models = list(stats['by_model'].keys())
        model_filter = st.sidebar.multiselect(
            "Model",
            options=available_models,
            default=[]
        )
        if not model_filter:
            model_filter = None

    # Date range filter
    use_date_filter = st.sidebar.checkbox("Filter by date")
    date_range = None
    if use_date_filter and stats['date_range'] and stats['date_range'][0]:
        min_date = datetime.fromisoformat(stats['date_range'][0]).date()
        max_date = datetime.fromisoformat(stats['date_range'][1]).date()

        start_date = st.sidebar.date_input("From", value=min_date, min_value=min_date, max_value=max_date)
        end_date = st.sidebar.date_input("To", value=max_date, min_value=min_date, max_value=max_date)

        date_range = (datetime.combine(start_date, datetime.min.time()),
                     datetime.combine(end_date, datetime.max.time()))

    # Pagination
    st.sidebar.markdown("---")
    page_size = st.sidebar.select_slider(
        "Entries per page",
        options=[10, 25, 50, 100, 200],
        value=50
    )

    # Get entries
    entries = get_entries(
        search=search_query,
        source_filter=source_filter,
        model_filter=model_filter,
        date_range=date_range,
        limit=page_size,
        offset=0
    )

    # Use session state to track selected entry
    if 'selected_entry_index' not in st.session_state:
        st.session_state.selected_entry_index = 0

    # Ensure index is within bounds
    if st.session_state.selected_entry_index >= len(entries) and entries:
        st.session_state.selected_entry_index = 0

    # MESSAGE LIST IN SIDEBAR
    st.sidebar.markdown("---")
    st.sidebar.markdown(f'<h3 style="margin-top: 1rem;"><span class="material-icons" style="vertical-align: middle; font-size: 20px; margin-right: 8px;">chat</span>Messages ({len(entries)})</h3>', unsafe_allow_html=True)

    if entries:
        # Render message list in sidebar
        for i, entry in enumerate(entries):
            is_selected = (i == st.session_state.selected_entry_index)

            # Single-line button label - just the title
            title = entry['title'][:35] + "..." if len(entry['title']) > 35 else entry['title']

            # Use a button for each list item
            if st.sidebar.button(
                title,
                key=f"msg_{i}",
                use_container_width=True,
                type="primary" if is_selected else "secondary"
            ):
                st.session_state.selected_entry_index = i
                st.rerun()

    # MAIN CONTENT AREA
    if entries:
        # Get selected entry
        entry = entries[st.session_state.selected_entry_index]

        # Two-column layout: Content (70%) | Metadata (30%)
        content_col, meta_col = st.columns([7, 3])

        with content_col:
            # Chat bubble display
            if entry['file_path']:
                content = get_entry_content(entry['file_path'])
                messages = parse_markdown_messages(content)

                if messages:
                    # Render in chat format
                    st.markdown('<div class="chat-container">', unsafe_allow_html=True)

                    for msg in messages:
                        # Icon
                        icons = {'user': 'account_circle', 'assistant': 'smart_toy', 'system': 'info'}
                        icon = icons.get(msg['role'], 'chat')

                        # Header
                        if msg['role'] == 'user':
                            header_html = f'''
                            <div style="text-align: right; margin-bottom: 0.5rem;">
                                <span style="font-size: 0.85rem; font-weight: 600; color: #4a5568;">
                                    <span class="material-icons" style="font-size: 18px; vertical-align: middle;">{icon}</span>
                                    {msg['role'].capitalize()}
                                </span>
                            </div>
                            '''
                        else:
                            header_html = f'''
                            <div style="margin-bottom: 0.5rem;">
                                <span style="font-size: 0.85rem; font-weight: 600; color: #4a5568;">
                                    <span class="material-icons" style="font-size: 18px; vertical-align: middle;">{icon}</span>
                                    {msg['role'].capitalize()}
                                </span>
                            </div>
                            '''

                        st.markdown(header_html, unsafe_allow_html=True)

                        # Message bubble with proper styling
                        if msg['role'] == 'user':
                            st.markdown(f'''
                            <div style="display: flex; justify-content: flex-end; margin-bottom: 1.5rem;">
                                <div style="max-width: 85%; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 1rem 1.25rem; border-radius: 18px; border-bottom-right-radius: 4px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                    {msg['content']}
                                </div>
                            </div>
                            ''', unsafe_allow_html=True)
                        else:
                            st.markdown(f'''
                            <div style="display: flex; justify-content: flex-start; margin-bottom: 1.5rem;">
                                <div style="max-width: 85%; background: #f7f9fc; color: #1a202c; padding: 1rem 1.25rem; border-radius: 18px; border-bottom-left-radius: 4px; border: 1px solid #e2e8f0; box-shadow: 0 2px 4px rgba(0,0,0,0.08);">
                                    {msg['content']}
                                </div>
                            </div>
                            ''', unsafe_allow_html=True)

                        # Timestamp
                        if msg.get('timestamp'):
                            if msg['role'] == 'user':
                                st.markdown(f'<div style="text-align: right; font-size: 0.75rem; color: #999; margin-top: -1rem; margin-bottom: 1rem;">{msg["timestamp"]}</div>', unsafe_allow_html=True)
                            else:
                                st.markdown(f'<div style="font-size: 0.75rem; color: #999; margin-top: -1rem; margin-bottom: 1rem;">{msg["timestamp"]}</div>', unsafe_allow_html=True)

                    st.markdown('</div>', unsafe_allow_html=True)
                else:
                    # Fallback to raw content if parsing fails
                    st.markdown(content)

        with meta_col:
            # Metadata panel
            render_metadata_sidebar(entry)

            # Download button
            if entry['file_path']:
                content = get_entry_content(entry['file_path'])
                st.download_button(
                    "Download Markdown",
                    data=content,
                    file_name=f"{entry['source_id'] or entry['id']}.md",
                    mime="text/markdown",
                    type="primary",
                    use_container_width=True
                )
    else:
        st.info("No entries found. Try adjusting your filters.")


# ============================================================================
# TAG MANAGEMENT PAGE
# ============================================================================
elif page == "Tag Management":
    st.markdown('<h1><span class="material-icons page-icon">label</span>Tag Management</h1>', unsafe_allow_html=True)
    st.info("Tag management features coming soon! Auto-tagging and manual tag editing will be implemented in Phase 2.")

    # Show current tags if any exist
    with db:
        cursor = db.conn.cursor()
        tags = cursor.execute("SELECT * FROM tags ORDER BY name").fetchall()

        if tags:
            st.markdown('<h3><span class="material-icons" style="vertical-align: middle; font-size: 20px; margin-right: 8px;">local_offer</span>Current Tags</h3>', unsafe_allow_html=True)
            tag_df = pd.DataFrame([dict(t) for t in tags])
            st.dataframe(tag_df, use_container_width=True)
        else:
            st.markdown("No tags in database yet.")


# ============================================================================
# EXPORT PAGE
# ============================================================================
elif page == "Export":
    st.markdown('<h1><span class="material-icons page-icon">file_download</span>Export</h1>', unsafe_allow_html=True)
    st.info("Export features coming soon! You'll be able to select entries by tag, date, or source and export to Obsidian, Bear, or generic Markdown formats.")

    st.markdown("""
    <h3><span class="material-icons" style="vertical-align: middle; font-size: 20px; margin-right: 8px;">pending_actions</span>Planned Export Features</h3>
    """, unsafe_allow_html=True)

    st.markdown("""
    - **Export by tag:** Select one or more tags to export
    - **Export by date range:** Export entries within a specific time period
    - **Export by source:** Export all entries from a specific source
    - **Multiple formats:**
        - Generic Markdown (portable)
        - Obsidian (with wikilinks and dataview)
        - Bear (with inline tags)
    - **Bulk export:** Export multiple entries as a ZIP file
    - **Preview before export:** See what you're exporting
    """)


# Footer
st.sidebar.markdown("---")
st.sidebar.markdown(f"""
    <div style='text-align: center; color: #888; font-size: 0.8rem;'>
        <p>Jungle Viewer v0.1.0</p>
        <p>Database: {config.database_path.name}</p>
    </div>
""", unsafe_allow_html=True)
