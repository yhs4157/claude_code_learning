"""
Utility Functions for PDF Parser
"""
import logging
import time
from typing import List, Dict, Any
from functools import wraps
from config import Config


def setup_logging():
    """Setup logging configuration"""
    logging.basicConfig(
        level=getattr(logging, Config.LOG_LEVEL),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    return logging.getLogger(__name__)


logger = setup_logging()


def rate_limit(max_per_minute: int):
    """
    Decorator to rate limit function calls

    Args:
        max_per_minute: Maximum number of calls allowed per minute
    """
    min_interval = 60.0 / max_per_minute
    last_called = [0.0]

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            elapsed = time.time() - last_called[0]
            wait_time = min_interval - elapsed
            if wait_time > 0:
                logger.debug(f"Rate limiting: waiting {wait_time:.2f}s")
                time.sleep(wait_time)
            last_called[0] = time.time()
            return func(*args, **kwargs)
        return wrapper
    return decorator


def estimate_table_complexity(table_data: List[List[str]]) -> int:
    """
    Estimate table complexity based on structure

    Args:
        table_data: 2D list representing table cells

    Returns:
        Complexity score (higher = more complex)
    """
    if not table_data:
        return 0

    complexity = 0

    # Check for nested tables (cells containing table-like patterns)
    for row in table_data:
        for cell in row:
            if isinstance(cell, str):
                # Look for pipe characters or multiple newlines (potential nested table)
                if '|' in cell and '\n' in cell:
                    complexity += 2
                # Look for multiple consecutive spaces (potential column alignment)
                if '  ' in cell:
                    complexity += 1

    # Check for varying column counts (merged cells)
    col_counts = [len(row) for row in table_data]
    if len(set(col_counts)) > 1:
        complexity += 2

    # Check for large tables
    total_cells = sum(len(row) for row in table_data)
    if total_cells > 50:
        complexity += 1

    return complexity


def merge_overlapping_regions(regions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Merge overlapping bounding box regions

    Args:
        regions: List of regions with 'bbox' key (x0, y0, x1, y1)

    Returns:
        List of merged regions
    """
    if not regions:
        return []

    # Sort by y0 (top position), then x0 (left position)
    sorted_regions = sorted(regions, key=lambda r: (r['bbox'][1], r['bbox'][0]))

    merged = [sorted_regions[0]]

    for current in sorted_regions[1:]:
        last = merged[-1]

        # Check if regions overlap
        if (current['bbox'][0] < last['bbox'][2] and  # x overlap
            current['bbox'][1] < last['bbox'][3]):      # y overlap

            # Merge bounding boxes
            merged[-1]['bbox'] = (
                min(last['bbox'][0], current['bbox'][0]),
                min(last['bbox'][1], current['bbox'][1]),
                max(last['bbox'][2], current['bbox'][2]),
                max(last['bbox'][3], current['bbox'][3])
            )

            # Merge content if exists
            if 'content' in last and 'content' in current:
                merged[-1]['content'] += '\n' + current['content']
        else:
            merged.append(current)

    return merged


def clean_text(text: str) -> str:
    """
    Clean extracted text

    Args:
        text: Raw text

    Returns:
        Cleaned text
    """
    if not text:
        return ""

    # Remove excessive whitespace
    lines = [line.strip() for line in text.split('\n')]
    # Remove empty lines but preserve single newlines
    cleaned_lines = [line for line in lines if line]

    return '\n'.join(cleaned_lines)


def format_bbox(bbox: tuple) -> Dict[str, float]:
    """
    Format bounding box to dict

    Args:
        bbox: Tuple of (x0, y0, x1, y1)

    Returns:
        Dict with x0, y0, x1, y1, width, height
    """
    x0, y0, x1, y1 = bbox
    return {
        'x0': x0,
        'y0': y0,
        'x1': x1,
        'y1': y1,
        'width': x1 - x0,
        'height': y1 - y0
    }


def bytes_to_mb(bytes_size: int) -> float:
    """Convert bytes to megabytes"""
    return bytes_size / (1024 * 1024)


def retry_on_exception(max_retries: int = 3, delay: float = 1.0, backoff: float = 2.0):
    """
    Decorator to retry function on exception

    Args:
        max_retries: Maximum number of retry attempts
        delay: Initial delay between retries (seconds)
        backoff: Multiplier for delay after each retry
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            current_delay = delay
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_retries:
                        logger.error(f"Failed after {max_retries} retries: {e}")
                        raise
                    logger.warning(f"Attempt {attempt + 1} failed: {e}. Retrying in {current_delay}s...")
                    time.sleep(current_delay)
                    current_delay *= backoff
            return None
        return wrapper
    return decorator
