import os
import re
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
ALLOWED_IMAGE_FORMATS = {'JPEG', 'PNG', 'WEBP'}
MAX_PROFILE_IMAGE_SIZE = 2 * 1024 * 1024  # 2 MB
MAX_BOOK_COVER_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB


def normalize_isbn(value: str) -> str:
    """Strip hyphens and spaces from an ISBN and uppercase any trailing 'X'."""
    if value is None:
        return ''
    return re.sub(r'[-\s]+', '', str(value)).upper()


def validate_not_blank(value: str) -> None:
    """Reject empty or whitespace-only text values."""
    if not value or not str(value).strip():
        raise ValidationError('This field cannot be empty or contain only whitespace.')


def validate_isbn(value: str) -> None:
    """Validate that an ISBN string conforms to ISBN-10 or ISBN-13 with a valid check digit."""
    cleaned = normalize_isbn(value)

    if len(cleaned) == 10 and re.fullmatch(r'\d{9}[\dX]', cleaned):
        total = sum(
            (10 - idx) * (10 if ch == 'X' else int(ch))
            for idx, ch in enumerate(cleaned)
        )
        if total % 11 == 0:
            return
        raise ValidationError('Invalid ISBN-10 checksum. Please double-check the digits.')

    if len(cleaned) == 13 and re.fullmatch(r'97[89]\d{10}', cleaned):
        total = sum(
            int(ch) * (1 if idx % 2 == 0 else 3)
            for idx, ch in enumerate(cleaned)
        )
        if total % 10 == 0:
            return
        raise ValidationError('Invalid ISBN-13 checksum. Please double-check the digits.')

    raise ValidationError(
        'Enter a valid ISBN-10 (10 characters) or ISBN-13 (13 digits starting with 978 or 979).'
    )


def validate_profile_image(image) -> None:
    """Validate profile image extension, content format, and 2 MB maximum file size."""
    if not image:
        return

    ext = os.path.splitext(image.name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            'Unsupported image format. Allowed extensions are: JPG, JPEG, PNG, and WEBP.'
        )

    if image.size > MAX_PROFILE_IMAGE_SIZE:
        raise ValidationError(
            'Image file size must not exceed 2 MB.'
        )

    try:
        pos = image.tell() if hasattr(image, 'tell') else None
        with Image.open(image) as img:
            img_format = img.format
            img.verify()
        if pos is not None and hasattr(image, 'seek'):
            image.seek(pos)
        if img_format not in ALLOWED_IMAGE_FORMATS:
            raise ValidationError(
                'Invalid image file content. Upload a genuine JPG, JPEG, PNG, or WEBP image.'
            )
    except (UnidentifiedImageError, OSError):
        raise ValidationError(
            'The uploaded file is not a valid image. Please upload a JPG, JPEG, PNG, or WEBP file.'
        )


def validate_book_cover_image(image) -> None:
    """Validate an optional book cover's extension, image content, and 5 MB limit."""
    if not image:
        return

    ext = os.path.splitext(image.name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            'Unsupported cover format. Allowed extensions are: JPG, JPEG, PNG, and WEBP.'
        )

    if image.size > MAX_BOOK_COVER_IMAGE_SIZE:
        raise ValidationError('Book cover image must not exceed 5 MB.')

    try:
        pos = image.tell() if hasattr(image, 'tell') else None
        with Image.open(image) as img:
            img_format = img.format
            img.verify()
        if pos is not None and hasattr(image, 'seek'):
            image.seek(pos)
        if img_format not in ALLOWED_IMAGE_FORMATS:
            raise ValidationError(
                'Invalid cover image content. Upload a genuine JPG, JPEG, PNG, or WEBP image.'
            )
    except (UnidentifiedImageError, OSError):
        raise ValidationError(
            'The uploaded file is not a valid book cover image. '
            'Upload a JPG, JPEG, PNG, or WEBP file.'
        )
