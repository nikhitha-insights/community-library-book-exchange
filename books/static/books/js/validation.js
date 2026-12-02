/**
 * Client-side interaction & form validation for Community Library & Book Exchange Hub.
 * Server-side Django validation remains authoritative.
 */

(function () {
  'use strict';

  // Mobile Navigation Toggle
  const navToggle = document.getElementById('navToggle');
  const navMenu = document.getElementById('navMenu');
  if (navToggle && navMenu) {
    navToggle.addEventListener('click', function () {
      const expanded = navMenu.classList.toggle('is-open');
      navToggle.setAttribute('aria-expanded', expanded ? 'true' : 'false');
    });
  }

  // An uploaded cover may be unavailable; use the local placeholder instead.
  document.querySelectorAll('img[data-book-cover]').forEach(function (image) {
    function showFallback() {
      if (image.dataset.fallbackApplied) {
        return;
      }
      image.dataset.fallbackApplied = 'true';
      image.src = image.dataset.fallback;
    }

    image.addEventListener('error', showFallback);
    image.addEventListener('load', function () {
      if (image.naturalWidth <= 1 || image.naturalHeight <= 1) {
        showFallback();
      }
    });
  });

  // Dismissible Alert Banners
  document.querySelectorAll('.alert-close').forEach(function (btn) {
    btn.addEventListener('click', function () {
      const alertEl = btn.closest('.alert');
      if (alertEl) {
        alertEl.remove();
      }
    });
  });

  // Helpers for Inline Client Errors
  function clearFieldError(input) {
    input.classList.remove('is-invalid');
    const existing = input.parentElement.querySelector('.client-error');
    if (existing) {
      existing.remove();
    }
  }

  function showFieldError(input, message) {
    clearFieldError(input);
    input.classList.add('is-invalid');
    const span = document.createElement('span');
    span.className = 'client-error';
    span.textContent = message;
    input.parentElement.appendChild(span);
  }

  const bookCoverInput = document.getElementById('id_cover_image');
  const bookCoverPreview = document.getElementById('bookCoverPreview');
  if (bookCoverInput && bookCoverPreview) {
    const allowedExtensions = ['.jpg', '.jpeg', '.png', '.webp'];
    const maxBytes = 5 * 1024 * 1024;
    const originalPreview = bookCoverPreview.dataset.originalSrc;

    bookCoverInput.addEventListener('change', function () {
      clearFieldError(bookCoverInput);
      const file = bookCoverInput.files && bookCoverInput.files[0];
      if (!file) {
        bookCoverPreview.src = originalPreview;
        return;
      }

      const lowerName = file.name.toLowerCase();
      const hasValidExtension = allowedExtensions.some(function (extension) {
        return lowerName.endsWith(extension);
      });
      if (!hasValidExtension) {
        showFieldError(
          bookCoverInput,
          'Unsupported format. Choose a JPG, JPEG, PNG, or WEBP image.'
        );
        bookCoverInput.value = '';
        return;
      }

      if (file.size > maxBytes) {
        showFieldError(bookCoverInput, 'Book cover image must not exceed 5 MB.');
        bookCoverInput.value = '';
        return;
      }

      const reader = new FileReader();
      reader.onload = function (event) {
        bookCoverPreview.src = event.target.result;
        bookCoverPreview.alt = 'Selected book cover preview';
      };
      reader.onerror = function () {
        showFieldError(bookCoverInput, 'The selected image could not be previewed.');
      };
      reader.readAsDataURL(file);
    });
  }

  // ISBN-10 and ISBN-13 Checksum Validator
  function isValidIsbn(rawValue) {
    const cleaned = rawValue.replace(/[-\s]+/g, '').toUpperCase();
    if (/^\d{9}[\dX]$/.test(cleaned)) {
      let sum = 0;
      for (let i = 0; i < 10; i++) {
        const val = cleaned[i] === 'X' ? 10 : parseInt(cleaned[i], 10);
        sum += (10 - i) * val;
      }
      return sum % 11 === 0;
    }

    if (/^97[89]\d{10}$/.test(cleaned)) {
      let sum = 0;
      for (let i = 0; i < 13; i++) {
        const digit = parseInt(cleaned[i], 10);
        sum += digit * (i % 2 === 0 ? 1 : 3);
      }
      return sum % 10 === 0;
    }

    return false;
  }

  // Validate Book & Request Forms
  document.querySelectorAll('form[data-validate-form="true"]').forEach(function (form) {
    const fields = form.querySelectorAll('[data-validate]');

    function validateField(input) {
      const rule = input.getAttribute('data-validate');
      const value = input.value.trim();

      if (rule === 'required') {
        if (!value) {
          showFieldError(input, 'This field cannot be empty.');
          return false;
        }
      } else if (rule === 'isbn') {
        if (!value) {
          showFieldError(input, 'ISBN is required.');
          return false;
        }
        if (!isValidIsbn(value)) {
          showFieldError(
            input,
            'Enter a valid ISBN-10 or ISBN-13 (e.g. 9780132350884 or 0132350882).'
          );
          return false;
        }
      } else if (rule === 'edition') {
        const num = Number(value);
        if (!value || !Number.isInteger(num) || num < 1 || num > 500) {
          showFieldError(input, 'Edition must be a positive whole number between 1 and 500.');
          return false;
        }
      } else if (rule === 'copies') {
        const num = Number(value);
        if (!value || !Number.isInteger(num) || num < 1 || num > 1000) {
          showFieldError(input, 'Copies must be a positive whole number between 1 and 1000.');
          return false;
        }
      }

      clearFieldError(input);
      return true;
    }

    fields.forEach(function (input) {
      input.addEventListener('blur', function () {
        validateField(input);
      });
      input.addEventListener('input', function () {
        if (input.classList.contains('is-invalid')) {
          validateField(input);
        }
      });
    });

    form.addEventListener('submit', function (event) {
      let formValid = true;
      fields.forEach(function (input) {
        if (!validateField(input)) {
          formValid = false;
        }
      });
      if (!formValid) {
        event.preventDefault();
      }
    });
  });

  // Profile Image Client-Side File Type, 2 MB Size Check & Live Preview
  const imageInput = document.querySelector('input[data-validate="profile-image"]');
  if (imageInput) {
    const allowedExtensions = ['.jpg', '.jpeg', '.png', '.webp'];
    const maxBytes = 2 * 1024 * 1024;
    const previewImg = document.getElementById('avatarPreviewImg');
    const previewInitials = document.getElementById('avatarPreviewInitials');

    imageInput.addEventListener('change', function () {
      clearFieldError(imageInput);
      const file = imageInput.files && imageInput.files[0];
      if (!file) {
        return;
      }

      const lowerName = file.name.toLowerCase();
      const hasValidExt = allowedExtensions.some(function (ext) {
        return lowerName.endsWith(ext);
      });

      if (!hasValidExt) {
        showFieldError(
          imageInput,
          'Unsupported format. Please select a JPG, JPEG, PNG, or WEBP image.'
        );
        imageInput.value = '';
        return;
      }

      if (file.size > maxBytes) {
        showFieldError(imageInput, 'Image size must not exceed 2 MB.');
        imageInput.value = '';
        return;
      }

      if (previewImg) {
        const reader = new FileReader();
        reader.onload = function (e) {
          previewImg.src = e.target.result;
          previewImg.style.display = 'block';
          if (previewInitials) {
            previewInitials.style.display = 'none';
          }
        };
        reader.readAsDataURL(file);
      }
    });
  }
})();
