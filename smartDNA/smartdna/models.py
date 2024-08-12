import datetime
from django.conf import settings
import os, datetime
from django.db import models
from core.utils import STATUS_CHOICES,ANOM_REASON
import json
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator

from django.contrib import messages
from django.contrib.admin import helpers
from django.contrib.admin.utils import get_deleted_objects, model_ngettext
from django.core.exceptions import PermissionDenied
from django.db import router
from django.template.response import TemplateResponse
from django.utils.encoding import force_text
from django.utils.translation import ugettext as _, ugettext_lazy
from django.template.defaultfilters import truncatechars

PROJECT_PATH = os.path.dirname(os.path.realpath(__file__)).split("smartDNA")[0]
FILE_PATH = PROJECT_PATH + "smartDNA"

class VerificationManager(models.Manager):
    def get_queryset(self):
        return super(VerificationManager, self).get_queryset()

class PeriodicScanAsset(models.Model):
    asset_code = models.CharField(verbose_name="Asset ID", max_length=32, default="")
    interval = models.CharField(verbose_name="Scan Interval", max_length=16, default="1")

class Verification(models.Model):
    asset_code = models.CharField(verbose_name="Asset-ID", max_length=300, default="", db_index=True)
    child_of = models.CharField(verbose_name="Parent Asset-ID ", max_length=32, default="NA", null=True, blank=True)
    scan_time = models.DateTimeField(verbose_name="Scan Time", default=datetime.datetime.now)  #,auto_now_add=True)
    credential = models.CharField(verbose_name="Credential", max_length=32, default="")
    d1 = models.CharField(verbose_name="D1", max_length=20, default="0.0")
    d2 = models.CharField(verbose_name="D2", max_length=20, default="0.0")
    d3 = models.CharField(verbose_name="D3", max_length=20, default="0.0")
    h1 = models.CharField(verbose_name="H1", max_length=20, default="0.0")
    h2 = models.CharField(verbose_name="H2", max_length=20, default="0.0")
    h3 = models.CharField(verbose_name="H3", max_length=20, default="0.0")
    angle = models.CharField(verbose_name="Orientation", max_length=8, default="")
    status = models.IntegerField(verbose_name="Status", choices=STATUS_CHOICES, default=1, db_index=True)
    orr_credential = models.IntegerField(verbose_name="Forensic Credential", default=1000)
    operator = models.CharField(verbose_name="Operator", max_length=30, default="", db_index=True)
    geo_location = models.CharField(verbose_name="Geo-Location", max_length=64, default="")
    street = models.CharField(verbose_name="Address", max_length=64, default="")
    locality = models.CharField(verbose_name="Locality", max_length=128, default="")
    city = models.CharField(verbose_name="City", max_length=64, default="none")
    state = models.CharField(verbose_name="State", max_length=32, default="")
    postal_code = models.CharField(verbose_name="Postal Code", max_length=16, default="")
    country = models.CharField(verbose_name="Country", max_length=32, default="") #Snehith 08/11/23
    auth_code = models.CharField(verbose_name="Mobile Number", max_length=20, default="none")
    image = models.FileField(upload_to='documents/',max_length=300)
    created = models.DateTimeField(verbose_name="Created on", blank=True, auto_now_add=True)
    modified = models.DateTimeField(verbose_name="Modified on", blank=True, auto_now=True)
    product_details = models.CharField(verbose_name="SKU", max_length=128, null=True, blank=True, default="Not Found")
    bit_mask = models.CharField(verbose_name="Bit Mask", max_length=128, null=True, blank=True, default="")
    color_profile = models.CharField(verbose_name="Color Profile", max_length=64, null=True, blank=True, default="")
    email_id = models.CharField(verbose_name="Recipient Email-ID", max_length=64, null=True, blank=True, default="")
    company_name = models.CharField(verbose_name="Company", max_length=64, null=True, blank=True, default="")
    dispatch_id = models.CharField(verbose_name="DispatchId", max_length=20, null=True, blank=True, default="")
    comments = models.CharField(verbose_name="Meta Data", max_length=32, null=True, blank=True, default="")
    images_cred = models.CharField(verbose_name="Image Credentials", max_length=256, null=True, blank=True, default="")
    copy_proof = models.TextField(verbose_name="Copy Proof", null=True, blank=True, default="")
    j1 = models.CharField(verbose_name="J1", max_length=20, default="0.0")
    j2 = models.CharField(verbose_name="J2", max_length=20, default="0.0")
    j3 = models.CharField(verbose_name="J3", max_length=20, default="0.0")

    objects = VerificationManager()

    class Meta:
        verbose_name_plural = 'Scan Monitoring'
        index_together = (('asset_code', 'city', 'status', 'scan_time', 'dispatch_id'),
                          ('product_details', 'city', 'status', 'scan_time', 'dispatch_id'), ('city', 'status', 'scan_time', 'dispatch_id'),
                          ('status', 'scan_time', 'city', 'dispatch_id'), ('dispatch_id', 'city', 'scan_time',
                                                                           'status'), ('scan_time', 'state', 'product_details', 'status'))

    def __unicode__(self):
        return 'Verification asset ID: ' + self.asset_code

    def save(self, *args, **kwargs):
        try:
            child_of = Registration.objects.filter(asset_code=self.asset_code)[0].child_of
        except:
            child_of = 'NA'
        if child_of != 'NA':
            self.child_of = child_of
        super(Verification, self).save(*args, **kwargs)

    """def delete(self,*args,**kwargs):
    	if self.pk:
    	 image=self.image
         print image
         if os.path.isfile(FILE_PATH+image.name) and image!="/media/documents/signature-not-found-4.png":
            os.remove(FILE_PATH+image.name)
         Verification_Mini.objects.get(id__exact=self.id).delete()
         super(Verification, self).delete()"""

    def release(self, *args, **kwargs):
        print("releasing the assets!")
        asset_code = self.asset_code
        print(asset_code)
        v = Verification.objects.filter(asset_code__exact=asset_code, status=1)
        for x in v:
            x.status = 10
            x.save()

    def sps(self, *args, **kwargs):
        print("sps ", args[0])
        asset_code = self.asset_code
        print("sps ", asset_code)
        psa = PeriodicScanAsset.objects.filter(asset_code=asset_code)
        if (psa.exists()):
            for p in psa:
                p.interval = args[0]
                p.save()
        else:
            psa = PeriodicScanAsset(asset_code=asset_code, interval=args[0])
            psa.save()

    def __unicode_self_(self):
        return "%s" % (self.asset_code)

    def sms_credential(self):
        return "Barcode=%s-d1=%s-d2=%s-d3=%s-ag=%s-pd=%s-co=%s-st=%s" % (
            self.asset_code, self.d1, self.d2, self.d3, self.angle, self.product_details, self.company_name,
            datetime.datetime.strptime(str(self.scan_time), "%Y-%m-%d %H:%M:%S").strftime("%B %d, %Y %I:%M:%S %p"))

    def total_credential(self):
        return "%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s" % (self.d1, self.d2, self.d3, self.angle, self.h1, self.h2, self.h3, self.j1, self.j2,
                                                                 self.j3, self.product_details, self.company_name, self.color_profile, self.auth_code,
                                                                 datetime.datetime.strptime(str(self.scan_time),
                                                                                            "%Y-%m-%d %H:%M:%S").strftime("%B %d, %Y %I:%M:%S %p"))

    def track_trace_credential(self):
        if self.child_of == "none":
            v = Verification.objects.filter(child_of=self.asset_code)
            c = '-'.join(v.values_list('asset_code', flat=True))
            print(c)
            return "%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s" % (
                self.d1, self.d2, self.d3, self.angle, self.h1, self.h2, self.h3, self.j1, self.j2, self.j3, self.product_details, self.company_name,
                self.color_profile, self.auth_code, datetime.datetime.strptime(str(self.scan_time),
                                                                               "%Y-%m-%d %H:%M:%S").strftime("%B %d, %Y %I:%M:%S %p"), c)
        else:
            p = self.child_of
            print(p)
            return "%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s" % (
                self.d1, self.d2, self.d3, self.angle, self.h1, self.h2, self.h3, self.j1, self.j2, self.j3, self.product_details, self.company_name,
                self.color_profile, self.auth_code, datetime.datetime.strptime(str(self.scan_time),
                                                                               "%Y-%m-%d %H:%M:%S").strftime("%B %d, %Y %I:%M:%S %p"), p)

    def colored_status(self):
        color = None
        if self.status == 1:
            color = "info"
        elif self.status == 12 or self.status == 16:
            color = "warning"
        if self.status == 2 or self.status == 13:
            color = "success"
        if self.status == 3 or self.status == 4 or self.status == 5 or self.status == 14 or self.status == 15:
            color = "important"
        if color is None:
            color = "inverse"
        return '<span class="badge badge-%s">%s</span>' % (color, STATUS_CHOICES[self.status - 1][1])

    colored_status.allow_tags = True
    colored_status.short_description = 'Status'

    def colored_asset_code(self):
        color = None
        if self.orr_credential == 1000 or self.orr_credential == 2000:
            color = "non-forensic"
        else:
            color = "forensic"
        truncate_asset_code = truncatechars(self.asset_code, 15)    
        return '<span class="badge badge-%s">%s</span>' % (color,truncate_asset_code)

    colored_asset_code.allow_tags = True
    colored_asset_code.short_description = "Asset ID"

    def show_childs(self):
        if self.child_of == 'none':
            selected1 = '?child_of__exact=' + self.asset_code + '&status__exact=1'
            selected = '/admin/smartdna/registration/' + '?child_of__exact=' + self.asset_code + '&status__exact=1'
            color = "warning"
            return '<span class ="badge badge-%s"><a href="%s" style="color:white">%s</a><span>' % (color, selected, 'Show Children')
        elif (Registration.objects.filter(child_of=self.asset_code, status=1).exists()) and self.child_of != 'NA':
            selected1 = '?child_of__exact=' + self.asset_code + '&status__exact=1'
            selected = '/admin/smartdna/registration/' + '?child_of__exact=' + self.asset_code + '&status__exact=1'
            color = "success"
            return '<span class ="badge badge-%s"><a href="%s" style="color:white">%s</a><span>' % (color, selected, 'Show Children')
        else:
            return self.child_of

    show_childs.allow_tags = True
    show_childs.short_description = 'Parent-ID'

    def colored_scan_time(self):
        bm = str(self.bit_mask).split('|')
        color = None
        if self.orr_credential == 2000:
            color = "important"

        elif len(bm) > 7 and bm[7] == 'false':
            color = "non-forensic"

        else:
            color = "forensic"
        return '<span class="badge badge-%s">%s</span>' % (color, self.scan_time.strftime('%Y-%m-%d %r'))

    colored_scan_time.allow_tags = True
    colored_scan_time.short_description = "Scan Time"

    def thumbnail(self):
        onerror_image = "this.src='/media/documents/signature-not-found-4.png'"
        return '<div class="thumbnail-container"><img class="thumbnail" src="%s" onerror="%s"/></div>' % (self.image, onerror_image)

    thumbnail.allow_tags = True
    thumbnail.short_description = 'Image'

    def item_info(self):
        item_info = self.product_details
        try:
            item_info = str(item_info).split('#')[0]
        except:
            item_info = self.product_details
        return item_info

    def forensic_status(self):
        orr_status = "non-forensic mode scan"
        if self.orr_credential == 0:
            orr_status = "Duplicate Label"
        elif self.orr_credential == 1:
            orr_status = "Original Label"
        elif self.orr_credential == 2:
            orr_status = "Scanning in dark"
        elif self.orr_credential == 3:
            orr_status = "Keep handset tilted down on label side and up on barcode side"
        return orr_status

    def admin_thumbnail(self):
        return '<img src="%s" />' % (self.image.url)

    admin_thumbnail.short_description = 'Thumbnail'
    admin_thumbnail.allow_tags = True

    def mnumber(self):
        bm = str(self.bit_mask).split('|')
        if len(bm) > 8 and bm[8] == 'true':
            return '<em style="float: left;width: 100px;"><i class="icon-ok-circle"></i>%s</em>' % (self.auth_code)
        else:
            return '<em style="float:left;width:100px;">%s</em>' % (self.auth_code)

    mnumber.allow_tags = True
    mnumber.short_description = 'Mobile Number'

class Registration(models.Model):
    asset_code = models.CharField(verbose_name="Asset-ID", max_length=300, default="", db_index=True)
    child_of = models.CharField(verbose_name="Parent Asset-ID ", max_length=32, default="NA", null=True, blank=True)
    scan_time = models.DateTimeField(verbose_name="Scan Time", default=datetime.datetime.now)  #,auto_now_add=True)
    credential = models.CharField(verbose_name="Credential", max_length=32, default="")
    d1 = models.CharField(verbose_name="D1", max_length=20, default="0.0")
    d2 = models.CharField(verbose_name="D2", max_length=20, default="0.0")
    d3 = models.CharField(verbose_name="D3", max_length=20, default="0.0")
    h1 = models.CharField(verbose_name="H1", max_length=20, default="0.0")
    h2 = models.CharField(verbose_name="H2", max_length=20, default="0.0")
    h3 = models.CharField(verbose_name="H3", max_length=20, default="0.0")
    angle = models.CharField(verbose_name="Orientation", max_length=8, default="")
    status = models.IntegerField(verbose_name="Status", choices=STATUS_CHOICES, default=1, db_index=True)
    orr_credential = models.IntegerField(verbose_name="Forensic Credential", default=1000)
    operator = models.CharField(verbose_name="Operator", max_length=30, default="", db_index=True)
    geo_location = models.CharField(verbose_name="Geo-Location", max_length=64, default="")
    street = models.CharField(verbose_name="Address", max_length=64, default="")
    locality = models.CharField(verbose_name="Locality", max_length=128, default="")
    city = models.CharField(verbose_name="City", max_length=64, default="none")
    state = models.CharField(verbose_name="State", max_length=32, default="")
    postal_code = models.CharField(verbose_name="Postal Code", max_length=16, default="")
    country = models.CharField(verbose_name="Country", max_length=32, default="") #Snehith 08/11/23
    auth_code = models.CharField(verbose_name="Mobile Number", max_length=20, default="none")
    image = models.FileField(upload_to='documents/',max_length=300)
    created = models.DateTimeField(verbose_name="Created on", blank=True, auto_now_add=True)
    modified = models.DateTimeField(verbose_name="Modified on", blank=True, auto_now=True)
    product_details = models.CharField(verbose_name="SKU", max_length=128, null=True, blank=True, default="Not Found")
    bit_mask = models.CharField(verbose_name="Bit Mask", max_length=128, null=True, blank=True, default="")
    color_profile = models.CharField(verbose_name="Color Profile", max_length=64, null=True, blank=True, default="")
    email_id = models.CharField(verbose_name="Recipient Email-ID", max_length=64, null=True, blank=True, default="")
    company_name = models.CharField(verbose_name="Company", max_length=64, null=True, blank=True, default="")
    dispatch_id = models.CharField(verbose_name="DispatchId", max_length=20, null=True, blank=True, default="")
    comments = models.CharField(verbose_name="Meta Data", max_length=256, null=True, blank=True, default="")
    copy_proof = models.TextField(verbose_name="Copy Proof", null=True, blank=True, default="")
    j1 = models.CharField(verbose_name="J1", max_length=20, default="0.0")
    j2 = models.CharField(verbose_name="J2", max_length=20, default="0.0")
    j3 = models.CharField(verbose_name="J3", max_length=20, default="0.0")

    objects = VerificationManager()

    class Meta:
        verbose_name_plural = 'Registrations'
        unique_together = ('asset_code', 'status')
        index_together = (('asset_code', 'city', 'status', 'scan_time', 'dispatch_id'),
                          ('product_details', 'city', 'status', 'scan_time', 'dispatch_id'), ('city', 'status', 'scan_time', 'dispatch_id'),
                          ('status', 'scan_time', 'city', 'dispatch_id'), ('dispatch_id', 'city', 'scan_time', 'status'),
                          ('scan_time', 'dispatch_id', 'status'), ('child_of',))
        permissions = (('can_release_registrations', 'Can release entries from Registrations'),)

    def __unicode__(self):
        return 'Registration asset ID: ' + self.asset_code

    def delete(self, *args, **kwargs):
        if self.pk:
            image = self.image
            print(image)
            if os.path.isfile(FILE_PATH + image.name) and image != "/media/documents/signature-not-found-4.png":
                os.remove(FILE_PATH + image.name)
            super(Verification, self).delete()

    def release(self, *args, **kwargs):
        from core.views import del_var
        global del_var
        if del_var:
            asset_code = self.asset_code
            print(asset_code)
            relcnt = 0
            regcnt = 0
            relcnt = Registration.objects.filter(asset_code__exact=asset_code, status=10).count()
            regcnt = Registration.objects.filter(asset_code__exact=asset_code, status=1).count()
            nfcregcnt = NFC.objects.filter(asset_code__exact=asset_code, status=1).count()
            nfcrelcnt = NFC.objects.filter(asset_code__exact=asset_code, status=10).count()

            if (relcnt > 0):
                v = Registration.objects.filter(asset_code__exact=asset_code, status=10)
                for x in v:
                    #x.scan_time=datetime.datetime.fromtimestamp
                    x.save()
            if (nfcrelcnt > 0):
                v = NFC.objects.filter(asset_code__exact=asset_code, status=10)
                for x in v:
                    #x.scan_time=datetime.datetime.fromtimestamp
                    x.save()
            if (regcnt > 0):
                v = Registration.objects.filter(asset_code__exact=asset_code, status=1)
                if (relcnt > 0):
                    v.delete()
            if (nfcregcnt > 0):
                v = NFC.objects.filter(asset_code__exact=asset_code, status=1)
                if (nfcrelcnt > 0):
                    v.delete()
            if (relcnt == 0):
                v = Registration.objects.filter(asset_code__exact=asset_code, status=1)
                for x in v:
                    x.status = 10
                    x.save()
            if (nfcrelcnt == 0):
                v = NFC.objects.filter(asset_code__exact=asset_code, status=1)
                for x in v:
                    x.status = 10
                    x.save()
        else:
            print("Cannot delete : SYNCING IN PROGRESS")

    def sps(self, *args, **kwargs):
        print("sps ", args[0])
        asset_code = self.asset_code
        print("sps ", asset_code)
        psa = PeriodicScanAsset.objects.filter(asset_code=asset_code)
        if (psa.exists()):
            for p in psa:
                p.interval = args[0]
                p.save()
        else:
            psa = PeriodicScanAsset(asset_code=asset_code, interval=args[0])
            psa.save()

    def __unicode_self_(self):
        return "%s" % (self.asset_code)

    def sms_credential(self):
        return "Barcode=%s-d1=%s-d2=%s-d3=%s-ag=%s-pd=%s-co=%s-st=%s" % (
            self.asset_code, self.d1, self.d2, self.d3, self.angle, self.product_details, self.company_name,
            datetime.datetime.strptime(str(self.scan_time), "%Y-%m-%d %H:%M:%S").strftime("%B %d, %Y %I:%M:%S %p"))

    def total_credential(self):
        #print datetime.datetime.strptime(str(self.scan_time),"%Y-%m-%d %H:%M:%S.%f").strftime("%B %d, %Y %I:%M:%S %p")
        print("print total_credential 11111111111111111")
        val = json.dumps({
            "d1": self.d1,
            "d2": self.d2,
            "d3": self.d3,
            "angle": self.angle,
            "h1": self.h1,
            "h2": self.h2,
            "h3": '0.0',
            "j1": self.j1,
            "j2": self.j2,
            "j3": self.j3,
            "product_details": self.product_details,
            "credential": self.credential,
            "scan_time": (datetime.datetime.strptime(str(self.scan_time), "%Y-%m-%d %H:%M:%S").strftime("%B %d, %Y %I:%M:%S %p"))
        })
        print("val")
        print(val)
        return val

    def track_trace_credential(self):
        print("Track Trace Credential")
        if not self.child_of or self.child_of == "none":
            v = Registration.objects.filter(child_of=self.asset_code)
            c = '-'.join(v.values_list('asset_code', flat=True))
            print(c)
            p = 'Child Assets' + '-' + c
            val = json.dumps({
                "d1": self.d1,
                "d2": self.d2,
                "d3": self.d3,
                "angle": self.angle,
                "h1": self.h1,
                "h2": self.h2,
                "h3": '0.0',
                "j1": self.j1,
                "j2": self.j2,
                "j3": self.j3,
                "product_details": self.product_details,
                "credential": self.credential,
                "color_profile": self.color_profile,
                "auth_code": self.auth_code,
                "scan_time": datetime.datetime.strptime(str(self.scan_time), "%Y-%m-%d %H:%M:%S").strftime("%B %d, %Y %I:%M:%S %p"),
                "parentChilds": p
            })
            print("2222222")
            print(val)
            return val

        elif (Registration.objects.filter(child_of=self.asset_code, status=1).exists()):
            par = self.child_of
            v = Registration.objects.filter(child_of=self.asset_code, status=1)
            c = '-'.join(v.values_list('asset_code', flat=True))
            p = 'Parent Asset' + '-' + par + '-' + 'Child Assets' + '-' + c
            print(p)
            val = json.dumps({
                "d1": self.d1,
                "d2": self.d2,
                "d3": self.d3,
                "angle": self.angle,
                "h1": self.h1,
                "h2": self.h2,
                "h3": '0.0',
                "j1": self.j1,
                "j2": self.j2,
                "j3": self.j3,
                "product_details": self.product_details,
                "credential": self.credential,
                "color_profile": self.color_profile,
                "auth_code": self.auth_code,
                "scan_time": datetime.datetime.strptime(str(self.scan_time), "%Y-%m-%d %H:%M:%S").strftime("%B %d, %Y %I:%M:%S %p"),
                "parentChilds": p
            })
            return val

        else:
            p = self.child_of
            print(p)
            p = 'Parent Asset' + '-' + p
            val = json.dumps({
                "d1": self.d1,
                "d2": self.d2,
                "d3": self.d3,
                "angle": self.angle,
                "h1": self.h1,
                "h2": self.h2,
                "h3": '0.0',
                "j1": self.j1,
                "j2": self.j2,
                "j3": self.j3,
                "product_details": self.product_details,
                "credential": self.credential,
                "color_profile": self.color_profile,
                "auth_code": self.auth_code,
                "scan_time": datetime.datetime.strptime(str(self.scan_time), "%Y-%m-%d %H:%M:%S").strftime("%B %d, %Y %I:%M:%S %p"),
                "parentChilds": p
            })
            print("11111")
            print(val)
            return val

    def colored_status(self):
        color = None
        if self.status == 1:
            color = "info"
        elif self.status == 12 or self.status == 16:
            color = "warning"
        if self.status == 2 or self.status == 13:
            color = "success"
        if self.status == 3 or self.status == 4 or self.status == 5 or self.status == 14 or self.status == 15:
            color = "important"
        if color is None:
            color = "inverse"
        return '<span class="badge badge-%s">%s</span>' % (color, STATUS_CHOICES[self.status - 1][1])

    colored_status.allow_tags = True
    colored_status.short_description = 'Status'

    def colored_asset_code(self):
        color = None
        if self.orr_credential == 1000:
            color = "non-forensic"
        else:
            color = "forensic"
        return '<span class="badge badge-%s">%s</span>' % (color, self.asset_code)

    colored_asset_code.allow_tags = True
    colored_asset_code.short_description = "Asset ID"

    def colored_scan_time(self):
        bm = str(self.bit_mask).split('|')
        color = None
        if len(bm) > 7 and bm[7] == 'false':
            color = "non-forensic"
        else:
            color = "forensic"
        return '<span class="badge badge-%s">%s</span>' % (color, self.scan_time.strftime('%Y-%m-%d %r'))

    colored_scan_time.allow_tags = True
    colored_scan_time.short_description = "Scan Time"

    def thumbnail(self):
        onerror_image = "this.src='/media/documents/signature-not-found-4.png'"
        print (self.image)
        return '<div class="thumbnail-container"><img class="thumbnail" src="%s" onerror="%s"/></div>' % (self.image, onerror_image)

    thumbnail.allow_tags = True
    thumbnail.short_description = 'Image'

    def show_childs(self):
        if self.child_of == 'none':
            selected = '?child_of__exact=' + self.asset_code + '&status__exact=1'
            color = "warning"
            return '<span class ="badge badge-%s"><a href="%s" style="color:white">%s</a><span>' % (color, selected, 'Show Children')
        elif (Registration.objects.filter(child_of=self.asset_code, status=1).exists()):
            selected = '?child_of__exact=' + self.asset_code + '&status__exact=1'
            color = "success"
            return '<span class ="badge badge-%s"><a href="%s" style="color:white">%s</a><span>' % (color, selected, 'Show Children')
        else:
            return self.child_of

    show_childs.allow_tags = True
    show_childs.short_description = 'Parent-ID'

    def item_info(self):
        item_info = self.product_details
        try:
            item_info = str(item_info).split('#')[0]
        except:
            item_info = self.product_details
        return item_info

    def forensic_status(self):
        orr_status = "non-forensic mode scan"
        if self.orr_credential == 0:
            orr_status = "Duplicate Label"
        elif self.orr_credential == 1:
            orr_status = "Original Label"
        elif self.orr_credential == 2:
            orr_status = "Scanning in dark"
        elif self.orr_credential == 3:
            orr_status = "Keep handset tilted down on label side and up on barcode side"
        return orr_status

    def admin_thumbnail(self):
        return '<img src="%s" />' % (self.image.url)

    admin_thumbnail.short_description = 'Thumbnail'
    admin_thumbnail.allow_tags = True

    def mnumber(self):
        bm = str(self.bit_mask).split('|')
        if len(bm) > 8 and bm[8] == 'true':
            return '<em style="float: left;width: 100px;"><i class="icon-ok-circle"></i>%s</em>' % (self.auth_code)
        else:
            return '<em style="float:left;width:100px;">%s</em>' % (self.auth_code)

    mnumber.allow_tags = True
    mnumber.short_description = 'Mobile Number'

class AnomalyRegistrations(models.Model):
    asset_code = models.CharField(verbose_name="Asset-ID", max_length=300, default="", db_index=True)
    child_of = models.CharField(verbose_name="Parent Asset-ID ", max_length=32, default="NA", null=True, blank=True)
    scan_time = models.DateTimeField(verbose_name="Scan Time", default=datetime.datetime.now)  #,auto_now_add=True)
    credential = models.CharField(verbose_name="Credential", max_length=32, default="")
    d1 = models.CharField(verbose_name="D1", max_length=20, default="0.0")
    d2 = models.CharField(verbose_name="D2", max_length=20, default="0.0")
    d3 = models.CharField(verbose_name="D3", max_length=20, default="0.0")
    h1 = models.CharField(verbose_name="H1", max_length=20, default="0.0")
    h2 = models.CharField(verbose_name="H2", max_length=20, default="0.0")
    h3 = models.CharField(verbose_name="H3", max_length=20, default="0.0")
    angle = models.CharField(verbose_name="Orientation", max_length=8, default="")
    status = models.IntegerField(verbose_name="Status", choices=STATUS_CHOICES, default=1, db_index=True)
    orr_credential = models.IntegerField(verbose_name="Forensic Credential", default=1000)
    operator = models.CharField(verbose_name="Operator", max_length=30, default="", db_index=True)
    geo_location = models.CharField(verbose_name="Geo-Location", max_length=64, default="")
    street = models.CharField(verbose_name="Address", max_length=64, default="")
    locality = models.CharField(verbose_name="Locality", max_length=128, default="")
    city = models.CharField(verbose_name="City", max_length=64, default="none")
    state = models.CharField(verbose_name="State", max_length=32, default="")
    postal_code = models.CharField(verbose_name="Postal Code", max_length=16, default="")
    country = models.CharField(verbose_name="Country", max_length=16, default="")
    auth_code = models.CharField(verbose_name="Mobile Number", max_length=20, default="none")
    image = models.FileField(upload_to='documents/')
    created = models.DateTimeField(verbose_name="Created on", blank=True, auto_now_add=True)
    modified = models.DateTimeField(verbose_name="Modified on", blank=True, auto_now=True)
    product_details = models.CharField(verbose_name="SKU", max_length=128, null=True, blank=True, default="Not Found")
    bit_mask = models.CharField(verbose_name="Bit Mask", max_length=128, null=True, blank=True, default="")
    color_profile = models.CharField(verbose_name="Color Profile", max_length=64, null=True, blank=True, default="")
    email_id = models.CharField(verbose_name="Recipient Email-ID", max_length=64, null=True, blank=True, default="")
    company_name = models.CharField(verbose_name="Company", max_length=64, null=True, blank=True, default="")
    dispatch_id = models.CharField(verbose_name="DispatchId", max_length=20, null=True, blank=True, default="")
    comments = models.CharField(verbose_name="Comments", max_length=128, null=True, blank=True, default="")
    copy_proof = models.TextField(verbose_name="Copy Proof", null=True, blank=True, default="")
    j1 = models.CharField(verbose_name="J1", max_length=20, default="0.0")
    j2 = models.CharField(verbose_name="J2", max_length=20, default="0.0")
    j3 = models.CharField(verbose_name="J3", max_length=20, default="0.0")
    anom_reason = models.IntegerField(verbose_name="Anomaly Reason", choices=ANOM_REASON, default=1)

    objects = VerificationManager()

    class Meta:
        verbose_name_plural = 'Anamoly Registrations'
        index_together = (('asset_code', 'city', 'status', 'scan_time', 'dispatch_id'),
                          ('product_details', 'city', 'status', 'scan_time', 'dispatch_id'), ('city', 'status', 'scan_time', 'dispatch_id'),
                          ('status', 'scan_time', 'city', 'dispatch_id'), ('dispatch_id', 'city', 'scan_time',
                                                                           'status'), ('scan_time', 'state', 'product_details', 'status'))

    """def delete(self,*args,**kwargs):
      if self.pk:
       image=self.image
         print image
         if os.path.isfile(FILE_PATH+image.name) and image!="/media/documents/signature-not-found-4.png":
            os.remove(FILE_PATH+image.name)
         Verification_Mini.objects.get(id__exact=self.id).delete()
         super(Verification, self).delete()"""

    def release(self, *args, **kwargs):
        print("releasing the assets!")
        asset_code = self.asset_code
        print(asset_code)
        v = Verification.objects.filter(asset_code__exact=asset_code, status=1)
        for x in v:
            x.status = 10
            x.save()

    def sps(self, *args, **kwargs):
        print("sps ", args[0])
        asset_code = self.asset_code
        print("sps ", asset_code)
        psa = PeriodicScanAsset.objects.filter(asset_code=asset_code)
        if (psa.exists()):
            for p in psa:
                p.interval = args[0]
                p.save()
        else:
            psa = PeriodicScanAsset(asset_code=asset_code, interval=args[0])
            psa.save()

    def __unicode_self_(self):
        return "%s" % (self.asset_code)

    def sms_credential(self):
        return "Barcode=%s-d1=%s-d2=%s-d3=%s-ag=%s-pd=%s-co=%s-st=%s" % (
            self.asset_code, self.d1, self.d2, self.d3, self.angle, self.product_details, self.company_name,
            datetime.datetime.strptime(str(self.scan_time), "%Y-%m-%d %H:%M:%S").strftime("%B %d, %Y %I:%M:%S %p"))

    def total_credential(self):
        return "%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s" % (self.d1, self.d2, self.d3, self.angle, self.h1, self.h2, self.h3, self.j1, self.j2,
                                                                 self.j3, self.product_details, self.credential, self.color_profile, self.auth_code,
                                                                 datetime.datetime.strptime(str(self.scan_time),
                                                                                            "%Y-%m-%d %H:%M:%S").strftime("%B %d, %Y %I:%M:%S %p"))

    def track_trace_credential(self):
        if self.child_of == "none":
            v = Verification.objects.filter(child_of=self.asset_code)
            c = '-'.join(v.values_list('asset_code', flat=True))
            print(c)
            return "%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s" % (
                self.d1, self.d2, self.d3, self.angle, self.h1, self.h2, self.h3, self.j1, self.j2, self.j3, self.product_details, self.credential,
                self.color_profile, self.auth_code, datetime.datetime.strptime(str(self.scan_time),
                                                                               "%Y-%m-%d %H:%M:%S").strftime("%B %d, %Y %I:%M:%S %p"), c)
        else:
            p = self.child_of
            print(p)
            return "%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s" % (
                self.d1, self.d2, self.d3, self.angle, self.h1, self.h2, self.h3, self.j1, self.j2, self.j3, self.product_details, self.company_name,
                self.color_profile, self.auth_code, datetime.datetime.strptime(str(self.scan_time),
                                                                               "%Y-%m-%d %H:%M:%S").strftime("%B %d, %Y %I:%M:%S %p"), p)

    def colored_status(self):
        color = None
        if self.status == 1:
            color = "info"
        elif self.status == 12 or self.status == 16:
            color = "warning"
        if self.status == 2 or self.status == 13:
            color = "success"
        if self.status == 3 or self.status == 4 or self.status == 5 or self.status == 14 or self.status == 15:
            color = "important"
        if color is None:
            color = "inverse"
        return '<span class="badge badge-%s">%s</span>' % (color, STATUS_CHOICES[self.status - 1][1])

    colored_status.allow_tags = True
    colored_status.short_description = 'Status'

    def colored_asset_code(self):
        color = None
        if self.orr_credential == 1000:
            color = "non-forensic"
        else:
            color = "forensic"
        return '<span class="badge badge-%s">%s</span>' % (color, self.asset_code)

    colored_asset_code.allow_tags = True
    colored_asset_code.short_description = "Asset ID"

    def show_childs(self):
        if self.child_of == 'none':
            selected = '?child_of__exact=' + self.asset_code
            #return '<a href="%s">%s</a>' % (selected,'Show Childs')
            return '<a href="%s">%s</a>' % (selected, 'Show Children')
        elif (Registration.objects.filter(child_of=self.asset_code).exists()):
            selected = '?child_of__exact=' + self.asset_code
            return '<a href="%s">%s</a>' % (selected, 'Show Children')
        else:
            return self.child_of

    show_childs.allow_tags = True
    show_childs.short_description = 'Parent-ID'

    def colored_scan_time(self):
        bm = str(self.bit_mask).split('|')
        color = None
        if len(bm) > 7 and bm[7] == 'false':
            color = "non-forensic"
        else:
            color = "forensic"
        return '<span class="badge badge-%s">%s</span>' % (color, self.scan_time.strftime('%Y-%m-%d %r'))

    colored_scan_time.allow_tags = True
    colored_scan_time.short_description = "Scan Time"

    def thumbnail(self):
        onerror_image = "this.src='/media/documents/signature-not-found-4.png'"
        return '<div class="thumbnail-container"><img class="thumbnail" src="%s" onerror="%s"/></div>' % (self.image, onerror_image)

    thumbnail.allow_tags = True
    thumbnail.short_description = 'Image'

    def item_info(self):
        item_info = self.product_details
        try:
            item_info = str(item_info).split('#')[0]
        except:
            item_info = self.product_details
        return item_info

    def forensic_status(self):
        orr_status = "non-forensic mode scan"
        if self.orr_credential == 0:
            orr_status = "Duplicate Label"
        elif self.orr_credential == 1:
            orr_status = "Original Label"
        elif self.orr_credential == 2:
            orr_status = "Scanning in dark"
        elif self.orr_credential == 3:
            orr_status = "Keep handset tilted down on label side and up on barcode side"
        return orr_status

    def admin_thumbnail(self):
        return '<img src="%s" />' % (self.image.url)

    admin_thumbnail.short_description = 'Thumbnail'
    admin_thumbnail.allow_tags = True

    def mnumber(self):
        bm = str(self.bit_mask).split('|')
        if len(bm) > 8 and bm[8] == 'true':
            return '<em style="float: left;width: 100px;"><i class="icon-ok-circle"></i>%s</em>' % (self.auth_code)
        else:
            return '<em style="float:left;width:100px;">%s</em>' % (self.auth_code)

    mnumber.allow_tags = True
    mnumber.short_description = 'Mobile Number'

class PostmortemImage(models.Model):
    asset_code = models.CharField(verbose_name="Asset Code", max_length=32, default="")
    scan_time = models.DateTimeField(verbose_name="Time of Scan", default=datetime.datetime.now)
    case_type = models.CharField(verbose_name="Case", max_length=32, default="")
    result = models.CharField(verbose_name="Result",
                              max_length=64,
                              choices=[('Not Audited', 'Not Audited'), ('Audited-OK', 'Audited-OK'), ('Audited-Discrepant', 'Audited-Discrepant')],
                              default="Not Audited")
    imagefile = models.FileField(upload_to='postmortem_image/')
    #print ('printing pathimagefile ' +str(imagefile)
    class Meta:
        verbose_name_plural = "Postmortem Images"

    def __unicode__(self):
        return 'PostmortemImage asset ID: ' + self.asset_code

    def delete(self, *args, **kwargs):
        image = self.imagefile
        if os.path.isfile(FILE_PATH + image.name):
            os.remove(FILE_PATH + image.name)

class Anomaly(models.Model):
    asset_code = models.CharField(verbose_name="Asset Code", max_length=32, default="")
    scan_time = models.DateTimeField(verbose_name="Time of smartDNA scan", default=datetime.datetime.now)
    operator = models.CharField(verbose_name="Operator", max_length=16, default="NF")
    location = models.CharField(verbose_name="Location", max_length=64, default="NF")

    class Meta:
        verbose_name = 'Anomaly Record'

    def __unicode__(self):
        return 'Anomaly asset ID: ' + self.asset_code

class Alert(models.Model):
    tracking_code = models.CharField(verbose_name="Tracking Code", max_length=256, default="")
    alert_message = models.CharField(verbose_name="Alert Message", max_length=64, default="")
    alert_time = models.DateTimeField(verbose_name="Scan Time", default=datetime.datetime.now)

    class Meta:
        verbose_name_plural = 'Scan Alert'

class AlertSubscriber(models.Model):
    subscriber = models.CharField(verbose_name="Subscriber Name", max_length=32, default="")
    phone = models.CharField(verbose_name="Mobile Number", help_text="optional", max_length=16, default="", blank=True, null=True)
    email = models.CharField(verbose_name="Email ID", max_length=64, default="")
    scr_status = models.CharField(verbose_name="Subscription Status",
                                  choices=[("Active", "Active"), ("Inactive", "Inactive")],
                                  max_length=24,
                                  default=0)

    class Meta:
        verbose_name_plural = "Alert Subscribers"

class ActivityLog(models.Model):
    staff = models.CharField(verbose_name="User", max_length=16, default="")
    activity_time = models.DateTimeField(verbose_name="Activity Time", default=datetime.datetime.now)
    operator = models.CharField(verbose_name="Operator", max_length=64, default="NF")
    ip_address = models.CharField(verbose_name="IP Address", max_length=16, default="NF")
    city = models.CharField(verbose_name="City", max_length=64, null=True, blank=True, default="NF")
    postal_code = models.CharField(verbose_name="Postal COde", max_length=16, null=True, blank=True, default="NF")
    remark = models.CharField(verbose_name="Remark", max_length=256, default="NF")

class NFC(models.Model):
    asset_code = models.CharField(verbose_name="Asset-ID", max_length=32, default="NA", db_index=True)
    nfc_id = models.CharField(verbose_name="NFC Id", max_length=64, null=True, blank=True, default="NA")
    nfc_data = models.TextField(verbose_name="NFC Data", null=True, blank=True, default="NA")
    status = models.IntegerField(verbose_name="Status", choices=STATUS_CHOICES, default=1, db_index=True)
    scan_time = models.DateTimeField(verbose_name="Scan Time", default=datetime.datetime.now)
    objects = VerificationManager()

    class Meta:
        verbose_name_plural = 'NFC Data'
        index_together = ('asset_code', 'nfc_id')

    def __unicode__(self):
        return 'NFC asset ID: ' + self.asset_code

    def show_asset_code(self):
        selected = str(self.asset_code) + str(self.status)
        if self.status == 1:
            return '<a href="/admin/smartdna/registration/">%s</a>' % (self.asset_code)
        else:
            return '<a href="/admin/smartdna/verification/">%s</a>' % (self.asset_code)

    show_asset_code.allow_tags = True
    show_asset_code.short_description = 'Asset ID'

    def colored_status(self):
        color = None
        if self.status == 1:
            color = "info"
        elif self.status == 12 or self.status == 16:
            color = "warning"
        elif self.status == 2 or self.status == 13:
            color = "success"
        elif self.status == 3 or self.status == 4 or self.status == 5 or self.status == 14 or self.status == 15:
            color = "important"
        elif color is None:
            color = "inverse"
        return '<span class="badge badge-%s">%s</span>' % (color, STATUS_CHOICES[self.status - 1][1])

    colored_status.allow_tags = True
    colored_status.short_description = 'Status'

class Distinct_City(models.Model):
    city = models.CharField(verbose_name="City", max_length=64, default="none")
    objects = VerificationManager()

    class Meta:
        verbose_name_plural = 'Distinct City'

    def __unicode__(self):
        return 'Distinct City: ' + self.city

class Distinct_DispatchId(models.Model):
    dispatch_id = models.CharField(verbose_name="DispatchId", max_length=20, null=True, blank=True, default="")
    objects = VerificationManager()

    class Meta:
        verbose_name_plural = 'Distinct Dispatch ID'

    def __unicode__(self):
        return 'Distinct dispatch_id: ' + self.dispatch_id

class chartData(models.Model):
    Verified = models.IntegerField(verbose_name="Verified", default=1)
    Discrepant = models.IntegerField(verbose_name="Discrepant", default=1)
    Tampered = models.IntegerField(verbose_name="Tampered", default=1)
    Label_Error = models.IntegerField(verbose_name="Label Error", default=1)
    rRows = models.IntegerField(verbose_name="rRows", default=1)
    vRows = models.IntegerField(verbose_name="vRows", default=1)
    tRows = models.IntegerField(verbose_name="tRows", default=1)
    dRows = models.IntegerField(verbose_name="dRows", default=1)
    eRows = models.IntegerField(verbose_name="eRows", default=1)
    aRows = models.IntegerField(verbose_name="aRows", default=1)
    objects = VerificationManager()

class General_Label_47mm(models.Model):
    d1 = models.FloatField(verbose_name="D1", default="0.0")
    d2 = models.FloatField(verbose_name="D2", default="0.0")
    d3 = models.FloatField(verbose_name="D3", default="0.0")
    h1 = models.FloatField(verbose_name="H1", default="0.0")
    h2 = models.FloatField(verbose_name="H2", default="0.0")
    h3 = models.FloatField(verbose_name="H3", default="0.0")
    angle = models.FloatField(verbose_name="Angle", default="5")
    type = models.CharField(verbose_name="Type", default = "47mm", max_length=5)
    cred_id = models.IntegerField(verbose_name="Credential ID", default="0")

    objects = VerificationManager()

    class Meta:
        verbose_name_plural = 'Pre-packaging data'
        index_together = ('cred_id', 'angle', 'type')

class iqr_spartial(models.Model):
	spatial_id =  models.CharField(verbose_name="Spatial ID", max_length=256, default="", db_index=True)
	spatial_orientation =  models.CharField(verbose_name="Orientation", max_length=8, default="")

	objects = VerificationManager()
	class Meta:
		verbose_name_plural = "IQR Spatial Data"
		index_together = ('spatial_id','spatial_orientation')

class AutomatedRegistrationViewManager(models.Manager):

    def repopulate(self):
        print("Repopulating!!!!----------")
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM %s"%Automated_Registration_View._meta.db_table)
            cursor.execute("""INSERT INTO %s (id, start_assetcode, second_assetcode, end_assetcode, start_id, second_id, end_id, created, angle, type, gap) 
            SELECT id, start_assetcode, second_assetcode, end_assetcode, start_id, second_id, end_id, created, angle, type, 0 as gap from %s"""%(Automated_Registration_View._meta.db_table, Automated_Registration._meta.db_table))

            regs = Automated_Registration.objects.order_by('start_assetcode')
            prev_row = None
            for row in regs:
                if not prev_row:
                    prev_row = row
                    continue
                gap_start_assetcode = prev_row.end_assetcode+1
                gap_end_assetcode = row.start_assetcode-1
                if gap_start_assetcode < gap_end_assetcode:
                    Automated_Registration_View(start_assetcode=gap_start_assetcode,
                                                end_assetcode=gap_end_assetcode,
                                                angle=row.angle,
                                                type=row.type,
                                                gap=1).save()
                prev_row = row


    def get_queryset(self):
        try:
            reg = Automated_Registration.objects.latest("created")
            reg_view = None
            try:
                reg_view = Automated_Registration_View.objs.latest("created")
            except:
                pass
            if not reg_view or reg_view.created < reg.created:
                self.repopulate()
        except:
            pass
        return super(AutomatedRegistrationViewManager, self).get_queryset()

class Automated_Registration(models.Model):
    start_assetcode = models.IntegerField(verbose_name="Start Range", default=0)
    second_assetcode = models.IntegerField(verbose_name="Second Range", default=0)
    end_assetcode = models.IntegerField(verbose_name="End Range", default=0)
    start_id = models.IntegerField(verbose_name="Start Id", default=0)
    second_id = models.IntegerField(verbose_name="Second Id", default=0)
    end_id = models.IntegerField(verbose_name="End Id", default=0)
    created = models.DateTimeField(verbose_name="Created on", blank=True, auto_now_add=True)
    angle = models.FloatField(verbose_name="Angle", default="5")
    type = models.CharField(verbose_name="Type", default="47mm", max_length=5)

    objects = VerificationManager()

    class Meta:
        verbose_name_plural = 'Production History'

    def batch_size(self):
        batch_size = abs(self.start_assetcode - self.end_assetcode) + 1
        return batch_size

    batch_size.short_description = "Batch Size"

class Automated_Registration_View(models.Model):
    start_assetcode = models.IntegerField(verbose_name="Start Range", default=0)
    second_assetcode = models.IntegerField(verbose_name="Second Range", default=0)
    end_assetcode = models.IntegerField(verbose_name="End Range", default=0)
    start_id = models.IntegerField(verbose_name="Start Id", default=0)
    second_id = models.IntegerField(verbose_name="Second Id", default=0)
    end_id = models.IntegerField(verbose_name="End Id", default=0)
    created = models.DateTimeField(verbose_name="Created on", auto_now_add=True)
    angle = models.FloatField(verbose_name="Angle", default="5")
    type = models.CharField(verbose_name="Type", default="47mm", max_length=5)
    gap = models.IntegerField(verbose_name="Registered/Gap", choices=((0,'Registered'), (1,'Gap'),), default=0)

    objects = AutomatedRegistrationViewManager()

    objs = VerificationManager()

    class Meta:
        proxy = False
        verbose_name_plural = 'Production History'

    def batch_size(self):
        batch_size = abs(self.start_assetcode - self.end_assetcode) + 1
        return batch_size

    batch_size.short_description = "Batch Size" 

    def colored_gap(self):
        color = None
        if self.gap == 0:
            color = "info"
        if self.gap == 1:
            color = "important"
        return '<span class="badge badge-%s">%s</span>' % (color, "Gap" if self.gap else "Registered")

    colored_gap.allow_tags = True
    colored_gap.short_description = 'Registered/Gap'
    
class scanAlertDetails(models.Model):
    alphanumeric = RegexValidator(r'^[0-9a-zA-Z]*$', 'Only alphanumeric characters are allowed.')
    barcode = models.CharField(verbose_name="Barcode", max_length=32, default="", validators=[alphanumeric])
    scan_interval = models.IntegerField(verbose_name="Expected scan interval in seconds", default=3600)
    scan_stop = models.DateTimeField(verbose_name="Expected scan stop date/time", default="")

    objects = VerificationManager()

    class Meta:
        verbose_name_plural = 'Scan Alerts'

    def clean(self):
        if self.scan_interval < 60:
            raise ValidationError("Scan Interval needs to be atleast 60sec")
        try:
            if self.scan_stop <= datetime.datetime.now():
                raise ValidationError("Scan stop date/time needs to be in the future")
        except:
            raise ValidationError("Scan stop date/time needs to be in the future")

    def delete(self, *args, **kwargs):
        if self.pk:
            super(scanAlertDetails, self).delete()

class Anomaly_Automated_Registration(models.Model):
    start_assetcode = models.IntegerField(verbose_name="Start Assetcode", default=0)
    second_assetcode = models.IntegerField(verbose_name="Second Assetcode", default=0)
    end_assetcode = models.IntegerField(verbose_name="End Assetcode", default=0)
    start_id = models.IntegerField(verbose_name="Start Id", default=0)
    second_id = models.IntegerField(verbose_name="Second Id", default=0)
    end_id = models.IntegerField(verbose_name="End Id", default=0)
    created = models.DateTimeField(verbose_name="Created on", blank=True, auto_now_add=True)
    angle = models.FloatField(verbose_name="Angle", default="5")
    type = models.CharField(verbose_name="Type", default="47mm", max_length=5)
    reason = models.TextField(verbose_name="Reason", blank = True, default = "")

    objects = VerificationManager()

    class Meta:
        verbose_name_plural = 'Production History Anomalies'

    def batch_size(self):
        batch_size = abs(self.start_assetcode - self.end_assetcode) + 1
        return batch_size

    batch_size.short_description = "Batch Size"

class BitmaskRegistrations(models.Model):
    asset_code = models.CharField(verbose_name="Asset-ID", max_length=300, default="", db_index=True)
    bit_mask = models.CharField(verbose_name="Bit Mask", max_length=600, null=True, blank=True, default="")
    dep_name = models.CharField(verbose_name="Deployment Name", max_length=32, default="", db_index=True)
    phone_manufacturer = models.CharField(verbose_name="Phone Manufacturer", max_length=32, default="", db_index=True)
    phone_model = models.CharField(verbose_name="Phone Model", max_length=32, default="", db_index=True)
    scan_data = models.CharField(verbose_name="Scan Data", max_length=32, default="", db_index=True)
    status = models.CharField(verbose_name="Status", max_length=32, default="", db_index=True)
    created = models.DateTimeField(verbose_name="Created on", blank=True, auto_now_add=True)
    best_height = models.CharField(verbose_name="Best Height", max_length=32, default="", db_index=True)

    objects = VerificationManager()
	
    class Meta:
        verbose_name_plural = 'Bitmask Registration'
		
class Appless_Verification(models.Model):
    asset_code = models.CharField(verbose_name="Asset-ID", max_length=32, default="", db_index=False)
    hit_count = models.IntegerField(verbose_name="Hit Count", default=0)
    last_hit_time =  models.DateTimeField(verbose_name="Modified on", blank=True, auto_now=True)
    last_source_ip = models.CharField(verbose_name="Last Source IP", max_length=32, default="", db_index=False)
    company_name = models.CharField(verbose_name="Company Name", max_length=32, default="", db_index=False)
    last_device_config = models.CharField(verbose_name="Last Device Config", max_length=256, default="", db_index=False)

    objects = VerificationManager()

    class Meta:
        verbose_name_plural = "Appless Verification"
        unique_together = ('asset_code',)

    def release(self, *args, **kwargs):
        asset_code = self.asset_code
        v = Appless_Verification.objects.filter(asset_code__exact=asset_code)
        for x in v:
            x.hit_count = 0
            x.save()

class Released_History(models.Model):
    asset_code = models.CharField(verbose_name="Asset-ID", max_length=32, default="", db_index=True)
    child_of = models.CharField(verbose_name="Parent Asset-ID ", max_length=32, default="NA", null=True, blank=True)
    scan_time = models.DateTimeField(verbose_name="Scan Time", default=datetime.datetime.now)  #,auto_now_add=True)
    credential = models.CharField(verbose_name="Credential", max_length=32, default="")
    d1 = models.CharField(verbose_name="D1", max_length=20, default="0.0")
    d2 = models.CharField(verbose_name="D2", max_length=20, default="0.0")
    d3 = models.CharField(verbose_name="D3", max_length=20, default="0.0")
    h1 = models.CharField(verbose_name="H1", max_length=20, default="0.0")
    h2 = models.CharField(verbose_name="H2", max_length=20, default="0.0")
    h3 = models.CharField(verbose_name="H3", max_length=20, default="0.0")
    angle = models.CharField(verbose_name="Orientation", max_length=8, default="")
    status = models.IntegerField(verbose_name="Status", choices=STATUS_CHOICES, default=1, db_index=True)
    orr_credential = models.IntegerField(verbose_name="Forensic Credential", default=1000)
    operator = models.CharField(verbose_name="Operator", max_length=30, default="", db_index=True)
    geo_location = models.CharField(verbose_name="Geo-Location", max_length=64, default="")
    street = models.CharField(verbose_name="Address", max_length=64, default="")
    locality = models.CharField(verbose_name="Locality", max_length=128, default="")
    city = models.CharField(verbose_name="City", max_length=64, default="none")
    state = models.CharField(verbose_name="State", max_length=32, default="")
    postal_code = models.CharField(verbose_name="Postal Code", max_length=16, default="")
    country = models.CharField(verbose_name="Country", max_length=16, default="")
    auth_code = models.CharField(verbose_name="Mobile Number", max_length=20, default="none")
    image = models.FileField(upload_to='documents/')
    created = models.DateTimeField(verbose_name="Created on", blank=True, auto_now_add=True)
    modified = models.DateTimeField(verbose_name="Modified on", blank=True, auto_now=True)
    product_details = models.CharField(verbose_name="SKU", max_length=128, null=True, blank=True, default="Not Found")
    bit_mask = models.CharField(verbose_name="Bit Mask", max_length=128, null=True, blank=True, default="")
    color_profile = models.CharField(verbose_name="Color Profile", max_length=64, null=True, blank=True, default="")
    email_id = models.CharField(verbose_name="Recipient Email-ID", max_length=64, null=True, blank=True, default="")
    company_name = models.CharField(verbose_name="Company", max_length=64, null=True, blank=True, default="")
    dispatch_id = models.CharField(verbose_name="DispatchId", max_length=20, null=True, blank=True, default="")
    comments = models.CharField(verbose_name="Comments", max_length=32, null=True, blank=True, default="")
    images_cred = models.CharField(verbose_name="Image Credentials", max_length=256, null=True, blank=True, default="")
    copy_proof = models.TextField(verbose_name="Copy Proof", null=True, blank=True, default="")
    j1 = models.CharField(verbose_name="J1", max_length=20, default="0.0")
    j2 = models.CharField(verbose_name="J2", max_length=20, default="0.0")
    j3 = models.CharField(verbose_name="J3", max_length=20, default="0.0")

    objects = VerificationManager()
	
class Meta:
    verbose_name_plural = 'Release History'
    index_together = (('asset_code', 'city', 'status', 'scan_time', 'dispatch_id'),
                          ('product_details', 'city', 'status', 'scan_time', 'dispatch_id'), ('city', 'status', 'scan_time', 'dispatch_id'),
                          ('status', 'scan_time', 'city', 'dispatch_id'), ('dispatch_id', 'city', 'scan_time',
                                                                           'status'), ('scan_time', 'state', 'product_details', 'status'))
    
    def __unicode__(self):
        return 'Released_History asset ID: ' + self.asset_code

   
    def mnumber(self):
        bm = str(self.bit_mask).split('|')
        if len(bm) > 8 and bm[8] == 'true':
            return '<em style="float: left;width: 100px;"><i class="icon-ok-circle"></i>%s</em>' % (self.auth_code)
        else:
            return '<em style="float:left;width:100px;">%s</em>' % (self.auth_code)

    mnumber.allow_tags = True
    mnumber.short_description = 'Mobile Number'

def validate_digit_length(phone):
    if not (phone.isdigit() and len(phone) == 10):
        raise ValidationError('%(phone)s must be 10 digits', params={'phone': phone},)
	
class Reg_Nums(models.Model):
    phone_regex = RegexValidator(regex=r'^\+??\d{0,10}$', message="Phone number must be entered in the format: '9999999999'. Up to 10 digits allowed.")
    auth_code = models.CharField(verbose_name="Mobile Number",validators=[validate_digit_length], max_length=10, default="9999999999", db_index=True)
    objects = VerificationManager()
    class Meta:
        verbose_name_plural = 'Authorised Number'

class LiveTracking(models.Model):
    asset_code = models.CharField(verbose_name="Asset-ID", max_length=32, default="", db_index=True)
    geo_location = models.CharField(verbose_name="Geo-Location", max_length=64, default="", db_index= True)
    battery_percentage = models.CharField(verbose_name="Battery", max_length=64, default="")
    created = models.DateTimeField(verbose_name="Server Time", blank=True, auto_now_add=True)
    m_number = models.CharField(verbose_name="Phone Number", max_length=128, default="", db_index=True)
    phone_time = models.DateTimeField(verbose_name="Ping Time", blank=True, auto_now_add=True)
    pkt_verified = models.CharField(verbose_name="Pkg Integrity Check", max_length=10, default="NA")
    objects = VerificationManager()

    def plot_qr(self):
            selected = '/live_tracking_details/'+self.asset_code+'/'
            tt = "<a href = '#'  onclick=\"window.open('%s','_blank','location=0,height=1200,width=900');\">%s</a>" % (selected,'Plot QR')
            return '<span>%s</span>'%(tt)
            #return '<span><a href="%s">%s</a><span>' % (selected, 'Plot QR')
    plot_qr.allow_tags = True

class Not_Scanned_Alerts(models.Model):
      asset_code = models.CharField(verbose_name="Asset-ID", max_length=32, default="", db_index=True)
      branch_code = models.CharField(verbose_name="Branch",max_length=32,default="",db_index=True)
      last_scanned = models.CharField(verbose_name="last scanned in days",max_length=32,default="",db_index=True)
      class Meta:
          verbose_name_plural ='Non-Verified Alerts for Active Assets Registration in Last 120 days'

##Snehith Loyalty
class Loyalty(models.Model):
    asset_code = models.CharField(verbose_name="Asset-ID",max_length=32, default="",db_index=True)
    sku = models.CharField(verbose_name="SKU",max_length=32,default='NA',db_index=True)
    scan_time = models.DateTimeField(verbose_name="Scan Time", default=datetime.datetime.now)
    phone_number = models.CharField(verbose_name="Phone Number",max_length=18,default="none",db_index=True)
    loyalty_enabled = models.BooleanField(verbose_name="Enabled",default=False)
    loyalty_claimed = models.BooleanField(verbose_name="Claimed",default=False)

    class Meta:
        verbose_name_plural = "Loyalty"
##Snehith Loyalty

#Used in alerts.py for tracking which assets reached in target branch
class Target_Branch_data(models.Model):
    asset_code = models.CharField(verbose_name="Asset-ID", max_length=32, default="", db_index=True)
    scan_time = models.DateTimeField(verbose_name="Scan Time", default=datetime.datetime.now)

class OTP(models.Model):
    phone_number = models.CharField(max_length=20)
    otp = models.CharField(max_length=4)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-created_at']  # Ensure records are sorted by creation time in descending order
    def save(self, *args, **kwargs):
        # Check if there are already 50 records in the database
        if OTP.objects.count() >= 50:
            # Delete the oldest record (last item in the ordered queryset)
            OTP.objects.last().delete()
        # Call the parent save method to save the new OTP
        super(OTP, self).save(*args, **kwargs)

def default_image_path():
    return os.path.join('documents', '/media/documents/signature-not-found-4.png')
 
class applessVerification(models.Model):
    asset_code =  models.CharField(verbose_name="Asset-ID", max_length=300, default="", db_index=True)
    status = models.CharField(verbose_name="Status", default="", max_length=300, db_index=True)
    geo_location = models.CharField(verbose_name="Geo-Location", max_length=64, default="")
    scan_time = models.DateTimeField(verbose_name="Scan Time", default=datetime.datetime.now())
    company_name = models.CharField(verbose_name="Deployment Name", max_length=300,default="")
    street = models.CharField(verbose_name="Address", max_length=64, default="")
    locality = models.CharField(verbose_name="Locality", max_length=128, default="")
    city = models.CharField(verbose_name="City", max_length=64, default="none")
    state = models.CharField(verbose_name="State", max_length=32, default="")
    postal_code = models.CharField(verbose_name="Postal Code", max_length=16, default="")
    country = models.CharField(verbose_name="Country", max_length=32, default="") #Snehith 08/11/23
    image = models.FileField(upload_to='appless_scan_images/',max_length=300 ,default=default_image_path)
    endPoint = models.CharField(verbose_name="End Point", max_length=32, default="")
    scan_type = models.CharField(verbose_name="Scan Type", max_length=500, default="NA")
    email_id = models.CharField(verbose_name="User", max_length=256, default="NA")
    
    class Meta:
        verbose_name_plural = 'Appless Scan Monitoring'

    def colored_status(self):
        color = None
        # print( "state " + str(self.status))
        if self.status == "Duplicate" or self.status == "Tampered":
            color = "important"
        if self.status == "Original":
            color = "success"
        if color is None:
            color = "inverse"
        return '<span class="badge badge-%s">%s</span>' % (color, self.status)

    colored_status.allow_tags = True
    colored_status.short_description = 'Status'

    def colored_asset_code(self):
        color = "forensic"
        truncate_asset_code = truncatechars(self.asset_code, 15)
        return '<span class="badge badge-%s">%s</span>' % (color,truncate_asset_code)

    colored_asset_code.allow_tags = True
    colored_asset_code.short_description = "Asset ID"
    
    def thumbnail(self):
        onerror_image = "this.src='/media/documents/signature-not-found-4.png'"
        # print("IMAGE URL +++ " + str(self.image))
        return '<div class="thumbnail-container"><img class="thumbnail" src="%s" onerror="%s"/></div>' % (self.image, onerror_image)

    thumbnail.allow_tags = True
    thumbnail.short_description = 'Image'
    
    def admin_thumbnail(self):
        return '<img src="%s" />' % (self.image.url)

    admin_thumbnail.short_description = 'Thumbnail'
    admin_thumbnail.allow_tags = True

class threatProtection(models.Model):
    threat =  models.CharField(verbose_name="Threat", max_length=300, default="", db_index=True)
    platform = models.CharField(verbose_name="Platform", default="", max_length=300, db_index=True)
    identified = models.DateTimeField(verbose_name="Identification Time", default=datetime.datetime.now())
    threat_level = models.CharField(verbose_name="Threat Level", max_length=64, default="")
    open_site = models.CharField(verbose_name="Open Site", max_length=64, default="")

    def get_absolute_url(self):
        # Define the custom URL here
        url = "https://" + self.threat
        return url # You can return any URL you want here

    def Threats(self):
        color = "forensic"
        truncate_threat = truncatechars(self.threat, 15)
        return '<span class="badge badge-%s">%s</span>' % (color,truncate_threat)

    def Levels(self):
        color = "warning"
        # truncate_threat = truncatechars(self.threat_level, 15)
        return '<span class="badge badge-%s">%s</span>' % (color,self.threat_level)

    def Site(self):
        color = "forensic"
        return '<span class="badge badge-%s"><a href="%s" target="_blank">%s</a></span>' % (color, self.get_absolute_url(), self.threat)

    Threats.allow_tags = True
    Levels.allow_tags = True
    Site.allow_tags = True
    
class allowedEmails(models.Model):
    email_id = models.CharField(verbose_name="Email Id", max_length=60, default="", db_index=True)
    
    class Meta:
        verbose_name_plural = 'Authorised Email Ids'