from pathlib import Path
import uuid

from app.core.config import settings
from app.services.exceptions import DomainValidationError, NotFoundError

_SIGNATURES: list[tuple[bytes, str, str]] = [
    (b"\xff\xd8\xff", ".jpg", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", ".png", "image/png"),
    (b"RIFF", ".webp", "image/webp"),
]


def _detect_image_format(data: bytes) -> tuple[str, str]:
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg", "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png", "image/png"
    if len(data) >= 12 and data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return ".webp", "image/webp"
    raise DomainValidationError("Поддерживаются только изображения форматов JPEG, PNG и WebP")


class LocalQuestionImageStorage:

    def __init__(self, root_dir: Path | None = None, max_size_bytes: int | None = None) -> None:
        self.root_dir = Path(root_dir or settings.media_root)
        self.max_size_bytes = max_size_bytes if max_size_bytes is not None else settings.max_image_size_bytes

    def ensure_dir(self) -> None:
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def save_image(self, content: bytes, question_id: int) -> tuple[str, str]:
        """Сохраняет файл и возвращает (stored_filename, public_url)."""
        if not content:
            raise DomainValidationError("Файл изображения пуст")
        if len(content) > self.max_size_bytes:
            raise DomainValidationError(
                f"Размер изображения превышает допустимый лимит ({self.max_size_bytes} байт)"
            )

        extension, _ = _detect_image_format(content)
        self.ensure_dir()

        filename = f"q{question_id}_{uuid.uuid4().hex}{extension}"
        target_path = self.root_dir / filename
        target_path.write_bytes(content)

        url_prefix = settings.media_url_prefix.rstrip("/")
        image_url = f"{url_prefix}/{filename}"
        return filename, image_url

    def resolve_safe_path(self, filename: str) -> Path:
        """Защита от path traversal"""
        if not filename or Path(filename).name != filename or "/" in filename or "\\" in filename:
            raise DomainValidationError("Некорректное имя файла изображения")

        self.ensure_dir()
        base_resolved = self.root_dir.resolve()
        candidate = (self.root_dir / filename).resolve()

        if base_resolved not in candidate.parents:
            raise DomainValidationError("Недопустимый путь к файлу")
        if not candidate.is_file():
            raise NotFoundError("Файл изображения не найден")

        return candidate

    def get_file_for_serving(self, filename: str) -> tuple[Path, str]:
        path = self.resolve_safe_path(filename)
        raw = path.read_bytes()
        _, media_type = _detect_image_format(raw)
        return path, media_type

    def delete_by_url(self, image_url: str | None) -> None:
        if not image_url:
            return
        prefix = settings.media_url_prefix.rstrip("/") + "/"
        if not image_url.startswith(prefix):
            return
        filename = image_url.removeprefix(prefix)
        if not filename or Path(filename).name != filename:
            return
        path = self.root_dir / filename
        if path.is_file():
            path.unlink(missing_ok=True)


question_image_storage = LocalQuestionImageStorage()