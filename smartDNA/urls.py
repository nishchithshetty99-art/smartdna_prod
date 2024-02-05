from django.conf import settings
from django.conf.urls import url, include
from django.contrib import admin
from django.views.static import serve
admin.autodiscover()

urlpatterns = [
   # url(r'^grappelli/', include('grappelli.urls')), # grappelli URLS
    url(r'', include('smartDNA.core.urls')),
    url(r'^dashboard/', include('smartDNA.analytics.urls')),
    url(r'^admin/', include(admin.site.urls)),
    url(r'^event/',include('smartDNA.event.urls')),
    url(r'^media/(?P<path>.*)$', serve, {
        'document_root': settings.MEDIA_ROOT,
    }),
    url(r'^static/(?P<path>.*)$', serve, {
        'document_root': settings.STATIC_ROOT,
    }),
]
