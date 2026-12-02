from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from .validators import (
    normalize_isbn,
    validate_isbn,
    validate_not_blank,
    validate_book_cover_image,
    validate_profile_image,
)


class Book(models.Model):
    """Represents a book listed by a community member for borrowing or exchange."""

    AVAILABILITY_AVAILABLE = 'Available'
    AVAILABILITY_RESERVED = 'Reserved'
    AVAILABILITY_BORROWED = 'Borrowed'

    AVAILABILITY_CHOICES = [
        (AVAILABILITY_AVAILABLE, 'Available'),
        (AVAILABILITY_RESERVED, 'Reserved'),
        (AVAILABILITY_BORROWED, 'Borrowed'),
    ]

    title = models.CharField(max_length=200, validators=[validate_not_blank])
    author = models.CharField(max_length=150, validators=[validate_not_blank])
    isbn = models.CharField(max_length=13, validators=[validate_isbn])
    cover_image = models.ImageField(
        upload_to='book_covers/',
        blank=True,
        null=True,
        validators=[validate_book_cover_image],
    )
    edition = models.PositiveIntegerField(
        validators=[
            MinValueValidator(1, message='Edition must be at least 1.'),
            MaxValueValidator(500, message='Edition cannot exceed 500.'),
        ]
    )
    copies = models.PositiveIntegerField(
        validators=[
            MinValueValidator(1, message='Number of copies must be at least 1.'),
            MaxValueValidator(1000, message='Number of copies cannot exceed 1000.'),
        ]
    )
    availability = models.CharField(
        max_length=20,
        choices=AVAILABILITY_CHOICES,
        default=AVAILABILITY_AVAILABLE,
    )
    description = models.TextField(validators=[validate_not_blank])
    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='books',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def clean(self):
        """Normalize text fields and validate availability choices."""
        super().clean()
        if self.title is not None:
            self.title = self.title.strip()
        if self.author is not None:
            self.author = self.author.strip()
        if self.description is not None:
            self.description = self.description.strip()
        if self.isbn is not None:
            self.isbn = normalize_isbn(self.isbn)

        valid_choices = {choice[0] for choice in self.AVAILABILITY_CHOICES}
        if self.availability not in valid_choices:
            raise ValidationError({'availability': 'Select a valid availability status.'})

    def __str__(self):
        return f'{self.title} by {self.author} (ISBN: {self.isbn})'


class UserProfile(models.Model):
    """Stores extended profile details and avatar image for a user."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    profile_image = models.ImageField(
        upload_to='profile_images/',
        blank=True,
        null=True,
        validators=[validate_profile_image],
    )

    def __str__(self):
        return f'Profile of {self.user.username}'


class BookRequest(models.Model):
    """Represents a Borrow or Exchange inquiry submitted by a user for a book."""

    REQUEST_BORROW = 'Borrow'
    REQUEST_EXCHANGE = 'Exchange'
    REQUEST_TYPE_CHOICES = [
        (REQUEST_BORROW, 'Borrow'),
        (REQUEST_EXCHANGE, 'Exchange'),
    ]

    STATUS_PENDING = 'Pending'
    STATUS_APPROVED = 'Approved'
    STATUS_REJECTED = 'Rejected'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_APPROVED, 'Approved'),
        (STATUS_REJECTED, 'Rejected'),
    ]

    book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name='requests',
    )
    requester = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='book_requests',
    )
    request_type = models.CharField(
        max_length=20,
        choices=REQUEST_TYPE_CHOICES,
        default=REQUEST_BORROW,
    )
    message = models.TextField(validators=[validate_not_blank])
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def clean(self):
        super().clean()
        if self.message is not None:
            self.message = self.message.strip()

    def __str__(self):
        return f'{self.request_type} request for "{self.book.title}" by {self.requester.username} ({self.status})'
