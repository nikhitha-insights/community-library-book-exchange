from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

from .models import Book, BookRequest, UserProfile
from .validators import (
    normalize_isbn,
    validate_book_cover_image,
    validate_isbn,
    validate_profile_image,
)


class BookForm(forms.ModelForm):
    """Form for creating and updating book listings with server-side validation."""

    isbn = forms.CharField(
        max_length=20,
        label='ISBN (10 or 13 digits)',
        widget=forms.TextInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'e.g. 9780132350884 or 0132350882',
                'data-validate': 'isbn',
            }
        ),
        error_messages={
            'required': 'Please enter the ISBN-10 or ISBN-13 number.',
        },
    )

    class Meta:
        model = Book
        fields = [
            'title',
            'author',
            'isbn',
            'edition',
            'copies',
            'availability',
            'description',
            'cover_image',
        ]
        widgets = {
            'title': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'e.g. Clean Code: A Handbook of Agile Software Craftsmanship',
                    'data-validate': 'required',
                }
            ),
            'author': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'e.g. Robert C. Martin',
                    'data-validate': 'required',
                }
            ),
            'edition': forms.NumberInput(
                attrs={
                    'class': 'form-control',
                    'min': '1',
                    'max': '500',
                    'placeholder': 'e.g. 1',
                    'data-validate': 'edition',
                }
            ),
            'copies': forms.NumberInput(
                attrs={
                    'class': 'form-control',
                    'min': '1',
                    'max': '1000',
                    'placeholder': 'e.g. 2',
                    'data-validate': 'copies',
                }
            ),
            'availability': forms.Select(
                attrs={
                    'class': 'form-control',
                }
            ),
            'description': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 4,
                    'placeholder': 'Describe the book condition, academic subject, and exchange/borrowing notes...',
                    'data-validate': 'required',
                }
            ),
            'cover_image': forms.ClearableFileInput(
                attrs={
                    'class': 'form-control file-input',
                    'accept': '.jpg,.jpeg,.png,.webp',
                }
            ),
        }
        labels = {
            'cover_image': 'Book Cover Image (Optional)',
        }
        help_texts = {
            'cover_image': 'Optional. JPG, JPEG, PNG, or WEBP; maximum file size 5 MB.',
        }
        error_messages = {
            'title': {
                'required': 'Book title cannot be empty.',
                'max_length': 'Book title cannot exceed 200 characters.',
            },
            'author': {
                'required': 'Author name cannot be empty.',
                'max_length': 'Author name cannot exceed 150 characters.',
            },
            'edition': {
                'required': 'Please specify the book edition.',
                'invalid': 'Edition must be a valid positive whole number.',
            },
            'copies': {
                'required': 'Please specify the number of copies.',
                'invalid': 'Copies must be a valid positive whole number.',
            },
            'availability': {
                'required': 'Please choose an availability status.',
                'invalid_choice': 'Select a valid availability status.',
            },
            'description': {
                'required': 'Please provide a short description of the book.',
            },
        }

    def clean_title(self):
        title = (self.cleaned_data.get('title') or '').strip()
        if not title:
            raise ValidationError('Book title cannot be empty.')
        return title

    def clean_author(self):
        author = (self.cleaned_data.get('author') or '').strip()
        if not author:
            raise ValidationError('Author name cannot be empty.')
        return author

    def clean_isbn(self):
        raw_isbn = self.cleaned_data.get('isbn', '')
        cleaned_isbn = normalize_isbn(raw_isbn)
        validate_isbn(cleaned_isbn)
        return cleaned_isbn

    def clean_edition(self):
        edition = self.cleaned_data.get('edition')
        if edition is None or edition < 1:
            raise ValidationError('Edition must be a positive integer (1 or greater).')
        if edition > 500:
            raise ValidationError('Edition cannot exceed 500.')
        return edition

    def clean_copies(self):
        copies = self.cleaned_data.get('copies')
        if copies is None or copies < 1:
            raise ValidationError('Number of copies must be at least 1.')
        if copies > 1000:
            raise ValidationError('Number of copies cannot exceed 1000.')
        return copies

    def clean_availability(self):
        availability = self.cleaned_data.get('availability')
        valid_choices = {choice[0] for choice in Book.AVAILABILITY_CHOICES}
        if availability not in valid_choices:
            raise ValidationError('Select a valid availability status.')
        return availability

    def clean_description(self):
        description = (self.cleaned_data.get('description') or '').strip()
        if not description:
            raise ValidationError('Book description cannot be empty.')
        return description

    def clean_cover_image(self):
        image = self.cleaned_data.get('cover_image')
        validate_book_cover_image(image)
        return image


class SignupForm(UserCreationForm):
    """User registration form requiring username, email, and password confirmation."""

    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'you@university.edu',
                'autocomplete': 'email',
            }
        ),
        error_messages={
            'required': 'An email address is required.',
            'invalid': 'Enter a valid email address.',
        },
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'email')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Choose a username',
            'autocomplete': 'username',
        })
        self.fields['password1'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Create a strong password',
            'autocomplete': 'new-password',
        })
        self.fields['password2'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Confirm your password',
            'autocomplete': 'new-password',
        })

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError('An account with this email address already exists.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
        return user


class LoginForm(AuthenticationForm):
    """Styled login form for authenticating community members."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Enter your username',
            'autocomplete': 'username',
        })
        self.fields['password'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Enter your password',
            'autocomplete': 'current-password',
        })


class ProfileForm(forms.ModelForm):
    """Form for uploading or replacing a user's profile image."""

    profile_image = forms.ImageField(
        required=True,
        label='Profile Photo',
        widget=forms.FileInput(
            attrs={
                'class': 'form-control file-input',
                'accept': '.jpg,.jpeg,.png,.webp',
                'data-validate': 'profile-image',
            }
        ),
        error_messages={
            'required': 'Please select an image file (JPG, JPEG, PNG, or WEBP) to upload.',
            'invalid_image': 'The selected file is not a valid image.',
        },
    )

    class Meta:
        model = UserProfile
        fields = ['profile_image']

    def clean_profile_image(self):
        image = self.cleaned_data.get('profile_image')
        validate_profile_image(image)
        return image


class BookRequestForm(forms.ModelForm):
    """Form for submitting a Borrow or Exchange inquiry for a book."""

    class Meta:
        model = BookRequest
        fields = ['request_type', 'message']
        widgets = {
            'request_type': forms.Select(
                attrs={
                    'class': 'form-control',
                }
            ),
            'message': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 4,
                    'placeholder': 'Introduce yourself, mention preferred pickup/exchange timing, or propose a book to exchange...',
                    'data-validate': 'required',
                }
            ),
        }
        error_messages = {
            'request_type': {
                'required': 'Please choose whether you want to Borrow or Exchange.',
                'invalid_choice': 'Please select either Borrow or Exchange.',
            },
            'message': {
                'required': 'Please include a short message for the book owner.',
            },
        }

    def clean_request_type(self):
        request_type = self.cleaned_data.get('request_type')
        valid_types = {choice[0] for choice in BookRequest.REQUEST_TYPE_CHOICES}
        if request_type not in valid_types:
            raise ValidationError('Please select a valid request type (Borrow or Exchange).')
        return request_type

    def clean_message(self):
        message = (self.cleaned_data.get('message') or '').strip()
        if not message:
            raise ValidationError('Message cannot be empty.')
        return message
