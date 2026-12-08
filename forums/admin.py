from django.contrib import admin

from .models import Reply, Thread

admin.site.register((Thread, Reply))
