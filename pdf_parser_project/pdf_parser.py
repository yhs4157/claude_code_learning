"""
PDF Parser using PyMuPDF and pdfplumber
"""
import fitz  # PyMuPDF
import pdfplumber
from PIL import Image
from typing import List, Dict, Any, Optional, Tuple
from io import BytesIO
from config import Config
from utils import logger, estimate_table_complexity, format_bbox, clean_text


class PDFParser:
    """PDF Parser that combines PyMuPDF and pdfplumber"""

    def __init__(self, pdf_path: str):
        """
        Initialize PDF Parser

        Args:
            pdf_path: Path to PDF file
        """
        self.pdf_path = pdf_path
        self.fitz_doc = None
        self.plumber_doc = None
        self.total_pages = 0

    def __enter__(self):
        """Context manager entry"""
        self.fitz_doc = fitz.open(self.pdf_path)
        self.plumber_doc = pdfplumber.open(self.pdf_path)
        self.total_pages = len(self.fitz_doc)
        logger.info(f"Opened PDF: {self.pdf_path} ({self.total_pages} pages)")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        if self.fitz_doc:
            self.fitz_doc.close()
        if self.plumber_doc:
            self.plumber_doc.close()
        logger.info(f"Closed PDF: {self.pdf_path}")

    def get_document_metadata(self) -> Dict[str, Any]:
        """
        Extract document metadata

        Returns:
            Dictionary containing metadata
        """
        metadata = self.fitz_doc.metadata
        return {
            'title': metadata.get('title', ''),
            'author': metadata.get('author', ''),
            'subject': metadata.get('subject', ''),
            'keywords': metadata.get('keywords', ''),
            'creator': metadata.get('creator', ''),
            'producer': metadata.get('producer', ''),
            'creation_date': metadata.get('creationDate', ''),
            'modification_date': metadata.get('modDate', ''),
            'total_pages': self.total_pages
        }

    def extract_text_with_positions(self, page_num: int) -> List[Dict[str, Any]]:
        """
        Extract text with position information using PyMuPDF

        Args:
            page_num: Page number (0-indexed)

        Returns:
            List of text blocks with metadata
        """
        page = self.fitz_doc[page_num]
        blocks = page.get_text("dict")["blocks"]

        text_blocks = []
        for block in blocks:
            if block.get("type") == 0:  # Text block
                for line in block.get("lines", []):
                    text_content = ""
                    for span in line.get("spans", []):
                        text_content += span.get("text", "")

                    if text_content.strip():
                        text_blocks.append({
                            'text': text_content,
                            'bbox': format_bbox(line['bbox']),
                            'font': line['spans'][0].get('font', '') if line.get('spans') else '',
                            'size': line['spans'][0].get('size', 0) if line.get('spans') else 0,
                            'type': 'text'
                        })

        return text_blocks

    def extract_images(self, page_num: int) -> List[Dict[str, Any]]:
        """
        Extract images from page using PyMuPDF

        Args:
            page_num: Page number (0-indexed)

        Returns:
            List of image data with metadata
        """
        page = self.fitz_doc[page_num]
        images = []

        # Get image list
        image_list = page.get_images(full=True)

        for img_index, img_info in enumerate(image_list):
            xref = img_info[0]

            # Extract image
            base_image = self.fitz_doc.extract_image(xref)
            image_bytes = base_image["image"]
            image_ext = base_image["ext"]

            # Convert to PIL Image
            pil_image = Image.open(BytesIO(image_bytes))

            # Get image position on page
            img_rects = page.get_image_rects(xref)
            bbox = img_rects[0] if img_rects else fitz.Rect(0, 0, 0, 0)

            images.append({
                'image': pil_image,
                'image_bytes': image_bytes,
                'format': image_ext,
                'bbox': format_bbox(bbox),
                'size': pil_image.size,
                'type': 'image',
                'index': img_index
            })

        return images

    def detect_tables_plumber(self, page_num: int) -> List[Dict[str, Any]]:
        """
        Detect and extract tables using pdfplumber

        Args:
            page_num: Page number (0-indexed)

        Returns:
            List of table data with metadata
        """
        page = self.plumber_doc.pages[page_num]
        tables = []

        # Extract tables
        extracted_tables = page.extract_tables()

        for table_index, table_data in enumerate(extracted_tables):
            if not table_data:
                continue

            # Estimate complexity
            complexity = estimate_table_complexity(table_data)

            # Get table bounding box (approximation)
            # pdfplumber doesn't provide exact table bbox, so we estimate
            bbox = self._estimate_table_bbox(page, table_data)

            tables.append({
                'data': table_data,
                'bbox': bbox,
                'complexity': complexity,
                'type': 'table',
                'index': table_index,
                'needs_gemini': complexity >= Config.TABLE_COMPLEXITY_THRESHOLD
            })

        return tables

    def _estimate_table_bbox(self, page, table_data: List[List[str]]) -> Dict[str, float]:
        """
        Estimate table bounding box

        Args:
            page: pdfplumber page object
            table_data: Table data

        Returns:
            Bounding box dict
        """
        # This is an approximation - pdfplumber doesn't provide exact bbox
        # We use page dimensions as fallback
        return {
            'x0': 0,
            'y0': 0,
            'x1': page.width,
            'y1': page.height,
            'width': page.width,
            'height': page.height
        }

    def convert_page_to_image(self, page_num: int, dpi: int = None) -> Image.Image:
        """
        Convert PDF page to image using PyMuPDF

        Args:
            page_num: Page number (0-indexed)
            dpi: DPI for rendering (default from config)

        Returns:
            PIL Image
        """
        if dpi is None:
            dpi = Config.IMAGE_DPI

        page = self.fitz_doc[page_num]

        # Calculate zoom factor for desired DPI
        zoom = dpi / 72  # 72 is default DPI
        mat = fitz.Matrix(zoom, zoom)

        # Render page to pixmap
        pix = page.get_pixmap(matrix=mat)

        # Convert to PIL Image
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

        return img

    def extract_page_content(self, page_num: int) -> Dict[str, Any]:
        """
        Extract all content from a page (text, images, tables)

        Args:
            page_num: Page number (0-indexed)

        Returns:
            Dictionary containing all page content
        """
        logger.info(f"Processing page {page_num + 1}/{self.total_pages}")

        # Extract text blocks
        text_blocks = self.extract_text_with_positions(page_num)

        # Extract images
        images = self.extract_images(page_num)

        # Detect tables
        tables = self.detect_tables_plumber(page_num)

        # Convert page to image (for full page analysis if needed)
        page_image = self.convert_page_to_image(page_num)

        return {
            'page_number': page_num + 1,  # 1-indexed for user display
            'text_blocks': text_blocks,
            'images': images,
            'tables': tables,
            'page_image': page_image,
            'has_complex_tables': any(t.get('needs_gemini', False) for t in tables)
        }

    def simple_table_to_markdown(self, table_data: List[List[str]]) -> str:
        """
        Convert simple table to markdown format

        Args:
            table_data: 2D list of table cells

        Returns:
            Markdown formatted table
        """
        if not table_data:
            return ""

        # Clean cell data
        cleaned_data = [
            [str(cell).strip() if cell else "" for cell in row]
            for row in table_data
        ]

        # Build markdown table
        markdown_lines = []

        # Header row
        if cleaned_data:
            header = cleaned_data[0]
            markdown_lines.append("| " + " | ".join(header) + " |")
            markdown_lines.append("|" + "|".join(["---" for _ in header]) + "|")

            # Data rows
            for row in cleaned_data[1:]:
                # Pad row if needed to match header length
                while len(row) < len(header):
                    row.append("")
                markdown_lines.append("| " + " | ".join(row[:len(header)]) + " |")

        return "\n".join(markdown_lines)

    def get_full_page_text(self, page_num: int) -> str:
        """
        Get full page text (simple extraction)

        Args:
            page_num: Page number (0-indexed)

        Returns:
            Full page text
        """
        page = self.fitz_doc[page_num]
        text = page.get_text()
        return clean_text(text)
