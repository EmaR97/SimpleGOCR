from dataclasses import dataclass
from enum import Enum
from typing import Optional, Union, Literal, List, TypeAlias

from pydantic import BaseModel


class DetailLevel(Enum):
    AUTO = "auto"
    LOW = "low"
    HIGH = "high"


class AudioFormat(Enum):
    WAV = "wav"
    MP3 = "mp3"


@dataclass
class ChatCompletionContentPartTextParam:
    text: str
    type: Literal["text"] = "text"


@dataclass
class ImageURL:
    url: str
    detail: Optional[DetailLevel] = None


@dataclass
class ChatCompletionContentPartImageParam:
    image_url: ImageURL
    type: Literal["image_url"] = "image_url"


@dataclass
class InputAudio:
    data: str
    format: AudioFormat


@dataclass
class ChatCompletionContentPartInputAudioParam:
    input_audio: InputAudio
    type: Literal["input_audio"] = "input_audio"


@dataclass
class FileFile:
    file_data: Optional[str] = None
    file_id: Optional[str] = None
    filename: Optional[str] = None


@dataclass
class File:
    file: FileFile
    type: Literal["file"] = "file"


# Type alias for content parts
ChatCompletionContentPartParam = Union[
    ChatCompletionContentPartTextParam, ChatCompletionContentPartImageParam, ChatCompletionContentPartInputAudioParam, File]


@dataclass
class ChatCompletionUserMessageParam:
    content: Union[str, List[ChatCompletionContentPartParam]]
    role: Literal["user"] = "user"
    name: Optional[str] = None


@dataclass
class ChatCompletionDeveloperMessageParam:
    content: Union[str, List[ChatCompletionContentPartTextParam]]
    role: Literal["developer"] = "developer"
    name: Optional[str] = None


@dataclass
class ChatCompletionSystemMessageParam:
    content: Union[str, List[ChatCompletionContentPartTextParam]]
    role: Literal["system"] = "system"
    name: Optional[str] = None


# Type alias for all message types
ChatCompletionMessageParam: TypeAlias = Union[
    ChatCompletionDeveloperMessageParam, ChatCompletionSystemMessageParam, ChatCompletionUserMessageParam,]


@dataclass
class ChatCompletionRequest(BaseModel):
    model: str
    messages: List[ChatCompletionMessageParam]
    temperature: float = 0.7
    stream: Optional[bool] = False
