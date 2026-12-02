from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import (
    BookForm,
    BookRequestForm,
    LoginForm,
    ProfileForm,
    SignupForm,
)
from .models import Book, BookRequest, UserProfile


def home_view(request):
    """Render the Community Library & Book Exchange Hub homepage with stats and featured listings."""
    all_books = Book.objects.select_related('owner').all()
    featured_books = all_books.filter(availability=Book.AVAILABILITY_AVAILABLE)[:3]
    recent_books = all_books[:6]

    stats = {
        'total_books': all_books.count(),
        'available_books': all_books.filter(availability=Book.AVAILABILITY_AVAILABLE).count(),
        'community_members': User.objects.count(),
        'total_requests': BookRequest.objects.count(),
    }

    context = {
        'featured_books': featured_books,
        'recent_books': recent_books,
        'stats': stats,
    }
    return render(request, 'books/home.html', context)


def book_list(request):
    """Display paginated book catalog (5 per page) with title/author search."""
    query = request.GET.get('q', '').strip()
    availability_filter = request.GET.get('availability', '').strip()

    books_qs = Book.objects.select_related('owner').all()
    if query:
        books_qs = books_qs.filter(
            Q(title__icontains=query) | Q(author__icontains=query)
        )
    if availability_filter in {choice[0] for choice in Book.AVAILABILITY_CHOICES}:
        books_qs = books_qs.filter(availability=availability_filter)

    paginator = Paginator(books_qs, 5)
    page_number = request.GET.get('page', 1)

    try:
        page_obj = paginator.page(page_number)
    except PageNotAnInteger:
        page_obj = paginator.page(1)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages)

    context = {
        'page_obj': page_obj,
        'books': page_obj.object_list,
        'query': query,
        'availability_filter': availability_filter,
        'availability_choices': Book.AVAILABILITY_CHOICES,
        'total_results': paginator.count,
    }
    return render(request, 'books/book_list.html', context)


def book_detail(request, pk):
    """Display full details for a single book along with owner info and action controls."""
    book = get_object_or_404(Book.objects.select_related('owner'), pk=pk)
    owner_profile = UserProfile.objects.filter(user=book.owner).first()
    book_requests = (
        book.requests.select_related('requester').all()
        if request.user.is_authenticated and request.user == book.owner
        else None
    )
    user_existing_request = (
        book.requests.filter(requester=request.user).first()
        if request.user.is_authenticated and request.user != book.owner
        else None
    )

    context = {
        'book': book,
        'owner_profile': owner_profile,
        'book_requests': book_requests,
        'user_existing_request': user_existing_request,
    }
    return render(request, 'books/book_detail.html', context)


@login_required
def book_create(request):
    """Create a new book listing owned by the currently logged-in user."""
    if request.method == 'POST':
        form = BookForm(request.POST, request.FILES)
        if form.is_valid():
            book = form.save(commit=False)
            book.owner = request.user
            book.save()
            messages.success(request, f'"{book.title}" has been added to the library catalog.')
            return redirect('book_detail', pk=book.pk)
        messages.error(request, 'Please correct the errors below before saving your book.')
    else:
        form = BookForm()

    return render(request, 'books/book_form.html', {
        'form': form,
        'is_edit': False,
    })


@login_required
def book_update(request, pk):
    """Edit an existing book listing; restricted strictly to the book owner."""
    book = get_object_or_404(Book, pk=pk)
    if book.owner != request.user:
        messages.error(request, 'You do not have permission to edit this book.')
        return render(request, 'books/403.html', {'book': book, 'action': 'edit'}, status=403)

    if request.method == 'POST':
        form = BookForm(request.POST, request.FILES, instance=book)
        if form.is_valid():
            updated_book = form.save()
            messages.success(request, f'"{updated_book.title}" has been updated successfully.')
            return redirect('book_detail', pk=updated_book.pk)
        messages.error(request, 'Please review the highlighted validation errors.')
    else:
        form = BookForm(instance=book)

    return render(request, 'books/book_form.html', {
        'form': form,
        'book': book,
        'is_edit': True,
    })


@login_required
def book_delete(request, pk):
    """Confirm and delete a book listing via POST; restricted strictly to the book owner."""
    book = get_object_or_404(Book, pk=pk)
    if book.owner != request.user:
        messages.error(request, 'You do not have permission to delete this book.')
        return render(request, 'books/403.html', {'book': book, 'action': 'delete'}, status=403)

    if request.method == 'POST':
        title = book.title
        book.delete()
        messages.success(request, f'"{title}" has been removed from the catalog.')
        return redirect('book_list')

    return render(request, 'books/book_confirm_delete.html', {'book': book})


@login_required
def request_book(request, pk):
    """Allow an authenticated user to submit a Borrow or Exchange request for a book."""
    book = get_object_or_404(Book.objects.select_related('owner'), pk=pk)
    if book.owner == request.user:
        messages.warning(request, 'You cannot submit a borrow or exchange request for your own book.')
        return redirect('book_detail', pk=book.pk)

    if request.method == 'POST':
        form = BookRequestForm(request.POST)
        if form.is_valid():
            book_request = form.save(commit=False)
            book_request.book = book
            book_request.requester = request.user
            book_request.save()
            messages.success(
                request,
                f'Your {book_request.request_type} request for "{book.title}" has been sent to {book.owner.username}.',
            )
            return redirect('book_detail', pk=book.pk)
        messages.error(request, 'Please correct the errors in your request form.')
    else:
        form = BookRequestForm()

    return render(request, 'books/book_request.html', {
        'form': form,
        'book': book,
    })


@login_required
@require_POST
def accept_book_request(request, pk):
    """Approve a pending request only when its book is still available."""
    with transaction.atomic():
        book_request = get_object_or_404(
            BookRequest.objects.select_for_update(),
            pk=pk,
        )
        book = get_object_or_404(
            Book.objects.select_for_update(),
            pk=book_request.book_id,
            owner=request.user,
        )

        if book_request.status != BookRequest.STATUS_PENDING:
            messages.warning(request, 'This request has already been processed.')
        elif book.availability != Book.AVAILABILITY_AVAILABLE:
            messages.error(request, 'This book is no longer available, so the request cannot be approved.')
        else:
            book_request.status = BookRequest.STATUS_APPROVED
            book_request.save(update_fields=['status'])
            book.availability = Book.AVAILABILITY_RESERVED
            book.save(update_fields=['availability'])
            messages.success(
                request,
                f'You approved the {book_request.request_type.lower()} request for "{book.title}".',
            )

    return redirect('profile')


@login_required
@require_POST
def reject_book_request(request, pk):
    """Reject a pending request owned by the current user's book."""
    with transaction.atomic():
        book_request = get_object_or_404(
            BookRequest.objects.select_for_update(),
            pk=pk,
        )
        book = get_object_or_404(
            Book.objects.select_for_update(),
            pk=book_request.book_id,
            owner=request.user,
        )

        if book_request.status != BookRequest.STATUS_PENDING:
            messages.warning(request, 'This request has already been processed.')
        else:
            book_request.status = BookRequest.STATUS_REJECTED
            book_request.save(update_fields=['status'])
            messages.success(
                request,
                f'You rejected the {book_request.request_type.lower()} request for "{book.title}".',
            )

    return redirect('profile')


def signup_view(request):
    """Register a new user account and initialize their profile."""
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            UserProfile.objects.get_or_create(user=user)
            login(request, user)
            messages.success(request, f'Welcome to the Community Library, {user.username}!')
            return redirect('home')
        messages.error(request, 'Please fix the errors below to complete your registration.')
    else:
        form = SignupForm()

    return render(request, 'books/signup.html', {'form': form})


def login_view(request):
    """Authenticate an existing user and redirect to the requested page or homepage."""
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'Welcome back, {user.username}!')
            next_url = request.POST.get('next') or request.GET.get('next')
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                return redirect(next_url)
            return redirect('home')
        messages.error(request, 'Invalid username or password. Please try again.')
    else:
        form = LoginForm(request)

    return render(request, 'books/login.html', {
        'form': form,
        'next': request.GET.get('next', ''),
    })


def logout_view(request):
    """Log out the current user and redirect to the homepage."""
    if request.user.is_authenticated:
        logout(request)
        messages.info(request, 'You have been signed out safely.')
    return redirect('home')


@login_required
def profile_view(request):
    """Display the user profile dashboard and allow profile image upload/replacement."""
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your profile photo has been updated.')
            return redirect('profile')
        messages.error(request, 'Could not update profile photo. Please check the file requirements.')
    else:
        form = ProfileForm(instance=profile)

    my_books = Book.objects.filter(owner=request.user)
    sent_requests = BookRequest.objects.filter(requester=request.user).select_related('book', 'book__owner')
    received_requests = BookRequest.objects.filter(book__owner=request.user).select_related('book', 'requester')

    context = {
        'profile': profile,
        'form': form,
        'my_books': my_books,
        'sent_requests': sent_requests,
        'received_requests': received_requests,
    }
    return render(request, 'books/profile.html', context)


@login_required
@require_POST
def profile_remove_photo(request):
    """Remove only the current user's profile image and preserve their profile record."""
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if profile.profile_image:
        profile.profile_image.delete(save=False)
    profile.profile_image = None
    profile.save(update_fields=['profile_image'])
    messages.success(request, 'Your profile photo has been removed.')
    return redirect('profile')
