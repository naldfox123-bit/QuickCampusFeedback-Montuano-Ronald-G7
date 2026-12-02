"""PD3 hardening tests: access control, validation, data integrity and error pages."""
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse

from .forms import DAILY_LIMIT
from .models import Feedback
from .tests import PASSWORD, VALID, make_admin, make_feedback, make_student


class LoginRequiredTests(TestCase):
    """Every feedback view must send anonymous visitors to the login page."""

    def setUp(self):
        self.fb = make_feedback(make_student())

    def test_every_feedback_url_requires_login(self):
        urls = [reverse('feedback:list'), reverse('feedback:mine'), reverse('feedback:create'),
                reverse('feedback:detail', args=[self.fb.pk]),
                reverse('feedback:update', args=[self.fb.pk]),
                reverse('feedback:delete', args=[self.fb.pk])]
        for url in urls:
            with self.subTest(url=url):
                r = self.client.get(url)
                self.assertRedirects(r, f"{reverse('accounts:login')}?next={url}", fetch_redirect_response=False)

    def test_anonymous_post_cannot_create_update_or_delete(self):
        self.client.post(reverse('feedback:create'), VALID)
        self.client.post(reverse('feedback:update', args=[self.fb.pk]), {**VALID, 'title': 'Changed by nobody'})
        self.client.post(reverse('feedback:delete', args=[self.fb.pk]))
        self.fb.refresh_from_db()
        self.assertEqual(Feedback.objects.count(), 1)
        self.assertEqual(self.fb.title, 'Broken aircon in Room 301')


class AccessControlTests(TestCase):
    """Roles are checked inside the views, not only by hiding buttons."""

    def setUp(self):
        self.maria = make_student('maria')
        self.pedro = make_student('pedro')
        self.theirs = make_feedback(self.pedro, title='Wi-Fi is slow in the library')
        self.client.login(username='maria', password=PASSWORD)

    def test_changing_the_id_in_the_url_cannot_edit_or_delete_another_users_record(self):
        for name in ('feedback:update', 'feedback:delete'):
            url = reverse(name, args=[self.theirs.pk])
            with self.subTest(view=name):
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(self.client.post(url, VALID).status_code, 404)
        self.theirs.refresh_from_db()
        self.assertEqual(self.theirs.title, 'Wi-Fi is slow in the library')
        self.assertEqual(self.theirs.user, self.pedro)

    def test_owner_cannot_be_changed_by_posting_a_user_field(self):
        mine = make_feedback(self.maria)
        self.client.post(reverse('feedback:update', args=[mine.pk]),
                         {**VALID, 'title': 'Aircon fixed? not yet', 'user': self.pedro.pk})
        mine.refresh_from_db()
        self.assertEqual(mine.user, self.maria)

    def test_student_cannot_open_the_admin_panel_or_django_admin(self):
        r = self.client.get(reverse('dashboard:admin_panel'))
        self.assertRedirects(r, reverse('dashboard:home'), fetch_redirect_response=False)
        self.assertEqual(self.client.get('/admin/').status_code, 302)

    def test_admin_cannot_use_student_only_views(self):
        self.client.logout()
        make_admin()
        self.client.login(username='boss', password=PASSWORD)
        for name in ('feedback:create', 'feedback:mine'):
            r = self.client.get(reverse(name))
            self.assertRedirects(r, reverse('dashboard:home'), fetch_redirect_response=False)
        self.client.post(reverse('feedback:create'), VALID)
        self.assertEqual(Feedback.objects.count(), 1)


class PostOnlyActionsTests(TestCase):
    def setUp(self):
        self.maria = make_student('maria')
        self.fb = make_feedback(self.maria)
        self.client.login(username='maria', password=PASSWORD)

    def test_get_never_deletes_it_only_asks_for_confirmation(self):
        r = self.client.get(reverse('feedback:delete', args=[self.fb.pk]))
        self.assertContains(r, 'Delete feedback?')
        self.assertTrue(Feedback.objects.filter(pk=self.fb.pk).exists())

    def test_put_and_delete_http_methods_do_not_delete(self):
        url = reverse('feedback:delete', args=[self.fb.pk])
        self.assertEqual(self.client.put(url).status_code, 405)
        self.assertEqual(self.client.delete(url).status_code, 405)
        self.assertTrue(Feedback.objects.filter(pk=self.fb.pk).exists())

    def test_forms_have_csrf_tokens_and_post_without_token_is_rejected(self):
        for url in (reverse('feedback:create'), reverse('feedback:update', args=[self.fb.pk]),
                    reverse('feedback:delete', args=[self.fb.pk])):
            self.assertContains(self.client.get(url), 'csrfmiddlewaretoken')
        from django.test import Client
        strict = Client(enforce_csrf_checks=True)
        strict.login(username='maria', password=PASSWORD)
        r = strict.post(reverse('feedback:delete', args=[self.fb.pk]))
        self.assertEqual(r.status_code, 403)
        self.assertTrue(Feedback.objects.filter(pk=self.fb.pk).exists())


class ValidationTests(TestCase):
    def setUp(self):
        self.student = make_student()
        self.client.login(username='maria', password=PASSWORD)

    def test_whitespace_only_text_is_rejected_on_the_server(self):
        r = self.client.post(reverse('feedback:create'), {**VALID, 'title': '          ', 'description': ' ' * 30})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Feedback.objects.count(), 0)

    def test_too_long_values_are_rejected(self):
        r = self.client.post(reverse('feedback:create'), {**VALID, 'title': 'T' * 101, 'description': 'D' * 1001})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Feedback.objects.count(), 0)

    def test_html_in_text_is_escaped_not_executed(self):
        payload = '<script>alert(1)</script>'
        self.client.post(reverse('feedback:create'), {**VALID, 'title': 'XSS test title', 'description': payload + ' pad pad'})
        fb = Feedback.objects.get()
        for url in (reverse('feedback:detail', args=[fb.pk]), reverse('feedback:list'), reverse('feedback:mine')):
            self.assertNotContains(self.client.get(url), payload)

    def test_error_and_success_messages_are_shown(self):
        bad = self.client.post(reverse('feedback:create'), {})
        self.assertContains(bad, 'Please fix the errors below.')
        ok = self.client.post(reverse('feedback:create'), VALID, follow=True)
        self.assertContains(ok, 'Your feedback was submitted')
        fb = Feedback.objects.get()
        upd = self.client.post(reverse('feedback:update', args=[fb.pk]), {**VALID, 'description': 'Now it also leaks water.'}, follow=True)
        self.assertContains(upd, 'Your feedback was updated')
        dele = self.client.post(reverse('feedback:delete', args=[fb.pk]), follow=True)
        self.assertContains(dele, 'The feedback was deleted')

    def test_redirect_after_post_prevents_duplicate_on_refresh(self):
        r = self.client.post(reverse('feedback:create'), VALID)
        self.assertEqual(r.status_code, 302)
        self.client.get(r['Location'])
        self.assertEqual(Feedback.objects.count(), 1)

    def test_daily_limit_is_per_student(self):
        for i in range(DAILY_LIMIT):
            make_feedback(self.student, title=f'Feedback number {i}')
        other = make_student('pedro')
        self.client.logout()
        self.client.login(username='pedro', password=PASSWORD)
        r = self.client.post(reverse('feedback:create'), VALID)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Feedback.objects.filter(user=other).count(), 1)


class DataIntegrityTests(TestCase):
    def setUp(self):
        self.maria = make_student('maria')

    def test_database_rejects_duplicate_title_for_same_user_case_insensitively(self):
        make_feedback(self.maria, title='Broken aircon in Room 301')
        with self.assertRaises(IntegrityError), transaction.atomic():
            Feedback.objects.create(user=self.maria, title='BROKEN AIRCON IN ROOM 301', category='OTHER',
                                    description='A duplicate that bypasses the form.')

    def test_database_rejects_unknown_category_and_blank_text(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Feedback.objects.create(user=self.maria, title='Valid looking title', category='HACK',
                                    description='Valid looking description.')
        with self.assertRaises(IntegrityError), transaction.atomic():
            Feedback.objects.create(user=self.maria, title='     ', category='OTHER',
                                    description='Valid looking description.')

    def test_same_title_is_allowed_for_different_users(self):
        make_feedback(self.maria)
        make_feedback(make_student('pedro'))
        self.assertEqual(Feedback.objects.count(), 2)

    def test_model_validators_enforce_minimum_lengths(self):
        from django.core.exceptions import ValidationError
        fb = Feedback(user=self.maria, title='Hey', category='OTHER', description='short')
        with self.assertRaises(ValidationError) as ctx:
            fb.full_clean()
        self.assertIn('title', ctx.exception.message_dict)
        self.assertIn('description', ctx.exception.message_dict)

    def test_list_page_uses_a_constant_number_of_queries(self):
        for i in range(8):
            make_feedback(make_student(f'user{i}'), title=f'Entry number {i}')
        self.client.login(username='user0', password=PASSWORD)
        with self.assertNumQueries(4):  # session, user, count, one joined page query
            self.client.get(reverse('feedback:list'))


@override_settings(DEBUG=False, ALLOWED_HOSTS=['testserver'])
class ErrorPageTests(TestCase):
    def setUp(self):
        make_student()
        self.client.login(username='maria', password=PASSWORD)

    def test_unknown_url_shows_custom_404_not_debug_page(self):
        r = self.client.get('/this/does/not/exist/')
        self.assertEqual(r.status_code, 404)
        self.assertContains(r, 'Page not found', status_code=404)
        self.assertNotContains(r, 'Request URL', status_code=404)

    def test_missing_or_garbage_ids_do_not_crash(self):
        for name in ('feedback:detail', 'feedback:update', 'feedback:delete'):
            self.assertEqual(self.client.get(reverse(name, args=[999999])).status_code, 404)
        self.assertEqual(self.client.get('/feedback/abc/').status_code, 404)
        self.assertEqual(self.client.get('/feedback/99999999999999999999999/').status_code, 404)

    def test_bad_query_parameters_do_not_crash(self):
        for qs in ('?page=abc', '?page=9999', '?category=%00', '?sort=%27%3B--', '?q=' + 'a' * 5000):
            r = self.client.get(reverse('feedback:list') + qs)
            self.assertIn(r.status_code, (200, 404), qs)

    def test_server_error_page_has_no_traceback(self):
        from django.views.defaults import server_error
        from django.test import RequestFactory
        r = server_error(RequestFactory().get('/'))
        self.assertEqual(r.status_code, 500)
        self.assertIn(b'Something went wrong', r.content)
        self.assertNotIn(b'Traceback', r.content)

    def test_csrf_failure_uses_friendly_page(self):
        from django.test import Client
        strict = Client(enforce_csrf_checks=True)
        r = strict.post(reverse('accounts:login'), {'username': 'maria', 'password': PASSWORD})
        self.assertEqual(r.status_code, 403)
        self.assertContains(r, 'form has expired', status_code=403)


class SettingsSecurityTests(TestCase):
    def test_debug_is_off_in_tests_and_controlled_from_env(self):
        from pathlib import Path
        from django.conf import settings
        self.assertFalse(settings.DEBUG)
        source = (Path(settings.BASE_DIR) / 'campusfeedback' / 'settings.py').read_text()
        self.assertIn("os.getenv('DEBUG'", source)
        self.assertIn("os.getenv('SECRET_KEY'", source)
