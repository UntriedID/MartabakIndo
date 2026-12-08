from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from articles.models import StudyPost

from .models import Reply, Thread


class ForumTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.author = users.create_user(username="author")
        cls.reader = users.create_user(username="reader")
        cls.staff = users.create_user(username="staff", is_staff=True)

    def test_public_thread_and_permissions(self):
        self.assertContains(self.client.get(reverse("forums:list")), "Belum ada topik.")
        create = reverse("forums:create")
        self.assertEqual(self.client.get(create).status_code, 302)
        self.client.force_login(self.author)
        self.assertContains(self.client.get(create), "Buat topik")
        self.client.post(create, {"title": "Diskusi", "body": "Topik mandiri"})
        thread = Thread.objects.get()

        self.client.force_login(self.reader)
        self.assertEqual(self.client.post(reverse("forums:edit", args=[thread.pk]), {
            "title": "Edit", "body": "Pengunjung",
        }).status_code, 403)
        reply_url = reverse("forums:reply", args=[thread.pk])
        self.assertRedirects(self.client.post(reply_url, {"body": "Balasan"}), thread.get_absolute_url())
        reply = Reply.objects.get()
        self.assertEqual(reply.author, self.reader)

        remove = reverse("forums:reply_delete", args=[reply.pk])
        self.client.force_login(self.author)
        self.assertEqual(self.client.post(remove).status_code, 403)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(remove).status_code, 200)
        self.assertTrue(Reply.objects.filter(pk=reply.pk).exists())
        self.assertRedirects(self.client.post(remove), thread.get_absolute_url())
        self.assertFalse(Reply.objects.filter(pk=reply.pk).exists())
        self.client.logout()
        self.assertContains(self.client.get(thread.get_absolute_url()), "Topik mandiri")

    def test_note_link_observes_visibility(self):
        note = StudyPost.objects.create(
            author=self.author, title="Catatan rahasia", status=StudyPost.Status.PUBLISHED,
        )
        thread = Thread.objects.create(author=self.author, title="Judul", body="Isi", note=note)
        self.assertContains(self.client.get(thread.get_absolute_url()), note.title)
        note.status = StudyPost.Status.HIDDEN
        note.save()
        self.assertNotContains(self.client.get(thread.get_absolute_url()), note.title)
        self.client.force_login(self.reader)
        response = self.client.post(reverse("forums:create"), {
            "title": "Judul", "body": "Isi", "note": note.pk,
        })
        self.assertTrue(response.context["form"].errors["note"])
