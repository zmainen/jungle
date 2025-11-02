"""Google Drive parser for importing documents.

Supports:
- Google Docs (exported to markdown)
- Text files (.txt)
- Markdown files (.md)
"""
import os
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any
import re

try:
    from google.oauth2.credentials import Credentials
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaIoBaseDownload
    import io
    GOOGLE_AVAILABLE = True
except ImportError:
    GOOGLE_AVAILABLE = False

from .base_parser import BaseParser, Conversation, Message, ParserRegistry


@ParserRegistry.register('google_drive')
class GoogleDriveParser(BaseParser):
    """Parser for Google Drive documents."""

    # Supported MIME types
    MIME_TYPES = {
        'application/vnd.google-apps.document': 'gdoc',
        'text/plain': 'txt',
        'text/markdown': 'md',
    }

    # Export format for Google Docs
    EXPORT_MIME_TYPE = 'text/plain'  # Export as plain text

    def __init__(self, credentials_path: Optional[str] = None,
                 credentials_env: Optional[str] = None):
        """Initialize Google Drive parser.

        Args:
            credentials_path: Path to credentials JSON file
            credentials_env: Environment variable containing credentials

        Raises:
            ImportError: If Google API libraries not installed
            ValueError: If credentials not provided
        """
        super().__init__('google_drive')

        if not GOOGLE_AVAILABLE:
            raise ImportError(
                "Google API libraries not installed. "
                "Install with: pip install google-auth google-auth-oauthlib "
                "google-auth-httplib2 google-api-python-client"
            )

        # Load credentials
        self.credentials = self._load_credentials(credentials_path, credentials_env)
        self.service = None

    def _load_credentials(self, credentials_path: Optional[str],
                         credentials_env: Optional[str]) -> Credentials:
        """Load Google Drive API credentials.

        Args:
            credentials_path: Path to credentials file
            credentials_env: Environment variable name

        Returns:
            Credentials object

        Raises:
            ValueError: If credentials cannot be loaded
        """
        # Try environment variable first
        if credentials_env:
            creds_json = os.environ.get(credentials_env)
            if creds_json:
                import json
                creds_dict = json.loads(creds_json)
                return service_account.Credentials.from_service_account_info(creds_dict)

        # Try file path
        if credentials_path:
            credentials_path = os.path.expanduser(credentials_path)
            if os.path.exists(credentials_path):
                return service_account.Credentials.from_service_account_file(credentials_path)

        raise ValueError("Google Drive credentials not found")

    def _get_service(self):
        """Get or create Google Drive API service."""
        if self.service is None:
            self.service = build('drive', 'v3', credentials=self.credentials)
        return self.service

    def validate_input(self, folder_ids: List[str]) -> bool:
        """Validate folder IDs.

        Args:
            folder_ids: List of Google Drive folder IDs

        Returns:
            True if valid

        Raises:
            ValueError: If validation fails
        """
        if not isinstance(folder_ids, list):
            raise ValueError("Input must be a list of folder IDs")

        if not folder_ids:
            raise ValueError("At least one folder ID required")

        return True

    def parse(self, folder_ids: List[str]) -> List[Conversation]:
        """Parse documents from Google Drive folders.

        Args:
            folder_ids: List of folder IDs to scan

        Returns:
            List of conversations parsed from documents
        """
        self.validate_input(folder_ids)
        service = self._get_service()

        all_conversations = []

        for folder_id in folder_ids:
            # List files in folder
            query = f"'{folder_id}' in parents and trashed=false"
            results = service.files().list(
                q=query,
                fields="files(id, name, mimeType, createdTime, modifiedTime, webViewLink)",
                pageSize=100
            ).execute()

            files = results.get('files', [])

            for file in files:
                if file['mimeType'] not in self.MIME_TYPES:
                    continue  # Skip unsupported file types

                try:
                    conversation = self._parse_file(service, file)
                    if conversation:
                        all_conversations.append(conversation)
                except Exception as e:
                    print(f"Error parsing {file['name']}: {e}")
                    continue

        return all_conversations

    def _parse_file(self, service, file_metadata: Dict[str, Any]) -> Optional[Conversation]:
        """Parse a single Google Drive file.

        Args:
            service: Google Drive API service
            file_metadata: File metadata from API

        Returns:
            Conversation or None if parsing fails
        """
        file_id = file_metadata['id']
        file_name = file_metadata['name']
        mime_type = file_metadata['mimeType']

        # Download or export content
        content = self._get_file_content(service, file_id, mime_type)

        if not content:
            return None

        # Parse content into conversation format
        messages = self._parse_content(content)

        if not messages:
            return None

        # Extract metadata
        create_time = datetime.fromisoformat(file_metadata['createdTime'].replace('Z', '+00:00'))
        update_time = datetime.fromisoformat(file_metadata['modifiedTime'].replace('Z', '+00:00'))
        url = file_metadata.get('webViewLink', '')

        # Create conversation
        conversation = Conversation(
            title=self.sanitize_title(file_name),
            source='google_drive',
            source_id=file_id,
            url=url,
            create_time=create_time,
            update_time=update_time,
            messages=messages,
            metadata={
                'mime_type': mime_type,
                'file_type': self.MIME_TYPES.get(mime_type, 'unknown')
            }
        )

        return conversation

    def _get_file_content(self, service, file_id: str, mime_type: str) -> Optional[str]:
        """Download file content from Google Drive.

        Args:
            service: Google Drive API service
            file_id: File ID
            mime_type: File MIME type

        Returns:
            File content as string
        """
        try:
            if mime_type == 'application/vnd.google-apps.document':
                # Export Google Doc as plain text
                request = service.files().export_media(
                    fileId=file_id,
                    mimeType=self.EXPORT_MIME_TYPE
                )
            else:
                # Download regular file
                request = service.files().get_media(fileId=file_id)

            # Download content
            fh = io.BytesIO()
            downloader = MediaIoBaseDownload(fh, request)

            done = False
            while not done:
                status, done = downloader.next_chunk()

            # Get content as string
            content = fh.getvalue().decode('utf-8')
            return content

        except Exception as e:
            print(f"Error downloading file {file_id}: {e}")
            return None

    def _parse_content(self, content: str) -> List[Message]:
        """Parse document content into messages.

        For now, treats entire document as a single message.
        Can be enhanced to detect conversation patterns.

        Args:
            content: Document content

        Returns:
            List of messages
        """
        if not content or not content.strip():
            return []

        # Simple approach: treat as single note/document
        message = Message(
            role='user',
            content=content.strip(),
            timestamp=None
        )

        return [message]

    def _detect_conversation_format(self, content: str) -> List[Message]:
        """Attempt to detect and parse conversation format in content.

        Looks for patterns like:
        - "User:" / "Assistant:"
        - "Q:" / "A:"
        - Timestamped entries

        Args:
            content: Document content

        Returns:
            List of messages
        """
        messages = []

        # Pattern: "User:" or "Assistant:" at start of line
        pattern = r'^(User|Assistant|Q|A):\s*(.+?)(?=^(?:User|Assistant|Q|A):|$)'

        matches = re.finditer(pattern, content, re.MULTILINE | re.DOTALL)

        for match in matches:
            role_label = match.group(1).lower()
            text = match.group(2).strip()

            # Map labels to roles
            role = 'assistant' if role_label in ['assistant', 'a'] else 'user'

            messages.append(Message(
                role=role,
                content=text,
                timestamp=None
            ))

        # If no pattern found, return single message
        if not messages:
            return [Message(role='user', content=content.strip())]

        return messages

    def list_folders(self, parent_folder_id: Optional[str] = None) -> List[Dict[str, str]]:
        """List folders in Google Drive.

        Args:
            parent_folder_id: Parent folder ID (None for root)

        Returns:
            List of folder metadata dicts
        """
        service = self._get_service()

        query = "mimeType='application/vnd.google-apps.folder' and trashed=false"
        if parent_folder_id:
            query += f" and '{parent_folder_id}' in parents"

        results = service.files().list(
            q=query,
            fields="files(id, name)",
            pageSize=100
        ).execute()

        return results.get('files', [])

    def search_files(self, query: str, folder_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Search for files by name.

        Args:
            query: Search query
            folder_id: Optional folder to search in

        Returns:
            List of file metadata
        """
        service = self._get_service()

        search_query = f"name contains '{query}' and trashed=false"
        if folder_id:
            search_query += f" and '{folder_id}' in parents"

        results = service.files().list(
            q=search_query,
            fields="files(id, name, mimeType, createdTime, modifiedTime, webViewLink)",
            pageSize=100
        ).execute()

        return results.get('files', [])
