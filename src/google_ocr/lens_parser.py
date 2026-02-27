import json
import logging
from dataclasses import dataclass, field
from typing import List, Optional, Any

logger = logging.getLogger(__name__)


class LensResponseError(Exception):
    """Raised when the API returns an unexpected response."""

    pass


@dataclass
class BoundingBox:
    """Represents a bounding box with coordinates and confidence."""

    x: float  # Center x coordinate (relative)
    y: float  # Center y coordinate (relative)
    width: float  # Width (relative)
    height: float  # Height (relative)
    confidence: Optional[float] = None
    rotation: Optional[float] = None


@dataclass
class TextWord:
    """Represents a single word with its text and bounding box."""

    text: str
    bounding_box: BoundingBox
    separator: str = " "  # Space or empty string after the word
    word_id: Optional[int] = None


@dataclass
class TextLine:
    """Represents a line of text composed of words."""

    words: List[TextWord]
    bounding_box: BoundingBox
    line_text: str = field(init=False)

    def __post_init__(self):
        self.line_text = "".join(word.text + word.separator for word in self.words).rstrip()


@dataclass
class TextParagraph:
    """Represents a paragraph composed of text lines."""

    lines: List[TextLine]
    bounding_box: BoundingBox
    paragraph_text: str = field(init=False)

    def __post_init__(self):
        self.paragraph_text = "\n".join(line.line_text for line in self.lines)


@dataclass
class DetectedObject:
    """Represents an object detected in the image."""

    object_id: str
    bounding_box: BoundingBox
    is_primary: bool = False
    confidence: Optional[float] = None


@dataclass
class LensTextData:
    """Complete text data extracted from Lens response."""

    paragraphs: List[TextParagraph]
    full_text: str = field(init=False)

    def __post_init__(self):
        self.full_text = "\n\n".join(p.paragraph_text for p in self.paragraphs)


@dataclass
class LensParsedResponse:
    """High-level parsed response from Lens API."""

    query_metadata: Any  # The first element, contains metadata about the query
    detected_objects: List[DetectedObject]  # Detected objects in the image
    text_data: Optional[LensTextData] = None  # Extracted text data if present
    vsrid: Optional[str] = None  # Visual search request ID


class LensParser:
    """Parser for Google Lens API responses."""

    JSON_PREFIX = ")]}'"

    @staticmethod
    def parse_lens_response(raw_content: str) -> Any:
        """Parse the raw JSON response from Lens API."""
        if raw_content.startswith(LensParser.JSON_PREFIX):
            content = raw_content[len(LensParser.JSON_PREFIX) :].lstrip("\n")
        else:
            content = raw_content

        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            raise LensResponseError(f"Failed to parse Lens response as JSON: {e}") from e

    @staticmethod
    def extract_text_from_lens_data(data: Any) -> str:
        """Extract plain text from parsed Lens response data."""
        if not isinstance(data, list) or len(data) == 0:
            return ""

        try:
            paragraphs_container = data[0][0]
        except (IndexError, TypeError):
            logger.debug("Unexpected data structure in Lens response")
            return ""

        if not isinstance(paragraphs_container, list):
            return ""

        text_paragraphs = []
        for paragraph in paragraphs_container:
            if not isinstance(paragraph, list) or len(paragraph) < 2:
                continue

            lines_container = paragraph[1]
            if not isinstance(lines_container, list):
                continue

            text_lines = []
            for line in lines_container:
                if not isinstance(line, list) or len(line) == 0:
                    continue

                words = line[0]
                if not isinstance(words, list):
                    continue

                line_text = "".join(
                    str(word[1]) + str(word[2])
                    for word in words
                    if isinstance(word, list) and len(word) >= 3
                )
                if line_text:
                    text_lines.append(line_text)

            if text_lines:
                text_paragraphs.append("\n".join(text_lines))

        return "\n\n".join(text_paragraphs)

    @staticmethod
    def parse_structured_text(data: Any) -> Optional[LensTextData]:
        """Parse structured text data with bounding boxes."""
        if not isinstance(data, list) or len(data) == 0:
            return None

        try:
            paragraphs_container = data[0][0]
        except (IndexError, TypeError):
            logger.debug("Unexpected data structure in Lens response")
            return None

        if not isinstance(paragraphs_container, list):
            return None

        paragraphs = []
        for paragraph in paragraphs_container:
            if not isinstance(paragraph, list) or len(paragraph) < 2:
                continue

            # Paragraph bounding box
            para_bbox_data = paragraph[0]
            para_bbox = None
            if isinstance(para_bbox_data, list) and len(para_bbox_data) >= 4:
                para_bbox = BoundingBox(
                    x=para_bbox_data[0],
                    y=para_bbox_data[1],
                    width=para_bbox_data[2],
                    height=para_bbox_data[3],
                )

            lines_container = paragraph[1]
            if not isinstance(lines_container, list):
                continue

            lines = []
            for line in lines_container:
                if not isinstance(line, list) or len(line) == 0:
                    continue

                # Line bounding box
                line_bbox_data = line[0] if len(line) > 0 else None
                line_bbox = None
                if isinstance(line_bbox_data, list) and len(line_bbox_data) >= 4:
                    line_bbox = BoundingBox(
                        x=line_bbox_data[0],
                        y=line_bbox_data[1],
                        width=line_bbox_data[2],
                        height=line_bbox_data[3],
                    )

                words_data = line[0] if len(line) > 1 else []
                if not isinstance(words_data, list):
                    continue

                words = []
                for word_data in words_data:
                    if not isinstance(word_data, list) or len(word_data) < 3:
                        continue

                    # Word bounding box
                    word_bbox_data = word_data[0]
                    word_bbox = None
                    if isinstance(word_bbox_data, list) and len(word_bbox_data) >= 4:
                        word_bbox = BoundingBox(
                            x=word_bbox_data[0],
                            y=word_bbox_data[1],
                            width=word_bbox_data[2],
                            height=word_bbox_data[3],
                            confidence=word_data[3] if len(word_data) > 3 else None,
                        )

                    word = TextWord(
                        text=str(word_data[1]),
                        separator=str(word_data[2]) if len(word_data) > 2 else " ",
                        bounding_box=word_bbox or BoundingBox(x=0, y=0, width=0, height=0),
                        word_id=word_data[4] if len(word_data) > 4 else None,
                    )
                    words.append(word)

                if words:
                    line_obj = TextLine(
                        words=words,
                        bounding_box=line_bbox or BoundingBox(x=0, y=0, width=0, height=0),
                    )
                    lines.append(line_obj)

            if lines:
                paragraph_obj = TextParagraph(
                    lines=lines, bounding_box=para_bbox or BoundingBox(x=0, y=0, width=0, height=0)
                )
                paragraphs.append(paragraph_obj)

        return LensTextData(paragraphs=paragraphs) if paragraphs else None

    @staticmethod
    def parse_detected_objects(data: Any) -> List[DetectedObject]:
        """Parse detected objects from Lens response."""
        objects = []
        if not isinstance(data, list) or len(data) < 2:
            return objects

        try:
            objects_data = data[1]
            if not isinstance(objects_data, list):
                return objects

            for obj_data in objects_data:
                if not isinstance(obj_data, list) or len(obj_data) < 3:
                    continue

                # Parse bounding box
                bbox_data = obj_data[0]
                bbox = None
                if isinstance(bbox_data, list) and len(bbox_data) >= 4:
                    bbox = BoundingBox(
                        x=bbox_data[0], y=bbox_data[1], width=bbox_data[2], height=bbox_data[3]
                    )

                obj = DetectedObject(
                    object_id=str(obj_data[1]),
                    is_primary=bool(obj_data[2]) if len(obj_data) > 2 else False,
                    bounding_box=bbox or BoundingBox(x=0, y=0, width=0, height=0),
                    confidence=obj_data[3] if len(obj_data) > 3 else None,
                )
                objects.append(obj)
        except (IndexError, TypeError):
            logger.debug("Could not parse detected objects")

        return objects

    @staticmethod
    def parse_full_response(
        raw_content: str, vsrid: Optional[str] = None
    ) -> Optional[LensParsedResponse]:
        """Parse complete Lens response with all available data."""
        parsed = LensParser.parse_lens_response(raw_content)

        if not isinstance(parsed, list) or len(parsed) < 2:
            return None

        # Extract text data
        text_data = None
        try:
            text_container = parsed[0][2] if len(parsed[0]) > 2 else None
            if text_container:
                text_data = LensParser.parse_structured_text(text_container)
        except (IndexError, TypeError):
            logger.debug("No text data found in response")

        # Extract detected objects
        detected_objects = LensParser.parse_detected_objects(parsed)

        return LensParsedResponse(
            query_metadata=parsed[0] if parsed else None,
            detected_objects=detected_objects,
            text_data=text_data,
            vsrid=vsrid,
        )
