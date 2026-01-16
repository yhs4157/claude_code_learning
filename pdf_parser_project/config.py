"""
Configuration and Environment Variables Management
"""
import os
from dotenv import load_dotenv
from typing import Optional

# Load environment variables from .env file
load_dotenv()


class Config:
    """Configuration class for PDF Parser"""

    # Gemini API Configuration
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash-exp")

    # Processing Configuration
    # Mode: 'text_first' or 'full_vision'
    PROCESSING_MODE: str = os.getenv("PROCESSING_MODE", "text_first")

    # Table Detection Thresholds
    TABLE_COMPLEXITY_THRESHOLD: int = int(os.getenv("TABLE_COMPLEXITY_THRESHOLD", "3"))
    # If table has more than this many nested cells, use Gemini Vision

    # Image Processing
    IMAGE_DPI: int = int(os.getenv("IMAGE_DPI", "300"))
    IMAGE_FORMAT: str = os.getenv("IMAGE_FORMAT", "PNG")

    # Output Configuration
    OUTPUT_DIR: str = os.getenv("OUTPUT_DIR", "./output")
    OUTPUT_JSON_FILENAME: str = os.getenv("OUTPUT_JSON_FILENAME", "output.json")
    OUTPUT_MD_FILENAME: str = os.getenv("OUTPUT_MD_FILENAME", "output.md")

    # Elasticsearch Configuration (optional)
    ES_HOST: Optional[str] = os.getenv("ES_HOST")
    ES_PORT: Optional[int] = int(os.getenv("ES_PORT", "9200")) if os.getenv("ES_PORT") else None
    ES_INDEX: str = os.getenv("ES_INDEX", "pdf_documents")

    # API Rate Limiting
    GEMINI_REQUESTS_PER_MINUTE: int = int(os.getenv("GEMINI_REQUESTS_PER_MINUTE", "60"))

    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    @classmethod
    def validate(cls) -> bool:
        """Validate required configuration"""
        if not cls.GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY is required. Please set it in .env file.")
        return True

    @classmethod
    def create_output_dir(cls):
        """Create output directory if it doesn't exist"""
        os.makedirs(cls.OUTPUT_DIR, exist_ok=True)

    @classmethod
    def get_output_json_path(cls) -> str:
        """Get full path for JSON output"""
        return os.path.join(cls.OUTPUT_DIR, cls.OUTPUT_JSON_FILENAME)

    @classmethod
    def get_output_md_path(cls) -> str:
        """Get full path for Markdown output"""
        return os.path.join(cls.OUTPUT_DIR, cls.OUTPUT_MD_FILENAME)


# Prompt Templates for Gemini
class PromptTemplates:
    """Prompt templates for Gemini API"""

    TABLE_EXTRACTION = """
    이 이미지에서 표(Table)를 추출하여 마크다운 형식으로 변환해주세요.

    요구사항:
    1. 모든 셀의 내용을 정확히 보존할 것
    2. 표 안에 표(Nested Table)가 있다면, 가능한 한 구조를 유지하여 변환할 것
    3. 병합된 셀은 적절히 처리할 것
    4. 헤더 행이 있다면 마크다운 표 형식에 맞게 구분선(---)을 추가할 것

    출력 형식: 마크다운 표만 출력 (추가 설명 불필요)
    """

    IMAGE_DESCRIPTION = """
    이 이미지의 내용을 상세히 설명해주세요.

    요구사항:
    1. 이미지에 포함된 모든 텍스트를 추출할 것
    2. 차트, 그래프, 다이어그램이 있다면 그 의미와 데이터를 설명할 것
    3. 이미지의 맥락과 주요 정보를 명확히 전달할 것
    4. 가능하면 구조화된 형태로 설명할 것

    출력 형식: 마크다운 형식으로 작성
    """

    FULL_PAGE_ANALYSIS = """
    이 PDF 페이지의 전체 내용을 마크다운 형식으로 변환해주세요.

    요구사항:
    1. 텍스트의 계층 구조(제목, 부제목 등)를 유지할 것
    2. 표가 있다면 마크다운 표 형식으로 변환할 것
    3. 이미지나 다이어그램이 있다면 그 내용을 설명으로 추가할 것
    4. 원본의 레이아웃과 의미를 최대한 보존할 것
    5. 리스트, 번호 매기기 등의 서식을 유지할 것

    출력 형식: 마크다운 형식으로 작성
    """
