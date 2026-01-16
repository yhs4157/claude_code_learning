"""
Gemini API Analyzer for images and complex tables
"""
import google.generativeai as genai
from PIL import Image
from typing import Optional, List
from io import BytesIO
from config import Config, PromptTemplates
from utils import logger, rate_limit, retry_on_exception


class GeminiAnalyzer:
    """Analyzer using Google Gemini API"""

    def __init__(self, api_key: str = None, model_name: str = None):
        """
        Initialize Gemini Analyzer

        Args:
            api_key: Gemini API key (default from config)
            model_name: Model name (default from config)
        """
        self.api_key = api_key or Config.GEMINI_API_KEY
        self.model_name = model_name or Config.GEMINI_MODEL

        if not self.api_key:
            raise ValueError("Gemini API key is required")

        # Configure Gemini
        genai.configure(api_key=self.api_key)

        # Initialize model
        self.model = genai.GenerativeModel(self.model_name)

        logger.info(f"Initialized Gemini Analyzer with model: {self.model_name}")

    @rate_limit(max_per_minute=Config.GEMINI_REQUESTS_PER_MINUTE)
    @retry_on_exception(max_retries=3, delay=2.0)
    def analyze_image(self, image: Image.Image, prompt: str = None) -> str:
        """
        Analyze image using Gemini Vision

        Args:
            image: PIL Image
            prompt: Custom prompt (default: image description prompt)

        Returns:
            Analysis result text
        """
        if prompt is None:
            prompt = PromptTemplates.IMAGE_DESCRIPTION

        logger.debug(f"Analyzing image with Gemini (size: {image.size})")

        try:
            # Generate content
            response = self.model.generate_content([prompt, image])

            # Extract text from response
            result = response.text

            logger.debug(f"Gemini response length: {len(result)} characters")
            return result

        except Exception as e:
            logger.error(f"Error analyzing image with Gemini: {e}")
            raise

    @rate_limit(max_per_minute=Config.GEMINI_REQUESTS_PER_MINUTE)
    @retry_on_exception(max_retries=3, delay=2.0)
    def extract_table_from_image(self, image: Image.Image) -> str:
        """
        Extract table from image and convert to markdown

        Args:
            image: PIL Image containing table

        Returns:
            Markdown formatted table
        """
        logger.debug(f"Extracting table from image with Gemini (size: {image.size})")

        try:
            # Generate content with table extraction prompt
            response = self.model.generate_content([
                PromptTemplates.TABLE_EXTRACTION,
                image
            ])

            # Extract text from response
            result = response.text

            logger.debug(f"Gemini table extraction result length: {len(result)} characters")
            return result

        except Exception as e:
            logger.error(f"Error extracting table with Gemini: {e}")
            raise

    @rate_limit(max_per_minute=Config.GEMINI_REQUESTS_PER_MINUTE)
    @retry_on_exception(max_retries=3, delay=2.0)
    def analyze_full_page(self, page_image: Image.Image) -> str:
        """
        Analyze full page and convert to markdown

        Args:
            page_image: PIL Image of entire page

        Returns:
            Markdown formatted page content
        """
        logger.debug(f"Analyzing full page with Gemini (size: {page_image.size})")

        try:
            # Generate content with full page analysis prompt
            response = self.model.generate_content([
                PromptTemplates.FULL_PAGE_ANALYSIS,
                page_image
            ])

            # Extract text from response
            result = response.text

            logger.debug(f"Gemini full page analysis result length: {len(result)} characters")
            return result

        except Exception as e:
            logger.error(f"Error analyzing full page with Gemini: {e}")
            raise

    def crop_image_region(self, image: Image.Image, bbox: dict) -> Image.Image:
        """
        Crop image to specific region

        Args:
            image: PIL Image
            bbox: Bounding box dict with x0, y0, x1, y1

        Returns:
            Cropped PIL Image
        """
        # Extract coordinates
        x0 = int(bbox.get('x0', 0))
        y0 = int(bbox.get('y0', 0))
        x1 = int(bbox.get('x1', image.width))
        y1 = int(bbox.get('y1', image.height))

        # Ensure coordinates are within image bounds
        x0 = max(0, min(x0, image.width))
        y0 = max(0, min(y0, image.height))
        x1 = max(0, min(x1, image.width))
        y1 = max(0, min(y1, image.height))

        # Crop image
        cropped = image.crop((x0, y0, x1, y1))

        logger.debug(f"Cropped image from {image.size} to {cropped.size}")
        return cropped

    def analyze_table_region(self, page_image: Image.Image, bbox: dict) -> str:
        """
        Analyze specific table region in page

        Args:
            page_image: PIL Image of full page
            bbox: Bounding box of table region

        Returns:
            Markdown formatted table
        """
        # Crop to table region
        table_image = self.crop_image_region(page_image, bbox)

        # Extract table
        return self.extract_table_from_image(table_image)

    def batch_analyze_images(self, images: List[Image.Image], prompt: str = None) -> List[str]:
        """
        Analyze multiple images

        Args:
            images: List of PIL Images
            prompt: Custom prompt for all images

        Returns:
            List of analysis results
        """
        results = []
        total = len(images)

        logger.info(f"Batch analyzing {total} images")

        for idx, image in enumerate(images, 1):
            logger.info(f"Processing image {idx}/{total}")
            try:
                result = self.analyze_image(image, prompt)
                results.append(result)
            except Exception as e:
                logger.error(f"Failed to analyze image {idx}: {e}")
                results.append(f"[Error analyzing image: {str(e)}]")

        return results

    def get_model_info(self) -> dict:
        """
        Get information about the current model

        Returns:
            Dictionary with model information
        """
        return {
            'model_name': self.model_name,
            'api_configured': bool(self.api_key),
        }
