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

    def test_thread_search_shows_reply_count_and_empty_state(self):
        matching = Thread.objects.create(
            author=self.author,
            title="Diskusi aljabar",
            body="Contoh pembahasan persamaan linear.",
        )
        Thread.objects.create(author=self.author, title="Pengumuman", body="Jadwal diskusi")
        Reply.objects.create(author=self.reader, thread=matching, body="Saya ikut berdiskusi.")

        response = self.client.get(reverse("forums:list"), {"q": "aljabar"})
        self.assertContains(response, "Diskusi aljabar")
        self.assertContains(response, "Contoh pembahasan persamaan linear.")
        self.assertContains(response, "1 balasan")
        self.assertContains(response, "1 topik ditemukan untuk")
        self.assertNotContains(response, "Pengumuman")
        self.assertContains(self.client.get(matching.get_absolute_url()), "Balasan (1)")

        empty = self.client.get(reverse("forums:list"), {"q": "tidak-ditemukan"})
        self.assertContains(empty, "Tidak ada topik yang cocok")
        self.assertContains(empty, "Hapus pencarian")

    def test_forum_pagination_keeps_search_query(self):
        for index in range(21):
            Thread.objects.create(
                author=self.author,
                title=f"Topik {index}",
                body="kata kunci forum",
            )

        response = self.client.get(reverse("forums:list"), {"q": "kunci", "sort": "active"})
        self.assertContains(response, "?q=kunci&amp;sort=active&amp;page=2")
        second_page = self.client.get(reverse("forums:list"), {"q": "kunci", "sort": "active", "page": 2})
        self.assertEqual(second_page.context["page_obj"].number, 2)
        self.assertEqual(second_page.context["sort"], "active")
        self.assertContains(second_page, 'value="kunci"')

    def test_forum_can_sort_by_reply_activity(self):
        active = Thread.objects.create(author=self.author, title="Diskusi aktif", body="Isi")
        newer = Thread.objects.create(author=self.author, title="Diskusi baru", body="Isi")
        Reply.objects.create(author=self.reader, thread=active, body="Balasan satu")
        Reply.objects.create(author=self.reader, thread=active, body="Balasan dua")
        Reply.objects.create(author=self.reader, thread=newer, body="Balasan baru")

        response = self.client.get(reverse("forums:list"), {"sort": "active"})
        self.assertEqual(response.context["thread_list"][0].pk, active.pk)
        self.assertContains(response, 'value="active" selected')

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
