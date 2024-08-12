import os
from django.contrib import admin
import json
from django import forms
import datetime
from django.conf import settings
from settings import PARTIAL_DEMO
depn = os.path.dirname(os.path.realpath(__file__)).split("/")[-1]
try:
    from django.db.models.loading import get_model
except ImportError:
    from django.apps import apps
    get_model = apps.get_model

Anomaly = get_model(depn, 'Anomaly')
Alert =   get_model(depn, 'Alert')
AlertSubscriber = get_model(depn, 'AlertSubscriber')
Verification = get_model(depn, 'Verification')
Registration = get_model(depn, 'Registration')
AnomalyRegistrations = get_model(depn, 'AnomalyRegistrations')
BitmaskRegistrations = get_model(depn, 'BitmaskRegistrations')
ActivityLog = get_model(depn, 'ActivityLog')
PostmortemImage = get_model(depn, 'PostmortemImage')
PeriodicScanAsset = get_model(depn, 'PeriodicScanAsset')
Automated_Registration = get_model(depn, 'Automated_Registration')
Automated_Registration_View = get_model(depn, 'Automated_Registration_View')
Anomaly_Automated_Registration = get_model(depn, 'Anomaly_Automated_Registration')
ApplessVerification = get_model(depn, 'Appless_Verification')
scanAlertDetails = get_model(depn, 'scanAlertDetails')
NFC = get_model(depn, 'NFC')
Distinct_City = get_model(depn, 'Distinct_City')
Distinct_DispatchId = get_model(depn, 'Distinct_DispatchId')
Released_History = get_model(depn, 'Released_History')
Reg_Nums = get_model(depn,"Reg_Nums")
LiveTracking = get_model(depn, 'LiveTracking')
Not_Scanned_Alerts = get_model(depn,'Not_Scanned_Alerts')

from core.models import Configuration, Deployment
from core.utils import trim_tuple
from core.forms import ScanIntervalForm
from core.filter import DateTimeRangeFilter
from django.conf import settings
from django.contrib.admin import SimpleListFilter
from smartdna.models import Loyalty,applessVerification,threatProtection
Auth_Email = get_model(depn,"allowedEmails")

print('kishortest '+depn, PostmortemImage)

demo_mode = settings.DEMO_MODE


class authEmailAdmin(admin.ModelAdmin):
    ordering = ('-id', )
    list_display = ('email_id',)

    def get_actions(self, request):
        actions = super(authEmailAdmin, self).get_actions(request)
        if demo_mode and str(request.user) == "admin":
            print ("demo mode")
        else:
            del actions['delete_selected']
        return actions
    
class PeriodicAlertFilter(admin.SimpleListFilter):
    title = ('PeriodicAlert')
    parameter_name = 'periodicity'

    def lookups(self, request, model_admin):
        w = []
        w.append(["15 min", "15 min"])
        w.append(["30 min", "30 min"])
        w.append(["60 min", "60 min"])
        return w

    def queryset(self, request, queryset):
            return queryset

class DistinctCityFilter(admin.SimpleListFilter):
    title = ('City')
    parameter_name = 'city'

    def lookups(self, request, model_admin):
        w = []
        qs = Distinct_City.objects.filter()
        for c in qs:
            w.append([c.city, c.city])
        return w

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(city__exact=self.value())
        else:
            return queryset

class DistinctDispatchIdFilter(admin.SimpleListFilter):
    title = ('Dispatch Id')
    parameter_name = 'Dispatch Id'

    def lookups(self, request, model_admin):
        v = []
        qs = Distinct_DispatchId.objects.filter()
        for c in qs:
            v.append([c.dispatch_id, c.dispatch_id])
        return v

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(dispatch_id__exact=self.value())
        else:
            return queryset

def recent_scan_time(asset_code):
    allid = []
    allv = Verification.objects.filter(asset_code__exact=asset_code)
    for xv in allv:
        allid.append(xv.id)
    #print allid
    maxid = max(allid)
    mid = Verification.objects.get(id__exact=maxid)
    #print "recent Scan time ",mid.scan_time
    return mid.scan_time

class ViewModelAdmin(admin.ModelAdmin):
    change_form_template = 'admin/view_form.html'

    def changelist_view(self, request, extra_context=None):
        ctx = extra_context or {}
        try:
            page_title = Verification._meta.verbose_name_plural.title()
            ctx['title'] = page_title
        except:
            page_title = Verification._meta.verbose_name.title()
            ctx['title'] = page_title
        return super(ViewModelAdmin, self).changelist_view(request, extra_context=ctx)

    def change_view(self, request, object_id, form_url='', extra_context=None):
        extra_context = extra_context or {}
        if demo_mode and str(request.user) == "admin":
            extra_context['show_save'] = True
            extra_context['show_tools'] = True
        else:
            extra_context['show_save'] = False
            extra_context['show_tools'] = False
        return super(ViewModelAdmin, self).change_view(
            request,
            object_id,
            form_url,
            extra_context=extra_context,
        )

    def has_delete_permission(self, request, obj=Verification()):
        try:
            if demo_mode and str(request.user) == "admin":
                return True
            else:
                return False
        except:
            return False

    def has_add_permission(self, request):
        try:
            if demo_mode and str(request.user) == "admin":
                return True
            else:
                return False
        except:
            return False

    def save_model(self, request, obj, form, change):
        #print request.user
        try:
            if demo_mode and str(request.user) == "admin":
                super(VerificationAdmin, self).save_model(request, obj, form, change)
            else:
                print("not allowed to edit")
        except:
            print("Edit exception")

class VerificationAdmin(ViewModelAdmin):
    list_filter = ('status', ('modified', DateTimeRangeFilter), DistinctCityFilter, DistinctDispatchIdFilter)
    ordering = ('-id', )
    search_fields = ('asset_code', 'product_details', 'auth_code','comments')

    def get_list_display(self, request):
        dep=Deployment.objects.filter(user=request.user)
        dep_name=dep[0].dep_name
        config = Configuration.objects.filter(dep_name=1).first()
    
        list_display = ('colored_asset_code', 'colored_scan_time', 'colored_status', 'modified', 'city', 'dispatch_id', 'mnumber', 'operator',
                        'thumbnail')
        if config.dep_type == "Track-Trace":
            list_display = ('colored_asset_code','comments' ,'show_childs', 'colored_scan_time', 'colored_status', 'modified', 'city', 'dispatch_id', 'mnumber',
                            'operator', 'thumbnail')
        return list_display

    def get_form(self, request, obj=None, **kwargs):
        form = super(VerificationAdmin, self).get_form(request, obj, **kwargs)
        if str(request.user) != "admin":
            self.exclude = ('d1', 'd2', 'd3', 'h1', 'h2', 'h3', 'angle', 'orr_credential')
        return form

    def get_actions(self, request):
        actions = super(VerificationAdmin, self).get_actions(request)
        if demo_mode and str(request.user) == "admin":
            print("demo mode")
        else:
            del actions['delete_selected']
        return actions

class AnomalyRegAdmin(ViewModelAdmin):
    list_filter = ('status', ('modified', DateTimeRangeFilter), DistinctCityFilter, DistinctDispatchIdFilter,'anom_reason')
    ordering = ('-id', )
    search_fields = ('asset_code', 'product_details', 'auth_code', 'city')

    def get_list_display(self, request):
        #dep=Deployment.objects.filter(user=request.user)
        #dep_name=dep[0].dep_name
        config = Configuration.objects.filter(dep_name=1)[0]
        list_display = ('colored_asset_code', 'colored_scan_time', 'colored_status', 'modified', 'city', 'dispatch_id', 'anom_reason', 'operator',
                        'thumbnail')
        if config.dep_type == "Track-Trace":
            list_display = ('colored_asset_code', 'show_childs', 'colored_scan_time', 'colored_status', 'modified', 'city', 'dispatch_id', 'anom_reason',
                            'operator', 'thumbnail')
        return list_display

    def get_form(self, request, obj=None, **kwargs):
        form = super(AnomalyRegAdmin, self).get_form(request, obj, **kwargs)
        if str(request.user) != "admin":
            self.exclude = ('d1', 'd2', 'd3', 'h1', 'h2', 'h3', 'angle', 'orr_credential')
        return form

    def get_actions(self, request):
        actions = super(AnomalyRegAdmin, self).get_actions(request)
        if demo_mode and str(request.user) == "admin":
            print("demo mode")
        else:
            del actions['delete_selected']
        return actions

def is_registration_locked():
    locked = True
    PROJECT_PATH = os.path.dirname(os.path.realpath(__file__)).split("smartDNA")[0]
    with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
        data = json.load(f)
        if 'registration_lock' in data:
            if data["registration_lock"] == "True":
            	locked = True
            else:
            	locked = False
    
    return locked

class RegistrationAdmin(ViewModelAdmin):
    list_filter = ('status', ('modified', DateTimeRangeFilter), DistinctCityFilter, DistinctDispatchIdFilter)
    ordering = ('-id', )
    search_fields = ('asset_code', 'product_details', 'auth_code', 'comments')
    actions = ['bulk_release']  #,'set_periodic_scan']

    def get_list_display(self, request):
        #dep=Deployment.objects.filter(user=request.user)
        #dep_name=dep[0].dep_name
        config = Configuration.objects.filter(dep_name=1)[0]
        list_display = ('colored_asset_code', 'colored_scan_time', 'colored_status', 'modified', 'city', 'dispatch_id', 'mnumber', 'operator',
                        'thumbnail')
        if config.dep_type == "Track-Trace":
            list_display = ('colored_asset_code','comments','show_childs', 'colored_scan_time', 'colored_status', 'modified', 'city', 'dispatch_id', 'mnumber',
                            'operator', 'thumbnail')
        return list_display

    def get_form(self, request, obj=None, **kwargs):
        form = super(RegistrationAdmin, self).get_form(request, obj, **kwargs)
        if str(request.user) != "admin":
            self.exclude = ('d1', 'd2', 'd3', 'h1', 'h2', 'h3', 'angle', 'orr_credential')
        return form

    ''' def get_actions(self, request):
        actions = super(RegistrationAdmin, self).get_actions(request)
        if not request.user.has_perm('smartdna.can_release_registrations'):
            del actions['bulk_release']
        if not(demo_mode and str(request.user) == "admin"):
            del actions['delete_selected']
        return actions'''

    def get_actions(self, request):
        actions = super(RegistrationAdmin, self).get_actions(request)
        #if not request.user.has_perm('smartdna.can_release_registrations'):
        #    del actions['bulk_release']

        if demo_mode and str(request.user) == "admin":
            print ("demo mode")
        elif PARTIAL_DEMO and str(request.user) == "admin":
            del actions['delete_selected']
        else:
            del actions['delete_selected']
            del actions['bulk_release']
        return actions

    def bulk_release(self, request, queryset):
        for obj in queryset:
            obj.release()
        if queryset.count() == 1:
            message_bit = "1 record "
        else:
            message_bit = "%s records " % queryset.count()
        self.message_user(request, "%s successfully Released!" % message_bit)

    bulk_release.short_description = "Release Selected Entries"

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context['lock_status'] = 'UnLock' if is_registration_locked() else 'Lock'
        return super(RegistrationAdmin, self).changelist_view(
            request,
            extra_context=extra_context,
        )

class AlertAdmin(ViewModelAdmin):
    list_display = ("tracking_code", "alert_time", "alert_message")
    ordering = ('-id', )
    search_fields = ('tracking_code', )
    actions = None

class AlertSubscriberAdmin(admin.ModelAdmin):
    list_display = ('subscriber', 'email', 'phone', 'scr_status')
    ordering = ('-id', )

    def changelist_view(self, request, extra_context=None):
        try:
            page_title = AlertSubscriber._meta.verbose_name_plural.title()
            ctx = {'title': page_title}
            return super(AlertSubscriberAdmin, self).changelist_view(request, extra_context=ctx)
        except:
            page_title = AlertSubscriber._meta.verbose_name.title()
            ctx = {'title': page_title}
            return super(AlertSubscriberAdmin, self).changelist_view(request, extra_context=ctx)

class AnomalyAdmin(ViewModelAdmin):
    list_display = ("asset_code", "scan_time", "operator", "location")
    ordering = ('-id', )
    search_fields = ('asset_code', )
    actions = None

class ActivityLogAdmin(ViewModelAdmin):
    list_display = ("staff", "activity_time", "ip_address", "city", "postal_code", "remark")
    ordering = ('-id', )
    search_fields = (
        "postal_code",
        "remark",
    )
    actions = None

class PostmortemImageAdmin(ViewModelAdmin):
    list_display = ("imagefile", "id")
    #list_display = trim_tuple(PostmortemImage._meta.get_fields(), "id")
#    list_display = trim_tuple(PeriodicScanAsset._meta.get_fields(), "id")

class PeriodicScanAssetAdmin(admin.ModelAdmin):
    list_display = trim_tuple(PeriodicScanAsset._meta.get_fields(), "id")

    def get_actions(self, request):
        if str(request.user) == "admin":
            actions = super(PeriodicScanAssetAdmin, self).get_actions(request)
            return actions
        else:
            actions = super(PeriodicScanAssetAdmin, self).get_actions(request)
            del actions['delete_selected']
            return actions

    def has_delete_permission(self, request, obj=PeriodicScanAsset()):
        try:
            if str(request.user) == "admin":
                return True
            else:
                return False
        except:
            return True

    def has_add_permission(self, request):
        try:
            if str(request.user) == "admin":
                return True
            else:
                return False
        except:
            return True

    def save_model(self, request, obj, form, change):
        #print request.user
        try:
            if str(request.user) == "admin":
                super(PeriodicScanAssetAdmin, self).save_model(request, obj, form, change)
            else:
                print("not allowed to edit")
        except:
            print("Edit exception")
        #print request.user

class NFCAdmin(ViewModelAdmin):
    ordering = ('-id', )
    search_fields = ('asset_code', 'nfc_id')
    actions = ['bulk_release', 'delete_selected']

    def get_list_display(self, request):
        config = Configuration.objects.filter(dep_name=1)[0]
        if config.dep_type == "Track-Trace":
            list_display = ('show_asset_code', 'nfc_id', 'nfc_data', 'colored_status', 'scan_time')
        return list_display

    def get_actions(self, request):
        actions = super(NFCAdmin, self).get_actions(request)
        del actions['delete_selected']
        return actions

def is_pre_packaging_registration_locked():
    locked = True
    PROJECT_PATH = os.path.dirname(os.path.realpath(__file__)).split("smartDNA")[0]
    with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
        data = json.load(f)
        if 'pre_registration_lock' in data:
            locked = data["pre_registration_lock"] == "True"

    return locked

class AutomatedRegistrationAdmin(ViewModelAdmin):
    ordering = ('start_assetcode', )
    search_fields = ('start_assetcode', 'gap', )
    list_filter =('gap',)
    actions = ['delete_selected']

    def get_list_display(self, request):
        config = Configuration.objects.filter(dep_name=1)[0]
        list_display = []
        if config.dep_type == "Track-Trace":
            list_display = ('colored_gap', 'start_assetcode', 'second_assetcode', 'end_assetcode', 'created', 'batch_size')
        return list_display

    def delete_selected(self, request, queryset):
        from django.contrib.admin.actions import delete_selected as ds
        if request.POST.get('post'):
            try:
                Automated_Registration.objects.filter(id__in = queryset.values_list('id', flat=True)).delete()
            except:
                pass
            ret = ds(self, request, queryset)
            Automated_Registration_View.objects.repopulate()
            return ret
        return ds(self, request, queryset)

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context['lock_text'] = 'UnLock' if is_pre_packaging_registration_locked() else 'Lock'
        print(extra_context)
        return super(AutomatedRegistrationAdmin, self).changelist_view(
            request,
            extra_context=extra_context,
        )

class scanAlertDetailsAdmin(admin.ModelAdmin):  #ViewModelAdmin):
    list_display = ("barcode", "scan_interval", "scan_stop")
    ordering = ('-id', )
    search_fields = ('barcode', )
    actions = ['delete_selected']

    def get_actions(self, request):
        actions = super(scanAlertDetailsAdmin, self).get_actions(request)
        if str(request.user) == "admin":
            print("scanAlert Mode")
        return actions

    def get_form(self, request, obj=None, **kwargs):
        form = super(scanAlertDetailsAdmin, self).get_form(request, obj, **kwargs)
        return form

class AnomalyAutomatedRegistrationAdmin(ViewModelAdmin):
    ordering = ('-id', )
    search_fields = ('start_assetcode', )
    
    def get_list_display(self, request):
        config = Configuration.objects.filter(dep_name=1)[0]
        list_display = []
        if config.dep_type == "Track-Trace":
            list_display = ('start_assetcode', 'second_assetcode', 'end_assetcode','created', 'batch_size','reason')
        return list_display

class BitmaskRegistrationAdmin(ViewModelAdmin):
    ordering = ('-id', )
    search_fields = ('asset_code', 'phone_model', 'phone_manufacturer',)

    def get_list_display(self, request):
        config = Configuration.objects.filter(dep_name=1)[0]
        list_display = []
        list_display = ('phone_model','best_height','scan_data','dep_name','created')
        return list_display
    
class ApplessVerificationAdmin(ViewModelAdmin):
    ordering = ('-id',)
    search_fields = ('asset_code',)
    list_display = ('asset_code', 'hit_count', 'last_hit_time','company_name','last_source_ip')
    actions = ['bulk_release','delete_selected']

    def bulk_release(self, request, queryset):
        for obj in queryset:
            obj.release()
        if queryset.count() == 1:
            message_bit = "1 record "
        else:
            message_bit = "%s records " % queryset.count()
        self.message_user(request, "%s successfully Released!" % message_bit)

class Released_HistoryAdmin(ViewModelAdmin):
    list_filter = ('status', ('modified', DateTimeRangeFilter), DistinctCityFilter, DistinctDispatchIdFilter)
    ordering = ('-id', )
    search_fields = ('asset_code', 'product_details', 'auth_code', 'city')

    def get_list_display(self, request):
        #dep=Deployment.objects.filter(user=request.user)
        #dep_name=dep[0].dep_name
        config = Configuration.objects.filter(dep_name=1)[0]
        list_display = ('asset_code', 'scan_time', 'status', 'modified', 'city', 'dispatch_id','auth_code', 'operator')
        if config.dep_type == "Track-Trace":
            list_display = ('asset_code', 'scan_time','status', 'modified', 'city', 'dispatch_id','auth_code',
                            'operator')
        return list_display

    def get_form(self, request, obj=None, **kwargs):
        form = super(Released_HistoryAdmin, self).get_form(request, obj, **kwargs)
        if str(request.user) != "admin":
            self.exclude = ('d1', 'd2', 'd3', 'h1', 'h2', 'h3', 'angle', 'orr_credential')
        return form

    def get_actions(self, request):
        actions = super(Released_HistoryAdmin, self).get_actions(request)
        if demo_mode and str(request.user) == "admin":
            print ("demo mode")
        else:
            del actions['delete_selected']
        return actions

class Reg_NumsAdmin(admin.ModelAdmin):
    ordering = ('-id', )
    #search_fields = ('auth_code')
    list_display = ('auth_code',)
    #def get_form(self, request, obj=None, **kwargs):
     #   form = super(Reg_NumsAdmin, self).get_form(request, obj, **kwargs)
     #   if str(request.user) != "admin":
     #       self.exclude = ('d1', 'd2', 'd3', 'h1', 'h2', 'h3', 'angle', 'orr_credential')
     #   return form

    def get_actions(self, request):
        actions = super(Reg_NumsAdmin, self).get_actions(request)
        if demo_mode and str(request.user) == "admin":
            print ("demo mode")
        else:
            del actions['delete_selected']
        return actions

class LiveTrackingAdmin(ViewModelAdmin):
    list_display = ("asset_code","m_number","geo_location","created","phone_time","pkt_verified","battery_percentage","plot_qr")
    list_filter = (PeriodicAlertFilter,)
    search_fields = ('asset_code', )

    def get_actions(self, request):
        from core.models import Deployment
        user = request.user
        dep = Deployment.objects.filter(user=user)
        user_type = dep[0].user_type
        actions = super(LiveTrackingAdmin, self).get_actions(request)
        if user_type == "Auditor":
            print ("demo mode")
        else:
            del actions['delete_selected']
        return actions

class Not_Scanned_AlertsAdmin(admin.ModelAdmin):
    ordering = ('-id', )
    search_fields = ('branch_code','asset_code','last_scanned')
    list_display = ('asset_code','branch_code','last_scanned')
    #def get_form(self, request, obj=None, **kwargs):
     #   form = super(Reg_NumsAdmin, self).get_form(request, obj, **kwargs)
     #   if str(request.user) != "admin":
     #       self.exclude = ('d1', 'd2', 'd3', 'h1', 'h2', 'h3', 'angle', 'orr_credential')
     #   return form
    def get_actions(self, request):
        actions = super(Not_Scanned_AlertsAdmin, self).get_actions(request)
        if demo_mode and str(request.user) == "admin":
            print ("demo mode")
        else:
            del actions['delete_selected']
        return actions
    def has_add_permission(self, request):
        try:
            if demo_mode and str(request.user) == "admin":
                return True
            else:
                return False
        except:
            return False

##Snehith Loyalty
class LoyaltyAdmin(admin.ModelAdmin):
    search_fileds = ('asset_code')
    list_display = ('asset_code','sku','scan_time','phone_number','loyalty_enabled','loyalty_claimed')
    #actions = None
    def get_actions(self, request):
        actions = super(LoyaltyAdmin, self).get_actions(request)
        if demo_mode and str(request.user) == "admin":
            print ("demo mode")
        else:
            del actions['delete_selected']
        return actions
    def has_add_permission(self, request):
        try:
            if demo_mode and str(request.user) == "admin":
                return True
            else:
                return False
        except:
            return False
##Snehith Loyalty    

## Appless Verification
# Snehith 22/05/24
from core.filter import CityFilter

class applessAdmin(admin.ModelAdmin):
    list_filter = ('status', CityFilter,'company_name','email_id',) # Snehith 22/05/24
    search_fields = ('asset_code','scan_type','company_name','email_id',)
    list_display = ('colored_asset_code','colored_status','email_id','scan_time','city','country','thumbnail')
    def get_actions(self, request):
        actions = super(applessAdmin, self).get_actions(request)
        if demo_mode and str(request.user) == "admin":
            print ("demo mode")
        else:
            del actions['delete_selected']
        return actions
    def has_add_permission(self, request):
        try:
            if demo_mode and str(request.user) == "admin":
                return True
            else:
                return False
        except:
            return False
## Appless Verification

class threatAdmin(admin.ModelAdmin):
    search_fields = ('threat',)
    list_display = ('Threats','platform','identified','Levels','Site')

    def get_actions(self, request):
        actions = super(threatAdmin, self).get_actions(request)
        if demo_mode and str(request.user) == "admin":
            print ("demo mode")
        else:
            del actions['delete_selected']
        return actions
    def has_add_permission(self, request):
        try:
            if demo_mode and str(request.user) == "admin":
                return True
            else:
                return False
        except:
            return False

admin.site.register(Automated_Registration_View, AutomatedRegistrationAdmin)
admin.site.register(Registration, RegistrationAdmin)
admin.site.register(Verification, VerificationAdmin)
admin.site.register(AnomalyRegistrations, AnomalyRegAdmin)
admin.site.register(scanAlertDetails, scanAlertDetailsAdmin)
admin.site.register(NFC, NFCAdmin)
admin.site.register(ApplessVerification, ApplessVerificationAdmin)
admin.site.register(Alert, AlertAdmin)
admin.site.register(AlertSubscriber, AlertSubscriberAdmin)
admin.site.register(Anomaly, AnomalyAdmin)
admin.site.register(ActivityLog, ActivityLogAdmin)
admin.site.register(PostmortemImage, PostmortemImageAdmin)
admin.site.register(BitmaskRegistrations, BitmaskRegistrationAdmin)
admin.site.register(Released_History, Released_HistoryAdmin)
admin.site.register(Reg_Nums,Reg_NumsAdmin)
admin.site.register(LiveTracking,LiveTrackingAdmin)
admin.site.register(Anomaly_Automated_Registration, AnomalyAutomatedRegistrationAdmin)
admin.site.register(Not_Scanned_Alerts,Not_Scanned_AlertsAdmin)
admin.site.register(Loyalty,LoyaltyAdmin) ##Snehith Loyalty
admin.site.register(applessVerification,applessAdmin)
admin.site.register(threatProtection,threatAdmin)
admin.site.register(Auth_Email,authEmailAdmin)