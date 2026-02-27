import difflib
import logging
import unittest
from pathlib import Path
from typing import Optional

from google_ocr.google_lens_direct import (
    GoogleLensClient,
    LensResponse,
    LensAuthError,
)
from google_ocr.lens_parser import (
    LensParser,
    LensResponseError,
    LensParsedResponse,
    LensTextData,
)

# Configure logging for tests
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TestGoogleLensIntegration(unittest.TestCase):
    """Integration tests for Google Lens client"""

    @classmethod
    def setUpClass(cls):
        """Set up test fixtures once for all tests"""
        try:
            cls.client = GoogleLensClient()
            cls.parser = LensParser()
        except LensAuthError as e:
            raise unittest.SkipTest(f"Skipping integration tests - authentication failed: {e}")

        cls.test_image = (
            Path(__file__).parent / "../../test_resources/fixtures/images/example_image.jpg"
        )

        # Expected text file path
        cls.expected_text_path = (
            Path(__file__).parent
            / "../../test_resources/fixtures/expected_outputs/expected_lens_text.txt"
        )

        # Cache for API responses
        cls._cached_response = None

    def _get_cached_response(self):
        """Get cached response or make the API call"""
        if self.__class__._cached_response is None:
            logger.info("Making actual API call to cache response")
            self.__class__._cached_response = self.client.upload_image_from_path_and_get_metadata(
                str(self.test_image)
            )
        else:
            logger.info("Using cached response")
        return self.__class__._cached_response

    def setUp(self):
        """Set up per-test fixtures"""
        # Ensure we have a clean client for each test
        self.client = self.__class__.client
        self.parser = self.__class__.parser

    def test_upload_and_get_metadata_integration(self):
        """
        Integration test for the complete upload_and_get_metadata workflow
        Tests the actual API calls with a real image
        """
        # Execute the complete workflow
        result = self._get_cached_response()

        # Assertions
        self.assertIsNotNone(result, "Should return a LensResponse object")
        self.assertIsInstance(result, LensResponse, "Should return a LensResponse instance")
        self.assertEqual(result.status_code, 200, "Should return 200 status code")
        self.assertIn("Content-Type", result.headers, "Should have content-type header")
        self.assertTrue(len(result.content) > 0, "Should have content in response")
        self.assertTrue(result.content.startswith(")]}'"), "Response should start with JSON prefix")

        # Print test results for visibility
        print(f"\nIntegration test results:")
        print(f"Status Code: {result.status_code}")
        print(f"Content length: {len(result.content)} characters")
        print(f"Response URL: {result.url}")

    def test_response_parsing(self):
        """Test that the response can be properly parsed"""
        # Get metadata first
        result = self._get_cached_response()
        self.assertIsNotNone(result, "Failed to get metadata")

        # Parse the response using the parser
        try:
            parsed = self.parser.parse_lens_response(result.content)
            self.assertIsInstance(parsed, (list, dict), "Parsed response should be a list or dict")
            self.assertTrue(len(parsed) > 0, "Parsed response should have content")
        except LensResponseError as e:
            self.fail(f"Failed to parse response: {e}")

    def test_text_extraction_structure(self):
        """Test that text can be extracted from the parsed response"""
        # Get and parse metadata
        result = self._get_cached_response()
        self.assertIsNotNone(result)

        parsed = self.parser.parse_lens_response(result.content)

        # Extract text data from expected location
        try:
            text_data = parsed[0][2]
            self.assertIsNotNone(text_data, "Text data should exist")
        except (IndexError, TypeError) as e:
            self.fail(f"Unexpected parsed data structure: {e}")

        # Extract text using the parser
        extracted_text = self.parser.extract_text_from_lens_data(text_data)
        self.assertIsInstance(extracted_text, str, "Extracted text should be a string")
        self.assertTrue(len(extracted_text) > 0, "Should extract non-empty text")

        print(f"\nExtracted text length: {len(extracted_text)} characters")
        print(f"First 200 chars: {extracted_text[:200]}...")

    def test_structured_parsing(self):
        """Test the enhanced structured parsing capabilities"""
        # Get metadata
        result = self._get_cached_response()
        self.assertIsNotNone(result)

        # Get full parsed response using the new method
        vsrid = extract_param_from_url(result.url, "vsrid")
        parsed_response = self.parser.parse_full_response(result.content, vsrid)

        self.assertIsInstance(
            parsed_response, LensParsedResponse, "Should return LensParsedResponse"
        )
        self.assertIsNotNone(parsed_response.query_metadata, "Should have query metadata")
        self.assertIsInstance(
            parsed_response.detected_objects, list, "Should have detected objects list"
        )

        # Test structured text data if present
        if parsed_response.text_data:
            self.assertIsInstance(
                parsed_response.text_data, LensTextData, "Should have LensTextData"
            )
            self.assertTrue(
                len(parsed_response.text_data.full_text) > 0, "Should have extracted text"
            )

            # Test paragraph structure
            for paragraph in parsed_response.text_data.paragraphs:
                self.assertIsInstance(paragraph.paragraph_text, str)
                self.assertTrue(len(paragraph.lines) > 0, "Paragraph should have lines")

        print(f"\nStructured parsing results:")
        print(f"Detected objects: {len(parsed_response.detected_objects)}")
        print(f"Has text data: {parsed_response.text_data is not None}")
        print(f"VSRID: {parsed_response.vsrid}")

    def test_functional_text_extraction(self):
        """
        Functional test that compares extracted text against expected output
        with 95% similarity threshold.
        """
        # Get metadata for functional test image
        result = self._get_cached_response()
        self.assertIsNotNone(result, "Failed to get metadata for functional test")

        # Parse response
        parsed = self.parser.parse_lens_response(result.content)

        # Extract text data
        try:
            text_data = parsed[0][2]
        except (IndexError, TypeError) as e:
            self.fail(f"Unexpected parsed data structure: {e}")

        extracted_text = self.parser.extract_text_from_lens_data(text_data)

        # Check if expected text file exists
        if not self.expected_text_path.exists():
            # Create baseline file
            with open(self.expected_text_path, "w", encoding="utf-8") as f:
                f.write(extracted_text)
            self.skipTest(
                f"Created expected text file at {self.expected_text_path}. "
                "Please review the extracted text and rerun the test."
            )

        # Read expected text
        with open(self.expected_text_path, "r", encoding="utf-8") as f:
            expected_text = f.read()

        # Calculate similarity
        matcher = difflib.SequenceMatcher(None, expected_text, extracted_text)
        similarity = matcher.ratio()

        # Print detailed results
        print(f"\nFunctional test results:")
        print(f"Similarity: {similarity:.2%} (threshold: 95%)")
        print(f"Expected length: {len(expected_text)} chars")
        print(f"Extracted length: {len(extracted_text)} chars")

        # Assert minimum similarity
        self.assertGreaterEqual(
            similarity,
            0.95,
            f"Text similarity {similarity:.2%} is below 95% threshold\n"
            f"Expected first 200: {expected_text[:200]}\n"
            f"Extracted first 200: {extracted_text[:200]}",
        )

    def test_extract_text_from_image_consistency(self):
        """
        Test that extract_text_from_image returns the same result as the multi-step process
        """
        # Get result from high-level method
        high_level_result = self.client.extract_text_from_image_path(str(self.test_image))
        self.assertIsNotNone(high_level_result, "High-level method should succeed")

        # Get result from step-by-step process
        metadata = self._get_cached_response()
        self.assertIsNotNone(metadata)

        parsed = self.parser.parse_lens_response(metadata.content)
        text_data = parsed[0][2]
        step_by_step_result = self.parser.extract_text_from_lens_data(text_data)

        # Results should be identical
        self.assertEqual(
            high_level_result,
            step_by_step_result,
            "High-level method should produce same result as step-by-step process",
        )

    def test_client_new_parsing_methods(self):
        """Test the new client methods that use the enhanced parser"""
        # Test get_full_parsed_response
        parsed_response = self.client.get_full_parsed_response_from_file(
            *read_image_file(str(self.test_image))
        )

        self.assertIsNotNone(parsed_response, "Should get parsed response")
        self.assertIsInstance(
            parsed_response, LensParsedResponse, "Should return LensParsedResponse"
        )

        # Verify structure
        if parsed_response.text_data:
            self.assertTrue(len(parsed_response.text_data.full_text) > 0, "Should extract text")

        print(f"\nNew client method results:")
        print(
            f"Text preview: {parsed_response.text_data.full_text[:100] if parsed_response.text_data else 'No text'}..."
        )


# Helper function needed for the test
def extract_param_from_url(url: str, param_name: str) -> Optional[str]:
    """Extract parameter from URL - duplicated here for test independence"""
    from urllib.parse import urlparse, parse_qs

    parsed = urlparse(url)
    params = parse_qs(parsed.query)
    values = params.get(param_name, [])
    return values[0] if values else None


def read_image_file(image_path: str) -> Optional[tuple[bytes, str]]:
    """Read image file - duplicated here for test independence"""
    try:
        with open(image_path, "rb") as f:
            image_data = f.read()
        filename = Path(image_path).name
        return image_data, filename
    except (FileNotFoundError, IOError) as e:
        logger.error(f"Failed to read image file {image_path}: {e}")
        return None


if __name__ == "__main__":
    # Run with verbose output
    unittest.main(verbosity=2)
