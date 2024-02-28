from django.contrib import admin
from .models import UserAudit
import os
from django.utils.safestring import mark_safe
from django.conf import settings
demo_mode = settings.DEMO_MODE
PROJECT_PATH = os.path.dirname(os.path.realpath(__file__)).split("smartDNA")[0]
class interlinkAdmin(admin.ModelAdmin):
    list_filter = ('session', 'operator','req_time' )
    readonly_fields = ['excel']
    list_display = ('act_str', 'colored_status','operator','session', 'req_time','excel')
    actions=['bulk_release']
    def excel(self,obj):
        return mark_safe("<a href='/media/interlink_excels/%s'>Download</a>"% obj.excel_name)
    def get_actions(self, request):
        actions = super(interlinkAdmin, self).get_actions(request)
        if demo_mode and str(request.user) == "admin":
            print ("demo mode")
        else:
            del actions['delete_selected']
        return actions
    def has_delete_permission(self, request, obj=UserAudit()):
        try:
            if str(request.user) == "admin":
                return True
            else:
                return False
        except:
            return True
    def bulk_release(self, request, queryset):
        print("query",queryset)
        for obj in queryset:
            print("obj",obj.excel_name)
            excel_path = PROJECT_PATH + 'smartDNA/media/interlink_excels/'+obj.excel_name
            print("path",excel_path)
            obj.release(excel_path)
            obj.status="Released"
            obj.save()
        if queryset.count() == 1:
            message_bit = "1 record "
        else:
            message_bit = "%s records " % queryset.count()
        self.message_user(request, "%s successfully Released!" % message_bit)
    bulk_release.short_description = "Release Selected Entries"
    excel.allow_tags=True
admin.site.register(UserAudit,interlinkAdmin)
