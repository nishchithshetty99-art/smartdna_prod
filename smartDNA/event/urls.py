from django.conf.urls import url, include
from django.contrib.auth.decorators import login_required
from event import views
from django.contrib import admin
admin.autodiscover()

urlpatterns = [
        url(r'^register/$', views.registerView, name='register'),
        url(r'^formview/$', views.viewform, name='viewform'),
        url(r'^newForm/$', views.newForm, name='newForm'),
]