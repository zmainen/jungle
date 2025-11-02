"""Markdown exporter for conversations.

Exports conversations to markdown files with YAML frontmatter.
"""
import yaml
from pathlib import Path
from datetime import datetime
from typing import Optional, List
import re

from parsers.base_parser import Conversation, Message


class MarkdownExporter:
    """Export conversations to markdown format with YAML frontmatter."""

    def __init__(self, output_dir: str):
        """Initialize markdown exporter.

        Args:
            output_dir: Directory to write markdown files
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export(self, conversation: Conversation, filename: Optional[str] = None) -> Path:
        """Export conversation to markdown file.

        Args:
            conversation: Conversation to export
            filename: Optional filename (generated if not provided)

        Returns:
            Path to created markdown file
        """
        if filename is None:
            filename = self._generate_filename(conversation)

        file_path = self.output_dir / filename

        # Ensure parent directory exists
        file_path.parent.mkdir(parents=True, exist_ok=True)

        content = self._format_conversation(conversation)

        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)

        return file_path

    def export_batch(self, conversations: List[Conversation], progress_callback: Optional[callable] = None) -> List[Path]:
        """Export multiple conversations.

        Args:
            conversations: List of conversations
            progress_callback: Optional callback(current, total, path)

        Returns:
            List of created file paths
        """
        file_paths = []

        for i, conv in enumerate(conversations):
            try:
                path = self.export(conv)
                file_paths.append(path)

                if progress_callback:
                    progress_callback(i + 1, len(conversations), path)

            except Exception as e:
                print(f"Error exporting conversation {conv.title}: {e}")
                continue

        return file_paths

    def _generate_filename(self, conversation: Conversation) -> str:
        """Generate filename for conversation.

        Args:
            conversation: Conversation

        Returns:
            Filename with .md extension
        """
        # Use source_id if available for uniqueness
        if conversation.source_id:
            base_name = f"{conversation.source}_{conversation.source_id[:8]}"
        else:
            # Use sanitized title
            base_name = self._sanitize_filename(conversation.title)

        # Add date prefix if available
        if conversation.create_time:
            date_str = conversation.create_time.strftime("%Y%m%d")
            base_name = f"{date_str}_{base_name}"

        return f"{base_name}.md"

    def _sanitize_filename(self, name: str, max_length: int = 100) -> str:
        """Sanitize string for use as filename.

        Args:
            name: String to sanitize
            max_length: Maximum length

        Returns:
            Sanitized filename
        """
        # Remove or replace invalid characters
        invalid_chars = '<>:"/\\|?*'
        for char in invalid_chars:
            name = name.replace(char, '-')

        # Replace spaces with underscores
        name = name.replace(' ', '_')

        # Remove multiple underscores/dashes
        name = re.sub(r'[-_]+', '-', name)

        # Truncate
        name = name[:max_length]

        # Remove leading/trailing dashes
        name = name.strip('-_')

        return name or 'untitled'

    def _format_conversation(self, conversation: Conversation) -> str:
        """Format conversation as markdown with frontmatter.

        Args:
            conversation: Conversation to format

        Returns:
            Formatted markdown string
        """
        # Build frontmatter
        frontmatter = self._build_frontmatter(conversation)

        # Build body
        body = self._build_body(conversation)

        # Combine
        content = f"---\n{frontmatter}---\n\n{body}"

        return content

    def _build_frontmatter(self, conversation: Conversation) -> str:
        """Build YAML frontmatter for conversation.

        Args:
            conversation: Conversation

        Returns:
            YAML frontmatter string
        """
        data = {
            'title': conversation.title,
            'source': conversation.source,
        }

        # Add optional fields
        if conversation.source_id:
            data['source_id'] = conversation.source_id

        if conversation.url:
            data['url'] = conversation.url

        if conversation.create_time:
            data['create_time'] = conversation.create_time.isoformat()

        if conversation.update_time:
            data['update_time'] = conversation.update_time.isoformat()

        if conversation.model:
            data['model'] = conversation.model

        data['message_count'] = conversation.message_count
        data['word_count'] = conversation.word_count

        if conversation.tags:
            data['tags'] = conversation.tags

        # Source-specific fields
        if conversation.source == 'chatgpt' and conversation.conversation_id:
            data['conversation_id'] = conversation.conversation_id

        if conversation.source == 'bear' and conversation.bear_tags:
            data['bear_tags'] = conversation.bear_tags

        # Add metadata
        if conversation.metadata:
            # Filter out internal metadata
            external_metadata = {
                k: v for k, v in conversation.metadata.items()
                if not k.startswith('_')
            }
            if external_metadata:
                data['metadata'] = external_metadata

        # Convert to YAML
        return yaml.dump(data, default_flow_style=False, allow_unicode=True, sort_keys=False)

    def _build_body(self, conversation: Conversation) -> str:
        """Build markdown body for conversation.

        Args:
            conversation: Conversation

        Returns:
            Markdown body string
        """
        lines = []

        for i, message in enumerate(conversation.messages):
            # Format message header
            role = message.role.title()

            if message.timestamp:
                timestamp_str = message.timestamp.strftime("%Y-%m-%d %H:%M")
                header = f"## {role} ({timestamp_str})"
            else:
                header = f"## {role}"

            lines.append(header)
            lines.append("")  # Blank line

            # Message content
            content = message.content.strip()

            # Handle code blocks (already formatted)
            if content.startswith("```"):
                lines.append(content)
            else:
                lines.append(content)

            lines.append("")  # Blank line between messages

        return "\n".join(lines)

    def get_output_path(self, conversation: Conversation) -> Path:
        """Get output path for conversation without exporting.

        Args:
            conversation: Conversation

        Returns:
            Path where conversation would be exported
        """
        filename = self._generate_filename(conversation)
        return self.output_dir / filename


class ObsidianExporter(MarkdownExporter):
    """Exporter for Obsidian-compatible markdown."""

    def _build_frontmatter(self, conversation: Conversation) -> str:
        """Build Obsidian-compatible frontmatter.

        Args:
            conversation: Conversation

        Returns:
            YAML frontmatter
        """
        # Get base frontmatter
        base = super()._build_frontmatter(conversation)

        # Parse YAML
        data = yaml.safe_load(base)

        # Add Obsidian-specific fields
        data['aliases'] = [conversation.title]

        # Format tags for Obsidian (can use # or list)
        # Using list format for frontmatter
        if 'tags' in data and data['tags']:
            data['tags'] = data['tags']

        # Add cssclass for styling
        data['cssclass'] = 'conversation'

        return yaml.dump(data, default_flow_style=False, allow_unicode=True, sort_keys=False)

    def _build_body(self, conversation: Conversation) -> str:
        """Build Obsidian-compatible markdown body.

        Args:
            conversation: Conversation

        Returns:
            Markdown body
        """
        # Get base body
        body = super()._build_body(conversation)

        # Add backlinks section if there are tags
        if conversation.tags:
            tags_line = " ".join(f"#{tag}" for tag in conversation.tags)
            body += f"\n\n---\n\n**Tags:** {tags_line}\n"

        return body


class BearExporter(MarkdownExporter):
    """Exporter for Bear-compatible markdown."""

    def _build_frontmatter(self, conversation: Conversation) -> str:
        """Build minimal frontmatter for Bear.

        Bear doesn't use YAML frontmatter, but we'll keep minimal metadata.

        Args:
            conversation: Conversation

        Returns:
            YAML frontmatter
        """
        # Bear primarily uses inline tags, so minimal frontmatter
        data = {
            'title': conversation.title,
            'source': conversation.source,
        }

        if conversation.create_time:
            data['created'] = conversation.create_time.isoformat()

        return yaml.dump(data, default_flow_style=False, allow_unicode=True)

    def _build_body(self, conversation: Conversation) -> str:
        """Build Bear-compatible markdown body.

        Args:
            conversation: Conversation

        Returns:
            Markdown body with inline tags
        """
        lines = []

        # Add title as H1
        lines.append(f"# {conversation.title}")
        lines.append("")

        # Add inline tags at the top (Bear style)
        all_tags = conversation.tags.copy()
        if conversation.bear_tags:
            # Use original Bear tags if available
            tags_line = " ".join(conversation.bear_tags)
        else:
            tags_line = " ".join(f"#{tag}" for tag in all_tags)

        if tags_line:
            lines.append(tags_line)
            lines.append("")

        # Add metadata line
        meta_parts = [f"**Source:** {conversation.source}"]
        if conversation.create_time:
            meta_parts.append(f"**Created:** {conversation.create_time.strftime('%Y-%m-%d')}")
        lines.append(" | ".join(meta_parts))
        lines.append("")
        lines.append("---")
        lines.append("")

        # Add messages
        for message in conversation.messages:
            role = message.role.title()
            header = f"**{role}:**"

            lines.append(header)
            lines.append("")
            lines.append(message.content.strip())
            lines.append("")

        return "\n".join(lines)


if __name__ == "__main__":
    # Test exporter
    from parsers.base_parser import Conversation, Message
    from datetime import datetime

    # Create test conversation
    conv = Conversation(
        title="Test Conversation",
        source="chatgpt",
        source_id="test-123",
        create_time=datetime.now(),
        model="gpt-4o",
        tags=["test", "example"],
        messages=[
            Message(role="user", content="Hello, how are you?", timestamp=datetime.now()),
            Message(role="assistant", content="I'm doing well, thank you!", timestamp=datetime.now()),
        ]
    )

    # Test generic exporter
    print("Testing Generic Markdown Exporter...")
    exporter = MarkdownExporter("test_output/generic")
    path = exporter.export(conv)
    print(f"Exported to: {path}")

    # Test Obsidian exporter
    print("\nTesting Obsidian Exporter...")
    obsidian_exporter = ObsidianExporter("test_output/obsidian")
    path = obsidian_exporter.export(conv)
    print(f"Exported to: {path}")

    # Test Bear exporter
    print("\nTesting Bear Exporter...")
    bear_exporter = BearExporter("test_output/bear")
    path = bear_exporter.export(conv)
    print(f"Exported to: {path}")

    print("\n✓ All exporters working!")
