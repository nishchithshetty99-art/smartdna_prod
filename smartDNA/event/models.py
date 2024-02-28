from django.db import models
import datetime
from django.utils import timezone
# Create your models here.

class Registeration(models.Model):
    METHODS = (
    ('method1','METHOD 1'),
    ('method2', 'METHOD 2'),
    ('method3','METHOD 3'),
    )
   
    name = models.CharField(verbose_name = "Name", max_length = 40, blank=False)
    number = models.CharField(verbose_name = "Number", max_length = 25, blank=False, unique=True)
    company_name = models.CharField(verbose_name= "Company Name", max_length=40, blank=False)
    company_email = models.CharField(verbose_name= "Company Email", max_length=40, blank=False)
    sheet_id = models.CharField(verbose_name="Sheet ID", max_length=10 , blank=False, unique=True)
    time = models.DateTimeField(verbose_name="Date Time", default=timezone.now())
    method = models.CharField(verbose_name="Method used to duplicate", max_length=200, blank=True, default="method1", choices=METHODS)
    event_name = models.CharField(verbose_name="Event Name", max_length=30, blank=True, default="null")