from django.db import models
import datetime
#import openpyxl
#from openpyxl import load_workbook
import xlrd
from core.utils import STATUS_CHOICES,ANOM_REASON
from smartdna.models import Registration
# Create your models here.
class UserAudit(models.Model):
    session = models.CharField(verbose_name="Mobile Number", max_length=20, null=False)
    operator = models.CharField(verbose_name="Operator", max_length=30, default="", db_index=True)
    req_time = models.DateTimeField(verbose_name="Register Time", default=datetime.datetime.now)
    act_str = models.CharField(verbose_name="Action String", max_length=300, null=True, blank=True, default="")
    excel_name = models.CharField(verbose_name="Excel Name", max_length=300, null=True, blank=True, default="")
    status=models.CharField(verbose_name="status",choices=STATUS_CHOICES, max_length=300,null=True, blank=True, default="")
    #download = models.FileField(upload_to='/home/ubuntu/smartdna-test/smartDNA/media/interlink_excels/excel_name',max_length=300)
    geo_location = models.CharField(verbose_name="Geo-Location", max_length=64, default="")

    def __unicode__(self):
        return self.title

    def release(self, *args, **kwargs):
        from core.views import del_var
        global del_var
        print("path",*args)
        if del_var:
            workbook = xlrd.open_workbook(*args)
            sheet = workbook.sheet_by_index(0)
            for i in range(sheet.nrows):
                value = sheet.cell_value(i, 0)
                print("val",value)
                asset_code = value
                print(asset_code)
                relcnt = 0
                regcnt = 0
                relcnt = Registration.objects.filter(asset_code__exact=asset_code, status=10).count()
                regcnt = Registration.objects.filter(asset_code__exact=asset_code, status=1).count()
                if (relcnt > 0):
                    v = Registration.objects.filter(asset_code__exact=asset_code, status=10)
                    for x in v:
                        x.save()
                if (regcnt > 0):
                    v = Registration.objects.filter(asset_code__exact=asset_code, status=1)
                    if (relcnt > 0):
                        v.delete()
                if (relcnt == 0):
                    v = Registration.objects.filter(asset_code__exact=asset_code, status=1)
                    for x in v:
                        x.status = 10
                        x.save()
            else:
                print("Cannot delete : SYNCING IN PROGRESS")

    def colored_status(self):
        color = None
        if self.status == "Registered":
            color = "success"
        elif self.status == "Released" :
            color = "inverse"
        if self.status == "Anamoly" :
            color = "warning"
        if self.status == "NA":
            color = "info"
        return '<span class="badge badge-%s">%s</span>' % (color, (self.status) )
    colored_status.allow_tags = True
    colored_status.short_description = 'Status'
