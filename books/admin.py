from django.contrib import admin

from .models import Book, BookRequest, UserProfile


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'author',
        'isbn',
        'edition',
        'copies',
        'availability',
        'owner',
        'created_at',
    )
    search_fields = ('title', 'author', 'isbn', 'owner__username')
    list_filter = ('availability', 'created_at')
    readonly_fields = ('created_at',)
    list_per_page = 20


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'profile_image')
    search_fields = ('user__username', 'user__email')
    list_filter = ('user__is_active',)


@admin.register(BookRequest)
class BookRequestAdmin(admin.ModelAdmin):
    list_display = (
        'book',
        'requester',
        'request_type',
        'status',
        'created_at',
    )
    search_fields = ('book__title', 'requester__username', 'message')
    list_filter = ('request_type', 'status', 'created_at')
    readonly_fields = ('created_at',)
    list_per_page = 20
