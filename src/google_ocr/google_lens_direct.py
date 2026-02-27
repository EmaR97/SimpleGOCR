import logging
import os
from dataclasses import dataclass
from typing import Dict, List, Optional, Any
from urllib.parse import urlparse, parse_qs

import requests
from dotenv import load_dotenv

from google_ocr.lens_parser import LensParser, LensResponseError

# Load environment variables at module level
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Custom exceptions
class LensClientError(Exception):
    """Base exception for Google Lens client errors."""

    pass


class LensAuthError(LensClientError):
    """Raised when authentication (cookies) is missing or invalid."""

    pass


@dataclass
class LensResponse:
    """Data class to hold raw response information."""

    status_code: int
    headers: Dict[str, str]
    content: str
    url: str
    parsed_data: Optional[Any] = None


class GoogleLensClient:
    """Client for interacting with Google Lens API."""

    BASE_URL = "https://lens.google.com/v3/upload"
    METADATA_URL = "https://lens.google.com/qfmetadata"

    def __init__(
        self,
        enid: Optional[str] = None,
        socs: Optional[str] = None,
        session: Optional[requests.Session] = None,
    ):
        self.session = session or requests.Session()
        self.parser = LensParser()
        self._setup_defaults(enid, socs)

    def _setup_defaults(self, enid: Optional[str], socs: Optional[str]) -> None:
        socs_value = socs or os.environ.get("GOOGLE_LENS_SOCS")

        if not socs_value:
            raise LensAuthError(
                "Missing required cookies. Provide enid and socs or set "
                "GOOGLE_LENS_ENID and GOOGLE_LENS_SOCS environment variables."
            )

        self.session.cookies.update({"SOCS": socs_value})
        self.session.headers.update(
            {
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
            }
        )

    def _make_request(self, method: str, url: str, **kwargs) -> LensResponse:
        """Centralized request handling with consistent response formatting."""
        response = self.session.request(method, url, **kwargs)
        response.raise_for_status()
        return LensResponse(
            status_code=response.status_code,
            headers=dict(response.headers),
            content=response.text,
            url=response.url,
        )

    def upload_image(self, image_url: str) -> LensResponse:
        params = {"url": image_url, "authuser": 0}
        return self._make_request("GET", self.BASE_URL, params=params)

    def get_metadata(self, vsrid: str) -> LensResponse:
        params = {"vsrid": vsrid}
        return self._make_request("GET", self.METADATA_URL, params=params)

    def _extract_vsrid_and_fetch_metadata(
        self, url: str, source: str = "upload"
    ) -> Optional[LensResponse]:
        """Common logic for extracting vsrid from URL and fetching metadata."""
        vsrid = extract_param_from_url(url, "vsrid")
        if not vsrid:
            logger.debug("No 'vsrid' parameter found in %s response URL", source)
            return None

        logger.debug("Extracted vsrid from %s: %s", source, vsrid)

        try:
            return self.get_metadata(vsrid)
        except requests.RequestException as e:
            logger.error("Metadata fetch failed: %s", e)
            return None

    def upload_and_get_metadata(self, image_url: str) -> Optional[LensResponse]:
        try:
            upload_response = self.upload_image(image_url)
            return self._extract_vsrid_and_fetch_metadata(upload_response.url, "upload")
        except requests.RequestException as e:
            logger.error("Upload failed: %s", e)
            return None

    def _process_text_extraction(self, metadata_response: LensResponse) -> Optional[str]:
        """Common text extraction logic for both URL and file uploads."""
        if not metadata_response:
            return None

        try:
            parsed = self.parser.parse_lens_response(metadata_response.content)
        except LensResponseError as e:
            logger.error("Failed to parse response: %s", e)
            return None

        try:
            text_data = parsed[0][2]
        except (IndexError, TypeError) as e:
            logger.error("Unexpected parsed data structure: %s", e)
            return None

        return self.parser.extract_text_from_lens_data(text_data)

    def extract_text_from_image(self, image_url: str) -> Optional[str]:
        metadata_response = self.upload_and_get_metadata(image_url)
        return self._process_text_extraction(metadata_response)

    def upload_image_file(self, image_data: bytes, filename: str = "image.png") -> LensResponse:
        files = {"encoded_image": (filename, image_data, "image/png")}
        response = self.session.post(self.BASE_URL, files=files, allow_redirects=False, timeout=30)

        if response.status_code != 303:
            raise LensResponseError(f"Expected 303 redirect, got {response.status_code}")

        redirect_url = response.headers.get("Location")
        if not redirect_url:
            raise LensResponseError("No Location header in redirect response")

        return LensResponse(
            status_code=response.status_code,
            headers=dict(response.headers),
            content=response.text,
            url=redirect_url,
        )

    def upload_file_and_get_metadata(
        self, image_data: bytes, filename: str = "image.png"
    ) -> Optional[LensResponse]:
        try:
            upload_response = self.upload_image_file(image_data, filename)
            return self._extract_vsrid_and_fetch_metadata(upload_response.url, "file upload")
        except (requests.RequestException, LensResponseError) as e:
            logger.error("File upload failed: %s", e)
            return None

    def extract_text_from_image_file(
        self, image_data: bytes, filename: str = "image.png"
    ) -> Optional[str]:
        metadata_response = self.upload_file_and_get_metadata(image_data, filename)
        return self._process_text_extraction(metadata_response)

    def extract_text_from_image_path(self, image_path: str) -> Optional[str]:
        result = read_image_file(image_path)
        if not result:
            return None

        image_data, filename = result
        return self.extract_text_from_image_file(image_data, filename)

    def upload_image_from_path_and_get_metadata(self, image_path: str) -> Optional[LensResponse]:
        result = read_image_file(image_path)
        if not result:
            return None

        image_data, filename = result
        return self.upload_file_and_get_metadata(image_data, filename)

    # New methods using the enhanced parser
    def get_full_parsed_response(self, image_url: str) -> Optional[Any]:
        """Get fully parsed response with structured data."""
        metadata_response = self.upload_and_get_metadata(image_url)
        if not metadata_response:
            return None

        vsrid = extract_param_from_url(metadata_response.url, "vsrid")
        return self.parser.parse_full_response(metadata_response.content, vsrid)

    def get_full_parsed_response_from_file(
        self, image_data: bytes, filename: str = "image.png"
    ) -> Optional[Any]:
        """Get fully parsed response from file upload with structured data."""
        metadata_response = self.upload_file_and_get_metadata(image_data, filename)
        if not metadata_response:
            return None

        vsrid = extract_param_from_url(metadata_response.url, "vsrid")
        return self.parser.parse_full_response(metadata_response.content, vsrid)


# Utility functions


def extract_param_from_url(url: str, param_name: str) -> Optional[str]:
    parsed = urlparse(url)
    params = parse_qs(parsed.query)
    values = params.get(param_name, [])
    return values[0] if values else None


def extract_all_params(url: str) -> Dict[str, List[str]]:
    parsed = urlparse(url)
    return parse_qs(parsed.query)


def read_image_file(image_path: str) -> Optional[tuple[bytes, str]]:
    """
    Read an image file and return its data and filename.

    Returns:
        Tuple of (image_data, filename) if successful, None otherwise.
    """
    try:
        with open(image_path, "rb") as f:
            image_data = f.read()
        filename = os.path.basename(image_path)
        return image_data, filename
    except FileNotFoundError:
        logger.error("Image file not found: %s", image_path)
        return None
    except IOError as e:
        logger.error("Failed to read image file %s: %s", image_path, e)
        return None
