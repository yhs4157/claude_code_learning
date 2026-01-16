"""
Elasticsearch Formatter - Convert parsed data to ES-friendly format
"""
import json
from typing import List, Dict, Any
from datetime import datetime
from config import Config
from utils import logger


class ElasticsearchFormatter:
    """Format parsed PDF data for Elasticsearch indexing"""

    def __init__(self, document_metadata: Dict[str, Any] = None):
        """
        Initialize formatter

        Args:
            document_metadata: Document-level metadata
        """
        self.document_metadata = document_metadata or {}
        self.pages_data = []

    def add_page(self, page_data: Dict[str, Any]):
        """
        Add processed page data

        Args:
            page_data: Dictionary containing page content and metadata
        """
        self.pages_data.append(page_data)

    def format_for_elasticsearch(self) -> List[Dict[str, Any]]:
        """
        Format all pages for Elasticsearch indexing

        Returns:
            List of documents ready for ES indexing
        """
        documents = []

        for page_data in self.pages_data:
            doc = {
                # Document identification
                'page_number': page_data.get('page_number'),
                'document_title': self.document_metadata.get('title', ''),
                'document_author': self.document_metadata.get('author', ''),

                # Content
                'content': page_data.get('markdown_content', ''),
                'raw_text': page_data.get('raw_text', ''),

                # Metadata
                'metadata': {
                    'has_tables': page_data.get('has_tables', False),
                    'has_images': page_data.get('has_images', False),
                    'table_count': page_data.get('table_count', 0),
                    'image_count': page_data.get('image_count', 0),
                    'processing_mode': page_data.get('processing_mode', 'unknown'),
                    'font_info': page_data.get('font_info', []),
                },

                # Document metadata
                'document_metadata': self.document_metadata,

                # Timestamps
                'indexed_at': datetime.utcnow().isoformat(),
                'document_created_at': self.document_metadata.get('creation_date', ''),
                'document_modified_at': self.document_metadata.get('modification_date', ''),

                # Search optimization
                'search_text': self._create_search_text(page_data),
            }

            documents.append(doc)

        logger.info(f"Formatted {len(documents)} pages for Elasticsearch")
        return documents

    def _create_search_text(self, page_data: Dict[str, Any]) -> str:
        """
        Create optimized search text combining all content

        Args:
            page_data: Page data dictionary

        Returns:
            Combined search text
        """
        parts = []

        # Add main content
        if page_data.get('markdown_content'):
            parts.append(page_data['markdown_content'])

        # Add raw text if different
        if page_data.get('raw_text') and page_data['raw_text'] != page_data.get('markdown_content'):
            parts.append(page_data['raw_text'])

        # Add document metadata
        if self.document_metadata.get('title'):
            parts.append(self.document_metadata['title'])
        if self.document_metadata.get('keywords'):
            parts.append(self.document_metadata['keywords'])

        return '\n\n'.join(parts)

    def save_json(self, output_path: str = None):
        """
        Save formatted data as JSON

        Args:
            output_path: Output file path (default from config)
        """
        if output_path is None:
            output_path = Config.get_output_json_path()

        documents = self.format_for_elasticsearch()

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(documents, f, ensure_ascii=False, indent=2)

        logger.info(f"Saved JSON to: {output_path}")

    def save_markdown(self, output_path: str = None):
        """
        Save formatted data as readable Markdown

        Args:
            output_path: Output file path (default from config)
        """
        if output_path is None:
            output_path = Config.get_output_md_path()

        markdown_lines = []

        # Add document header
        if self.document_metadata.get('title'):
            markdown_lines.append(f"# {self.document_metadata['title']}\n")

        if self.document_metadata.get('author'):
            markdown_lines.append(f"**Author:** {self.document_metadata['author']}\n")

        if self.document_metadata.get('subject'):
            markdown_lines.append(f"**Subject:** {self.document_metadata['subject']}\n")

        markdown_lines.append(f"**Total Pages:** {self.document_metadata.get('total_pages', len(self.pages_data))}\n")
        markdown_lines.append("---\n")

        # Add each page
        for page_data in self.pages_data:
            page_num = page_data.get('page_number', 0)
            markdown_lines.append(f"\n## Page {page_num}\n")

            content = page_data.get('markdown_content', '')
            if content:
                markdown_lines.append(content)
                markdown_lines.append("\n")

            # Add page separator
            markdown_lines.append("\n---\n")

        # Write to file
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(markdown_lines))

        logger.info(f"Saved Markdown to: {output_path}")

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get statistics about parsed document

        Returns:
            Statistics dictionary
        """
        total_pages = len(self.pages_data)
        total_tables = sum(p.get('table_count', 0) for p in self.pages_data)
        total_images = sum(p.get('image_count', 0) for p in self.pages_data)
        pages_with_tables = sum(1 for p in self.pages_data if p.get('has_tables', False))
        pages_with_images = sum(1 for p in self.pages_data if p.get('has_images', False))

        total_content_length = sum(
            len(p.get('markdown_content', '')) for p in self.pages_data
        )

        return {
            'total_pages': total_pages,
            'total_tables': total_tables,
            'total_images': total_images,
            'pages_with_tables': pages_with_tables,
            'pages_with_images': pages_with_images,
            'total_content_length': total_content_length,
            'average_content_per_page': total_content_length / total_pages if total_pages > 0 else 0,
        }

    def create_elasticsearch_mapping(self) -> Dict[str, Any]:
        """
        Create Elasticsearch mapping for the document index

        Returns:
            Elasticsearch mapping definition
        """
        mapping = {
            "mappings": {
                "properties": {
                    "page_number": {"type": "integer"},
                    "document_title": {
                        "type": "text",
                        "fields": {"keyword": {"type": "keyword"}}
                    },
                    "document_author": {
                        "type": "text",
                        "fields": {"keyword": {"type": "keyword"}}
                    },
                    "content": {
                        "type": "text",
                        "analyzer": "standard"
                    },
                    "raw_text": {
                        "type": "text",
                        "analyzer": "standard"
                    },
                    "search_text": {
                        "type": "text",
                        "analyzer": "standard"
                    },
                    "metadata": {
                        "properties": {
                            "has_tables": {"type": "boolean"},
                            "has_images": {"type": "boolean"},
                            "table_count": {"type": "integer"},
                            "image_count": {"type": "integer"},
                            "processing_mode": {"type": "keyword"},
                        }
                    },
                    "indexed_at": {"type": "date"},
                    "document_created_at": {"type": "date"},
                    "document_modified_at": {"type": "date"},
                }
            }
        }

        return mapping

    def save_mapping(self, output_path: str = None):
        """
        Save Elasticsearch mapping to file

        Args:
            output_path: Output file path
        """
        if output_path is None:
            output_path = Config.OUTPUT_DIR + "/es_mapping.json"

        mapping = self.create_elasticsearch_mapping()

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(mapping, f, ensure_ascii=False, indent=2)

        logger.info(f"Saved Elasticsearch mapping to: {output_path}")
