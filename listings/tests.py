from decimal import Decimal
from io import BytesIO
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth.models import AnonymousUser
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from accounts.models import CustomUser
from ukaytana.views import custom_500

from .forms import ListingForm
from .models import Listing, ListingPhoto


LOCAL_TEST_STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}


def image_upload(name="photo.png", color=(255, 0, 0), content_type="image/png"):
    image = Image.new("RGB", (2, 2), color)
    content = BytesIO()
    image.save(content, format="PNG")
    return SimpleUploadedFile(name, content.getvalue(), content_type=content_type)


@override_settings(DEBUG=False, SECURE_SSL_REDIRECT=False)
class ErrorPageTests(TestCase):
    def test_unknown_url_uses_custom_404_page(self):
        response = self.client.get("/this-page-does-not-exist/")

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(response, "Page not found", status_code=404)
        self.assertNotContains(response, "Traceback", status_code=404)

    @override_settings(DEBUG=True, ALLOWED_HOSTS=["testserver"])
    def test_unknown_url_uses_custom_404_page_when_debug_is_enabled(self):
        response = self.client.get("/this-page-does-not-exist/")

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(
            response, "Oops, this page is off the rack.", status_code=404
        )
        self.assertNotContains(response, "Technical 404", status_code=404)

    def test_missing_listing_id_uses_custom_404_page(self):
        seller = CustomUser.objects.create_user(
            username="missing-listing-seller",
            email="missing-listing-seller@example.test",
            password="Strong-test-password-123",
            role=CustomUser.Role.SELLER,
        )
        self.client.force_login(seller)

        response = self.client.get(
            reverse("listing_detail", kwargs={"pk": 999999})
        )

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")

    def test_custom_500_page_does_not_expose_debug_details(self):
        request = RequestFactory().get("/failed-request/")
        request.user = AnonymousUser()

        response = custom_500(request)

        self.assertEqual(response.status_code, 500)
        self.assertIn(b"Something went wrong", response.content)
        self.assertNotIn(b"Traceback", response.content)


@override_settings(STORAGES=LOCAL_TEST_STORAGES)
class ListingPhotoStorageTests(TestCase):
    def setUp(self):
        self.media_dir = TemporaryDirectory()
        media_settings = override_settings(MEDIA_ROOT=self.media_dir.name)
        media_settings.enable()
        self.addCleanup(media_settings.disable)
        self.addCleanup(self.media_dir.cleanup)

        self.seller = CustomUser.objects.create_user(
            username="seller",
            email="seller@example.test",
            password="Strong-test-password-123",
            role=CustomUser.Role.SELLER,
        )

    def create_listing(self, **overrides):
        values = {
            "seller": self.seller,
            "title": "Vintage top",
            "category": Listing.Category.TOPS,
            "description": "A comfortable secondhand top.",
            "size": Listing.Size.M,
            "condition": Listing.Condition.GOOD,
            "price": Decimal("150.00"),
        }
        values.update(overrides)
        return Listing.objects.create(**values)

    def valid_form_data(self, **overrides):
        values = {
            "title": "Vintage top",
            "category": Listing.Category.TOPS,
            "description": "A comfortable secondhand top.",
            "size": Listing.Size.M,
            "condition": Listing.Condition.GOOD,
            "price": "150.00",
        }
        values.update(overrides)
        return values

    def test_seller_can_create_listing_with_uploaded_photo(self):
        self.client.force_login(self.seller)

        response = self.client.post(
            reverse("listing_create"),
            {
                **self.valid_form_data(),
                "action": "publish",
                "photos": [image_upload()],
            },
        )

        listing = Listing.objects.get()
        photo = listing.photos.get()
        self.assertRedirects(response, reverse("my_listings"))
        self.assertEqual(listing.status, Listing.Status.PUBLISHED)
        self.assertTrue(photo.image.storage.exists(photo.image.name))

    def test_uploaded_photo_can_be_read_back_from_configured_storage(self):
        listing = self.create_listing()
        photo = ListingPhoto.objects.create(
            listing=listing, image=image_upload()
        )

        with photo.image.open("rb") as stored_image:
            self.assertEqual(stored_image.read(), image_upload().read())

    def test_photo_objects_are_saved_under_the_listing_prefix(self):
        listing = self.create_listing()
        photo = ListingPhoto.objects.create(
            listing=listing, image=image_upload()
        )

        self.assertTrue(photo.image.name.startswith("listings/"))

    def test_uploading_same_filename_does_not_overwrite_existing_photo(self):
        listing = self.create_listing()
        first = ListingPhoto.objects.create(
            listing=listing, image=image_upload(color=(255, 0, 0))
        )
        second = ListingPhoto.objects.create(
            listing=listing, image=image_upload(color=(0, 0, 255))
        )

        self.assertNotEqual(first.image.name, second.image.name)
        with first.image.open("rb") as stored_image:
            self.assertEqual(stored_image.read(), image_upload(color=(255, 0, 0)).read())
        with second.image.open("rb") as stored_image:
            self.assertEqual(stored_image.read(), image_upload(color=(0, 0, 255)).read())

    def test_removing_photo_deletes_its_stored_object(self):
        listing = self.create_listing()
        photo = ListingPhoto.objects.create(
            listing=listing, image=image_upload()
        )
        storage = photo.image.storage
        name = photo.image.name
        form = ListingForm(
            data={
                **self.valid_form_data(),
                "remove_photos": [str(photo.pk)],
            },
            instance=listing,
        )

        self.assertTrue(form.is_valid(), form.errors)
        form.save_photos(form.save())

        self.assertFalse(storage.exists(name))
        self.assertFalse(ListingPhoto.objects.filter(pk=photo.pk).exists())

    def test_form_rejects_upload_that_would_exceed_photo_limit(self):
        listing = self.create_listing()
        for _ in range(5):
            ListingPhoto.objects.create(listing=listing, image=image_upload())
        form = ListingForm(
            data=self.valid_form_data(),
            files={"photos": [image_upload("sixth.png")]},
            instance=listing,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("photos", form.errors)

    def test_form_rejects_non_image_upload(self):
        form = ListingForm(
            data=self.valid_form_data(),
            files={
                "photos": [
                    SimpleUploadedFile(
                        "not-an-image.txt", b"not an image", "text/plain"
                    )
                ]
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn("photos", form.errors)

    def test_listing_creation_requires_login(self):
        response = self.client.get(reverse("listing_create"))

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_seller_cannot_edit_another_sellers_listing(self):
        listing = self.create_listing()
        other_seller = CustomUser.objects.create_user(
            username="other-seller",
            email="other-seller@example.test",
            password="Strong-test-password-123",
            role=CustomUser.Role.SELLER,
        )
        self.client.force_login(other_seller)

        response = self.client.get(
            reverse("listing_edit", kwargs={"pk": listing.pk})
        )

        self.assertEqual(response.status_code, 404)

    def test_supabase_storage_generates_signed_object_urls(self):
        listing = self.create_listing()
        photo = ListingPhoto(listing=listing)
        photo.image.name = "listings/photo.png"
        remote_storages = {
            "default": {
                "BACKEND": "storages.backends.s3.S3Storage",
                "OPTIONS": {
                    "bucket_name": "private-listings",
                    "endpoint_url": (
                        "https://storage-project.storage.supabase.co/"
                        "storage/v1/s3"
                    ),
                    "region_name": "ap-southeast-1",
                    "access_key": "test-access-key",
                    "secret_key": "test-secret-key",
                    "addressing_style": "path",
                    "signature_version": "s3v4",
                    "querystring_auth": True,
                },
            },
            "staticfiles": LOCAL_TEST_STORAGES["staticfiles"],
        }

        with override_settings(STORAGES=remote_storages):
            url = photo.image.url

        parsed_url = urlsplit(url)
        self.assertEqual(parsed_url.netloc, "storage-project.storage.supabase.co")
        self.assertIn("/storage/v1/s3/private-listings/listings/photo.png", parsed_url.path)
        self.assertIn("X-Amz-Signature", parse_qs(parsed_url.query))


class AdminListingManagementTests(TestCase):
    def setUp(self):
        self.admin = CustomUser.objects.create_user(
            username="admin",
            email="admin@example.test",
            password="Strong-test-password-123",
            role=CustomUser.Role.ADMIN,
        )
        self.seller = CustomUser.objects.create_user(
            username="seller",
            email="seller@example.test",
            password="Strong-test-password-123",
            role=CustomUser.Role.SELLER,
        )
        self.draft = self.create_listing("Draft item", Listing.Status.DRAFT)
        self.published = self.create_listing(
            "Published item", Listing.Status.PUBLISHED
        )
        self.sold = self.create_listing("Sold item", Listing.Status.SOLD)

    def create_listing(self, title, status):
        return Listing.objects.create(
            seller=self.seller,
            title=title,
            category=Listing.Category.TOPS,
            description="A listing for administrator review.",
            size=Listing.Size.M,
            condition=Listing.Condition.GOOD,
            price=Decimal("150.00"),
            status=status,
        )

    def test_admin_can_view_all_listing_statuses(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse("admin_listings"))

        self.assertEqual(response.status_code, 200)
        for listing in (self.draft, self.published, self.sold):
            self.assertContains(response, listing.title)
        self.assertEqual(response.context["status_tabs"][0], ("", "All", 3))

    def test_admin_can_filter_listings_by_status(self):
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse("admin_listings"), {"status": Listing.Status.PUBLISHED}
        )

        self.assertContains(response, self.published.title)
        self.assertNotContains(response, self.draft.title)
        self.assertNotContains(response, self.sold.title)

    def test_admin_listing_page_requires_login(self):
        response = self.client.get(reverse("admin_listings"))

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_non_admin_cannot_view_admin_listing_page(self):
        self.client.force_login(self.seller)

        response = self.client.get(reverse("admin_listings"))

        self.assertRedirects(
            response, reverse("dashboard"), fetch_redirect_response=False
        )

    def test_admin_can_unpublish_a_listing_from_management_page(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse(
                "listing_status",
                kwargs={"pk": self.published.pk, "action": "unpublish"},
            )
        )

        self.published.refresh_from_db()
        self.assertRedirects(response, reverse("admin_listings"))
        self.assertEqual(self.published.status, Listing.Status.DRAFT)

    def test_admin_can_delete_a_listing_from_management_page(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("listing_delete", kwargs={"pk": self.draft.pk})
        )

        self.assertRedirects(response, reverse("admin_listings"))
        self.assertFalse(Listing.objects.filter(pk=self.draft.pk).exists())

    def test_admin_dashboard_links_to_listing_management(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse("admin_dashboard"))

        self.assertContains(response, reverse("admin_listings"))
        self.assertContains(response, "Manage listings")
