from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser

from .forms import DAILY_LIMIT
from .models import Feedback

PASSWORD = 'S3cure-Pass!9'


def make_student(username='maria'):
    return CustomUser.objects.create_user(username=username, email=f'{username}@cit.edu', password=PASSWORD)


def make_admin():
    return CustomUser.objects.create_superuser(username='boss', email='boss@cit.edu', password=PASSWORD)


def make_feedback(user, title='Broken aircon in Room 301', category='FACILITIES',
                  description='The aircon in Room 301 has not worked for two weeks.'):
    return Feedback.objects.create(user=user, title=title, category=category, description=description)


VALID = {'title': 'Broken aircon in Room 301', 'category': 'FACILITIES',
         'description': 'The aircon in Room 301 has not worked for two weeks.'}


class CreateFeedbackTests(TestCase):
    def setUp(self):
        self.student = make_student()
        self.client.login(username='maria', password=PASSWORD)

    def test_requires_login(self):
        self.client.logout()
        r = self.client.get(reverse('feedback:create'))
        self.assertRedirects(r, f"{reverse('accounts:login')}?next={reverse('feedback:create')}",
                             fetch_redirect_response=False)

    def test_student_can_submit_and_record_is_saved_for_them(self):
        r = self.client.post(reverse('feedback:create'), VALID, follow=True)
        self.assertRedirects(r, reverse('feedback:mine'))
        fb = Feedback.objects.get()
        self.assertEqual(fb.user, self.student)
        self.assertEqual(fb.category, 'FACILITIES')
        self.assertContains(r, 'Your feedback was submitted')

    def test_admin_cannot_submit(self):
        self.client.logout()
        make_admin()
        self.client.login(username='boss', password=PASSWORD)
        r = self.client.post(reverse('feedback:create'), VALID)
        self.assertRedirects(r, reverse('dashboard:home'), fetch_redirect_response=False)
        self.assertEqual(Feedback.objects.count(), 0)

    def test_required_fields(self):
        r = self.client.post(reverse('feedback:create'), {})
        self.assertContains(r, 'This field is required')
        self.assertEqual(Feedback.objects.count(), 0)

    def test_short_title_and_description_rejected(self):
        r = self.client.post(reverse('feedback:create'), {**VALID, 'title': 'Hey', 'description': 'Too short'})
        self.assertContains(r, 'at least 5 characters')
        self.assertContains(r, 'at least 10 characters')
        self.assertEqual(Feedback.objects.count(), 0)

    def test_invalid_category_rejected(self):
        r = self.client.post(reverse('feedback:create'), {**VALID, 'category': 'NOPE'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Feedback.objects.count(), 0)

    def test_duplicate_title_rejected_case_insensitive(self):
        make_feedback(self.student)
        r = self.client.post(reverse('feedback:create'), {**VALID, 'title': 'broken AIRCON in room 301'})
        self.assertContains(r, 'already submitted')
        self.assertEqual(Feedback.objects.count(), 1)

    def test_same_title_allowed_for_different_students(self):
        make_feedback(make_student('pedro'))
        r = self.client.post(reverse('feedback:create'), VALID)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Feedback.objects.count(), 2)

    def test_daily_limit(self):
        for i in range(DAILY_LIMIT):
            make_feedback(self.student, title=f'Feedback number {i}')
        r = self.client.post(reverse('feedback:create'), VALID)
        self.assertContains(r, 'at most')
        self.assertEqual(Feedback.objects.count(), DAILY_LIMIT)


class ManageFeedbackTests(TestCase):
    def setUp(self):
        self.student = make_student()
        self.other = make_student('pedro')
        self.mine = make_feedback(self.student)
        self.theirs = make_feedback(self.other, title='Wi-Fi is slow in the library')
        self.client.login(username='maria', password=PASSWORD)

    def test_my_list_shows_only_own_feedback(self):
        r = self.client.get(reverse('feedback:mine'))
        self.assertContains(r, 'Broken aircon')
        self.assertNotContains(r, 'Wi-Fi is slow')

    def test_update_own_feedback(self):
        r = self.client.post(reverse('feedback:update', args=[self.mine.pk]),
                             {**VALID, 'title': 'Aircon still broken in Room 301'})
        self.assertRedirects(r, reverse('feedback:mine'))
        self.mine.refresh_from_db()
        self.assertEqual(self.mine.title, 'Aircon still broken in Room 301')

    def test_cannot_edit_someone_elses_feedback(self):
        url = reverse('feedback:update', args=[self.theirs.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, VALID).status_code, 404)
        self.theirs.refresh_from_db()
        self.assertEqual(self.theirs.title, 'Wi-Fi is slow in the library')

    def test_edit_keeps_same_title_valid(self):
        r = self.client.post(reverse('feedback:update', args=[self.mine.pk]), {**VALID, 'description': 'Updated: still not fixed after a month.'})
        self.assertEqual(r.status_code, 302)

    def test_delete_own_feedback(self):
        url = reverse('feedback:delete', args=[self.mine.pk])
        self.assertContains(self.client.get(url), 'Delete feedback?')
        r = self.client.post(url)
        self.assertRedirects(r, reverse('feedback:mine'))
        self.assertFalse(Feedback.objects.filter(pk=self.mine.pk).exists())

    def test_cannot_delete_someone_elses_feedback(self):
        r = self.client.post(reverse('feedback:delete', args=[self.theirs.pk]))
        self.assertEqual(r.status_code, 404)
        self.assertTrue(Feedback.objects.filter(pk=self.theirs.pk).exists())

    def test_admin_can_delete_any_feedback(self):
        self.client.logout()
        make_admin()
        self.client.login(username='boss', password=PASSWORD)
        r = self.client.post(reverse('feedback:delete', args=[self.theirs.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Feedback.objects.filter(pk=self.theirs.pk).exists())

    def test_admin_cannot_edit_or_open_my_list(self):
        self.client.logout()
        make_admin()
        self.client.login(username='boss', password=PASSWORD)
        for name, args in (('feedback:update', [self.mine.pk]), ('feedback:mine', [])):
            r = self.client.get(reverse(name, args=args))
            self.assertRedirects(r, reverse('dashboard:home'), fetch_redirect_response=False)

    def test_student_dashboard_shows_own_recent_feedback(self):
        r = self.client.get(reverse('dashboard:student_home'))
        self.assertContains(r, 'Broken aircon')
        self.assertNotContains(r, 'Wi-Fi is slow')
        self.assertEqual(r.context['my_count'], 1)

    def test_deleting_user_removes_their_feedback(self):
        self.other.delete()
        self.assertFalse(Feedback.objects.filter(title='Wi-Fi is slow in the library').exists())
