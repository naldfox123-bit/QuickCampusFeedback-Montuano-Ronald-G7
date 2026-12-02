from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser

from .models import Feedback
from .tests import PASSWORD, make_admin, make_feedback, make_student


class BrowseFeedbackTests(TestCase):
    def setUp(self):
        self.maria = make_student('maria')
        self.pedro = make_student('pedro')
        make_feedback(self.maria, 'Broken aircon in Room 301', 'FACILITIES', 'The aircon has not worked for two weeks.')
        make_feedback(self.pedro, 'Wi-Fi is slow in the library', 'SERVICES', 'Pages take minutes to load at noon.')
        make_feedback(self.pedro, 'Unsafe stairs at the gym', 'SAFETY', 'The handrail near the aircon duct is loose.')
        self.client.login(username='maria', password=PASSWORD)

    def get(self, **params):
        return self.client.get(reverse('feedback:list'), params)

    def test_requires_login(self):
        self.client.logout()
        r = self.client.get(reverse('feedback:list'))
        self.assertRedirects(r, f"{reverse('accounts:login')}?next={reverse('feedback:list')}",
                             fetch_redirect_response=False)

    def test_student_sees_everyones_feedback(self):
        r = self.get()
        self.assertEqual(len(r.context['feedback_list']), 3)

    def test_search_matches_title_or_description(self):
        titles = [f.title for f in self.get(q='aircon').context['feedback_list']]
        self.assertCountEqual(titles, ['Broken aircon in Room 301', 'Unsafe stairs at the gym'])
        self.assertEqual(len(self.get(q='wi-fi').context['feedback_list']), 1)
        self.assertEqual(len(self.get(q='nothing like this').context['feedback_list']), 0)

    def test_category_filter(self):
        r = self.get(category='SERVICES')
        self.assertEqual([f.title for f in r.context['feedback_list']], ['Wi-Fi is slow in the library'])

    def test_search_and_filter_together(self):
        r = self.get(q='aircon', category='SAFETY')
        self.assertEqual([f.title for f in r.context['feedback_list']], ['Unsafe stairs at the gym'])

    def test_invalid_category_is_ignored(self):
        self.assertEqual(len(self.get(category='HACK').context['feedback_list']), 3)

    def test_sort_newest_first_by_default_and_oldest_on_request(self):
        self.assertEqual(self.get().context['feedback_list'][0].title, 'Unsafe stairs at the gym')
        self.assertEqual(self.get(sort='oldest').context['feedback_list'][0].title, 'Broken aircon in Room 301')

    def test_pagination_keeps_filters(self):
        for i in range(11):
            make_feedback(self.pedro, f'Cafeteria queue is long {i}', 'SERVICES', 'The queue is very long at lunch.')
        r = self.get(category='SERVICES')
        self.assertTrue(r.context['is_paginated'])
        self.assertContains(r, 'category=SERVICES&page=2')
        self.assertEqual(len(self.get(category='SERVICES', page=2).context['feedback_list']), 2)

    def test_authors_are_hidden_from_other_students(self):
        r = self.get()
        self.assertContains(r, 'maria (you)')
        self.assertContains(r, 'Anonymous student')
        self.assertNotContains(r, 'pedro')

    def test_admin_sees_authors(self):
        self.client.logout()
        make_admin()
        self.client.login(username='boss', password=PASSWORD)
        r = self.get()
        self.assertContains(r, 'pedro')
        self.assertNotContains(r, 'Anonymous student')

    def test_detail_page_and_buttons(self):
        mine = Feedback.objects.get(user=self.maria)
        theirs = Feedback.objects.filter(user=self.pedro).first()
        r = self.client.get(reverse('feedback:detail', args=[mine.pk]))
        self.assertContains(r, reverse('feedback:update', args=[mine.pk]))
        self.assertContains(r, reverse('feedback:delete', args=[mine.pk]))
        r = self.client.get(reverse('feedback:detail', args=[theirs.pk]))
        self.assertContains(r, theirs.title)
        self.assertNotContains(r, reverse('feedback:update', args=[theirs.pk]))
        self.assertNotContains(r, reverse('feedback:delete', args=[theirs.pk]))

    def test_detail_requires_login_and_404s_for_missing(self):
        self.assertEqual(self.client.get(reverse('feedback:detail', args=[9999])).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(reverse('feedback:detail', args=[1])).status_code, 302)


class AdminFeedbackTests(TestCase):
    def setUp(self):
        self.maria = make_student('maria')
        self.fb = make_feedback(self.maria)
        make_feedback(self.maria, 'Wi-Fi is slow in the library', 'SERVICES', 'Pages take minutes to load.')
        make_admin()
        self.client.login(username='boss', password=PASSWORD)

    def test_admin_dashboard_shows_feedback_stats(self):
        r = self.client.get(reverse('dashboard:admin_panel'))
        self.assertEqual(r.context['feedback_count'], 2)
        self.assertIn(('Facilities', 1), r.context['by_category'])
        self.assertIn(('Services', 1), r.context['by_category'])
        self.assertContains(r, 'Broken aircon')

    def test_admin_can_open_detail_and_delete_but_not_edit(self):
        detail = self.client.get(reverse('feedback:detail', args=[self.fb.pk]))
        self.assertContains(detail, reverse('feedback:delete', args=[self.fb.pk]))
        self.assertNotContains(detail, reverse('feedback:update', args=[self.fb.pk]))
        r = self.client.post(reverse('feedback:delete', args=[self.fb.pk]))
        self.assertRedirects(r, reverse('feedback:list'))
        self.assertFalse(Feedback.objects.filter(pk=self.fb.pk).exists())

    def test_student_dashboard_links_to_browse(self):
        self.client.logout()
        self.client.login(username='maria', password=PASSWORD)
        r = self.client.get(reverse('dashboard:student_home'))
        self.assertContains(r, 'Browse all feedback (2)')
