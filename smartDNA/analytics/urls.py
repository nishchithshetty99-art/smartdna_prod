from django.conf.urls import url, include
from django.contrib.auth.decorators import login_required
from analytics import views
from django.contrib import admin
admin.autodiscover()

urlpatterns = [
    #Portal Views
    url(r'^main/$', login_required(views.main), name='main'),
    url(r'^get_latest/$', login_required(views.get_last_status), name='get_last_status'),
    url(r'^analytics/$', login_required(views.analytics), name='analytics'),
    url(r'get_country_data/$',views.get_country_data,name="get_country_data"),
    url(r'get_sku/$',views.get_sku,name="get_sku"),
    url(r'get_action/$',views.get_action,name="get_action"),
]
