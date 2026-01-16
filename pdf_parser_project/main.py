"""
Main PDF Parser Application
Combines PyMuPDF, pdfplumber, and Gemini API to parse PDFs into Elasticsearch-ready format
"""
import argparse
import sys
from pathlib import Path
from tqdm import tqdm

from config import Config
from pdf_parser import PDFParser
from gemini_analyzer import GeminiAnalyzer
from elasticsearch_formatter import ElasticsearchFormatter
from utils import logger


class PDFProcessorPipeline:
    """Main PDF processing pipeline"""

    def __init__(self, pdf_path: str, processing_mode: str = None):
        """
        Initialize pipeline

        Args:
            pdf_path: Path to PDF file
            processing_mode: 'text_first' or 'full_vision'
        """
        self.pdf_path = pdf_path
        self.processing_mode = processing_mode or Config.PROCESSING_MODE

        # Validate config
        Config.validate()
        Config.create_output_dir()

        # Initialize components
        self.parser = None
        self.analyzer = GeminiAnalyzer()
        self.formatter = None

        logger.info(f"Initialized PDF Processor Pipeline")
        logger.info(f"Processing mode: {self.processing_mode}")

    def process_pdf(self):
        """Process entire PDF"""
        logger.info(f"Starting PDF processing: {self.pdf_path}")

        with PDFParser(self.pdf_path) as parser:
            self.parser = parser

            # Get document metadata
            doc_metadata = parser.get_document_metadata()
            logger.info(f"Document: {doc_metadata.get('title', 'Untitled')} "
                       f"({doc_metadata['total_pages']} pages)")

            # Initialize formatter
            self.formatter = ElasticsearchFormatter(doc_metadata)

            # Process each page
            for page_num in tqdm(range(parser.total_pages),
                                desc="Processing pages",
                                unit="page"):
                page_data = self.process_page(page_num)
                self.formatter.add_page(page_data)

        # Save results
        self.save_results()

        # Print statistics
        self.print_statistics()

        logger.info("PDF processing completed successfully")

    def process_page(self, page_num: int) -> dict:
        """
        Process a single page

        Args:
            page_num: Page number (0-indexed)

        Returns:
            Processed page data
        """
        # Extract page content
        page_content = self.parser.extract_page_content(page_num)

        if self.processing_mode == 'full_vision':
            # Full page Gemini analysis
            return self._process_page_full_vision(page_content)
        else:
            # Text-first approach
            return self._process_page_text_first(page_content)

    def _process_page_text_first(self, page_content: dict) -> dict:
        """
        Process page using text-first approach

        Args:
            page_content: Extracted page content

        Returns:
            Processed page data
        """
        markdown_parts = []
        page_num = page_content['page_number']

        # 1. Extract text blocks
        text_blocks = page_content.get('text_blocks', [])
        if text_blocks:
            # Sort by vertical position
            sorted_blocks = sorted(text_blocks, key=lambda b: b['bbox']['y0'])

            # Combine text
            for block in sorted_blocks:
                text = block.get('text', '').strip()
                if text:
                    markdown_parts.append(text)

        # 2. Process tables
        tables = page_content.get('tables', [])
        table_count = len(tables)

        for table in tables:
            if table.get('needs_gemini', False):
                # Use Gemini for complex tables
                logger.debug(f"Page {page_num}: Processing complex table with Gemini")
                table_md = self.analyzer.analyze_table_region(
                    page_content['page_image'],
                    table['bbox']
                )
            else:
                # Use simple conversion for simple tables
                logger.debug(f"Page {page_num}: Converting simple table to markdown")
                table_md = self.parser.simple_table_to_markdown(table['data'])

            if table_md:
                markdown_parts.append(f"\n{table_md}\n")

        # 3. Process images
        images = page_content.get('images', [])
        image_count = len(images)

        for img_idx, image_data in enumerate(images):
            logger.debug(f"Page {page_num}: Analyzing image {img_idx + 1}/{image_count}")

            # Analyze image with Gemini
            image_description = self.analyzer.analyze_image(image_data['image'])

            if image_description:
                markdown_parts.append(f"\n**[Image {img_idx + 1}]**\n\n{image_description}\n")

        # Combine all parts
        markdown_content = '\n\n'.join(markdown_parts)

        # Get raw text for search
        raw_text = self.parser.get_full_page_text(page_num - 1)

        return {
            'page_number': page_num,
            'markdown_content': markdown_content,
            'raw_text': raw_text,
            'has_tables': table_count > 0,
            'has_images': image_count > 0,
            'table_count': table_count,
            'image_count': image_count,
            'processing_mode': 'text_first',
            'font_info': self._extract_font_info(text_blocks),
        }

    def _process_page_full_vision(self, page_content: dict) -> dict:
        """
        Process page using full vision approach

        Args:
            page_content: Extracted page content

        Returns:
            Processed page data
        """
        page_num = page_content['page_number']

        logger.debug(f"Page {page_num}: Analyzing full page with Gemini")

        # Analyze entire page with Gemini
        markdown_content = self.analyzer.analyze_full_page(page_content['page_image'])

        # Get raw text for search
        raw_text = self.parser.get_full_page_text(page_num - 1)

        # Count elements
        table_count = len(page_content.get('tables', []))
        image_count = len(page_content.get('images', []))

        return {
            'page_number': page_num,
            'markdown_content': markdown_content,
            'raw_text': raw_text,
            'has_tables': table_count > 0,
            'has_images': image_count > 0,
            'table_count': table_count,
            'image_count': image_count,
            'processing_mode': 'full_vision',
            'font_info': [],
        }

    def _extract_font_info(self, text_blocks: list) -> list:
        """
        Extract unique font information from text blocks

        Args:
            text_blocks: List of text blocks

        Returns:
            List of unique fonts
        """
        fonts = set()
        for block in text_blocks:
            if block.get('font') and block.get('size'):
                fonts.add(f"{block['font']}:{block['size']}")

        return sorted(list(fonts))

    def save_results(self):
        """Save processing results"""
        logger.info("Saving results...")

        # Save JSON
        self.formatter.save_json()

        # Save Markdown
        self.formatter.save_markdown()

        # Save Elasticsearch mapping
        self.formatter.save_mapping()

        logger.info("Results saved successfully")

    def print_statistics(self):
        """Print processing statistics"""
        stats = self.formatter.get_statistics()

        print("\n" + "=" * 60)
        print("PROCESSING STATISTICS")
        print("=" * 60)
        print(f"Total Pages:              {stats['total_pages']}")
        print(f"Total Tables:             {stats['total_tables']}")
        print(f"Total Images:             {stats['total_images']}")
        print(f"Pages with Tables:        {stats['pages_with_tables']}")
        print(f"Pages with Images:        {stats['pages_with_images']}")
        print(f"Total Content Length:     {stats['total_content_length']:,} chars")
        print(f"Avg Content per Page:     {stats['average_content_per_page']:.0f} chars")
        print("=" * 60)


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description='PDF Parser with Gemini AI - Convert PDF to Elasticsearch-ready format',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic usage (text-first mode)
  python main.py input.pdf

  # Use full vision mode
  python main.py input.pdf --mode full_vision

  # Specify output directory
  python main.py input.pdf --output ./my_output

  # Custom DPI for page images
  python main.py input.pdf --dpi 200
        """
    )

    parser.add_argument('pdf_path', type=str, help='Path to PDF file')
    parser.add_argument('--mode', type=str, choices=['text_first', 'full_vision'],
                       default=None, help='Processing mode (default: from config)')
    parser.add_argument('--output', type=str, default=None,
                       help='Output directory (default: from config)')
    parser.add_argument('--dpi', type=int, default=None,
                       help='DPI for page images (default: from config)')

    args = parser.parse_args()

    # Validate PDF path
    pdf_path = Path(args.pdf_path)
    if not pdf_path.exists():
        logger.error(f"PDF file not found: {args.pdf_path}")
        sys.exit(1)

    # Override config if needed
    if args.output:
        Config.OUTPUT_DIR = args.output
    if args.dpi:
        Config.IMAGE_DPI = args.dpi
    if args.mode:
        Config.PROCESSING_MODE = args.mode

    # Create pipeline and process
    try:
        pipeline = PDFProcessorPipeline(str(pdf_path), processing_mode=args.mode)
        pipeline.process_pdf()

    except KeyboardInterrupt:
        logger.warning("\nProcessing interrupted by user")
        sys.exit(1)

    except Exception as e:
        logger.error(f"Processing failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
