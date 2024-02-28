from django.contrib import admin
from . models import Registeration
# Register your models here.

class RegisterationAdmin(admin.ModelAdmin):
    list_display = ('sheet_id','name', 'company_name', 'time', 'method', 'event_name')
    #ordering = ('-id')
    search_fields = ('sheet_id', 'company_name')

admin.site.register(Registeration, RegisterationAdmin)