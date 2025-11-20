"""URL content extractor for Kubernetes documentation."""
import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from urllib.parse import urlparse
import re

import aiohttp
import requests
from bs4 import BeautifulSoup
from html2text import HTML2Text
from tenacity import retry, stop_after_attempt, wait_exponential
from loguru import logger

from config.settings import settings
from config.kubernetes_urls import CONTENT_EXTRACTION_CONFIG, URL_HIERARCHY_PATTERNS


@dataclass
class ExtractedContent:
    """Container for extracted content with metadata."""
    url: str
    title: str
    content: str
    raw_html: Optional[str] = None
    extracted_at: str = None
    content_type: str = "documentation"  # documentation, api_reference, example, etc.
    hierarchy: Dict[str, str] = None
    code_blocks: List[Dict[str, str]] = None
    tables: List[str] = None
    links: List[str] = None

    def __post_init__(self):
        """Initialize derived fields."""
        if self.extracted_at is None:
            self.extracted_at = datetime.utcnow().isoformat()
        if self.hierarchy is None:
            self.hierarchy = {}
        if self.code_blocks is None:
            self.code_blocks = []
        if self.tables is None:
            self.tables = []
        if self.links is None:
            self.links = []

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage."""
        return asdict(self)

    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), indent=2)


class URLExtractor:
    """Extract and parse content from Kubernetes documentation URLs."""

    def __init__(self, cache_dir: Optional[Path] = None):
        """Initialize the URL extractor.

        Args:
            cache_dir: Directory to cache downloaded content. Defaults to settings.cache_dir
        """
        self.cache_dir = cache_dir or settings.cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.session: Optional[aiohttp.ClientSession] = None
        self.html_converter = self._setup_html2text()
        logger.add(
            settings.logs_dir / "url_extraction.log",
            rotation="500 MB",
            level=settings.log_level
        )

    @staticmethod
    def _setup_html2text() -> HTML2Text:
        """Configure HTML to text converter."""
        converter = HTML2Text()
        converter.ignore_links = False
        converter.ignore_images = False
        converter.body_width = 0  # Don't wrap text
        converter.unicode_snob = True
        return converter

    def _get_cache_path(self, url: str) -> Path:
        """Get cache file path for a URL."""
        # Create a safe filename from URL
        safe_name = re.sub(r'[^\w\-_]', '_', urlparse(url).path)
        return self.cache_dir / f"{safe_name}.json"

    def _load_from_cache(self, url: str) -> Optional[ExtractedContent]:
        """Load extracted content from cache if available."""
        cache_path = self._get_cache_path(url)
        if cache_path.exists():
            try:
                with open(cache_path, 'r') as f:
                    data = json.load(f)
                logger.debug(f"Loaded from cache: {url}")
                # Reconstruct ExtractedContent from dict
                return ExtractedContent(**data)
            except Exception as e:
                logger.warning(f"Failed to load cache for {url}: {e}")
        return None

    def _save_to_cache(self, content: ExtractedContent) -> None:
        """Save extracted content to cache."""
        try:
            cache_path = self._get_cache_path(content.url)
            with open(cache_path, 'w') as f:
                f.write(content.to_json())
            logger.debug(f"Cached extraction: {content.url}")
        except Exception as e:
            logger.warning(f"Failed to cache extraction: {e}")

    @staticmethod
    def _extract_code_blocks(html: str) -> List[Dict[str, str]]:
        """Extract code blocks from HTML with language info."""
        code_blocks = []
        soup = BeautifulSoup(html, 'html.parser')

        # Look for code/pre tags
        for pre in soup.find_all(['pre', 'code']):
            # Try to detect language
            classes = pre.get('class', [])
            language = 'text'
            for cls in classes:
                if cls.startswith('language-'):
                    language = cls.replace('language-', '')
                    break

            code_text = pre.get_text(strip=True)
            if code_text:
                code_blocks.append({
                    'language': language,
                    'code': code_text,
                    'context': str(pre.parent) if pre.parent else ''
                })

        return code_blocks

    @staticmethod
    def _extract_tables(html: str) -> List[str]:
        """Extract tables from HTML."""
        tables = []
        soup = BeautifulSoup(html, 'html.parser')

        for table in soup.find_all('table'):
            table_text = table.get_text(strip=True)
            if table_text:
                tables.append(table_text)

        return tables

    @staticmethod
    def _extract_links(html: str, base_url: str) -> List[str]:
        """Extract and resolve links from HTML."""
        links = []
        soup = BeautifulSoup(html, 'html.parser')
        base_domain = urlparse(base_url).scheme + "://" + urlparse(base_url).netloc

        for link in soup.find_all('a', href=True):
            href = link['href']
            # Handle relative URLs
            if href.startswith('/'):
                href = base_domain + href
            elif not href.startswith('http'):
                href = base_url.rstrip('/') + '/' + href

            if href not in links:
                links.append(href)

        return links

    def _extract_hierarchy(self, url: str, soup: BeautifulSoup) -> Dict[str, str]:
        """Extract content hierarchy from URL and page structure."""
        hierarchy = {}

        # Extract from URL path
        path_parts = urlparse(url).path.split('/')
        if len(path_parts) > 2:
            hierarchy['section'] = path_parts[2]  # e.g., 'concepts', 'reference'
        if len(path_parts) > 3:
            hierarchy['subsection'] = path_parts[3]  # e.g., 'workloads', 'storage'

        # Extract from page structure
        title_tag = soup.find('h1')
        if title_tag:
            hierarchy['page_title'] = title_tag.get_text(strip=True)

        # Extract breadcrumb if available
        breadcrumb = soup.find('nav', {'aria-label': 'breadcrumb'})
        if breadcrumb:
            breadcrumbs = [link.get_text(strip=True) for link in breadcrumb.find_all('a')]
            if breadcrumbs:
                hierarchy['breadcrumb'] = ' > '.join(breadcrumbs)

        return hierarchy

    @retry(
        stop=stop_after_attempt(CONTENT_EXTRACTION_CONFIG['retry_attempts']),
        wait=wait_exponential(multiplier=1, min=2, max=10)
    )
    async def _fetch_url_async(self, url: str, session: aiohttp.ClientSession) -> Optional[str]:
        """Fetch URL content asynchronously with retry logic."""
        try:
            headers = {
                'User-Agent': CONTENT_EXTRACTION_CONFIG['user_agent'],
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
            }

            async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(
                total=CONTENT_EXTRACTION_CONFIG['timeout_seconds']
            )) as response:
                if response.status == 200:
                    logger.debug(f"Successfully fetched: {url}")
                    return await response.text()
                else:
                    logger.warning(f"Failed to fetch {url}: HTTP {response.status}")
                    return None
        except asyncio.TimeoutError:
            logger.error(f"Timeout fetching {url}")
            raise
        except Exception as e:
            logger.error(f"Error fetching {url}: {e}")
            raise

    @retry(
        stop=stop_after_attempt(CONTENT_EXTRACTION_CONFIG['retry_attempts']),
        wait=wait_exponential(multiplier=1, min=2, max=10)
    )
    def _fetch_url_sync(self, url: str) -> Optional[str]:
        """Fetch URL content synchronously with retry logic."""
        try:
            headers = {
                'User-Agent': CONTENT_EXTRACTION_CONFIG['user_agent'],
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
            }

            response = requests.get(
                url,
                headers=headers,
                timeout=CONTENT_EXTRACTION_CONFIG['timeout_seconds']
            )
            response.raise_for_status()
            logger.debug(f"Successfully fetched: {url}")
            return response.text
        except requests.RequestException as e:
            logger.error(f"Error fetching {url}: {e}")
            raise

    def _process_html(self, html: str, url: str) -> ExtractedContent:
        """Process HTML content and extract structured information."""
        soup = BeautifulSoup(html, 'html.parser')

        # Remove script and style elements
        for script in soup(['script', 'style']):
            script.decompose()

        # Extract title
        title_tag = soup.find('h1')
        title = title_tag.get_text(strip=True) if title_tag else urlparse(url).path

        # Convert HTML to markdown
        content = self.html_converter.handle(html)

        # Extract additional structured data
        code_blocks = self._extract_code_blocks(html)
        tables = self._extract_tables(html)
        links = self._extract_links(html, url)
        hierarchy = self._extract_hierarchy(url, soup)

        # Determine content type
        content_type = self._classify_content_type(url, soup)

        return ExtractedContent(
            url=url,
            title=title,
            content=content,
            raw_html=html,
            content_type=content_type,
            hierarchy=hierarchy,
            code_blocks=code_blocks,
            tables=tables,
            links=links
        )

    @staticmethod
    def _classify_content_type(url: str, soup: BeautifulSoup) -> str:
        """Classify content type based on URL and page structure."""
        if 'reference' in url:
            return 'api_reference'
        elif 'example' in url or 'tutorial' in url:
            return 'example'
        elif 'concepts' in url:
            return 'concept'
        elif 'tasks' in url:
            return 'task'
        else:
            return 'documentation'

    def extract(self, url: str, use_cache: bool = True) -> Optional[ExtractedContent]:
        """Extract content from a single URL.

        Args:
            url: URL to extract content from
            use_cache: Whether to use cached content if available

        Returns:
            ExtractedContent object or None if extraction failed
        """
        logger.info(f"Extracting content from: {url}")

        # Check cache
        if use_cache:
            cached = self._load_from_cache(url)
            if cached:
                return cached

        try:
            # Fetch content
            html = self._fetch_url_sync(url)
            if not html:
                return None

            # Process HTML
            content = self._process_html(html, url)

            # Save to cache
            self._save_to_cache(content)

            logger.info(f"Successfully extracted: {url} ({len(content.content)} chars)")
            return content

        except Exception as e:
            logger.error(f"Failed to extract {url}: {e}")
            return None

    async def extract_async(self, urls: List[str], use_cache: bool = True) -> Dict[str, Optional[ExtractedContent]]:
        """Extract content from multiple URLs asynchronously.

        Args:
            urls: List of URLs to extract
            use_cache: Whether to use cached content

        Returns:
            Dictionary mapping URLs to ExtractedContent
        """
        results = {}

        async with aiohttp.ClientSession() as session:
            tasks = []

            for url in urls:
                # Check cache first
                if use_cache:
                    cached = self._load_from_cache(url)
                    if cached:
                        results[url] = cached
                        continue

                tasks.append(self._extract_url_async(url, session, results))

            # Execute all tasks
            await asyncio.gather(*tasks, return_exceptions=True)

        return results

    async def _extract_url_async(self, url: str, session: aiohttp.ClientSession, results: Dict) -> None:
        """Helper to extract single URL asynchronously."""
        try:
            html = await self._fetch_url_async(url, session)
            if html:
                content = self._process_html(html, url)
                self._save_to_cache(content)
                results[url] = content
                logger.info(f"Successfully extracted async: {url}")
            else:
                results[url] = None
        except Exception as e:
            logger.error(f"Failed to extract async {url}: {e}")
            results[url] = None

        # Rate limiting
        await asyncio.sleep(CONTENT_EXTRACTION_CONFIG['rate_limit_delay'])

    def extract_batch(self, urls: List[str], use_cache: bool = True, batch_size: int = 5) -> Dict[str, Optional[ExtractedContent]]:
        """Extract content from multiple URLs synchronously with batching.

        Args:
            urls: List of URLs to extract
            use_cache: Whether to use cached content
            batch_size: Number of URLs to process concurrently

        Returns:
            Dictionary mapping URLs to ExtractedContent
        """
        results = {}

        for i in range(0, len(urls), batch_size):
            batch = urls[i:i + batch_size]
            logger.info(f"Processing batch {i//batch_size + 1} ({len(batch)} URLs)")

            for url in batch:
                result = self.extract(url, use_cache=use_cache)
                results[url] = result

            # Rate limiting between batches
            if i + batch_size < len(urls):
                asyncio.run(asyncio.sleep(CONTENT_EXTRACTION_CONFIG['rate_limit_delay']))

        return results

    def clear_cache(self) -> None:
        """Clear the content cache."""
        try:
            for cache_file in self.cache_dir.glob("*.json"):
                cache_file.unlink()
            logger.info(f"Cleared cache directory: {self.cache_dir}")
        except Exception as e:
            logger.error(f"Failed to clear cache: {e}")
