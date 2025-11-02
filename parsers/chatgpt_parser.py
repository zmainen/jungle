"""ChatGPT parser for importing conversation exports.

Parses conversations.json from ChatGPT data export.
"""
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Set
import re

from .base_parser import BaseParser, Conversation, Message, ParserRegistry


@ParserRegistry.register('chatgpt')
class ChatGPTParser(BaseParser):
    """Parser for ChatGPT conversation exports."""

    def __init__(self):
        """Initialize ChatGPT parser."""
        super().__init__('chatgpt')

    def validate_input(self, input_path: str) -> bool:
        """Validate ChatGPT JSON file.

        Args:
            input_path: Path to conversations.json

        Returns:
            True if valid

        Raises:
            ValueError: If validation fails
        """
        path = Path(input_path)

        if not path.exists():
            raise ValueError(f"File not found: {input_path}")

        if not path.suffix == '.json':
            raise ValueError("Input must be a JSON file")

        # Try to load and validate structure
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            if not isinstance(data, list):
                raise ValueError("JSON must contain a list of conversations")

            if len(data) == 0:
                raise ValueError("JSON file is empty")

            # Validate first conversation has expected structure
            if data and 'mapping' not in data[0]:
                raise ValueError("Invalid ChatGPT export format (missing 'mapping')")

            return True

        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON: {e}")

    def parse(self, input_path: str) -> List[Conversation]:
        """Parse ChatGPT conversations from JSON export.

        Args:
            input_path: Path to conversations.json

        Returns:
            List of parsed conversations
        """
        self.validate_input(input_path)

        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        conversations = []
        skipped_no_messages = 0
        skipped_errors = 0

        for i, conv_data in enumerate(data):
            try:
                conversation = self._parse_conversation(conv_data)
                if conversation and conversation.messages:
                    conversations.append(conversation)
                elif conversation:
                    skipped_no_messages += 1
            except Exception as e:
                skipped_errors += 1
                print(f"Error parsing conversation {i}: {e}")
                continue

        if skipped_no_messages > 0:
            print(f"Skipped {skipped_no_messages} conversations with no messages")
        if skipped_errors > 0:
            print(f"Skipped {skipped_errors} conversations with errors")

        return conversations

    def _parse_conversation(self, conv_data: Dict[str, Any]) -> Optional[Conversation]:
        """Parse a single conversation from ChatGPT export.

        Args:
            conv_data: Conversation dictionary from JSON

        Returns:
            Conversation object or None if invalid
        """
        # Extract basic metadata
        conv_id = conv_data.get('id', '')
        title = conv_data.get('title', 'Untitled Conversation')

        # Parse timestamps
        create_time = self._parse_timestamp(conv_data.get('create_time'))
        update_time = self._parse_timestamp(conv_data.get('update_time'))

        # Extract messages from mapping
        mapping = conv_data.get('mapping', {})
        if not mapping:
            return None

        messages = self._extract_messages(mapping, conv_id)

        if not messages:
            return None

        # Determine model used (from first assistant message)
        model = self._extract_model(messages, conv_data)

        # Check if archived
        is_archived = conv_data.get('is_archived', False)

        # Create conversation
        conversation = Conversation(
            title=self.sanitize_title(title),
            source='chatgpt',
            source_id=conv_id,
            conversation_id=conv_id,  # Alias
            create_time=create_time,
            update_time=update_time,
            model=model,
            messages=messages,
            metadata={
                'is_archived': is_archived,
                'conversation_template_id': conv_data.get('conversation_template_id'),
                'gizmo_id': conv_data.get('gizmo_id'),
            }
        )

        return conversation

    def _extract_messages(self, mapping: Dict[str, Any], conv_id: str = None) -> List[Message]:
        """Extract and order messages from conversation mapping.

        The mapping is a tree structure. We need to traverse it to get
        the linear conversation flow.

        Args:
            mapping: Message mapping dictionary
            conv_id: Conversation ID (unused, for signature compatibility)

        Returns:
            List of messages in order
        """
        # Build the message tree
        messages_by_id = {}
        root_id = None

        for msg_id, node in mapping.items():
            message_data = node.get('message')

            if message_data is None:
                # Some nodes don't have messages (they're just structure)
                continue

            # Get message content
            author = message_data.get('author', {})
            role = author.get('role', 'unknown')

            # Skip system messages and other non-content roles
            if role not in ['user', 'assistant', 'system']:
                continue

            # Extract content
            content = self._extract_message_content(message_data)

            if not content or not content.strip():
                continue

            # Parse timestamp
            timestamp = self._parse_timestamp(message_data.get('create_time'))

            # Create message
            message = Message(
                role=role,
                content=content,
                timestamp=timestamp,
                metadata={
                    'id': message_data.get('id', ''),
                    'author_name': author.get('name'),
                    'model': message_data.get('metadata', {}).get('model_slug'),
                    'finish_reason': message_data.get('metadata', {}).get('finish_details', {}).get('type'),
                }
            )

            messages_by_id[msg_id] = {
                'message': message,
                'parent': node.get('parent'),
                'children': node.get('children', [])
            }

        # Find root node (node with no parent) - check ALL nodes, not just messages
        for msg_id, node in mapping.items():
            if node.get('parent') is None:
                root_id = msg_id
                break

        # Traverse the tree to build linear conversation
        # Follow the main branch (first child at each level)
        messages = []

        if root_id:
            current_id = root_id
            visited = set()

            while current_id and current_id not in visited:
                visited.add(current_id)

                if current_id in messages_by_id:
                    messages.append(messages_by_id[current_id]['message'])

                    # Get children
                    children = messages_by_id[current_id].get('children', [])

                    # Move to first child
                    current_id = children[0] if children else None
                else:
                    # Move to first child in mapping
                    node = mapping.get(current_id, {})
                    children = node.get('children', [])
                    current_id = children[0] if children else None

        return messages

    def _extract_message_content(self, message_data: Dict[str, Any]) -> str:
        """Extract text content from message data.

        Args:
            message_data: Message dictionary

        Returns:
            Message text content
        """
        content = message_data.get('content', {})

        if not isinstance(content, dict):
            return str(content) if content else ''

        content_type = content.get('content_type', 'text')

        if content_type == 'text':
            parts = content.get('parts', [])
            if parts:
                # Join all parts (usually just one)
                return '\n\n'.join(str(part) for part in parts if part)

        elif content_type == 'code':
            # Code blocks
            text = content.get('text', '')
            return f"```\n{text}\n```"

        elif content_type == 'execution_output':
            # Code execution output
            text = content.get('text', '')
            return f"[Execution Output]\n{text}"

        elif content_type == 'image':
            # Image references
            image_url = content.get('image_url', '')
            return f"[Image: {image_url}]"

        elif content_type == 'multimodal_text':
            # Multimodal content (text + images)
            parts = content.get('parts', [])
            result = []
            for part in parts:
                if isinstance(part, str):
                    result.append(part)
                elif isinstance(part, dict):
                    if 'image_url' in part:
                        result.append(f"[Image: {part['image_url']}]")
                    elif 'text' in part:
                        result.append(part['text'])
            return '\n\n'.join(result)

        return ''

    def _extract_model(self, messages: List[Message], conv_data: Dict[str, Any]) -> Optional[str]:
        """Extract the model name used in the conversation.

        Args:
            messages: List of messages
            conv_data: Original conversation data

        Returns:
            Model name or None
        """
        # Try to get from first assistant message
        for message in messages:
            if message.role == 'assistant' and message.metadata.get('model'):
                return message.metadata['model']

        # Try to get from conversation default_model_slug
        model = conv_data.get('default_model_slug')
        if model:
            return model

        # Try to get from conversation metadata
        conv_metadata = conv_data.get('metadata', {})
        if isinstance(conv_metadata, dict):
            model = conv_metadata.get('default_model_slug')
            if model:
                return model

        return None

    def _parse_timestamp(self, timestamp: Any) -> Optional[datetime]:
        """Parse timestamp from ChatGPT export.

        Args:
            timestamp: Timestamp value (unix timestamp or ISO string)

        Returns:
            Datetime object or None
        """
        if timestamp is None:
            return None

        try:
            if isinstance(timestamp, (int, float)):
                # Unix timestamp
                return datetime.fromtimestamp(timestamp)
            elif isinstance(timestamp, str):
                # ISO format string
                return datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
        except (ValueError, OSError):
            pass

        return None

    def get_conversation_stats(self, input_path: str) -> Dict[str, Any]:
        """Get statistics about conversations in the export.

        Args:
            input_path: Path to conversations.json

        Returns:
            Dictionary of statistics
        """
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        stats = {
            'total_conversations': len(data),
            'models': {},
            'date_range': {'earliest': None, 'latest': None},
            'total_messages': 0,
            'archived_count': 0,
        }

        for conv in data:
            # Count models
            model = conv.get('default_model_slug', 'unknown')
            stats['models'][model] = stats['models'].get(model, 0) + 1

            # Date range
            create_time = self._parse_timestamp(conv.get('create_time'))
            if create_time:
                if stats['date_range']['earliest'] is None or create_time < stats['date_range']['earliest']:
                    stats['date_range']['earliest'] = create_time
                if stats['date_range']['latest'] is None or create_time > stats['date_range']['latest']:
                    stats['date_range']['latest'] = create_time

            # Count messages
            mapping = conv.get('mapping', {})
            message_count = sum(1 for node in mapping.values() if node.get('message'))
            stats['total_messages'] += message_count

            # Archived
            if conv.get('is_archived'):
                stats['archived_count'] += 1

        return stats


def parse_chatgpt_file(file_path: str) -> List[Conversation]:
    """Convenience function to parse ChatGPT export file.

    Args:
        file_path: Path to conversations.json

    Returns:
        List of conversations
    """
    parser = ChatGPTParser()
    return parser.parse(file_path)


if __name__ == "__main__":
    # Test parser
    import sys

    if len(sys.argv) < 2:
        print("Usage: python chatgpt_parser.py <path_to_conversations.json>")
        sys.exit(1)

    file_path = sys.argv[1]

    print(f"Parsing {file_path}...")
    parser = ChatGPTParser()

    # Get stats first
    stats = parser.get_conversation_stats(file_path)
    print(f"\nStatistics:")
    print(f"  Total conversations: {stats['total_conversations']}")
    print(f"  Total messages: {stats['total_messages']}")
    print(f"  Archived: {stats['archived_count']}")
    print(f"  Date range: {stats['date_range']['earliest']} to {stats['date_range']['latest']}")
    print(f"  Models: {stats['models']}")

    # Parse conversations
    print(f"\nParsing conversations...")
    conversations = parser.parse(file_path)

    print(f"\nParsed {len(conversations)} conversations")

    if conversations:
        print(f"\nFirst conversation:")
        conv = conversations[0]
        print(f"  Title: {conv.title}")
        print(f"  ID: {conv.source_id}")
        print(f"  Model: {conv.model}")
        print(f"  Messages: {len(conv.messages)}")
        print(f"  Created: {conv.create_time}")

        if conv.messages:
            print(f"\n  First message ({conv.messages[0].role}):")
            print(f"    {conv.messages[0].content[:200]}...")
