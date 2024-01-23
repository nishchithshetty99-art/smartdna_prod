import os, datetime
from django.conf import settings
from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.utils import six, timezone
from django.core.validators import RegexValidator
from django.core.validators import MaxValueValidator, MinValueValidator
from django.contrib.auth.models import (BaseUserManager, AbstractUser)


from core.utils import email_password

USER_CHOICES = (
    ('Auditor', 'Auditor'),
    ('Operator', 'Operator'),
    ('Vendor', 'Vendor'),
)
#DEP_CHOICES=(
#)
#print filter(lambda x: os.path.isdir(os.path.join(os.path.dirname(os.path.realpath(__file__)).split("smartDNA")[0]+'smartDNA/', x)), os.listdir(os.path.dirname(os.path.realpath(__file__)).split("smartDNA")[0]+'smartDNA/'))


class CustomUserManager(BaseUserManager):
    def _create_user(self, username, email, password, is_staff, is_superuser, **extra_fields):
        """
        Creates and saves a User with the given username, email and password.
        """
        now = timezone.now()
        if not username:
            raise ValueError('The given username must be set')
        email = self.normalize_email(email)
        user = self.model(username=username,
                          email=email,
                          is_staff=is_staff,
                          is_active=True,
                          is_superuser=is_superuser,
                          date_joined=now,
                          **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        email_password(email, username, password)
        return user

    def create_user(self, username, email=None, password=None, **extra_fields):
        return self._create_user(username, email, password, False, False, **extra_fields)

    def create_superuser(self, username, email, password, **extra_fields):
        return self._create_user(username, email, password, True, True, **extra_fields)


class CustomUser(AbstractUser):
    objects = CustomUserManager()

    class Meta:
        verbose_name_plural = "Users"


class Logger(models.Model):
    login_time = models.DateTimeField(verbose_name="Login Time", blank=True, auto_now=True)
    user = models.CharField(verbose_name="User", max_length=32)
    city = models.CharField(verbose_name="City", max_length=32, null=True, blank=True)
    postal_code = models.CharField(
        verbose_name="Postal Code",
        max_length=32,
        null=True,
        blank=True,
    )
    country_name = models.CharField(
        verbose_name="Country",
        max_length=32,
        null=True,
        blank=True,
    )
    country_code = models.CharField(
        verbose_name="Country Code",
        max_length=32,
        null=True,
        blank=True,
    )
    ip_address = models.CharField(
        verbose_name="IP Address",
        max_length=32,
        null=True,
        blank=True,
    )

    class Meta:
        verbose_name_plural = "User Login Records"

#SNEHITH email otp
class Session_tracking(models.Model):
    session_id = models.CharField(verbose_name="Session ID", max_length=64)
    user = models.CharField(verbose_name="User",max_length=32,default="NA")
    session_email = models.CharField(verbose_name="Session Email",max_length=64)
    session_login = models.DateTimeField(verbose_name="Login TIme",auto_now_add=True)
    logged_out = models.BooleanField(default=False)

    class Meta:
        verbose_name_plural = "User Sessions"


class Deployment(models.Model):
    user = models.OneToOneField(CustomUser)
    user_type = models.CharField(verbose_name="User Type", max_length=32, choices=USER_CHOICES, default="Auditor")
    dep_name = models.CharField(verbose_name="Deployment Name", max_length=32, default="")
    dep_path = models.CharField(verbose_name="Deployment Path", max_length=32, default="")
    user_role = models.CharField(verbose_name="User Role", max_length=8, default="")

    def __str__(self):
        return "%s's profile" % self.user


def create_user_profile(sender, instance, created, **kwargs):
    if created:
        profile, created = Deployment.objects.get_or_create(user=instance)


post_save.connect(create_user_profile, sender=CustomUser)


class Configuration(models.Model):
    dep_name = models.OneToOneField(Deployment)
    dep_user = models.CharField(verbose_name="Deployment User", max_length=32)
    dep_type = models.CharField(verbose_name="Deployment Type", max_length=32)
    email_host = models.CharField(verbose_name="Email Host", max_length=128)
    email_user = models.CharField(verbose_name="Email User", max_length=64)
    email_pass = models.CharField(verbose_name="Email Pass", max_length=64)
    email_port = models.IntegerField(verbose_name="Email Port", default=465)
    cleanup_interval = models.IntegerField(verbose_name="Cleanup Interval", default=90)


class LastSyncId(models.Model):
    last_updated_id = models.IntegerField(verbose_name="last sync id", default=1)

    class Meta:
        verbose_name_plural = "last sync id"


class Reg_phoneNumber(models.Model):
    phone_regex = RegexValidator(regex=r'^\d{9,15}$', message="Phone number must be entered in the format: '+999999999'. Up to 15 digits allowed.")
    PhoneNumber = models.CharField(validators=[phone_regex], max_length=20, blank=True)  # validators should be a list

    class Meta:
        verbose_name_plural = "Phone Number"


class Location(models.Model):
    geo_location = models.CharField(verbose_name="Geo-Location", max_length=64, default="", db_index= True)
    location_name = models.CharField(verbose_name="Branch Name", max_length=64, default="", db_index= True)

    class Meta:
        verbose_name_plural = "Branch Locations"

class ntl_iqr(models.Model):
    qr_value = models.CharField(verbose_name="Encrypted Value", max_length=300,default="",db_index=True)
    sequence_number = models.IntegerField(verbose_name="Sequence Number",default=0)
    reel_id = models.CharField(verbose_name="Reel ID", max_length=20, default ="")

    class Meta:
        unique_together = ('qr_value',)

class ntl_domestic(models.Model):
    qr_value = models.CharField(verbose_name="Encrypted Value", max_length=300,default="",db_index=True)
    sequence_number = models.IntegerField(verbose_name="Sequence Number",default=0)
    reel_id = models.CharField(verbose_name="Reel ID", max_length=20, default ="")

    class Meta:
        unique_together = ('qr_value',)

class ntl_transition(models.Model):
    qr_value = models.CharField(verbose_name="Encrypted Value", max_length=300,default="",db_index=True)
    sequence_number = models.IntegerField(verbose_name="Sequence Number",default=0)
    reel_id = models.CharField(verbose_name="Reel ID", max_length=20, default ="")

    class Meta:
        unique_together = ('qr_value',)


#SNEHITH EMAIL OTP
class User_Action_Table(models.Model):
    session_id = models.CharField(verbose_name="Session ID",max_length=40,default="",blank=True)
    user_name = models.CharField(verbose_name="User",max_length=32)
    email_id = models.CharField(verbose_name="Email ID",max_length=64,blank=True)
    action_time = models.DateTimeField(verbose_name="Modified On",auto_now=True)
    action = models.CharField(verbose_name="Action",max_length=60)
    model_name = models.CharField(verbose_name="Table",max_length=28,default="")

    class Meta:
        verbose_name_plural = "User Actions"
