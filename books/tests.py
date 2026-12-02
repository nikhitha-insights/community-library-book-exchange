import io
import os
import shutil
import tempfile

from django.contrib import admin
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .forms import BookForm, BookRequestForm, ProfileForm
from .models import Book, BookRequest, UserProfile


def create_test_image(name='avatar.png', fmt='PNG', size=(64, 64), color=(27, 67, 50)):
    """Generate a valid in-memory image file for upload tests."""
    buf = io.BytesIO()
    img = Image.new('RGB', size, color=color)
    img.save(buf, format=fmt)
    buf.seek(0)
    content_type = f'image/{fmt.lower()}'
    return SimpleUploadedFile(name, buf.read(), content_type=content_type)


class CommunityLibraryTests(TestCase):
    """Comprehensive test suite covering models, forms, views, permissions, and UI contracts."""

    def setUp(self):
        self.temp_media = tempfile.mkdtemp()
        self.owner = User.objects.create_user(
            username='alice',
            email='alice@example.edu',
            password='StrongPassword123!',
        )
        self.other_user = User.objects.create_user(
            username='bob',
            email='bob@example.edu',
            password='StrongPassword123!',
        )
        self.book = Book.objects.create(
            title='Clean Code',
            author='Robert C. Martin',
            isbn='9780132350884',
            edition=1,
            copies=3,
            availability=Book.AVAILABILITY_AVAILABLE,
            description='A handbook of agile software craftsmanship.',
            owner=self.owner,
        )

    def tearDown(self):
        shutil.rmtree(self.temp_media, ignore_errors=True)

    # 1. Homepage
    def test_homepage_renders_hero_stats_and_books(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Knowledge is Better When Shared.')
        self.assertContains(response, 'Clean Code')
        self.assertContains(response, 'Browse Books')
        self.assertContains(response, 'List Your Book')
        self.assertContains(response, 'viewport')
        self.assertNotContains(response, 'covers.openlibrary.org')
        self.assertContains(response, 'books/images/book-placeholder.svg')
        self.assertContains(response, 'Verified ISBN-10 &amp; ISBN-13 Catalog')
        self.assertContains(response, 'hero-photo')

    # 2. Book listing & 13. Availability status
    def test_book_list_displays_books_and_availability_badges(self):
        Book.objects.create(
            title='Design Patterns',
            author='Erich Gamma',
            isbn='0201633612',
            edition=1,
            copies=1,
            availability=Book.AVAILABILITY_RESERVED,
            description='Elements of reusable object-oriented software.',
            owner=self.owner,
        )
        Book.objects.create(
            title='Introduction to Algorithms',
            author='Thomas H. Cormen',
            isbn='9780262033848',
            edition=3,
            copies=2,
            availability=Book.AVAILABILITY_BORROWED,
            description='Comprehensive algorithms textbook.',
            owner=self.owner,
        )
        response = self.client.get(reverse('book_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'badge-available')
        self.assertContains(response, 'badge-reserved')
        self.assertContains(response, 'badge-borrowed')
        self.assertNotContains(response, 'covers.openlibrary.org')
        self.assertContains(response, 'books/images/book-placeholder.svg')

    def test_navbar_profile_pill_shows_initial_or_uploaded_profile_image(self):
        self.client.force_login(self.owner)
        initial_response = self.client.get(reverse('home'))
        self.assertContains(initial_response, 'class="nav-avatar nav-avatar-initial"')
        self.assertContains(initial_response, '>A</span>')

        with override_settings(MEDIA_ROOT=self.temp_media):
            profile = UserProfile.objects.create(user=self.owner)
            profile.profile_image.save('navbar-avatar.png', create_test_image(), save=True)
            image_response = self.client.get(reverse('home'))
            self.assertContains(
                image_response,
                '<img src="/media/profile_images/navbar-avatar.png" alt="" class="nav-avatar">',
            )
            self.assertContains(image_response, 'photo-1507842217343-583bb7270b66')
            self.assertEqual(
                image_response.content.decode().count('/media/profile_images/navbar-avatar.png'),
                1,
            )

    # 3. Book details
    def test_book_detail_displays_full_information(self):
        response = self.client.get(reverse('book_detail', args=[self.book.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Clean Code')
        self.assertContains(response, 'Robert C. Martin')
        self.assertContains(response, '9780132350884')
        self.assertContains(response, 'alice')
        self.assertNotContains(response, 'covers.openlibrary.org')
        self.assertContains(response, 'books/images/book-placeholder.svg')

    # 4. Signup, 5. Login, 6. Logout
    def test_signup_login_logout_flow(self):
        signup_resp = self.client.post(
            reverse('signup'),
            {
                'username': 'charlie',
                'email': 'charlie@example.edu',
                'password1': 'ComplexPass987!',
                'password2': 'ComplexPass987!',
            },
        )
        self.assertRedirects(signup_resp, reverse('home'))
        charlie = User.objects.get(username='charlie')
        self.assertTrue(UserProfile.objects.filter(user=charlie).exists())

        logout_resp = self.client.post(reverse('logout'))
        self.assertRedirects(logout_resp, reverse('home'))
        self.assertFalse(logout_resp.wsgi_request.user.is_authenticated)

        login_resp = self.client.post(
            reverse('login'),
            {'username': 'charlie', 'password': 'ComplexPass987!'},
        )
        self.assertRedirects(login_resp, reverse('home'))
        self.assertTrue(login_resp.wsgi_request.user.is_authenticated)

    # 7. Add a book
    def test_add_book_requires_login_and_sets_owner(self):
        anon_resp = self.client.get(reverse('book_create'))
        self.assertEqual(anon_resp.status_code, 302)

        self.client.login(username='bob', password='StrongPassword123!')
        create_resp = self.client.post(
            reverse('book_create'),
            {
                'title': 'The Pragmatic Programmer',
                'author': 'Andrew Hunt',
                'isbn': '978-0-13-595705-9',
                'edition': 2,
                'copies': 4,
                'availability': Book.AVAILABILITY_AVAILABLE,
                'description': 'From journeyman to master.',
            },
        )
        created = Book.objects.get(title='The Pragmatic Programmer')
        self.assertRedirects(create_resp, reverse('book_detail', args=[created.pk]))
        self.assertEqual(created.owner, self.other_user)
        self.assertEqual(created.isbn, '9780135957059')

    # 8. Edit a book
    def test_owner_can_edit_book(self):
        self.client.login(username='alice', password='StrongPassword123!')
        resp = self.client.post(
            reverse('book_update', args=[self.book.pk]),
            {
                'title': 'Clean Code Updated',
                'author': 'Robert C. Martin',
                'isbn': '9780132350884',
                'edition': 2,
                'copies': 5,
                'availability': Book.AVAILABILITY_RESERVED,
                'description': 'Updated description.',
            },
        )
        self.assertRedirects(resp, reverse('book_detail', args=[self.book.pk]))
        self.book.refresh_from_db()
        self.assertEqual(self.book.title, 'Clean Code Updated')
        self.assertEqual(self.book.availability, Book.AVAILABILITY_RESERVED)

    def test_book_cover_upload_optional_and_preserved_on_edit_without_replacement(self):
        self.assertFalse(BookForm().fields['cover_image'].required)
        self.client.force_login(self.owner)

        with override_settings(MEDIA_ROOT=self.temp_media):
            create_response = self.client.post(
                reverse('book_create'),
                {
                    'title': 'A Coverless Book',
                    'author': 'Community Author',
                    'isbn': '9780132350884',
                    'edition': 1,
                    'copies': 1,
                    'availability': Book.AVAILABILITY_AVAILABLE,
                    'description': 'This book has no uploaded cover.',
                },
            )
            self.assertEqual(create_response.status_code, 302)
            coverless = Book.objects.get(title='A Coverless Book')
            self.assertFalse(coverless.cover_image)

            create_with_cover_response = self.client.post(
                reverse('book_create'),
                {
                    'title': 'A Covered Book',
                    'author': 'Community Author',
                    'isbn': '9780132350884',
                    'edition': 1,
                    'copies': 1,
                    'availability': Book.AVAILABILITY_AVAILABLE,
                    'description': 'This book has an uploaded cover.',
                    'cover_image': create_test_image('created-cover.png'),
                },
            )
            self.assertEqual(create_with_cover_response.status_code, 302)
            covered_book = Book.objects.get(title='A Covered Book')
            self.assertTrue(covered_book.cover_image)

            first_cover = create_test_image('first-cover.png')
            upload_response = self.client.post(
                reverse('book_update', args=[self.book.pk]),
                {
                    'title': self.book.title,
                    'author': self.book.author,
                    'isbn': self.book.isbn,
                    'edition': self.book.edition,
                    'copies': self.book.copies,
                    'availability': self.book.availability,
                    'description': self.book.description,
                    'cover_image': first_cover,
                },
            )
            self.assertEqual(upload_response.status_code, 302)
            self.book.refresh_from_db()
            original_cover_name = self.book.cover_image.name
            self.assertTrue(original_cover_name.startswith('book_covers/'))

            edit_data = {
                'title': self.book.title,
                'author': self.book.author,
                'isbn': self.book.isbn,
                'edition': self.book.edition,
                'copies': self.book.copies,
                'availability': self.book.availability,
                'description': self.book.description,
            }
            keep_cover_response = self.client.post(
                reverse('book_update', args=[self.book.pk]),
                edit_data,
            )
            self.assertEqual(keep_cover_response.status_code, 302)
            self.book.refresh_from_db()
            self.assertEqual(self.book.cover_image.name, original_cover_name)

            replacement = create_test_image('replacement.webp', fmt='WEBP')
            replace_response = self.client.post(
                reverse('book_update', args=[self.book.pk]),
                {**edit_data, 'cover_image': replacement},
            )
            self.assertEqual(replace_response.status_code, 302)
            self.book.refresh_from_db()
            self.assertTrue(self.book.cover_image.name.endswith('replacement.webp'))

            detail_response = self.client.get(reverse('book_detail', args=[self.book.pk]))
            self.assertContains(detail_response, self.book.cover_image.url)
            self.assertContains(detail_response, 'data-book-cover')
            catalog_response = self.client.get(reverse('book_list'))
            self.assertContains(catalog_response, self.book.cover_image.url)
            homepage_response = self.client.get(reverse('home'))
            self.assertContains(homepage_response, self.book.cover_image.url)

    def test_book_cover_validation_rejects_bad_formats_and_files_over_five_mb(self):
        invalid_extension = SimpleUploadedFile(
            'cover.gif',
            b'not an image',
            content_type='image/gif',
        )
        invalid_form = BookForm(
            data={
                'title': 'Test Book',
                'author': 'Test Author',
                'isbn': '9780132350884',
                'edition': 1,
                'copies': 1,
                'availability': Book.AVAILABILITY_AVAILABLE,
                'description': 'Book cover validation test.',
            },
            files={'cover_image': invalid_extension},
        )
        self.assertFalse(invalid_form.is_valid())
        self.assertIn('cover_image', invalid_form.errors)

        oversized_image = Image.frombytes('RGB', (1400, 1400), os.urandom(1400 * 1400 * 3))
        oversized_buffer = io.BytesIO()
        oversized_image.save(oversized_buffer, format='PNG')
        self.assertGreater(len(oversized_buffer.getvalue()), 5 * 1024 * 1024)
        oversized_cover = SimpleUploadedFile(
            'oversized.png',
            oversized_buffer.getvalue(),
            content_type='image/png',
        )
        oversized_form = BookForm(
            data={
                'title': 'Test Book',
                'author': 'Test Author',
                'isbn': '9780132350884',
                'edition': 1,
                'copies': 1,
                'availability': Book.AVAILABILITY_AVAILABLE,
                'description': 'Book cover validation test.',
            },
            files={'cover_image': oversized_cover},
        )
        self.assertFalse(oversized_form.is_valid())
        self.assertIn('5 MB', str(oversized_form.errors['cover_image']))

    # 9. Delete a book
    def test_owner_can_delete_book_via_post(self):
        self.client.login(username='alice', password='StrongPassword123!')
        get_resp = self.client.get(reverse('book_delete', args=[self.book.pk]))
        self.assertEqual(get_resp.status_code, 200)
        self.assertContains(get_resp, 'Delete Permanently')

        post_resp = self.client.post(reverse('book_delete', args=[self.book.pk]))
        self.assertRedirects(post_resp, reverse('book_list'))
        self.assertFalse(Book.objects.filter(pk=self.book.pk).exists())

    # 10. Ownership restrictions
    def test_non_owner_cannot_edit_or_delete_book(self):
        self.client.login(username='bob', password='StrongPassword123!')
        edit_resp = self.client.get(reverse('book_update', args=[self.book.pk]))
        self.assertEqual(edit_resp.status_code, 403)

        del_resp = self.client.post(reverse('book_delete', args=[self.book.pk]))
        self.assertEqual(del_resp.status_code, 403)
        self.assertTrue(Book.objects.filter(pk=self.book.pk).exists())

    # 11. ISBN validation & 12. Edition/copy validation
    def test_isbn_edition_copy_and_availability_validation(self):
        # Valid ISBN-10 with X check digit
        valid_form = BookForm(
            data={
                'title': 'Python Cookbook',
                'author': 'David Beazley',
                'isbn': '0-306-40615-2',
                'edition': 3,
                'copies': 2,
                'availability': 'Available',
                'description': 'Practical Python recipes.',
            }
        )
        self.assertTrue(valid_form.is_valid(), valid_form.errors)
        self.assertEqual(valid_form.cleaned_data['isbn'], '0306406152')

        # Invalid ISBN, edition=0, copies=0, bad availability
        invalid_form = BookForm(
            data={
                'title': '   ',
                'author': '   ',
                'isbn': '9780132350889',
                'edition': 0,
                'copies': 0,
                'availability': 'UnknownStatus',
                'description': '   ',
            }
        )
        self.assertFalse(invalid_form.is_valid())
        for field in ('title', 'author', 'isbn', 'edition', 'copies', 'availability', 'description'):
            self.assertIn(field, invalid_form.errors)

    # 14. Borrow request & 15. Exchange request
    def test_borrow_and_exchange_requests(self):
        self.client.login(username='bob', password='StrongPassword123!')
        borrow_resp = self.client.post(
            reverse('request_book', args=[self.book.pk]),
            {'request_type': BookRequest.REQUEST_BORROW, 'message': 'Can I borrow this for 2 weeks?'},
        )
        self.assertRedirects(borrow_resp, reverse('book_detail', args=[self.book.pk]))
        self.assertTrue(
            BookRequest.objects.filter(
                book=self.book,
                requester=self.other_user,
                request_type=BookRequest.REQUEST_BORROW,
            ).exists()
        )

        exchange_resp = self.client.post(
            reverse('request_book', args=[self.book.pk]),
            {'request_type': BookRequest.REQUEST_EXCHANGE, 'message': 'Will swap with Refactoring.'},
        )
        self.assertRedirects(exchange_resp, reverse('book_detail', args=[self.book.pk]))
        self.assertTrue(
            BookRequest.objects.filter(
                book=self.book,
                requester=self.other_user,
                request_type=BookRequest.REQUEST_EXCHANGE,
            ).exists()
        )

        # Owner cannot request their own book
        self.client.login(username='alice', password='StrongPassword123!')
        self_req = self.client.get(reverse('request_book', args=[self.book.pk]))
        self.assertRedirects(self_req, reverse('book_detail', args=[self.book.pk]))

    def test_profile_displays_request_details_and_only_pending_actions(self):
        pending = BookRequest.objects.create(
            book=self.book,
            requester=self.other_user,
            request_type=BookRequest.REQUEST_BORROW,
            message='I can return this next week.',
        )
        approved = BookRequest.objects.create(
            book=self.book,
            requester=self.owner,
            request_type=BookRequest.REQUEST_EXCHANGE,
            message='Previously approved request.',
            status=BookRequest.STATUS_APPROVED,
        )
        self.client.force_login(self.owner)

        response = self.client.get(reverse('profile'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.other_user.username)
        self.assertContains(response, self.book.title)
        self.assertContains(response, 'Borrow request')
        self.assertContains(response, 'I can return this next week.')
        self.assertContains(response, pending.created_at.strftime('%b %d, %Y'))
        self.assertContains(response, reverse('accept_book_request', args=[pending.pk]))
        self.assertContains(response, reverse('reject_book_request', args=[pending.pk]))
        self.assertNotContains(response, reverse('accept_book_request', args=[approved.pk]))
        self.assertNotContains(response, reverse('reject_book_request', args=[approved.pk]))

    def test_owner_can_accept_pending_request_once_and_reserve_book(self):
        book_request = BookRequest.objects.create(
            book=self.book,
            requester=self.other_user,
            request_type=BookRequest.REQUEST_BORROW,
            message='I would like to borrow this book.',
        )
        self.client.force_login(self.owner)
        accept_url = reverse('accept_book_request', args=[book_request.pk])

        response = self.client.post(accept_url, follow=True)

        self.assertRedirects(response, reverse('profile'))
        self.assertContains(response, 'You approved the borrow request')
        book_request.refresh_from_db()
        self.book.refresh_from_db()
        self.assertEqual(book_request.status, BookRequest.STATUS_APPROVED)
        self.assertEqual(self.book.availability, Book.AVAILABILITY_RESERVED)

        repeated_response = self.client.post(accept_url, follow=True)
        self.assertContains(repeated_response, 'This request has already been processed.')
        book_request.refresh_from_db()
        self.assertEqual(book_request.status, BookRequest.STATUS_APPROVED)
        self.book.refresh_from_db()
        self.assertEqual(self.book.availability, Book.AVAILABILITY_RESERVED)

    def test_request_cannot_be_approved_when_book_is_no_longer_available(self):
        self.book.availability = Book.AVAILABILITY_RESERVED
        self.book.save(update_fields=['availability'])
        book_request = BookRequest.objects.create(
            book=self.book,
            requester=self.other_user,
            request_type=BookRequest.REQUEST_EXCHANGE,
            message='I have a book to exchange.',
        )
        self.client.force_login(self.owner)

        response = self.client.post(
            reverse('accept_book_request', args=[book_request.pk]),
            follow=True,
        )

        self.assertContains(response, 'This book is no longer available')
        book_request.refresh_from_db()
        self.book.refresh_from_db()
        self.assertEqual(book_request.status, BookRequest.STATUS_PENDING)
        self.assertEqual(self.book.availability, Book.AVAILABILITY_RESERVED)

    def test_owner_can_reject_pending_request_without_deleting_it(self):
        book_request = BookRequest.objects.create(
            book=self.book,
            requester=self.other_user,
            request_type=BookRequest.REQUEST_EXCHANGE,
            message='I can offer another textbook.',
        )
        self.client.force_login(self.owner)

        response = self.client.post(
            reverse('reject_book_request', args=[book_request.pk]),
            follow=True,
        )

        self.assertContains(response, 'You rejected the exchange request')
        book_request.refresh_from_db()
        self.book.refresh_from_db()
        self.assertEqual(book_request.status, BookRequest.STATUS_REJECTED)
        self.assertEqual(self.book.availability, Book.AVAILABILITY_AVAILABLE)
        self.assertTrue(BookRequest.objects.filter(pk=book_request.pk).exists())

    def test_only_book_owner_can_accept_or_reject_requests(self):
        book_request = BookRequest.objects.create(
            book=self.book,
            requester=self.other_user,
            request_type=BookRequest.REQUEST_BORROW,
            message='Please consider my request.',
        )
        self.client.force_login(self.other_user)

        for action in ('accept_book_request', 'reject_book_request'):
            response = self.client.post(reverse(action, args=[book_request.pk]))
            self.assertEqual(response.status_code, 404)

        book_request.refresh_from_db()
        self.book.refresh_from_db()
        self.assertEqual(book_request.status, BookRequest.STATUS_PENDING)
        self.assertEqual(self.book.availability, Book.AVAILABILITY_AVAILABLE)

    def test_request_actions_require_login_and_post(self):
        book_request = BookRequest.objects.create(
            book=self.book,
            requester=self.other_user,
            request_type=BookRequest.REQUEST_BORROW,
            message='Please consider my request.',
        )
        accept_url = reverse('accept_book_request', args=[book_request.pk])
        unauthenticated_response = self.client.post(accept_url)
        self.assertEqual(unauthenticated_response.status_code, 302)
        self.assertEqual(
            unauthenticated_response.url,
            f'{reverse("login")}?next={accept_url}',
        )

        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(accept_url).status_code, 405)

    # 16. Profile image upload & 17. Invalid image rejection
    def test_profile_image_upload_and_invalid_image_rejection(self):
        self.client.login(username='alice', password='StrongPassword123!')
        with override_settings(MEDIA_ROOT=self.temp_media):
            valid_img = create_test_image('photo.png', fmt='PNG')
            resp = self.client.post(
                reverse('profile'),
                {'profile_image': valid_img},
            )
            self.assertRedirects(resp, reverse('profile'))
            profile = UserProfile.objects.get(user=self.owner)
            self.assertTrue(bool(profile.profile_image))

            # Replace with WEBP
            webp_img = create_test_image('photo2.webp', fmt='WEBP')
            resp_webp = self.client.post(reverse('profile'), {'profile_image': webp_img})
            self.assertRedirects(resp_webp, reverse('profile'))

            # Reject unsupported extension (.txt / spoofed)
            bad_ext = SimpleUploadedFile('notes.txt', b'not an image', content_type='text/plain')
            bad_form = ProfileForm(files={'profile_image': bad_ext})
            self.assertFalse(bad_form.is_valid())
            self.assertIn('profile_image', bad_form.errors)

            # Reject > 2 MB image
            oversized = SimpleUploadedFile(
                'huge.jpg',
                b'\xff\xd8\xff' + (b'0' * (2 * 1024 * 1024 + 10)),
                content_type='image/jpeg',
            )
            oversized_form = ProfileForm(files={'profile_image': oversized})
            self.assertFalse(oversized_form.is_valid())
            self.assertIn('profile_image', oversized_form.errors)

    def test_profile_photo_removal_deletes_file_and_restores_default_avatar(self):
        remove_url = reverse('profile_remove_photo')
        unauthenticated_response = self.client.post(remove_url)
        self.assertEqual(unauthenticated_response.status_code, 302)
        self.assertEqual(
            unauthenticated_response.url,
            f'{reverse("login")}?next={remove_url}',
        )
        self.client.force_login(self.owner)

        with override_settings(MEDIA_ROOT=self.temp_media):
            profile, _ = UserProfile.objects.get_or_create(user=self.owner)
            profile.profile_image.save('photo-to-remove.png', create_test_image(), save=True)
            image_path = profile.profile_image.path
            self.assertTrue(os.path.isfile(image_path))

            profile_page = self.client.get(reverse('profile'))
            self.assertContains(profile_page, 'Remove Photo')
            self.assertContains(profile_page, "confirm('Remove your profile photo?')")

            response = self.client.post(remove_url, follow=True)
            self.assertContains(response, 'Your profile photo has been removed.')
            self.assertContains(response, 'class="nav-avatar nav-avatar-initial"')
            self.assertContains(response, 'id="avatarPreviewInitials"')
            self.assertNotContains(response, 'Remove Photo')

            profile.refresh_from_db()
            self.assertTrue(UserProfile.objects.filter(pk=profile.pk).exists())
            self.assertFalse(profile.profile_image)
            self.assertFalse(os.path.exists(image_path))

        self.assertEqual(self.client.get(remove_url).status_code, 405)

    def test_profile_photo_removal_cannot_target_another_user(self):
        with override_settings(MEDIA_ROOT=self.temp_media):
            owner_profile, _ = UserProfile.objects.get_or_create(user=self.owner)
            owner_profile.profile_image.save(
                'alice-photo.png',
                create_test_image(),
                save=True,
            )
            image_path = owner_profile.profile_image.path

            self.client.force_login(self.other_user)
            response = self.client.post(
                reverse('profile_remove_photo'),
                {'profile_id': owner_profile.pk},
            )

            self.assertRedirects(response, reverse('profile'))
            owner_profile.refresh_from_db()
            self.assertTrue(owner_profile.profile_image)
            self.assertTrue(os.path.isfile(image_path))

    # 18. Pagination with > 5 books & 19. Search by title and author
    def test_pagination_and_search_by_title_and_author(self):
        for i in range(6):
            Book.objects.create(
                title=f'Algorithms Volume {i}',
                author=f'Author {i}',
                isbn='9780132350884',
                edition=1,
                copies=1,
                availability=Book.AVAILABILITY_AVAILABLE,
                description='Sample academic text.',
                owner=self.owner,
            )

        # Total = 7 books -> page 1 has 5, page 2 has 2
        page1 = self.client.get(reverse('book_list'))
        self.assertEqual(len(page1.context['books']), 5)

        page2 = self.client.get(reverse('book_list') + '?page=2')
        self.assertEqual(len(page2.context['books']), 2)

        # Invalid & out-of-range page numbers
        invalid_page = self.client.get(reverse('book_list') + '?page=abc')
        self.assertEqual(invalid_page.status_code, 200)
        self.assertEqual(invalid_page.context['page_obj'].number, 1)

        out_of_range = self.client.get(reverse('book_list') + '?page=999')
        self.assertEqual(out_of_range.status_code, 200)
        self.assertEqual(out_of_range.context['page_obj'].number, 2)

        # Search by title
        by_title = self.client.get(reverse('book_list') + '?q=Clean')
        self.assertEqual(by_title.context['total_results'], 1)
        self.assertContains(by_title, 'Clean Code')

        # Search by author
        by_author = self.client.get(reverse('book_list') + '?q=Robert')
        self.assertEqual(by_author.context['total_results'], 1)

        # Empty search state
        no_match = self.client.get(reverse('book_list') + '?q=NonExistentBookTitleXYZ')
        self.assertEqual(no_match.context['total_results'], 0)
        self.assertContains(no_match, 'No Matching Books Found')

    # 20. Admin registration check & Request form validation
    def test_admin_registrations_and_request_form_validation(self):
        self.assertIn(Book, admin.site._registry)
        self.assertIn(UserProfile, admin.site._registry)
        self.assertIn(BookRequest, admin.site._registry)

        empty_req = BookRequestForm(data={'request_type': 'Borrow', 'message': '   '})
        self.assertFalse(empty_req.is_valid())
        self.assertIn('message', empty_req.errors)

    def test_backend_audit_csrf_url_names_model_bounds_and_real_oversized_gif_images(self):
        # 1. Verify all named routes resolve cleanly
        url_checks = [
            ('home', []),
            ('book_list', []),
            ('book_create', []),
            ('book_detail', [self.book.pk]),
            ('book_update', [self.book.pk]),
            ('book_delete', [self.book.pk]),
            ('request_book', [self.book.pk]),
            ('signup', []),
            ('login', []),
            ('logout', []),
            ('profile', []),
        ]
        for name, args in url_checks:
            self.assertTrue(reverse(name, args=args).startswith('/'))

        # 2. CSRF protection enforcement on POST endpoints
        csrf_client = Client(enforce_csrf_checks=True)
        resp_no_csrf = csrf_client.post(
            reverse('login'),
            {'username': 'alice', 'password': 'StrongPassword123!'},
        )
        self.assertEqual(resp_no_csrf.status_code, 403)

        # 3. Direct model full_clean() upper/lower bounds
        bad_book = Book(
            title='Bounds Test',
            author='Tester',
            isbn='9780132350884',
            edition=501,
            copies=1001,
            availability='Available',
            description='Testing upper bounds.',
            owner=self.owner,
        )
        with self.assertRaises(ValidationError) as ctx:
            bad_book.full_clean()
        self.assertIn('edition', ctx.exception.message_dict)
        self.assertIn('copies', ctx.exception.message_dict)

        # 4. Reject valid GIF image extension via ProfileForm
        gif_img = create_test_image('anim.gif', fmt='GIF')
        gif_form = ProfileForm(files={'profile_image': gif_img})
        self.assertFalse(gif_form.is_valid())
        self.assertIn('profile_image', gif_form.errors)

        # 5. Reject genuine > 2 MB valid PNG image
        import os
        noise = Image.frombytes('RGB', (900, 900), os.urandom(900 * 900 * 3))
        big_buf = io.BytesIO()
        noise.save(big_buf, format='PNG')
        self.assertGreater(len(big_buf.getvalue()), 2 * 1024 * 1024)
        big_png = SimpleUploadedFile('big.png', big_buf.getvalue(), content_type='image/png')
        big_form = ProfileForm(files={'profile_image': big_png})
        self.assertFalse(big_form.is_valid())
        self.assertIn('2 MB', str(big_form.errors['profile_image']))

        # 6. Zero and negative page numbers handled safely without 500
        for p in ('0', '-1', '99999', 'notanint'):
            resp = self.client.get(reverse('book_list') + f'?page={p}')
            self.assertEqual(resp.status_code, 200)
