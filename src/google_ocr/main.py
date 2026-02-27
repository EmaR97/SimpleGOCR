import logging

import requests
from fastapi import FastAPI, HTTPException

from google_ocr.google_lens_direct import GoogleLensClient, LensAuthError
from google_ocr.shared import ChatCompletionRequest, ChatCompletionContentPartImageParam

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Google Lens OCR API", description="Extract text from images using Google Lens")

# Initialize Google Lens client
# Note: Make sure GOOGLE_LENS_SOCS environment variable is set
try:
    lens_client = GoogleLensClient()
except LensAuthError as e:
    logger.error(f"Failed to initialize Google Lens client: {e}")
    logger.warning("Please set GOOGLE_LENS_SOCS environment variable")
    lens_client = None

import base64
import re
from typing import Optional, Tuple


def parse_image_url(url: str) -> Tuple[Optional[bytes], Optional[str]]:
    """Parse image URL and return (image_content, filename) if valid."""
    # Check if it's a base64 data URL
    data_url_pattern = r'^data:image/([^;]+);base64,(.+)$'
    match = re.match(data_url_pattern, url)

    if match:
        # Handle base64 image
        image_format = match.group(1)  # png, jpeg, etc.
        base64_data = match.group(2)
        try:
            image_content = base64.b64decode(base64_data)
            filename = f"image.{image_format}"
            return image_content, filename
        except Exception as e:
            logger.error(f"Failed to decode base64 image: {e}")
            return None, None
    else:
        # Handle regular HTTP/HTTPS URL
        return None, None  # Let the existing download function handle it


def download_image_from_url(url: str) -> Optional[bytes]:
    """Download image from URL and return its bytes. Supports both HTTP URLs and base64 data URLs."""
    # Check if it's a base64 data URL first
    image_content, filename = parse_image_url(url)
    if image_content is not None:
        return image_content

    # If not base64, proceed with HTTP download
    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        return response.content
    except requests.RequestException as e:
        logger.error(f"Failed to download image from {url}: {e}")
        return None


def extract_text_from_image_content(image_content: bytes, filename: str = "image.jpg") -> Optional[str]:
    """Extract text from image bytes using Google Lens."""
    if not lens_client:
        raise HTTPException(status_code=503, detail="Google Lens client not initialized")

    try:
        return lens_client.extract_text_from_image_file(image_content, filename)
    except Exception as e:
        logger.error(f"Failed to extract text from image: {e}")
        return None


@app.post("/v1/completions")
async def chat_completion(request: ChatCompletionRequest):
    """
    Process chat completion requests with image support.
    If an image URL is found in user messages, it will be downloaded and text extracted.
    """
    if not lens_client:
        raise HTTPException(
            status_code=503,
            detail="Google Lens client not initialized. Please set GOOGLE_LENS_SOCS environment variable."
        )

    processed_messages = []

    for message in request.messages:
        if message.role == "user" and isinstance(message.content, list):
            # Process user message with content parts
            processed_content = []

            for part in message.content:
                if isinstance(part, ChatCompletionContentPartImageParam):
                    # Handle image URL
                    image_url = part.image_url.url
                    logger.info(f"Processing image from URL: {image_url}")

                    # Parse URL to check if it's base64
                    image_content, filename = parse_image_url(image_url)

                    # If not base64, download it
                    if image_content is None:
                        image_content = download_image_from_url(image_url)
                        filename = "image.jpg"  # default filename for HTTP downloads

                    if not image_content:
                        # If download/decode fails, keep original part but log warning
                        logger.warning(f"Failed to process image from {image_url}")
                        continue

                    # Extract text from image with appropriate filename
                    extracted_text = extract_text_from_image_content(image_content, filename)

                    processed_content.append(extracted_text)
            # Create new message with processed content
            processed_messages.append({
                "role": "user",
                "content": processed_content
            })

    # Here you would typically call your LLM with the processed messages
    # For now, we'll return the processed request as a demonstration
    return {
        "model": request.model,
        "messages": processed_messages,
        "temperature": request.temperature,
        "stream": request.stream,
        "note": "This is a processed request with images converted to text"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "lens_client_initialized": lens_client is not None
    }


# Optional: Add endpoint for direct image text extraction
@app.post("/extract-text-from-image")
async def extract_text_from_image(image_url: str):
    """
    Direct endpoint to extract text from an image URL.
    Useful for testing or when you only need OCR functionality.
    """
    if not lens_client:
        raise HTTPException(
            status_code=503,
            detail="Google Lens client not initialized. Please set GOOGLE_LENS_SOCS environment variable."
        )

    # Download the image
    image_content = download_image_from_url(image_url)
    if not image_content:
        raise HTTPException(status_code=400, detail=f"Failed to download image from {image_url}")

    # Extract text
    extracted_text = extract_text_from_image_content(image_content)
    if not extracted_text:
        raise HTTPException(status_code=422, detail="Failed to extract text from image")

    return {"extracted_text": extracted_text}
