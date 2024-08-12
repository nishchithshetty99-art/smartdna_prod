from django.contrib.auth import authenticate
from django.shortcuts import render_to_response, HttpResponse, HttpResponseRedirect
from django.template.context import RequestContext
from django.views.decorators.csrf import csrf_exempt
#from django.views.decorators.csrf import requires_csrf_token
from core.forms import UploadRegNumsForm, AnomalyForm, LoginForm, CheckForm, TrackTraceCheckForm, FetchForm, ScanAnalysisForm, DateRangeForm, BatchReportForm, SettingsForm, UpdateProductDetailsForm,qrRegForm,UpdateTargetBranchForm,UpdateInterlinkQrForm,UpdatePhonenumberForm
from core.models import Deployment, LastSyncId, Reg_phoneNumber, Location
from django.conf import settings
from django.db.models import Count
from django.db import transaction
from django.db.models import Q
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from core.model_utils import identify_noise, tamp_state
from core.utils import queryset_to_mediabook, export_media, export_media2, post_data_2sv, compress_image, getStatusCode, getAddress, sendSMS
from core.alerts import scan_alert
from os.path import basename
from django.core import serializers
from geopy.geocoders import Nominatim
from smartdna.models import chartData
#from geoip import geolite2
import os
import datetime
import json
import copy
import time
import requests
import xlrd
#from apscheduler.scheduler import Scheduler
import logging
import calendar
import re

from django.utils.http import urlquote

from django.shortcuts import render
from django.apps import apps
from django.contrib.auth.signals import user_logged_in,user_logged_out #SNEHITH OTP LOGIN
import random
import boto3
import hashlib
from django.conf import settings
import random
import string
from PIL import Image
from captcha.image import ImageCaptcha
from django.http import HttpResponse
import io
import base64
from django.http import JsonResponse

import sys,os

# Get an instance of a logger
logger = logging.getLogger(__name__)

#Snehith -> Initalise these so that it can bew used anywhere
dep = ''
dep_path = ''
dep_name = ''
## snehitht --

RegPhoneNo = False
del_var = True
PROJECT_PATH = os.path.dirname(os.path.realpath(__file__)).split("smartDNA")[0]
DEP_LIST_PATH = PROJECT_PATH + 'smartDNA/static/dep_list.json'

testing_var = False
from django.conf import settings
OTP_ENABLED = False
MAP_API = settings.MAP_API
MOBILE_OTP_ENABLED = settings.MOBILE_OTP_LOGIN
EMAIL_OTP_ENABLED = settings.EMAIL_OTP_LOGIN
ENABLE_GENERATION = settings.ALLOW_GENERATION

if MOBILE_OTP_ENABLED or EMAIL_OTP_ENABLED:
    OTP_ENABLED = True

error_codes = [
    "Success",
    "Data validation failed",
    "Invalid request",
    "Invalid phone number",
    "Wrong company/organization",
    "Access denied",
    "Unauthorised access",
    "Success-P1",
    "Success-P2",
    "Success-P3",
    "Success-P4",
    "Success-P5",
    "Success-P7",
    "Success-P8",
    "Success-P9",
    "Success-P10",
    "Anomaly",
    "wrongDispatch",
    "alreadyDispatch",
    "wrongReverse",
    "wrongLevel",
    "none"
]

##SNEHITH OTP LOGIN CODE BELOW
#CONTEXT PROCESSOR used in login.html

def mobileotpEnabled(request):
    if MOBILE_OTP_ENABLED:
       OTP_ENABLED = True
    return{'m_otp_enabled':MOBILE_OTP_ENABLED}

def emailotpEnabled(request):
    if EMAIL_OTP_ENABLED:
       OTP_ENABLED = True
    return{'e_otp_enabled':EMAIL_OTP_ENABLED}


##USER LOGGED INTO THE PROTAL
def portal_login(sender,user,request,**kwargs):
    from core.trackware import get_ip
    from django.conf import settings
    print("OTP  --" , OTP_ENABLED)
    if OTP_ENABLED:
        try:
            username = request.user
            addSession(request)
        except Exception as e:
            print ("Error :",e)

#Connecting Login Signal
user_logged_in.connect(portal_login)


##User logged out of the portal
def portal_logout(sender,user,request,**kwargs):
    from core.models import Session_tracking
    if OTP_ENABLED:
        try:
            current_session = Session_tracking.objects.get(session_id=request.session._session_key)
            current_session.logged_out = True
            current_session.save()
            del request.session["email"]
            del request.session["value"]
        except Exception as e:
            print (e)

#Connecting Logout Signal
user_logged_out.connect(portal_logout)
##OTP CODE END


#This API is used by mobile client to login into application
@csrf_exempt
def login(request):
    error_code = 0
    global error_codes
    if request.method == "POST":
        form = LoginForm(request.POST)  # A form bound to the POST data
        if form.is_valid():  # All validation rules pass
            usrname = form.cleaned_data['username']
            passwd = form.cleaned_data['password']
            print(usrname)
            print(passwd)
            user = authenticate(username=usrname, password=passwd)
            dep = Deployment.objects.filter(user=user)
            print("herer")
            if user is not None:
                user_type = dep[0].user_type
                if user.is_superuser:
                    data = "auditor"
                elif user_type == "Operator":
                    data = "operator"
                elif user_type == "Vendor":
                    data = "vendor"
                else:
                    data = "auditor"
            else:
                error_code = 6
        else:
            error_code = 1
    else:
        error_code = 2

    if (error_code):
        return render(request,'raw.html', {'data': error_codes[error_code],})
    else:
        return render(request,'raw.html', {'data': data,})

@csrf_exempt
def json_register(request):
    global error_codes
    error_code = 0
    live_track_res = False
    live_track_asset = []
    print("json_register")
    data = ""
    model_name = 'Verification'
    if request.method == "POST":
        if (request.META['HTTP_USER_AGENT'] != 'LinkSmart/1.0' and testing_var == False):
            return render(request,'raw.html', {'data': error_codes[5],})

        username = request.POST['username']
        password = request.POST['password']
        auth_code = request.POST['scan_auth']
        if RegPhoneNo == True:
            auth_code = int(auth_code)
            ac1 = Reg_phoneNumber.objects.values_list('PhoneNumber', flat=True)
            ac = list(map(int, ac1))
            for number in ac:
                if auth_code != number:
                    return render_to_response('raw.html', {
                        'data': error_codes[3],
                    })
        scanner_mode = request.POST['scanner_mode']
        json_file = request.FILES['json_file']
        user = authenticate(username=username, password=password)
        if user is not None:
            inconsistent = False
            alreadyReg = False
            dep = Deployment.objects.filter(user=user)
            dep_path = dep[0].dep_path
            dep_name = dep[0].dep_name
            #from django.db.models.loading import get_model
            from django.apps import apps
            #json_data = json.load(json_file) # old 
            buf = json_file.read()  # remove if not wokring
            json_data = json.loads(buf.decode('utf-8') )  #remove if not working
            json_data_copy = copy.deepcopy(json_data)
            geo_location = json_data[0]['location']
            location = "not found"
            location = getAddress(geo_location,dep_name)
            Verification = apps.get_model(dep_path, "Verification")
            Registration = apps.get_model(dep_path, "Registration")
            is_dispatch_mode = False
            bulk_upload_error = False
            data_skip_error = False
            inconsistent = False
            reg_lock = False
            while True:
                obj_list_ver = []
                obj_list_reg = []
                obj_list_anom = []
                set_dispatch_id = set()
                set_city = set()
                print(bulk_upload_error, "bulk upload")
                if bulk_upload_error == True:
                    print("Bulk Upload Error")
                    json_array = json_data_copy
                else:
                    json_array = json_data
                for records in json_array:
                    print("json register")
                    loyalty_scan_check = False
                    print(str(records['time_millis']))
                    try:
                        time_millis = str(records['time_millis'])
                        if (time_millis == "" or time_millis == None or time_millis == "None" ):
                            scan_time = str(datetime.datetime.fromtimestamp(float(time_millis) / 1e3).strftime('%Y-%m-%d %H:%M:%S'))
                        else:
                            timestamp_milliseconds = round(time.time() * 1000) 
                            timestamp_seconds = timestamp_milliseconds / 1000 
                            scan_time = str(datetime.datetime.utcfromtimestamp(timestamp_seconds).strftime('%Y-%m-%d %H:%M:%S'))
                    except:
                        print ("Time Exception!!!!!")
                        timestamp_milliseconds = round(time.time() * 1000) 
                        timestamp_seconds = timestamp_milliseconds / 1000 
                        scan_time = str(datetime.datetime.utcfromtimestamp(timestamp_seconds).strftime('%Y-%m-%d %H:%M:%S'))
                    asset_code = records['asset_code']
                    operator = records['operator']
                    bit_mask = records['bit_mask']
                    status = records['status']
                    productDetails = ""
                    # Snehith's code start
                    try:
                      from smartdna.models import LiveTracking,Registration,Verification
                      reg_object_cnt = Registration.objects.filter(asset_code = asset_code , status=1).count()
                      release_count = Registration.objects.filter(asset_code=asset_code,status=10).count()
                      livetrack_data_cnt = LiveTracking.objects.filter(asset_code=asset_code).count()
                      if livetrack_data_cnt > 0 and  Verification.objects.filter(asset_code=asset_code).count() > 0 and reg_object_cnt==0 :
                         LiveTracking.objects.filter(asset_code=asset_code).all().delete()
                         #Verification.objects.filter(asset_code=asset_code).all().delete()
                         print ("Data deleted from Live Tracking Details Successfully!")
                      else:
                         print ("No Data in Live Tracking Details for the asset_code to delete OR QR CODE already registered ")
                    except:
                      print ("New Registration ")
                    # Snehith's code end

                    if 'productDetails' in records:
                        productDetails = records['productDetails']
                    nfc_id = ""
                    if 'nfc_id' in records:
                        nfc_id = records['nfc_id']
                    nfc_data = ""
                    if 'nfc_data' in records:
                        nfc_data = records['nfc_data']
                    copy_proof = ""
                    if 'copy_proof' in records:
                        copy_proof = records['copy_proof']
                    j1 = "0.0"
                    j2 = "0.0"
                    j3 = "0.0"
                    if 'j1' and 'j2' and 'j3' in records:
                        j1 = records['j1']
                        j2 = records['j2']
                        j3 = records['j3']
                    if '|' in productDetails:
                        if status == 'Registered':
                            product_details, comments = productDetails.split('|')
                            dep = Deployment.objects.filter(user=user)
                            user_role = dep[0].user_role
                            dispatch_id = user_role + '+'
                        else:
                            dispatch_mode, comments = productDetails.split('|')
                            if dispatch_mode == 'NA':
                              dispatch_id = "NA"
                              product_details = "NA"
                              is_dispatch_mode = False
                            else:
                              is_dispatch_mode = True
                              dep_path = dep[0].dep_path
                              Registration = apps.get_model(dep_path, 'Registration')
                              try:
                                v = Registration.objects.get(asset_code__exact=asset_code, status=1)
                                product_details = v.product_details
                              except:
                                product_details = "NA"
                              user_role = dep[0].user_role
                              dispatch_mode, comments = productDetails.split('|')
                              if dispatch_mode == 'r':
                                 dispatch_id = user_role + '+'
                              elif dispatch_mode == 'Rr':
                                 dispatch_id = 'R' + user_role + '+'
                              elif dispatch_mode == 'd':
                                 dispatch_id = user_role + '-'
                              elif dispatch_mode == 'Rd':
                                 dispatch_id = 'R' + user_role + '-'
                    else:
                        dispatch_id = 'NA'
                        product_details = 'NA'
                        comments = productDetails
                        is_dispatch_mode = False
                    company_name = records['company_name']
                    img_link = "/media/documents/signature-not-found-4.png"
                    bm = []

                    try:
                        bm = bit_mask.split('|')
                    except:
                        print("bit mask parsing error")

                    if len(bm) > 7 and bm[5] == 'true':
                        temp_asset_code = ''
                        if len(asset_code)> 30:
                            temp_asset_code = asset_code[0:15]+asset_code[-15:]
                        else:
                            temp_asset_code = asset_code
                        img_link = '/media/documents/' + temp_asset_code + "_" + operator + "_" + time_millis + ".jpg"
                        #img_link = '/media/documents/'  +temp_asset_code + "_" + operator + "_" + time_millis+ ".gif"
                    credential = records['credential']
                    status_code = getStatusCode(status)
                    if status_code != 1:#Taking comments from the Registration Table
                      try:
                        Reg_asset = Registration.objects.filter(asset_code__exact=asset_code,status=1).order_by("-id")[0]
                        comments = Reg_asset.comments
                      except:
                        print("Nothing")

                    if status_code == 2:
                        try:
                            Registration = apps.get_model(dep_path, 'Registration')
                            r = Registration.objects.filter(asset_code__exact=asset_code, status=1)[0]
                            if (abs(float(records['h2']) - float(r.h2)) >= 4.0 or abs(float(records['h3']) - float(r.h3)) >= 5.0):
                                status_code = 15
                        except:
                            status_code = 2
                    records['child_of'] = 'NA'
                    records['scan_time'] = scan_time
                    records['status'] = status_code
                    records['geo_location'] = geo_location
                    records['street'] = location['street']
                    records['locality'] = location['locality']
                    
                    if(location['city']=="none"):
                        if(location['locality']=="none"):
                            records['city'] =str(location['state'])
                        else:
                            x=location['locality']
                            t=x.split(",")
                            records['city'] =str(t[-1])
                    else:
                        records['city'] = str(location['city'])

                    records['state'] = location['state']
                    records['country'] = location['country']
                    records['postal_code'] = location['postal_code']
                    records['auth_code'] = auth_code
                    records['product_details'] = product_details
                    records['dispatch_id'] = dispatch_id
                    records['image'] = img_link
                    records['copy_proof'] = copy_proof
                    records['j1'] = j1
                    records['j2'] = j2
                    records['j3'] = j3
                    records['comments'] = comments
                    if 'nfc_id' in records:
                        del records['nfc_id']
                    if 'nfc_data' in records:
                        del records['nfc_data']
                    if 'location' in records:
                        del records['location']
                    if 'time_millis' in records:
                        del records['time_millis']
                    if 'username' in records:
                        del records['username']
                    if 'password' in records:
                        del records['password']
                    if 'productDetails' in records:
                        del records['productDetails']
                    set_city.add(records['city'])
                    set_dispatch_id.add(records['dispatch_id'])
                    remote_add = request.META['REMOTE_ADDR']
                    #match = geolite2.lookup(remote_add)
                    match = "NZ"
                    print(match)
                   # if match is not None:
                   #     client_timezone = match.timezone
                   #     import pytz
                   #     tz = pytz.timezone(client_timezone)
                   #     client_time_now = datetime.datetime.now(tz).replace(tzinfo=None)
                   #     print(client_time_now)
                   #     client_scan_time = datetime.datetime.fromtimestamp(float(time_millis) / 1e3)
                   #     if client_scan_time > client_time_now:
                   #         elapsedTime = client_scan_time - client_time_now
                   #     else:
                   #         elapsedTime = client_time_now - client_scan_time
                   #     diff_time = divmod(elapsedTime.total_seconds(), 60)
                   #     diff_minutes = diff_time[0]
                   #     if diff_minutes >= 120:
                   #         records['orr_credential'] = 2000
                   #     print(diff_minutes)
                   # else:
                   #     pass

                    from smartdna.models import Registration, NFC, Verification, Distinct_City, Distinct_DispatchId
                    try:

                        with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
                            data1 = json.load(f)
                            s = data1["registration_lock"]
                        if status_code == 1 and s == "True":
                            error_code = 9
                            reg_lock = True
                            records['anom_reason']=6
                            records['comments'] = "Anomaly Reason : Registration Table Lock"
                            AnomalyRegistrations = apps.get_model(dep_path, 'AnomalyRegistrations')
                            v = AnomalyRegistrations(**records)
                            obj_list_anom.append(v)
                            continue
                        regCount = 0

                        dep = Deployment.objects.filter(user=user)
                        company_dep_name = dep[0].dep_name
                        if company_dep_name != company_name:
                            error_code = 4
                            records['anom_reason']=7
                            records['comments'] = "Anomaly Reason : Incorrect Company Name"
                            AnomalyRegistrations = apps.get_model(dep_path, 'AnomalyRegistrations')
                            v = AnomalyRegistrations(**records)
                            obj_list_anom.append(v)
                            inconsistent = True
                            continue

                        if status_code == 1 and bulk_upload_error == True:
                            regCount = Registration.objects.filter(asset_code=asset_code, status=1).count()

                        #Dual Registration in case of loyalty scan

                        if credential == "External" and status_code == 1:
                            print("Exterrnal")
                            #from django.db.models.loading import get_model
                            Registration = apps.get_model(dep_path, 'Registration')
                            Verification = apps.get_model(dep_path, 'Verification')
                            
                            #New Dep_list code below
                            from core.utils import read_dep_list
                            dep_list = read_dep_list()
                            
                            #dep_list = get_dep_list()
                            #dep = Deployment.objects.filter(user=user)
                            #dep_name = dep[0].dep_name
                            '''
                            if Loyalty_scan == "true":
                                print("Loyalty scan True")
                                ext_count = Registration.objects.filter(asset_code__exact=asset_code, credential="External", status=1).count()
                                int_count = Registration.objects.filter(asset_code__exact=asset_code, credential="Internal", status=1).count()
                                print(ext_count)
                                if ext_count == 0 and int_count > 0:
                                    ext_count = 0
                                    r = Registration.objects.filter(asset_code__exact=records['asset_code'], credential="Internal", status=1)
                                    r.delete()
                                    loyalty_scan_check = True
                                if ext_count > 0:
                                    error_code = 7
                                    data_entry = False
                                    records['anom_reason']=5
                                    AnomalyRegistrations = apps.get_model(dep_path, 'AnomalyRegistrations')
                                    v = AnomalyRegistrations(**records)
                                    obj_list_anom.append(v)
                                elif int_count == 0:
                                    error_code = 14
                                    data_entry = False
                                    AnomalyRegistrations = apps.get_model(dep_path, 'AnomalyRegistrations')
                                    v = AnomalyRegistrations(**records)
                                    obj_list_anom.append(v)
                                else:
                                    error_code = 0
                                    data_entry = False
                                    '''
                        elif credential == "Internal" and status_code == 1:
                            print("Internal Again")
                            data_entry = False
                            error_code = 10
                            data_skip_error = True
                            AnomalyRegistrations = apps.get_model(dep_path, 'AnomalyRegistrations')
                            v = AnomalyRegistrations(**records)
                            obj_list_anom.append(v)

                        if status_code == 1 and regCount > 0 and bulk_upload_error == True and loyalty_scan_check == False:
                            alreadyReg = True
                            data_skip_error = True
                            records['anom_reason']=2
                            AnomalyRegistrations = apps.get_model(dep_path, 'AnomalyRegistrations')
                            v = AnomalyRegistrations(**records)
                            obj_list_anom.append(v)
                            print("already registrered asset")

                        #When asset is not already registered in database but fafiled to upload because there is duplicate registeration data in bulk json file which resulted in rollback of the bulk commit
                        elif status_code == 1 and bulk_upload_error == True and len(obj_list_reg) > 0:
                            double_reg_attempt = False  # double registration while in offline mode
                            data_skip_error = True
                            for t in obj_list_reg:
                                if records['asset_code'] == t.asset_code:
                                    double_reg_attempt = True
                                    print("Double Registration attempt in offine mode")
                                    records['anom_reason']=3
                                    AnomalyRegistrations = apps.get_model(dep_path, 'AnomalyRegistrations')
                                    v = AnomalyRegistrations(**records)
                                    obj_list_anom.append(v)
                            if not double_reg_attempt:
                                Verification = apps.get_model(dep_path, "Registration")
                                v = Verification(**records)
                                obj_list_reg.append(v)
                        else:
                            if status_code == 1:
                                print("appending registration data")
                                Registration = apps.get_model(dep_path, "Registration")
                                v = Registration(**records)
                                obj_list_reg.append(v)
                                print("--------------------------> NFC DATA " + str(nfc_data) + " NFC ID " + nfc_id)
                                if nfc_id == 'NA' and nfc_data == 'NA':
                                    print("No Nfc Data")
                                else:
                                    try:
                                        NFC = apps.get_model(dep_path, "NFC")
                                        #Snehith NFC Update 06/09/2023
                                        oldNfcRecords = NFC.objects.filter(asset_code=asset_code)
                                        oldNfcRecords.delete()
                                        #Snehith NFC Update 06/09/2023
                                        print("NFC TIME ---------- " + str(scan_time))
                                        NFC(asset_code=asset_code, nfc_id=nfc_id, nfc_data=nfc_data, status=status_code, scan_time=scan_time).save()
                                    except:
                                        print("Duplicate nfc data")
                            elif bulk_upload_error == False:
                                #New Dep_list code below
                                from core.utils import read_dep_list
                                dep_list = read_dep_list()

                                ###Snehith 28/04
                                #dep_list = get_dep_list()
                                #dep = Deployment.objects.filter(user=user)
                                #dep_name = dep[0].dep_name
                                #dep_list = dep_list[dep_name]
                                # appending verification record data to obj_list_ver
                                Verification = apps.get_model(dep_path, "Verification")
                                v = Verification(**records)
                                t_id = 0
                                if is_dispatch_mode == True:
                                    try:
                                        vcnt = Verification.objects.filter(asset_code=asset_code, status=2, dispatch_id=dispatch_id).count() 
                                        #checking if asset has been received or dispatched at the particular supply chain level
                                    except:
                                        vcnt = 0
                                    is_dispatch_mode = False  # reset is_dispatch_mode
                                    
                                    if vcnt > 0 and status_code == 2:
                                        print("Wrong Dispatch id for the product: Please recheck the consignment mode")
                                    else:
                                        v.save()
                                        t_id = v.id
                                else:
                                    #snehith 28/04
                                    try:
                                        Loyalty_dep = dep_list["loyalty_scan"]
                                        
                                        live_track_enabled = dep_list['default_value']["live_tracking"]
                                        if live_track_enabled == 'true' and v.status==2 and Loyalty_dep =='false':#check if the livetrack has been enabled in the deplist
                                            from core.utils import check_target_branch
                                            live_track_res = check_target_branch(asset_code,v.geo_location)# In cour.utils - check if the asset has reached target branch
                                            if live_track_res:
                                                live_track_asset.append(asset_code)#Append it to the live track asset list
                                            print("Check Target Brnach Called ", live_track_res)
                                    except Exception as e:
                                        print("******************",e)
                                    # 28/04
                                    ##############LOYALTY
                                    if Loyalty_dep == 'true' and v.status == 2:#Check if Loyalty is enabled in the deplist and if the status is verified
                                        try:
                                            from core.utils import decryption
                                            from smartdna.models import Loyalty
                                            encrypted_qr = ''
                                            auth_qr = asset_code[:3]
                                            
                                            if auth_qr == "ENC": #check if the qr_code scanned is Authentication QR code
                                                encrypted_qr = asset_code[4:]
                                                loyalty_qr = decryption(encrypted_qr,auth_code)#Decryption code in core/utils.py - Decrypt the QR_code and add it in the loyalty table
                                            else:#If not Authentication QR
                                                try:
                                                    loyalty_claimed_asset = Loyalty.objects.filter(asset_code=asset_code).latest("id")
                                                    print("LLLLLLLL",loyalty_claimed_asset.loyalty_claimed)
                                                    if not loyalty_claimed_asset.loyalty_claimed:
                                                        loyalty_enabled_asset = Loyalty.objects.filter(asset_code=asset_code,loyalty_enabled=True,phone_number=auth_code).latest("id")#Get the latest scan of asset
                                                        phone_number = loyalty_enabled_asset.phone_number
                                                        time_diff_check = datetime.datetime.now() - loyalty_enabled_asset.scan_time
                                                        time_diff_mins = divmod(time_diff_check.total_seconds(),60)[0]
                                                        if time_diff_mins < 30.0 and auth_code == phone_number: #check the time limit and phone number before giving loyalty
                                                          sku_code = asset_code[0:4]# Assumption first 4 chars are the SKU
                                                          Loyalty.objects.create(asset_code=asset_code,sku=sku_code,phone_number=auth_code,loyalty_enabled=True,loyalty_claimed=True)
                                                          print("Loyalty claimed sucessfully!")#Above line sets the loyalty has been claimed
                                                        else:
                                                          print("Lotalty timeout|Different Location or phone_number")#Print for Loyalty timeout or different phone number
                                                except Exception as e:
                                                    print("******************E",e)
                                        except Exception as e:
                                            print("**************************e",e)
                                    ## Snehith 28/04 Live Track    
                                    print ("Verification Status Change")
                                    if(v.status == 2):
                                      try:
                                        va_count = Verification.objects.filter(asset_code=asset_code,status=17).count()
                                        if va_count > 0:
                                          for n in Verification.objects.filter(asset_code=asset_code,status=17):
                                            n.status = 19
                                            n.save()
                                      except:
                                        print ("No Appless Verification Data")
                                      obj_list_ver.append(v)
                                    else:
                                      obj_list_ver.append(v)
                                    print ("Appended")

                                try:
                                    NFC = apps.get_model(dep_path, "NFC")
                                    NFC(asset_code=asset_code, nfc_id=nfc_id, nfc_data=nfc_data, status=status_code, scan_time=scan_time).save()
                                except:
                                    print("Duplicate nfc data")
                    except Exception as e:
                        inconsistent = True
                        print("inconsistent data",e)
                #Snehith Parent-Child Diff 
                try:
                    registration = apps.get_model(dep_path,"Registration")
                    child_assets = registration.objects.filter(child_of=asset_code)
                    for child in child_assets:
                        child.dispatch_id=dispatch_id
                        child.save()
                except Exception as e:
                    print("Child error " , e)
                    print ("No Child for the asset")
                #Snehith Diff End 
                try:
                    print("Bulk create running..")
                    if len(obj_list_ver) > 0 and bulk_upload_error == False:
                        print("bulk create for Verification")
                        Verification = apps.get_model(dep_path, "Verification")
                        Verification.objects.bulk_create(obj_list_ver, batch_size=10000)
                        error_code = 0
                        print("SUCCESFULLY UPLOADED VERIFICATION DATA")
                    if len(obj_list_reg) > 0:
                        print("bulk creaate for Registration")
                        print(obj_list_reg)
                        Registration = apps.get_model(dep_path, "Registration")
                        Registration.objects.bulk_create(obj_list_reg, batch_size=10000) 
                        error_code = 0
                        print("SUCCESFULLY UPLOADED REGISTRATION DATA")
                    if len(obj_list_anom) > 0:
                        print("bulk creaate for Anomaly Registration")
                        print(obj_list_anom)
                        AnomalyRegistrations = apps.get_model(dep_path, "AnomalyRegistrations")
                        AnomalyRegistrations.objects.bulk_create(obj_list_anom, batch_size=10000)
                        error_code = 0
                        with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
                            print("open file")
                            data1 = json.load(f)
                            l = data1["anomaly"]
                        if data1["anomaly"] == "False":
                            data1["anomaly"] = "True"
                            with open(PROJECT_PATH + 'smartDNA/static/json/settings.json', 'w', 777) as j:
                                j.write(json.dumps(data1))
                        print("SUCCESFULLY UPLOADED ANOMALY REGISTRATION DATA")

                    #Saving unique city and dispatch id in the respective table

                    if len(set_city) > 0:
                        from smartdna.models import Distinct_City
                        for a in set_city:
                            citycnt = Distinct_City.objects.filter(city__exact=a).count()
                            if citycnt == 0:
                                Distinct_City(city=a).save()
                            else:
                                print(" city already exist in filter")
                    if len(set_dispatch_id) > 0:
                        from smartdna.models import Distinct_DispatchId
                        for a in set_dispatch_id:
                            dispatchcnt = Distinct_DispatchId.objects.filter(dispatch_id__exact=a).count()
                            if dispatchcnt == 0:
                                Distinct_DispatchId(dispatch_id=a).save()
                            else:
                                print(" disptach id already exist in filter")
                    if inconsistent:
                        error_code = 8
                    elif data_skip_error:
                        error_code = 7
                    elif reg_lock:
                        error_code = 9
                    else:
                        error_code = 0
                    print(error_code)
                    break
                except Exception as e:
                    bulk_upload_error = True
                    print("ERRORR ",e)
        else:
            error_code = 6
    else:
        error_code = 2
    ##SNEHITH live_track    
    if live_track_res:
        live_assets = ""
        live_assets = "|".join(live_track_asset)
        res_data = error_codes[error_code] + "|" + live_assets
    else:
        res_data = error_codes[error_code]
    ##SNehith live track    
    return render(request,'raw.html', {'data': res_data,})

@csrf_exempt
def fetch_track_trace(request):
    data = ""
    global error_codes
    error_code = 0
    print("fetch_track_trace***")
    if request.method == "POST":
        form = FetchForm(request.POST)  # A form bound to the POST data
        if form.is_valid():  # All validation rules pass
            print(request.POST)
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            asset_code = form.cleaned_data['asset_code']
            company_name = form.cleaned_data['company_name']
            dispatch_mode = form.cleaned_data['dispatch_mode']
            print(asset_code)
            user = authenticate(username=username, password=password)
            if user is not None:
                dep = Deployment.objects.filter(user=user)
                dep_path = dep[0].dep_path
                user_role = dep[0].user_role
                #Check whether asset code is under anomaly condition or
                #from django.utils.importlib import import_module
                from importlib import import_module
                Anomaly = import_module(dep_path + '.Anomaly')
                #from django.db.models.loading import get_model
                from django.apps import apps
                Verification = apps.get_model(dep_path, 'Verification')
                Registration = apps.get_model(dep_path, 'Registration')
                v = 0
                w = 0
                z = 0
                u = 0
                print(dispatch_mode)
                print("fetch_track_trace")
                if 'NA' not in dispatch_mode:
                    if dispatch_mode in ['r', 'd']:
                        if dispatch_mode == 'r':
                            dispatch_id = user_role + '+'
                        elif dispatch_mode == 'd':
                            dispatch_id = user_role + '-'
                        try:
                            parent = Registration.objects.filter(asset_code=asset_code, status=1).values("child_of")[0]
                            parent_asset_code = parent['child_of']
                            x = Verification.objects.filter(asset_code=asset_code, status=2, dispatch_id__in=[user_role + "+",
                                                                                                              user_role + "-"]).count()
                            y = Verification.objects.filter(asset_code=asset_code, status=2, dispatch_id="R" + user_role + "-").count()
                            if x == 0 and parent_asset_code != "NA":
                                x = Verification.objects.filter(asset_code=parent_asset_code,
                                                                status=2,
                                                                dispatch_id__in=[user_role + "+", user_role + "-"]).count()
                            if x == 0 and dispatch_mode == 'd':
                                v = 1
                            if x == 0 and dispatch_mode == 'r':
                                try:
                                    x = Verification.objects.filter(asset_code=asset_code,
                                                                    status=2).exclude(dispatch_id="NA").values("dispatch_id").order_by("-id")[0]
                                    if '-' not in x['dispatch_id'] and user_role != "M":
                                        u = 1
                                    elif '-' in x['dispatch_id'] and 'R' in x['dispatch_id']:
                                        u = 1
                                except:
                                    if user_role != "M":
                                        u = 1
                            elif x == 1 and dispatch_mode == 'r':
                                w = 1
                            elif x == 2:
                                w = 1
                            elif x == 1 and dispatch_mode == 'd' and y == 1:
                                z = 1
                        except:
                            print(" empty set")
                    elif dispatch_mode in ['Rr', 'Rd']:
                        if dispatch_mode == 'Rr':
                            user_role_rev = 'R' + user_role
                            dispatch_id = user_role_rev + '+'
                        elif dispatch_mode == 'Rd':
                            user_role_rev = 'R' + user_role
                            dispatch_id = user_role_rev + '-'
                        try:
                            x = Verification.objects.filter(asset_code=asset_code,
                                                            status=2,
                                                            dispatch_id__in=[user_role_rev + "+", user_role_rev + "-"]).values_list('dispatch_id',
                                                                                                                                    flat=True)
                            y = Verification.objects.filter(asset_code=asset_code, status=2, dispatch_id__in=[user_role + "+",
                                                                                                              user_role + "-"]).count()
                            if dispatch_mode in ['Rd', 'Rr'] and y == 0:
                                v = 1
                            elif dispatch_mode == 'Rr' and y == 1:
                                z = 1
                            elif dispatch_mode == 'Rd' and y == 2 and x.count() == 0:
                                z = 1
                            elif x.count() == 0 and dispatch_mode == 'Rr':
                                try:
                                    x = Verification.objects.filter(asset_code=asset_code,
                                                                    status=2).exclude(dispatch_id="NA").values("dispatch_id").order_by("-id")[0]
                                    if '-' not in x['dispatch_id']:
                                        u = 1
                                    elif '-' in x['dispatch_id'] and 'R' not in x['dispatch_id']:
                                        u = 1
                                except:
                                    pass
                            elif dispatch_mode == 'Rr' and dispatch_id in x:
                                w = 1
                            elif dispatch_mode == 'Rd' and dispatch_id in x:
                                w = 1
                            elif x.count() == 2:
                                w = 1
                            elif dispatch_mode == 'Rr' and y == 1 and user_role_rev + '-' in x:
                                z = 1
                        except:
                            print(" empty set")

                if Anomaly.isAnomaly(asset_code):
                    error_code = 16
                    print("anomaly", asset_code)
                elif v > 0:
                    error_code = 17
                elif w > 0:
                    error_code = 18
                elif z > 0:
                    error_code = 19
                elif u > 0:
                    error_code = 20
                elif Registration.objects.filter(asset_code__exact=asset_code, status=1, company_name=company_name).count() > 0:
                    print("registration", asset_code)
                    v = Registration.objects.filter(asset_code__exact=asset_code, status=1, company_name=company_name)[0]
                    q = Verification.objects.filter(asset_code__exact=asset_code, company_name=company_name)
                    vcount = q.exclude(status=1).count()
                    #data=str(v.track_trace_credential())+'|'+str(vcount)
                    data = v.track_trace_credential()
                    print((type(data)))
                    print(data)
                    data = json.loads(data)
                    d1 = {"vcount": vcount}
                    data.update(d1)
                    if v.copy_proof:
                        d2 = {"copy_proof": v.copy_proof}
                        data.update(d2)
                    if v.j1 and v.j2 and v.j3:
                        j = {"j1": v.j1, "j2": v.j2, "j3": v.j3}
                        data.update(j)
                    data = json.dumps(data)
                    return HttpResponse(data, content_type="application/json")
                else:
                    error_code = 21
                print(error_codes[error_code])
                print("track-trace data")
            else:
                error_code = 6
        else:
            error_code = 1
    else:
        error_code = 2
    print("Fetch Data Track-Trace")
    print(error_codes[error_code])
    return render(request,'raw.html', {'data': error_codes[error_code],})

@csrf_exempt
def fetchBh(request):
        print ("fetching bestheight")
        if request.method == "POST":
                model_name = request.POST["phone_model"]
                print("Phone model",model_name)
                #from django.db.models.loading import get_model
                BitmaskRegistrations = apps.get_model('smartdna', 'BitmaskRegistrations')
                try:
                 v= BitmaskRegistrations.objects.filter(phone_model=model_name)[0]
                 bh = v.best_height
                 print ("Best Height", bh)
                 return render_to_response('raw.html',{'data': bh})
                except Exception as e:
                 print ("Best Height Not Found",e)
                 return render(request,'raw.html',{'data': "none"})
        return render(request,'raw.html',{'data': "none"})

@csrf_exempt
def fetch(request):
    print("fetch api")
    data = ""
    global error_codes
    error_code = 0
    mobile_number = ''
    if request.method == "POST":
        form = FetchForm(request.POST)  # A form bound to the POST data
        print(request.POST)
        if form.is_valid():  # All validation rules pass
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            asset_code = form.cleaned_data['asset_code']
            company_name = form.cleaned_data['company_name']
            dispatch_mode = form.cleaned_data['dispatch_mode']
            print(asset_code)
            user = authenticate(username=username, password=password)
            if user is not None:
                dep = Deployment.objects.filter(user=user)
                dep_path = dep[0].dep_path
                #dep_name = dep[0].dep_name
                #dep_list = get_dep_list()[dep_name]
                #user_role = dep[0].user_role

                #New Dep_list code below
                from core.utils import read_dep_list
                dep_list = read_dep_list()
                user_role = dep[0].user_role #Fix cuz of new_deplist
                Loyalty = dep_list["loyalty_scan"]
                if Loyalty:
                    mobile_number = request.POST.get("mobile_number","NA")
                #Check whether asset code is under anomaly condition or
        #        from django.utils.importlib import import_module
                from importlib import import_module
                Anomaly = import_module(dep_path + '.Anomaly')
               # from django.db.models.loading import get_model
                Verification = apps.get_model(dep_path, 'Verification')
                Registration = apps.get_model(dep_path, 'Registration')
                NFC = apps.get_model(dep_path, 'NFC')
                v = 0
                w = 0
                z = 0
                u = 0
                print("fetch api")
                print(dep_path)
                if 'NA' not in dispatch_mode:
                    ### FORWARD DISPATCH MODE
                    if dispatch_mode in ['r', 'd']:# 'r'-> Recieve, 'd'-> Dispatch, 'Rr'-> Reverse-Recieve, 'Rd'-> Reverse-Dispatch
                        if dispatch_mode == 'r':
                            dispatch_id = user_role + '+'# user_role = 'M or L1 or L2 or RL1 or RL 2' and "+" is for Recieve and "-" is for Dispatch
                        elif dispatch_mode == 'd':
                            dispatch_id = user_role + '-'
                        try:
                            parent = Registration.objects.filter(asset_code=asset_code, status=1).values("child_of")[0]
                            parent_asset_code = parent['child_of'] #GET the parent asset_code of the child
                            ## x = Total No. of Verification/dispatches done for the asset_code 
                            x = Verification.objects.filter(asset_code=asset_code, status=2, dispatch_id__in=[user_role + "+",
                                                                                                              user_role + "-"]).count()  
                            ## y - If dispatched is reverse mode getting the count for the asset (NOT USED IN FORWARD DISPATCH MODE)
                            y = Verification.objects.filter(asset_code=asset_code, status=2, dispatch_id="R" + user_role + "-").count()
                            # x = 0, If the asset has not been dispatched/ recieved and has a parent asset_code 
                            if x == 0 and parent_asset_code != "NA":
                                #Get the count of Verification/Dispatches done for the Parent Asset_code
                                x = Verification.objects.filter(asset_code=parent_asset_code,
                                                                status=2,
                                                                dispatch_id__in=[user_role + "+", user_role + "-"]).count()
                            # x= 0, If it's not recieved or dispatched and if dispatch_mode is d 
                            if x == 0 and dispatch_mode == 'd':
                                #Then set it as 'wrong_dispatch'
                                v = 1
                            #If Not Dispatcted/Recieved by any level but trying to recieve  
                            elif x == 0 and dispatch_mode == 'r':
                                try:
                                    # x -> Dispatch status of the latest scan record for the asset_code 
                                    x = Verification.objects.filter(asset_code=asset_code,
                                                                    status=2).exclude(dispatch_id="NA").values("dispatch_id").order_by("-id")[0]
                                    #If not Dispatched and user is not Manufacturer
                                    if '-' not in x['dispatch_id'] and user_role != "M":
                                        # u ->> Wrong Level
                                        u = 1
                                    #IF Dispatched in Reverse mode  
                                    elif '-' in x['dispatch_id'] and 'R' in x['dispatch_id']:
                                        # u = Wrong Level 
                                        u = 1
                                except:
                                    #User not Manufacturer
                                    if user_role != "M":
                                        #Wrong Level
                                        u = 1
                            # If Dispatched/Recieved and dispatch mode is Recieve
                            elif x == 1 and dispatch_mode == 'r':
                                # w -> Already Dispatched
                                w = 1
                            elif x == 2:
                                w = 1
                            # IF Dispatched/Recieved and dispatch_mode is Dispatch and y -> Reverse Dispatch
                            elif x == 1 and dispatch_mode == 'd' and y == 1:
                                #z => Wrong Reverse
                                z = 1
                        except:
                            print(" empty set")
                    ##REVERSE DISPATCH MODE
                    # Rr -> Reverse_Recieve , Rd -> Reverse_Dispatch
                    elif dispatch_mode in ['Rr', 'Rd']:
                        if dispatch_mode == 'Rr':
                            user_role_rev = 'R' + user_role
                            dispatch_id = user_role_rev + '+'
                        elif dispatch_mode == 'Rd':
                            user_role_rev = 'R' + user_role
                            dispatch_id = user_role_rev + '-'
                        try:
                            #Get the latest dispatch_id of the asset_code in Reverse dispatch  mode
                            x = Verification.objects.filter(asset_code=asset_code,
                                                            status=2,
                                                            dispatch_id__in=[user_role_rev + "+", user_role_rev + "-"]).values_list('dispatch_id',
                                                                                                                                    flat=True)
                            #Get The count of the asset which has been Dispatched/Received 
                            y = Verification.objects.filter(asset_code=asset_code, status=2, dispatch_id__in=[user_role + "+",
                                                                                                              user_role + "-"]).count()
                            #If Dispatching in Reverse Dispatch/Recieve and y = 0   
                            if dispatch_mode in ['Rd', 'Rr'] and y == 0:
                                # v - Wrong Dispatch flag
                                v = 1
                            #If Trying to Reverse Recieve
                            elif dispatch_mode == 'Rr' and y == 1:
                                # z -> Wrong Reverse Flag
                                z = 1
                            #If not recieved and dispatched, x -> not dispachted/recieved 
                            elif dispatch_mode == 'Rd' and y == 2 and x.count() == 0:
                                # Wrong Reverse Flag
                                z = 1
                            # x-> nto dispatched/recieved and Reverse Recieve 
                            elif x.count() == 0 and dispatch_mode == 'Rr':
                                try:
                                    #X Get the Dispatch id for the Asset  
                                    x = Verification.objects.filter(asset_code=asset_code,
                                                                    status=2).exclude(dispatch_id="NA").values("dispatch_id").order_by("-id")[0]
                                    #If not dispatched 
                                    if '-' not in x['dispatch_id']:
                                        # u -> Wrong Level flag
                                        u = 1
                                    #If dispatch is not in reverse
                                    elif '-' in x['dispatch_id'] and 'R' not in x['dispatch_id']:
                                        # Wrong Level
                                        u = 1
                                except:
                                    pass
                            elif dispatch_mode == 'Rr' and dispatch_id in x:
                                # Already Dispatched
                                w = 1
                            elif dispatch_mode == 'Rd' and dispatch_id in x:
                                # Already Dispatched
                                w = 1
                            elif x.count() == 2:
                                # Already Dispatched
                                w = 1
                            elif dispatch_mode == 'Rr' and y == 1 and user_role_rev + '-' in x:
                                # Wrong Reverse
                                z = 1
                        except:
                            print(" empty set")

                if Anomaly.isAnomaly(asset_code):
                    error_code = 16 #Anomaly
                    print("anomaly--------------------------->", asset_code)
                elif v > 0:
                    error_code = 17 #Wrong Dispatch
                elif w > 0:
                    error_code = 18 #ALready Dispatch
                elif z > 0:
                    error_code = 19 #Wrong Reverse
                elif u > 0:
                    error_code = 20 #Wrong Level
                elif Registration.objects.filter(asset_code__exact=asset_code, status=1, company_name=company_name).count() > 0:
                    print("registration", asset_code)
                    v = Registration.objects.filter(asset_code__exact=asset_code, status=1, company_name=company_name)[0]
                    q = Verification.objects.filter(asset_code__exact=asset_code, company_name=company_name)
                    vcount = q.exclude(status=1).count()
                    nfc_count = NFC.objects.filter(asset_code__exact=asset_code, status=1).count()
                    if nfc_count == 0:
                        print("111111")
                        v1 = v.total_credential()
                        print(v1)
                        print((type(v1)))
                        data = json.loads(v1)
                        print(type(data))
                        d1 = {"vcount": vcount}
                        data.update(d1)
                        if not v.comments=="Not provided":
                            pd = {"product_details":v.product_details + "|" + v.comments}
                            data.update(pd)
                        if v.copy_proof:
                            d2 = {"copy_proof": v.copy_proof}
                            data.update(d2)
                        if v.j1 and v.j2 and v.j3:
                            j = {"j1": v.j1, "j2": v.j2, "j3": v.j3}
                            data.update(j)
                    else:
                        print("22222")
                        nfc = NFC.objects.filter(asset_code__exact=asset_code, status=1)[0]
                        nfc_id = nfc.nfc_id
                        nfc_data = nfc.nfc_data
                        scan_time = nfc.scan_time
                        scan_time = scan_time.strftime("%Y-%m-%d %H:%M:%S")
                        data1 = (v.total_credential())
                        data = json.loads(data1)
                        d1 = {"nfc_id": nfc_id, "nfc_data": nfc_data, "vcount": vcount, "scan_time": scan_time}
                        data.update(d1)
                        if v.copy_proof:
                            d2 = {"copy_proof": v.copy_proof}
                            data.update(d2)
                        if v.j1 and v.j2 and v.j3:
                            j = {"j1": v.j1, "j2": v.j2, "j3": v.j3}
                            data.update(j)
                    data = json.dumps(data)
                    print("1111111 - hereeeee", data)
                    return HttpResponse(data, content_type="application/json")
                elif Loyalty == 'true':#Check if loyalty is enabled
                    loyalty_enabled = ""
                    from smartdna.models import Loyalty
                    try:
                        loyalty_claimed_asset = Loyalty.objects.filter(asset_code=asset_code).latest("id")
                        print("LLLLLLLL",loyalty_claimed_asset.loyalty_claimed)
                        if loyalty_claimed_asset.loyalty_claimed:
                            loyalty_enabled = "-1"
                            return render(request,'raw.html', {'data': loyalty_enabled,})
                        loyalty_enabled_asset = Loyalty.objects.filter(asset_code=asset_code,loyalty_enabled=True,phone_number=mobile_number).latest("id")#get the latest loyalty_enabled asset(Auth scan done)
                        print("loyalty_enabled_asset",loyalty_enabled_asset)
                        phone_number = loyalty_enabled_asset.phone_number
                        time_diff_check = datetime.datetime.now() - loyalty_enabled_asset.scan_time
                        time_diff_mins = divmod(time_diff_check.total_seconds(),60)[0]
                        already_claimed = loyalty_enabled_asset.loyalty_claimed
                        if not already_claimed:#If loyalty not claimed already
                            if time_diff_mins < 30.0 and mobile_number == phone_number:#Check time limit and phone number
                                print("Claimed!!!")
                                loyalty_enabled = "1" #Claimed Successfully
                            else:
                                print("Lotalty timeout phone_number")
                                loyalty_enabled = "-2" #Time out/ Authenticate again
                        else:
                            loyalty_enabled = "-1" ##Already Claimed
                    except Exception as e:
                        print("Ae!*****************************",e)
                        Auth_qr = asset_code[0:3]
                        print (Auth_qr)
                        if Auth_qr == 'ENC':#Check if it's Auth Scan
                            loyalty_enabled = "2"
                        else:
                            loyalty_enabled = "0"
                        print('')
                    loyalty = {"loyalty_enabled":loyalty_enabled}
                    print("Fetch Data---------------->", loyalty_enabled)
                    return render(request,'raw.html', {'data': loyalty_enabled,})#Loyalty fetch fix
                else:
                    error_code = 21
            else:
                error_code = 6
        else:
            error_code = 1
    else:
        error_code = 2

    print("22222222222222222222222222222", error_code)
    return render(request,'raw.html', {'data': error_codes[error_code],})

def get_id_from_pre_packaging(asset_code,
                              start_assetcode, second_assetcode, end_assetcode,
                              start_id, second_id, end_id, cred_count):
    reverse = False
    if start_assetcode + 1 == second_assetcode:
        # Ascending order, assumes difference between second_assetcode and first is < cred_count
        # General_Label_47mm id is expected to start from 1 and go on until count()
        if ((second_assetcode - start_assetcode) == (second_id - start_id) or  # Normal case
                (second_assetcode - start_assetcode) == (second_id - start_id + cred_count)):  # second_id looped around
            reverse = False
        else:
            reverse = True
    else:       # Last two were scanned, instead of first two
        if ((end_assetcode - second_assetcode) == (end_id - second_id) or  # Normal case
                (end_assetcode - second_assetcode) == (end_id - second_id + cred_count)):  # second_id looped around
            reverse = False
        else:
            reverse = True

    if not reverse:
        fetch_id = int(start_id) + (int(asset_code - start_assetcode) % cred_count)
        if fetch_id > cred_count:
            fetch_id = (fetch_id - cred_count)
    else:  # Reverse order
        fetch_id = int(start_id) - (int(asset_code - start_assetcode) % cred_count)
        if fetch_id <= 0:
            fetch_id = (cred_count + fetch_id)

    return fetch_id

@csrf_exempt
def fetch_pre_packaging(request):
    data = ""
    global error_codes
    error_code = 0
    print("fetch pre packaging")
    print((request.POST))
    if request.method == "POST":
        form = FetchForm(request.POST)  # A form bound to the POST data
        if form.is_valid():  # All validation rules pass
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            asset_code = int(form.cleaned_data['asset_code'])
            company_name = form.cleaned_data['company_name']
            dispatch_mode = form.cleaned_data['dispatch_mode']
            logger.info("Pre-Packaging fetch for %d"%asset_code)
            user = authenticate(username=username, password=password)
            if user is not None:
                dep = Deployment.objects.filter(user=user)
                dep_path = dep[0].dep_path
                from smartdna.models import Automated_Registration, Verification, General_Label_47mm
                r1 = Automated_Registration.objects.filter(Q(start_assetcode__lte=int(asset_code)), Q(end_assetcode__gte=int(asset_code)))
                print((asset_code, "asset_code"))
                print((r1.count(), "R1.count"))
                if r1.count() > 0:
                    r = r1[0]
                    cred_count = General_Label_47mm.objects.filter(angle=r.angle, type=r.type).count()
                    fetch_id = get_id_from_pre_packaging(asset_code,
                                                         r.start_assetcode,
                                                         r.second_assetcode,
                                                         r.end_assetcode,
                                                         r.start_id,
                                                         r.second_id,
                                                         r.end_id,
                                                         cred_count)
                    fetch_cred = General_Label_47mm.objects.filter(cred_id=fetch_id, angle=r.angle, type=r.type)[0]
                    data = {
                        "d1":
                        fetch_cred.d1,
                        "d2":
                        fetch_cred.d2,
                        "d3":
                        fetch_cred.d3,
                        "angle":
                        888,
                        "h1":
                        fetch_cred.h1,
                        "h2":
                        fetch_cred.h2,
                        "h3":
                        fetch_cred.h3,
                        "product_details":
                        "NA",
                        "credential":
                        "NA",
                        "scan_time": (datetime.datetime.strptime(str(r.created), "%Y-%m-%d %H:%M:%S.%f").strftime("%B %d, %Y %I:%M:%S %p")),
                        # The following are not in populated in pre_packaging, yet
                        "copy_proof": "",
                        "j1": "0.0",
                        "j2": "0.0",
                        "j3": "0.0",
                    }
                    q = Verification.objects.filter(asset_code__exact=asset_code)
                    vcount = q.exclude(status=1).count()
                    data.update({"vcount": vcount})
                    data = json.dumps(data)
                    print((data, "fetch api pre packaging"))
                    return HttpResponse(data, content_type="application/json")
                else:
                    error_code = 21
            else:
                error_code = 6
        else:
            error_code = 1
    else:
        error_code = 2
    return render(request,'raw.html', {'data': error_codes[error_code],})


@csrf_exempt
def sms_fetch(request):
    data = 'none'
    global error_codes
    error_code = 0
    body_unicode = request.body.decode()
    print("body unicode", str(body_unicode))
    dep = Deployment.objects.filter(user=request.user)
    dep_name = dep[0].dep_name
    #print request.REQUEST
    sender = request.REQUEST['sender']
    comments = request.REQUEST['msg']
    if 'RGTR' in comments:
        print(comments)
        record = (comments[6:]).split('&')
        print("record first ", record[0])
        print("records length ", len(record))
        asset_code = record[1]
        time_millis = record[2]
        scan_time = datetime.datetime.fromtimestamp(float(time_millis) / 1e3).strftime('%Y-%m-%d %H:%M:%S')
        credential = record[3]
        orrcredential = '1000'
        d1 = '0.0'
        d2 = '0.0'
        d3 = '0.0'
        h1 = '0.0'
        h2 = '0.0'
        h3 = '0.0'
        j1 = '0.0'
        j2 = '0.0'
        j3 = '0.0'
        angle = '888.0'
        status = record[4]
        status_code = getStatusCode(status)
        g1 = record[5]
        g2 = record[6]
        geoLoc = g1 + '|' + g2
        location = getAddress(geoLoc,dep_name)
        operator = 'sms_user'
        username = 'sms_user'
        password = ''
        scan_auth = sender
        productDetails = record[8]
        bit_mask = record[7]
        color_profile = 'nft'
        img_link = "/media/documents/signature-not-found-4.png"
        try:
            company_name = record[9]
        except:
            company_name = 'Pioneer'
        try:
            email_id = record[10]
        except:
            email_id = 'none'
        bm = []
        try:
            bm = bit_mask.split('|')
            #print bm
        except:
            print("bit mask parsing error")
        #from django.utils.importlib import import_module
        from importlib import import_module
        save_data = import_module('smartdna' + '.save_data')
        if len(bm) > 6 and bm[5] == 'true':
           img_link = '/media/documents/' + asset_code + "_" + operator + "_" + time_millis + ".jpg"
        if status_code == 1 and Verification.objects.filter(asset_code__exact=asset_code, status=1).count() > 0:
            error_code = 0
        else:
            dispatch_id = 0
            comments = ""
            copy_proof = ""
            save_data.saveData(asset_code, scan_time, time_millis, credential, int(orrcredential), d1, d2, d3, h1, h2, h3, angle, status,
                               status_code, geoLoc, location['street'], location['locality'], location['city'], location['state'],
                               location['postal_code'], location['country'], operator, username, password, scan_auth, productDetails, bit_mask,
                               color_profile, img_link, email_id, company_name, dispatch_id, comments, copy_proof, j1, j2, j3)
            error_code = 0
            return render(request,'raw.html',{'data': error_codes[error_code],})

    else:
        asset_code, company_name = (comments[6:]).split('_')
        print(sender, asset_code, company_name)
       # from django.db.models.loading import get_model
        from django.apps import apps
        Verification = apps.get_model('smartdna', 'Verification')
        Registration = apps.get_model('smartdna', 'Registration')
        if Registration.objects.filter(asset_code__exact=asset_code, status=1, company_name=company_name).count() > 0:
            v = Registration.objects.filter(asset_code__exact=asset_code, status=1, company_name=company_name)[0]
            q = Verification.objects.filter(asset_code__exact=asset_code, company_name=company_name)
            vcount = q.exclude(status=1).count()
            credential = str(v.sms_credential()) + '-scan_count=' + str(vcount)
            resp = sendSMS('sushil.acharya@empover.com:empover', 'PHISMS', sender, credential)
            data = resp
        elif Verification.objects.filter(asset_code__exact=asset_code, status=1, company_name=company_name).count() > 0:
            v = Verification.objects.filter(asset_code__exact=asset_code, status=1, company_name=company_name)[0]
            q = Verification.objects.filter(asset_code__exact=asset_code, company_name=company_name)
            vcount = q.exclude(status=1).count()
            credential = str(v.sms_credential()) + '-scan_count=' + str(vcount)
            resp = sendSMS('sushil.acharya@empover.com:empover', 'PHISMS', sender, credential)
            data = resp
        else:
            data = 'none'
            credential = 'Barcode=' + asset_code + '-company_name=' + company_name + '-status=' + "Unregistered"
            resp = sendSMS('sushil.acharya@empover.com:empover', 'PHISMS', sender, credential)
            data = resp

        return render(request,'raw.html',{'data': data,})


@csrf_exempt
def track_trace_register(request):
    import os
    from os import path
    import datetime
    from datetime import timedelta

    error_code = 0
    global error_codes
    print("track_trace_register")
    data_reupload = True
    if request.method == "POST":
        if (request.META['HTTP_USER_AGENT'] != 'LinkSmart/1.0' and testing_var == False):
            return render(request,'raw.html',{'data': error_codes[5],})

        form = TrackTraceCheckForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            auth_code = form.cleaned_data['scan_auth']
            email_id = form.cleaned_data['email_id']
            company_name = form.cleaned_data['company_name']
            scan_rec = request.FILES['scan_records'] #newly added
            bufy = scan_rec.read() #newly added
            scan_records = json.loads(bufy.decode('utf-8')) # newly added
            #scan_records = json.load(request.FILES['scan_records']) #old
            name=str(round(datetime.datetime.utcnow().timestamp() * 1000))
            print(scan_records)
            if RegPhoneNo == True:
                auth_code = scan_records[0]['auth_code']
                auth_code = int(auth_code)
                ac1 = Reg_phoneNumber.objects.values_list('PhoneNumber', flat=True)
                ac = list(map(int, ac1))
                for number in ac:
                    print(number)
                    if auth_code != number:
                        return render(request,'raw.html',{'data': error_codes[3],})
            user = authenticate(username=username, password=password)
            print("trackuser",user)
            dep_name=''
            if request.user.is_authenticated:#bracket removed nishhh
                print("dep")
                dep = Deployment.objects.filter(user=request.user)
                dep_name = dep[0].dep_name

            if user is not None:
                print("user not none")
                inconsistent = False
                alreadyReg = False
                data_skip_error = False
                obj_list_reg = []
                obj_list_temp = []
                obj_list_temp_save = []
                obj_list_anom = []
                set_dispatch_id = set()
                set_city = set()
                geo_location = scan_records[0]['location']
                location = getAddress(geo_location,dep_name)
                set_count = 0
                set_count_mismatch = False
                pop_indx = []
                pop_tmp_indx = []
                tmp_indx = -1
                skip_already_reg = False
                data_entry = True
                directory = PROJECT_PATH+'smartDNA/media/Anomaly_Doc/'
                if not os.path.exists(directory):
                    os.makedirs(directory, mode=0o777)
                else:
                    for filename in os.listdir(directory):
                        print(filename)
                        if filename.endswith(".txt") or filename.endswith(".pdf"):
                            fil=os.path.join(directory, filename)
                            one_day_ago = datetime.datetime.now() - timedelta(days=1)
                            filetime = datetime.datetime.fromtimestamp(path.getmtime(fil))
                            print(filetime)
                            if filetime < one_day_ago:
                                os.remove(fil)
                    #name=str(round(datetime.datetime.utcnow().timestamp() * 1000))
                    p_asset=''
                    for rec in scan_records:
                        if(rec['child_of']=="none"):
                            p_asset+=rec['asset_code']
                            print("parent",p_asset)
                            break
                    with open(PROJECT_PATH+'smartDNA/media/Anomaly_Doc/Already_req_'+name+'_'+p_asset+'.txt', 'w') as f:
                        f.write('Already Regsitered'+'\t\t'+ 'Asset\n')
                    for records in scan_records:
                        #print company_name
                        loyalty_scan_check = False
                        print(records)
                        tmp_indx = tmp_indx + 1
                        asset_code = records['asset_code']
                        time_millis = str(records['time_millis'])
                        scan_time = str(datetime.datetime.fromtimestamp(float(time_millis) / 1e3).strftime('%Y-%m-%d %H:%M:%S'))
                        operator = username
                        bit_mask = records['bit_mask']
                        status = records['status']
                        productDetails = records['product_details']
                        copy_proof = ""
                        if 'copy_proof' in records:
                            copy_proof = records['copy_proof']
                        if 'j1' and 'j2' and 'j3' in records:
                            j1 = records['j1']
                            j2 = records['j2']
                            j3 = records['j3']
                        else:
                            j1 = "0.0"
                            j2 = "0.0"
                            j3 = "0.0"

                        if "|" in productDetails:
                            if status == 'Registered':
                                product_details, comments = productDetails.split('|')
                                dep = Deployment.objects.filter(user=user)
                                user_role = dep[0].user_role
                                dispatch_id = user_role + '+'
                            else:
                                dep_path = dep[0].dep_path
                                Registration = apps.get_model(dep_path, 'Registration')
                                try:
                                    v = Registration.objects.get(asset_code__exact=asset_code, status=1)
                                    product_details = v.product_details
                                except:
                                    product_details = "NA"
                                user_role = dep[0].user_role
                                dispatch_mode, comments = productDetails.split('|')
                                if dispatch_mode == 'r':
                                    dispatch_id = user_role + '+'
                                elif dispatch_mode == 'Rr':
                                    dispatch_id = 'R' + user_role + '+'
                                elif dispatch_mode == 'd':
                                    dispatch_id = user_role + '-'
                                elif dispatch_mode == 'Rd':
                                    dispatch_id = 'R' + user_role + '-'
                        else:
                            dispatch_id = 'NA'
                            product_details = 'NA'
                            comments = 'NA'

                        geo_location = records['location']
                        img_link = "/media/documents/signature-not-found-4.png"
                        #parsing bit_mask
                        bm = []
                        try:
                            bm = bit_mask.split('|')
                        except:
                            print("bit mask parsing error")
                        if len(bm) > 7 and bm[5] == 'true':
                            img_link = '/media/documents/' + asset_code + "_" + operator + "_" + time_millis + ".jpg"
                        credential = records['credential']
                        status_code = getStatusCode(status)
                        scan_time = datetime.datetime.fromtimestamp(float(time_millis) / 1e3).strftime('%Y-%m-%d %H:%M:%S')
                        records['scan_time'] = scan_time
                        records['status'] = status_code
                        records['geo_location'] = geo_location
                        records['street'] = location['street']
                        records['locality'] = location['locality']
                        print("tn")
                        if(location['city']=="none"):
                            if(location['locality']=="none"):
                                records['city'] =location['state']
                            else:
                                x=location['locality']
                                t=x.split(",")
                                records['city'] =t[-1]
                        else:
                            records['city'] = location['city']
                        print("bn")
                        records['state'] = location['state']
                        records['postal_code'] = location['postal_code']
                        records['country'] = location['country']
                        records['operator'] = operator
                        records['auth_code'] = auth_code
                        records['email_id'] = email_id
                        records['company_name'] = company_name
                        records['product_details'] = product_details
                        records['dispatch_id'] = dispatch_id
                        records['image'] = img_link
                        records['scan_time'] = scan_time
                        records['copy_proof'] = copy_proof
                        del records['time_millis']
                        del records['location']
                        print(request.META['REMOTE_ADDR'])
                        remote_add = request.META['REMOTE_ADDR']
                        #match = geolite2.lookup(remote_add)
                        match = "NZ"
                        print(match)
                        set_city.add(records['city'])
                        set_dispatch_id.add(records['dispatch_id'])
                        dep = Deployment.objects.filter(user=user)
                        dep_path = dep[0].dep_path
                        from django.apps import apps
                        Registration = apps.get_model(dep_path, 'Registration')
                        from smartdna.models import Registration

                        try:
                            with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
                                data1 = json.load(f)
                                s = data1["registration_lock"]
                            if status_code == 1 and s == "True":
                                error_code = 9
                                reg_lock = True
                                AnomalyRegistrations = apps.get_model(dep_path, 'AnomalyRegistrations')
                                v = AnomalyRegistrations(**records)
                                obj_list_anom.append(v)
                                continue

                            dep = Deployment.objects.filter(user=user)
                            company_dep_name = dep[0].dep_name
                            if company_dep_name != company_name:
                                print("wrongggggggggggggggggggggggggggggggggggggggggggg",company_name)
                                print("dep",company_dep_name)
                                error_code = 4
                                AnomalyRegistrations = apps.get_model(dep_path, 'AnomalyRegistrations')
                                v = AnomalyRegistrations(**records)
                                obj_list_anom.append(v)
                                inconsistent = True
                                alreadyReg = True  #So as to mark this set as anomaly to be not inserted in code below

                            regCount = 0
                            regCount_1 = 0

                            if status_code == 1 and credential in ['External', 'Internal']:
                                if records['child_of'] == "none":
                                    regCount = Registration.objects.filter(asset_code__exact=asset_code,
                                                                       status=1,
                                                                       company_name=company_name,
                                                                       credential=credential).count()
                                else:
                                    regCount = Registration.objects.filter(asset_code__exact=asset_code,
                                                                       status=1,
                                                                       company_name=company_name,
                                                                       credential=credential).exclude(child_of='none').count()
                                    regCount_1 = Registration.objects.filter(asset_code__exact=asset_code,
                                                                         status=1,
                                                                         company_name=company_name,
                                                                         credential=credential).count()
                            elif status_code == 1:
                                if records['child_of'] == "none":
                                    regCount = Registration.objects.filter(asset_code__exact=asset_code, status=1, company_name=company_name).count()
                                    print("regCountnone***")
                                    print(regCount)
                                else:
                                    regCount = Registration.objects.filter(asset_code__exact=asset_code, status=1,
                                                                       company_name=company_name).exclude(child_of='none').count()
                                    print("regCount***")
                                    print(regCount)

                                #Loyalty Scan Code

                            if credential == "External" and status_code == 1 and regCount_1 == 0 and regCount == 0:
                                print("Exterrnal")
                                from django.apps import apps
                                Registration = apps.get_model(dep_path, 'Registration')
                                Verification = apps.get_model(dep_path, 'Verification')
                                from core.utils import read_dep_list
                                dep_list = read_dep_list()
                                Loyalty_scan = dep_list["loyalty_scan"]

                                if Loyalty_scan == "true":
                                    print("Loyalty scan True")
                                    ext_count = Registration.objects.filter(asset_code__exact=asset_code, credential="External", status=1).count()
                                    int_count = Registration.objects.filter(asset_code__exact=asset_code, credential="Internal", status=1).count()
                                    print(ext_count)
                                    if ext_count == 0 and int_count > 0:
                                        ext_count = 0
                                        r = Registration.objects.filter(asset_code__exact=records['asset_code'], credential="Internal", status=1)
                                        r.delete()
                                        loyalty_scan_check = True
                                    if ext_count > 0:
                                        error_code = 7
                                        data_entry = False
                                        AnomalyRegistrations = apps.get_model(dep_path, 'AnomalyRegistrations')
                                        v = AnomalyRegistrations(**records)
                                        obj_list_anom.append(v)
                                    elif int_count == 0:
                                        error_code = 14
                                        data_entry = False
                                        AnomalyRegistrations = apps.get_model(dep_path, 'AnomalyRegistrations')
                                        v = AnomalyRegistrations(**records)
                                        obj_list_anom.append(v)
                                    else:
                                        error_code = 0
                            elif credential == "Internal" and status_code == 1:
                                print("Internal Again")
                                data_entry = False
                                error_code = 10

                            if regCount > 0 and records['child_of'] == 'none':
                                regCount2 = Registration.objects.filter(asset_code__exact=asset_code, status=1,
                                                                    company_name=company_name).exclude(child_of='none').count()
                                if regCount2 > 0:
                                    print("pop_tmp_index")
                                    pop_tmp_indx.append(tmp_indx)
                                    print(pop_tmp_indx)
                                    print("5555555555")
                                    skip_already_reg = True

                            if regCount == 0:
                                print("if regCount==0***")
                                print(alreadyReg)
                                print(obj_list_reg)
                                for indx, obj in enumerate(obj_list_reg):
                                    print(obj.asset_code)
                                    if obj.asset_code == asset_code:
                                        if records['child_of'] == obj.child_of:
                                            AnomalyRegistrations = apps.get_model(dep_path, 'AnomalyRegistrations')
                                            v = AnomalyRegistrations(**records)
                                            obj_list_anom.append(v)
                                            alreadyReg = True
                                            data_skip_error = True
                                        elif records['child_of'] != 'none' and records['child_of'] != 'tertiary' and obj.child_of == 'tertiary':
                                            pop_indx.append(asset_code)

                                for obj in obj_list_temp:
                                    if asset_code == obj.asset_code:
                                        AnomalyRegistrations = apps.get_model(dep_path, 'AnomalyRegistrations')
                                        v = AnomalyRegistrations(**records)
                                        obj_list_anom.append(v)
                                        alreadyReg = True
                                        data_skip_error = True
                            print(skip_already_reg)
                            print(regCount)
                            print("6666666")

                            if status_code == 1 and regCount > 0 and loyalty_scan_check == False and skip_already_reg == False:
                                alreadyReg = True
                                print("Already Registered")
                                data_skip_error = True
                                AnomalyRegistrations = apps.get_model(dep_path, 'AnomalyRegistrations')
                                v = AnomalyRegistrations(**records)
                                try:
                                    from smartdna.models import Registration
                                    already_reg_asset = Registration.objects.filter(asset_code=v.asset_code).latest("id")
                                    str_time = already_reg_asset.scan_time.strftime("%Y-%m-%d %H:%M:%S")
                                    if v.scan_time == str_time:
                                        v.anom_reason = 8
                                        print("Anomaly Status Changes -8")
                                    else:
                                        #nishu
                                        lst1=[]
                                        with open(PROJECT_PATH+'smartDNA/media/Anomaly_Doc/Already_req_'+name+'_'+p_asset+'.txt', 'a') as f:
                                            stri=''
                                            tmp=''
                                            print("vvvvvv -",v.child_of)
                                            if(v.child_of=="none"):
                                                dat=Registration.objects.filter(child_of=v.asset_code)
                                                for k in dat:
                                                    lst1.append(k.asset_code)
                                                for j in lst1:
                                                    stri+=j+","
                                                print("parent",stri)
                                                tmp= v.asset_code+'(parent_asset) '+' \t in \t '+stri + '\n'
                                                print(tmp)
                                                f.write(tmp)
                                            else:
                                                dat2=Registration.objects.filter(asset_code=v.asset_code)[0]
                                                tmp1=v.asset_code+ '\t with \t '+dat2.child_of+' (Parent_asset)\n'
                                                print("child",tmp1)
                                                f.write(tmp1)
                                                #nishuend
                                        v.anom_reason = 2

                                        data_reupload = False
                                except Exception as e:
                                    print("EXE -",e)

                                obj_list_anom.append(v)

                            v = Registration(**records)
                            obj_list_temp.append(v)
                            print(obj_list_temp)
                            if records['child_of'] in ['none', 'tertiary'] and alreadyReg == False and data_entry == True:
                                print(obj_list_temp)
                                for obj in obj_list_temp:
                                    try:
                                        print(obj.asset_code)
                                        pReg = Registration.objects.filter(asset_code__exact=obj.asset_code, status=1, child_of="none")
                                        pRegCount = pReg.count()
                                        print(pRegCount)

                                    except:
                                        pRegCount = 0
                                    if pRegCount > 0:
                                        pReg.delete()
                            # checking number of element in child parent set

                                if set_count == 0:
                                    set_count = len(obj_list_temp)
                                    print("set_count")
                                    print(set_count)
                                if set_count != len(obj_list_temp):
                                    set_count_mismatch = True
                                if len(pop_indx) > 0:
                                    for i in pop_indx:
                                        obj_list_reg[:] = (v for v in obj_list_reg if v.asset_code != i)
                                if len(pop_tmp_indx) > 0:
                                    for i in pop_tmp_indx:
                                        obj_list_temp.pop(i)

                                obj_list_reg = obj_list_reg + obj_list_temp
                                print(obj_list_reg)
                                obj_list_temp = []
                                tmp_indx = -1
                                pop_tmp_indx = []
                                pop_indx = []
                                skip_already_reg = False
                            if records['child_of'] in ['none', 'tertiary'] and alreadyReg == True and data_entry == False:
                                obj_list_temp = []
                                tmp_indx = -1
                                pop_tmp_indx = []
                                pop_indx = []
                                alreadyReg = False
                                skip_already_reg = False
                                data_entry = True
                        except:
                            inconsistent = True
                            print("data inconsistent")

                    try:
                        print("Bulk create running..")
                        print(obj_list_reg)
                        print(set_count_mismatch)
                        if len(obj_list_reg) > 0 and set_count_mismatch == False:
                            print("****")
                            Registration.objects.bulk_create(obj_list_reg, batch_size=10000)
                            print("SUCCESSFULLY UPLOADED REGISTRATION DATA")
                            error_code = 0
                        if len(obj_list_anom) > 0:
                            print("bulk creaate for Anomaly Registration")
                            print(obj_list_reg)
                            AnomalyRegistrations = apps.get_model(dep_path, "AnomalyRegistrations")
                            AnomalyRegistrations.objects.bulk_create(obj_list_anom, batch_size=10000)
                            error_code = 7
                            with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
                                print("open file")
                                data1 = json.load(f)
                                l = data1["anomaly"]
                                if data1["anomaly"] == "False":
                                    data1["anomaly"] = "True"
                                    with open(PROJECT_PATH + 'smartDNA/static/json/settings.json', 'w', 777) as j:
                                        j.write(json.dumps(data1))

                            print("SUCCESFULLY UPLOADED ANOMALY REGISTRATION DATA",obj_list_anom)
                        if set_count_mismatch == True:
                            AnomalyRegistrations = apps.get_model(dep_path, "AnomalyRegistrations")
                            AnomalyRegistrations.objects.bulk_create(obj_list_reg, batch_size=10000)
                            error_code = 8
                            with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
                                print("open file")
                                data1 = json.load(f)
                                l = data1["anomaly"]
                                if data1["anomaly"] == "False":
                                    data1["anomaly"] = "True"
                                    with open(PROJECT_PATH + 'smartDNA/static/json/settings.json', 'w', 777) as j:
                                        j.write(json.dumps(data1))
                            print("SUCCESFULLY UPLOADED ANOMALY REGISTRATION DATA DUE TO COUNT MISMATCH")
                        if len(set_city) > 0:
                            from smartdna.models import Distinct_City
                            for a in set_city:
                                citycnt = Distinct_City.objects.filter(city__exact=a).count()
                                if citycnt == 0:
                                    Distinct_City(city=a).save()
                                else:
                                    print(" city already exist in filter")
                        if len(set_dispatch_id) > 0:
                            for a in set_dispatch_id:
                                from smartdna.models import Distinct_DispatchId
                                dispatchcnt = Distinct_DispatchId.objects.filter(dispatch_id__exact=a).count()
                                if dispatchcnt == 0:
                                    Distinct_DispatchId(dispatch_id=a).save()
                                else:
                                    print(" disptach id already exist in filter")
                        if inconsistent:
                            print("inconsitent")
                            error_code = 8
                        elif data_skip_error:
                            error_code = 7
                    except:
                        error_code = 8
                        print("bulk upload error")
            else:
                print("hiii7")
                error_code = 6
        else:
            error_code = 1
    else:
        error_code = 2
    print(error_code)
    #nishu
    from fpdf import FPDF
    import ntpath
    try:
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", size = 15)
        f = open(PROJECT_PATH+'smartDNA/media/Anomaly_Doc/Already_req_'+name+'_'+p_asset+'.txt', "r")
        for x in f:
            print("nishu")
            pdf.cell(200,10,txt = x, ln = 1, align = 'C')
        loc = os.path.join(PROJECT_PATH+'smartDNA/media/Anomaly_Doc/Already_req_'+name+'_'+p_asset+'.pdf')
        pdf.output(loc)
        print("yerwsssss")
    except Exception as e:
        print("eeeeee",e)
    object_name = ntpath.basename(loc)
    if(data_reupload == True):
        error_code=0
        er_code=error_codes[error_code]
    else:
        er_code=error_codes[error_code]+"|"+object_name
    print("hiii",er_code)
    #nishuend
    return render(request,'raw.html', {'data': er_code})

@csrf_exempt      # all portals will hit this api
def bitmask_reg(request):
    if request.method == "POST":
        bitmask = request.POST['sharedbitmask']
        json_array = json.loads(bitmask)
        bm = []
        obj_list=[]
        #from django.db.models.loading import get_model
        from django.apps import apps
        from smartdna.models import BitmaskRegistrations
        dep_path = 'smartdna'
        phone_model_set = set()  #list(BitmaskRegistrations.objects.values_list("phone_model",flat=True))
        for records in json_array:
            try:
                print("---------Bit mask Reg called---------",records)
                bm = records['new_bitmask'].split('|')
                print ("length of bm is  " + str(len(bm)) + " Phone Model-" + str(bm[1])+ " Best Height " + bm[-1] + " P-S " +bm[-3] )
                if (len(bm) >= 22) and "Verified" in bm and not bm[-1]=="U-0" and not bm[-1]=="0": 
                        print ("length test Passed!")
                        records['phone_manufacturer'] = bm[0]
                        records['phone_model'] = bm[1]
                        records['scan_data']= bm[-3]
                        records['status']=bm[-4]
                        records['bit_mask']=records['new_bitmask']
                        records['best_height']=bm[-1]
                        records['dep_name']=bm[-5]
                        if '_id' in records:
                            del records['_id']
                        del records['new_bitmask']
                        del records['barcode']
                        BitmaskRegistrations = apps.get_model(dep_path, 'BitmaskRegistrations')
                        try :
                            v= BitmaskRegistrations.objects.filter(phone_model=records['phone_model'])[0]
                            if v.status == "Duplicate" and records['status']=="Verified":
                                print("Bitmask Updating Duplicate")
                                v.best_height=records['best_height']
                                v.status = "Verified"
                                v.scan_data = records['scan_data']
                                v.dep_name=records['dep_name']
                                v.bit_mask = records['bit_mask']
                                v.save()
                            elif v.status == "Verified":
                                print("Checking Secondary")
                                old_data = v.scan_data.split('-')
                                new_data = records['scan_data'].split('-')
                                print(new_data[3] +" -- "+old_data[3])
                                if new_data[3] > old_data[3]:
                                    print("Bitmask Updating Secondary Value")
                                    v.best_height=records['best_height']
                                    v.scan_data = records['scan_data']
                                    v.bit_mask = records['bit_mask']
                                    v.dep_name=records['dep_name']
                                    v.save()
                        except Exception as e:
                            phone_model_set.add(records['phone_model'])
                            v = BitmaskRegistrations(**records)
                            obj_list.append(v)
                            print ("Bitmask Added",e)
                            print ("Bitmask Registered Successfully")
                else:
                    print("Bitmask not added to table")
            except Exception as e:
                print ("Cannot insert into bitmask registration",e)
            try:
                bitmask = apps.get_model("smartdna", "BitmaskRegistrations")
                bitmask.objects.bulk_create(obj_list, batch_size=10000)
            except Exception as e:
                 print ("bitmask registration failed",e)
    else:
        print ("wrong method")
    print("Returning From BitmaskReg")
    return render(request,'raw.html', {'data': "200" })





@csrf_exempt
def register(request):
    print("Register API")
    global error_codes
    error_code = 0
    from datetime import timedelta
    username = request.POST['username']
    password = request.POST['password']
    user = authenticate(username=username, password=password)
    print (username,password)
    if user is None:
        return render(request,'raw.html',{'data': error_codes[6],})
    if request.method == "POST":
        if (request.META['HTTP_USER_AGENT'] != 'LinkSmart/1.0' and testing_var == True):
            return render(request,'raw.html',{'data': error_codes[5],})
        print(request.POST)
        form = CheckForm(request.POST)  # A form bound to the POST data
        if form.is_valid():  # All validation rules pass
            #from django.db.models.loading import get_model
            #from django.utils.importlib import import_module
            from django.apps import apps
            #from importlibs import import_module
            from importlib import import_module
            asset_code = str(form.cleaned_data['asset_code'])
            print(asset_code)
            print('regular scan mode: register')
            data_entry = True
            company_name = str(form.cleaned_data['company_name'])
            time_millis = str(form.cleaned_data['scan_time'])
            scan_time = str(datetime.datetime.fromtimestamp(float(time_millis) / 1e3).strftime('%Y-%m-%d %H:%M:%S'))
            credential = str(form.cleaned_data['credential'])
            orrcredential = str(form.cleaned_data['orrcredential'])
            d1 = form.cleaned_data['d1']
            d2 = form.cleaned_data['d2']
            d3 = form.cleaned_data['d3']
            h1 = form.cleaned_data['h1']
            h2 = form.cleaned_data['h2']
            h3 = form.cleaned_data['h3']
            j1 = form.cleaned_data['j1']
            j2 = form.cleaned_data['j2']
            j3 = form.cleaned_data['j3']
            angle = form.cleaned_data['angle']
            status = str(form.cleaned_data['status'])
            operator = str(form.cleaned_data['operator'])
            geoLoc = str(form.cleaned_data['location'])
            scan_auth = str(form.cleaned_data['scan_auth'])
            copy_proof = str(form.cleaned_data['copy_proof'])
            if not (j1 and j2 and j3):
                j1 = "0.0"
                j2 = "0.0"
                j3 = "0.0"

            if RegPhoneNo == True:
                ac1 = Reg_phoneNumber.objects.values_list('PhoneNumber', flat=True)
                ac = list(map(int, ac1))
                for number in ac:
                    print(number)
                    if scan_auth != number:
                        return render(request,'raw.html',{'data': error_codes[3],})

            productDetails = str(request.POST['productDetails'])
            if "|" in productDetails:
                if status == 'Registered':
                    product_details, comments = productDetails.split('|')
                    dep = Deployment.objects.filter(user=user)
                    user_role = dep[0].user_role
                    dispatch_id = user_role + '+'
                else:
                    dispatch_mode, comments = productDetails.split('|')
                    if dispatch_mode == 'NA':
                        dispatch_id = "NA"
                        is_dispatch_mode = False
                        product_details = "NA"
                    else:
                        dep = Deployment.objects.filter(user=user)
                        dep_path = dep[0].dep_path
                        Registration = apps.get_model(dep_path, 'Registration')
                    try:
                        v = Registration.objects.get(asset_code__exact=asset_code, status=1)
                        product_details = v.product_details
                    except:
                        product_details = "NA"
                    user_role = dep[0].user_role
                    dispatch_mode, comments = productDetails.split('|')
                    if dispatch_mode == 'r':
                        dispatch_id = user_role + '+'
                    elif dispatch_mode == 'Rr':
                        dispatch_id = 'R' + user_role + '+'
                    elif dispatch_mode == 'd':
                        dispatch_id = user_role + '-'
                    elif dispatch_mode == 'Rd':
                        dispatch_id = 'R' + user_role + '-'
            else:
                dispatch_id = 'NA'
                product_details = 'NA'
                comments = 'NA'
            bit_mask = str(form.cleaned_data['bit_mask'])
            color_profile = str(form.cleaned_data['color_profile'])
            img_link = "/media/documents/signature-not-found-4.png"
            email_id = str(form.cleaned_data['email_id'])
            nfc_id = str(form.cleaned_data['nfc_id'])
            nfc_data = str(form.cleaned_data['nfc_data'])
            print(request.META['REMOTE_ADDR'])
            remote_add = request.META['REMOTE_ADDR']
            match = "NZ"
            print(match)
            if match is not None:
                '''
                client_timezone = match.timezone
                import pytz
                tz = pytz.timezone(client_timezone)

                client_time_now = datetime.datetime.now(tz).replace(tzinfo=None)
                print(client_time_now)
                client_scan_time = datetime.datetime.fromtimestamp(float(time_millis) / 1e3)
                if client_scan_time > client_time_now:
                    elapsedTime = client_scan_time - client_time_now
                else:
                    elapsedTime = client_time_now - client_scan_time
                diff_time = divmod(elapsedTime.total_seconds(), 60)
                diff_minutes = diff_time[0]
                if diff_minutes >= 120:
                    orrcredential = 2000
                print(diff_minutes)
                '''
            else:
                pass
            bm = []
            try:
                bm = bit_mask.split('|')
                #print bm
            except:
                print("bit mask parsing error")
            #parsing address from geo-codes.
            if len(bm) > 6 and bm[5] == 'true':
                img_link = '/media/documents/' + asset_code + "_" + operator + "_" + time_millis + ".jpg"
            dep = Deployment.objects.filter(user=user)
            dep_path = dep[0].dep_path
            dep_name = dep[0].dep_name    
            location = getAddress(geoLoc,dep_name)
            model_name = 'Verification'
            #from django.db.models.loading import get_model
            #from django.utils.importlib import import_module
            from django.apps import apps
            from importlib import import_module
            from core.utils import alert_tm
            if status == 'Registered':
                model_name = 'Registration'
            Verification = apps.get_model(dep_path, model_name)

            status_code = getStatusCode(status)
            anomaly_reg = apps.get_model(dep_path, "AnomalyRegistrations")

            # check if company name is correct
            dep = Deployment.objects.filter(user=user)
            company_dep_name = dep[0].dep_name
            if company_dep_name != company_name:
                error_code = 4
                x = anomaly_reg(asset_code=asset_code,
                                scan_time=scan_time,
                                credential=credential,
                                orr_credential=int(orrcredential),
                                d1=d1,
                                d2=d2,
                                d3=d3,
                                h1=h1,
                                h2=h2,
                                h3=h3,
                                j1=j1,
                                j2=j2,
                                j3=j3,
                                angle=angle,
                                status=status_code,
                                geo_location=geoLoc,
                                street=location['street'],
                                locality=location['locality'],
                                city=location['city'],
                                state=location['state'],
                                postal_code=location['postal_code'],
                                country=location['country'],
                                operator=operator,
                                auth_code=scan_auth,
                                product_details=product_details,
                                bit_mask=bit_mask,
                                color_profile=color_profile,
                                image=img_link,
                                email_id=email_id,
                                company_name=company_name,
                                dispatch_id=dispatch_id,
                                comments=comments,
                                copy_proof=copy_proof)
                x.save()
                return render(request,'raw.html',{'data': error_codes[error_code],})

            # check if Registration Table is locked or unlocked
            with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
                data1 = json.load(f)
                s = data1["registration_lock"]
            if status_code == 1 and s == "True":
                error_code = 9
                x = anomaly_reg(asset_code=asset_code,
                                scan_time=scan_time,
                                credential=credential,
                                orr_credential=int(orrcredential),
                                d1=d1,
                                d2=d2,
                                d3=d3,
                                h1=h1,
                                h2=h2,
                                h3=h3,
                                j1=j1,
                                j2=j2,
                                j3=j3,
                                angle=angle,
                                status=status_code,
                                geo_location=geoLoc,
                                street=location['street'],
                                locality=location['locality'],
                                city=location['city'],
                                state=location['state'],
                                postal_code=location['postal_code'],
                                country=location['country'],
                                operator=operator,
                                auth_code=scan_auth,
                                product_details=product_details,
                                bit_mask=bit_mask,
                                color_profile=color_profile,
                                image=img_link,
                                email_id=email_id,
                                company_name=company_name,
                                dispatch_id=dispatch_id,
                                comments=comments,
                                copy_proof=copy_proof)
                x.save()
                return render(request,'raw.html',{'data': error_codes[error_code],})

            else:

                if credential == "External" and status_code == 1:
                    print("Exterrnal")
                    #from django.db.models.loading import get_model
                    from django.apps import apps
                    Registration = apps.get_model(dep_path, 'Registration')
                    Verification = apps.get_model(dep_path, 'Verification')
                    #dep_list = get_dep_list()
                    #dep = Deployment.objects.filter(user=user)
                    #dep_name = dep[0].dep_name

                    #New Dep_list code below
                    from core.utils import read_dep_list
                    dep_list = read_dep_list()
                    Loyalty_scan = dep_list["loyalty_scan"]
                    ##New Dep_list code end

                    #Loyalty_scan = True
                    if Loyalty_scan == "true":
                        print("Loyalty scan True")
                        ext_count = Registration.objects.filter(asset_code__exact=asset_code, credential="External", status=1).count()
                        int_cnt = Registration.objects.filter(asset_code__exact=asset_code, credential="Internal", status=1).count()
                        print(ext_count)
                        if ext_count == 0 and int_cnt > 0:
                            ext_count = 0
                            r = Registration.objects.filter(asset_code__exact=asset_code, credential="Internal", status=1)
                            r.delete()
                            x = Registration(asset_code=asset_code,
                                             scan_time=scan_time,
                                             credential=credential,
                                             orr_credential=int(orrcredential),
                                             d1=d1,
                                             d2=d2,
                                             d3=d3,
                                             h1=h1,
                                             h2=h2,
                                             h3=h3,
                                             j1=j1,
                                             j2=j2,
                                             j3=j3,
                                             angle=angle,
                                             status=status_code,
                                             geo_location=geoLoc,
                                             street=location['street'],
                                             locality=location['locality'],
                                             city=location['city'],
                                             state=location['state'],
                                             postal_code=location['postal_code'],
                                             country=location['country'],
                                             operator=operator,
                                             auth_code=scan_auth,
                                             product_details=product_details,
                                             bit_mask=bit_mask,
                                             color_profile=color_profile,
                                             image=img_link,
                                             email_id=email_id,
                                             company_name=company_name,
                                             dispatch_id=dispatch_id,
                                             comments=comments,
                                             copy_proof=copy_proof)
                            x.save()
                            error_code = 0
                            data_entry = False
                        elif ext_count > 0:
                            error_code = 7
                            data_entry = False
                            anomaly_reg = apps.get_model(dep_path, "AnomalyRegistrations")
                            x = anomaly_reg(asset_code=asset_code,
                                            scan_time=scan_time,
                                            credential=credential,
                                            orr_credential=int(orrcredential),
                                            d1=d1,
                                            d2=d2,
                                            d3=d3,
                                            h1=h1,
                                            h2=h2,
                                            h3=h3,
                                            j1=j1,
                                            j2=j2,
                                            j3=j3,
                                            angle=angle,
                                            status=status_code,
                                            geo_location=geoLoc,
                                            street=location['street'],
                                            locality=location['locality'],
                                            city=location['city'],
                                            state=location['state'],
                                            postal_code=location['postal_code'],
                                            country=location['country'],
                                            operator=operator,
                                            auth_code=scan_auth,
                                            product_details=product_details,
                                            bit_mask=bit_mask,
                                            color_profile=color_profile,
                                            image=img_link,
                                            email_id=email_id,
                                            company_name=company_name,
                                            dispatch_id=dispatch_id,
                                            comments=comments,
                                            copy_proof=copy_proof)
                            x.save()
                            with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
                                print("open file")
                                data1 = json.load(f)
                                l = data1["anomaly"]
                                if data1["anomaly"] == "False":
                                    data1["anomaly"] = "True"
                                    with open(PROJECT_PATH + 'smartDNA/static/json/settings.json', 'w', 777) as j:
                                        j.write(json.dumps(data1))
                        elif int_cnt == 0:
                            error_code = 14
                            data_entry = False
                            anomaly_reg = apps.get_model(dep_path, "AnomalyRegistrations")
                            x = anomaly_reg(asset_code=asset_code,
                                            scan_time=scan_time,
                                            credential=credential,
                                            orr_credential=int(orrcredential),
                                            d1=d1,
                                            d2=d2,
                                            d3=d3,
                                            h1=h1,
                                            h2=h2,
                                            h3=h3,
                                            j1=j1,
                                            j2=j2,
                                            j3=j3,
                                            angle=angle,
                                            status=status_code,
                                            geo_location=geoLoc,
                                            street=location['street'],
                                            locality=location['locality'],
                                            city=location['city'],
                                            state=location['state'],
                                            postal_code=location['postal_code'],
                                            country=location['country'],
                                            operator=operator,
                                            auth_code=scan_auth,
                                            product_details=product_details,
                                            bit_mask=bit_mask,
                                            color_profile=color_profile,
                                            image=img_link,
                                            email_id=email_id,
                                            company_name=company_name,
                                            dispatch_id=dispatch_id,
                                            comments=comments,
                                            copy_proof=copy_proof)
                            x.save()
                            with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
                                print("open file")
                                data1 = json.load(f)
                                l = data1["anomaly"]
                                if data1["anomaly"] == "False":
                                    data1["anomaly"] = "True"
                                    with open(PROJECT_PATH + 'smartDNA/static/json/settings.json', 'w', 777) as j:
                                        j.write(json.dumps(data1))
                        else:
                            error_code = 0
                            data_entry = False
                elif credential == "Internal" and status_code == 1:
                    print("Internal Again")
                    data_entry = False
                    anomaly_reg = apps.get_model(dep_path, "AnomalyRegistrations")
                    x = anomaly_reg(asset_code=asset_code,
                                    scan_time=scan_time,
                                    credential=credential,
                                    orr_credential=int(orrcredential),
                                    d1=d1,
                                    d2=d2,
                                    d3=d3,
                                    h1=h1,
                                    h2=h2,
                                    h3=h3,
                                    j1=j1,
                                    j2=j2,
                                    j3=j3,
                                    angle=angle,
                                    status=status_code,
                                    geo_location=geoLoc,
                                    street=location['street'],
                                    locality=location['locality'],
                                    city=location['city'],
                                    state=location['state'],
                                    postal_code=location['postal_code'],
                                    country=location['country'],
                                    operator=operator,
                                    auth_code=scan_auth,
                                    product_details=product_details,
                                    bit_mask=bit_mask,
                                    color_profile=color_profile,
                                    image=img_link,
                                    email_id=email_id,
                                    company_name=company_name,
                                    dispatch_id=dispatch_id,
                                    comments=comments,
                                    copy_proof=copy_proof)
                    x.save()
                    error_code = 10

                elif credential == "Internal" and status_code == 2:
                    #from django.db.models.loading import get_model
                    from django.apps import apps
                    Verification = apps.get_model(dep_path, 'Verification')
                    Registration = apps.get_model(dep_path, 'Registration')
                    #dep_list = get_dep_list()
                    #dep = Deployment.objects.filter(user=user)
                    #dep_name = dep[0].dep_name

                    #New Dep_list code below
                    from core.utils import read_dep_list
                    dep_list = read_dep_list()
                    Loyalty_scan = dep_list["loyalty_scan"]
                    ##New Dep_list code end

                    scan_time_dt = datetime.datetime.strptime(scan_time, '%Y-%m-%d %H:%M:%S')
                    time_dt = scan_time_dt - timedelta(days=30)
                    try:
                        loyalty_int_count = Verification.objects.filter(asset_code__exact=asset_code, status=2, credential=credential).count()
                    except:
                        loyalty_int_count = 0
                    try:
                        loyalty_ext = Verification.objects.filter(asset_code__exact=asset_code, status=2, credential="External").order_by("-id")[0]
                        loyalty_ext_count = 1
                    except:
                        loyalty_ext_count = 0
                    if Loyalty_scan == "false":
                        loyalty_int_count = 0
                        
                    if loyalty_int_count > 0:
                        error_code = 11  #already claimed loyalty
                        data_entry = False
                    elif loyalty_ext_count > 0 and (loyalty_ext.scan_time < time_dt):
                        data_entry = False
                        error_code = 12  #loyalty timw window expired
                    elif Registration.objects.filter(asset_code__exact=asset_code, credential="External", status=1).count() == 0:
                        #from django.db.models.loading import get_model
                        from django.apps import apps
                        if Loyalty_scan == "true":
                            error_code = 15
                            data_entry = False
                            print("Loyalty Cannot be claimed if external registration not done")
                    else:
                        error_codes = 13
                        r = Registration.objects.filter(asset_code__exact=asset_code, credential="External", status=1)[0]
                        r.h1 = '100'
                        r.save()
                if status_code == 2:
                    Registration = apps.get_model(dep_path, 'Registration')
                    try:
                        r = Registration.objects.filter(asset_code__exact=asset_code, status=1)[0]
                        if (abs(float(h2) - float(r.h2)) >= 2.0 or abs(float(h3) - float(r.h3)) >= 5.0):
                            status_code = 15
                    except:
                        print("No Registration found!")

                if status_code in (3, 4, 5, 8, 12, 15):

                    alert_tm(asset_code, status, scan_time, location, operator, company_name, dep_path, get_model)
                save_data = import_module(dep_path + '.save_data')
                Verification = apps.get_model(dep_path, model_name)
                if status_code == 1 and Verification.objects.filter(asset_code__exact=asset_code, status=1).count() > 0 and data_entry != False:
                    error_code = 7
                elif data_entry == True:
                    #Snehith code start
                    print ("Saving data")
                    print ("Status ", status)
                    if (status == 'Verified'):
                       try:
                        va_count = Verification.objects.filter(asset_code=asset_code,status = 17).count()
                        print (va_count)
                        if va_count>0:
                           for n in Verification.objects.filter(asset_code=asset_code,status=17):
                              n.status = 19
                              n.save()
                              print ("Appless scan status changed")
                       except:
                        print ("No Appless Verification Data")
                       t_id = save_data.saveData(asset_code, scan_time, time_millis, credential, int(orrcredential), d1, d2, d3, h1, h2, h3, angle,
                                              status, status_code, geoLoc, location['street'], location['locality'], location['city'],
                                              location['state'], location['postal_code'], location['country'], operator, username, password,
                                              scan_auth, product_details, bit_mask, color_profile, img_link, email_id, company_name, dispatch_id,
                                              comments, copy_proof, j1, j2, j3)
                    else:
                       t_id = save_data.saveData(asset_code, scan_time, time_millis, credential, int(orrcredential), d1, d2, d3, h1, h2, h3, angle,
                                              status, status_code, geoLoc, location['street'], location['locality'], location['city'],
                                              location['state'], location['postal_code'], location['country'], operator, username, password,
                                              scan_auth, product_details, bit_mask, color_profile, img_link, email_id, company_name, dispatch_id,
                                              comments, copy_proof, j1, j2, j3)
                    #snehith code end

                    if nfc_id == 'NA' and nfc_data == 'NA':
                        print("Non NFC mode")
                    else:
                        try:
                            NFC = apps.get_model(dep_path, "NFC")
                            NFC(asset_code=asset_code, nfc_id=nfc_id, nfc_data=nfc_data, status=status_code, scan_time=scan_time).save()
                        except:
                            print("Duplicate nfc data")
                    if error_code != 13:
                        error_code = 0
        else:
            error_code = 1
    else:
        error_code = 2
    print(error_codes[error_code])
    return render(request,'raw.html',{'data': error_codes[error_code],})


@csrf_exempt
def mv_register(request):
    data = ""
    error_code = 0
    global error_codes
    print('Registering machine vision data')
    username = request.POST['username']
    password = request.POST['password']
    record = request.POST['data']
    temp_record = json.loads(record)
    user = authenticate(username=username, password=password)
    if user is None:
        return render(request,'raw.html',{'data': error_codes[6],})
    dep = Deployment.objects.filter(user=user)
    dep_path = dep[0].dep_path
    #from django.db.models.loading import get_model
    from django.apps import apps
    obj_list_reg = []
    for records in temp_record:
        print("333333333")
        img_link = "/media/documents/signature-not-found-4.png"
        status = records['status']
        asset_code = records['asset_code']
        records['orr_credential'] = 0
        records['geo_location'] = records['location']
        records['product_details'] = records['productDetails']
        records['image'] = "/media/documents/signature-not-found-4.png"
        records['comments'] = "NA"
        records['street'] = "NA"
        records['locality'] = "NA"
        records['city'] = "NA"
        records['state'] = "NA"
        records['postal_code'] = "NA"
        records['country'] = "NA"
        records['image'] = img_link
        records['dispatch_id'] = "NA"
        records['comments'] = "NA"
        del records['productDetails']
        del records['location']
        del records['orrcredential']
        from smartdna.models import Registration
        try:
            regCount = 0
            if status == 1:
                regCount = Registration.objects.filter(asset_code=asset_code, status=1).count()
            if status == 1 and regCount > 0:
                alreadyReg = True
            else:
                if status == 1:
                    Registration = apps.get_model(dep_path, "Registration")
                    v = Registration(**records)
                    obj_list_reg.append(v)
                    print("2222222222")
        except:
            inconsistent = True
            print("error appending machine vision data ")
    try:
        print("Bulk create running..")
        if obj_list_reg > 0:
            Registration.objects.bulk_create(obj_list_reg, batch_size=10000)
            error_code = 0
        if inconsistent:
            error_code = 8
        else:
            error_code = 0
    except:
        print("bulk upload error")

    return render(request,'raw.html',{'data': error_codes[error_code],})


def monitoring(request):
    context={}
    return render(request,'monitoring.html',context)
    #return render_to_response('monitoring.html', context_instance=RequestContext(request))


def get_ip(request):
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    if xff:
        return xff.split(',')[0]
    return request.META.get('REMOTE_ADDR')


def get_port(request):
    if 'SERVER_PORT' in request.META:
        return request.META['SERVER_PORT']
    else:
        return None


def live_chart_data(request):
    try:
        data = chartData.objects.all().order_by('-id')
        rRows = data[0].rRows
        vRows = data[0].vRows
        tRows = data[0].tRows
        dRows = data[0].dRows
        eRows = data[0].eRows
        aRows = data[0].aRows

        raw_string = '{"cols": [{"id":"","label":"Topping","pattern":"","type":"string"},{"id":"","label":"Slices","pattern":"","type":"number"}],"rows": [{"c":[{"v":"Registered","f":null},{"v":%s,"f":null}]},{"c":[{"v":"Tampered","f":null},{"v":%s,"f":null}]},{"c":[{"v":"Discrepant","f":null},{"v":%s,"f":null}]},{"c":[{"v":"Verified","f":null},{"v":%s,"f":null}]},{"c":[{"v":"Label Error","f":null},{"v":%s,"f":null}]},{"c":[{"v":"Released","f":null},{"v":%s,"f":null}]}]}' % (
            rRows, tRows, dRows, vRows, eRows, aRows)
        return HttpResponse(raw_string, content_type="application/json")
    except:
        return HttpResponse('none', content_type="application/json")


def dashboard(request):
    from django.db.models.loading import get_model, get_app, get_models
    from django.apps import apps
    try:
        dep = Deployment.objects.filter(user=request.user)
        dep_path = dep[0].dep_path
        Verification = apps.get_model(dep_path, 'Verification')
        ActivityLog = apps.get_model(dep_path, 'ActivityLog')
        from core.models import Logger
        activity_data = ActivityLog.objects.all().order_by("-activity_time")[:10]
        last_login = Logger.objects.all().order_by("-login_time")[0]
        return render(request,'admin/dashboard.html',{'last_login': last_login,'activity_data': activity_data},)
    except:
        return HttpResponseRedirect("/admin/")


@csrf_exempt
def upload_image(request):
    print("image file")
    if request.method == 'POST':
        print("posted")
        username = request.POST['username']
        password = request.POST['password']
        myfile = request.FILES['myfile']
        filename = myfile.name
        print(filename, username, password)
        user = authenticate(username=username, password=password)
        if user is not None:
            fd = open(PROJECT_PATH + 'smartDNA/media/documents/' + filename, 'wb+', 777)
            print("open file object")
            for chunk in myfile.chunks():
                fd.write(chunk)
            fd.close()
            print(filename, "Uploaded Successfully")
            return HttpResponse("OK")
        else:
            return HttpResponse("Invalid User")
    else:
        return HttpResponse("Not Ok")


@csrf_exempt
def upload_postmortem_image(request):
    print("upload post mortem image")
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        myfile = request.FILES['myfile']
        filename = myfile.name
        print(filename, username, password)
        user = authenticate(username=username, password=password)
        if user is not None:
            print("uploading")
            asset_code, username, time_millis, ctwext = filename.split('|')
            case_type, ext = ctwext.split('.')
            scan_time = datetime.datetime.fromtimestamp(float(time_millis) / 1e3).strftime('%Y-%m-%d %H:%M:%S')
            fd = open(PROJECT_PATH + 'smartDNA/media/postmortem_image/' + filename, 'wb+', 0o0777)
            print ('protjec path =',PROJECT_PATH)
            imagefile = '/postmortem_image/' + filename
            print('imagefilepath='+ imagefile)
            dep = Deployment.objects.filter(user=user)
            dep_path = dep[0].dep_path
            #from django.db.models.loading import get_model
            from django.apps import apps
            PostmortemImage = apps.get_model(dep_path, 'PostmortemImage')
            print ('dep_pah_is '+dep_path)
            #print ('fd paht is '+fd)
            imdoc = PostmortemImage(asset_code=asset_code, scan_time=scan_time, case_type=case_type, imagefile=imagefile)
            imdoc.save()
            for chunk in myfile.chunks():
                fd.write(chunk)
            fd.close()
            print("upload success!")
            return HttpResponse("OK")
        else:
            return HttpResponse("Invalid User")
    else:
        return HttpResponse("Not Ok")


@csrf_exempt
def anomalyReg(request):
    print("Trying to post anomaly")
    error_code = 0
    global error_codes
    if request.method == "POST":
        print("Anomaly posted")
        form = AnomalyForm(request.POST)  # A form bound to the POST data
        if form.is_valid():  # All validation rules pass
            print("Anomaly valid post")
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            asset_code = form.cleaned_data['asset_code']
            scan_time = str(datetime.datetime.now())
            operator = form.cleaned_data['operator']
            location = form.cleaned_data['location']
            print(asset_code, operator)
            ostatus = ""
            user = authenticate(username=username, password=password)
            if user is not None:
                dep = Deployment.objects.filter(user=user)
                dep_path = dep[0].dep_path
                #from django.db.models.loading import get_model
                from django.apps import apps
                Anomaly = apps.get_model(dep_path, 'Anomaly')
                anomaly = Anomaly(asset_code=asset_code, scan_time=scan_time, operator=operator, location=location)
                anomaly.save()
                error_code = 0
            else:
                error_code = 6
        else:
            error_code = 1
    else:
        error_code = 2
    return render(request,'raw.html',{'data': error_codes[error_code],})


def support(request):
    with open(PROJECT_PATH + 'smartDNA/media/patrol-monitoring-application-guide.pdf', 'r') as pdf:
        response = HttpResponse(pdf.read(), content_type='application/pdf')
        response['Content-Disposition'] = 'inline;filename=patrol-monitoring-application-guide.pdf'
        return response
    pdf.closed


def analytics(request):
    data = "Feature on Demand"
    return render(request,'admin/analytics.html',{'data': data,})


def audit_monitoring(request):
    username = request.user
    dep = Deployment.objects.filter(user=username)
    dep_path = dep[0].dep_path
    url_path = "/admin/" + dep_path + "/verification/"
    return HttpResponseRedirect(url_path)

def bitmask_registrations(request):
    username = request.user
    dep = Deployment.objects.filter(user=username)
    dep_path = dep[0].dep_path
    url_path = "/admin/" + dep_path + "/bitmaskregistrations/"
    return HttpResponseRedirect(url_path)

def appless_verification(request):
    username = request.user
    dep = Deployment.objects.filter(user=username)
    dep_path = dep[0].dep_path
    url_path = "/admin/" + dep_path + "/applessverification/"
    return HttpResponseRedirect(url_path)

def anomaly_registrations(request):
    username = request.user
    dep = Deployment.objects.filter(user=username)
    dep_path = dep[0].dep_path
    url_path = "/admin/" + dep_path + "/anomalyregistrations/"
    return HttpResponseRedirect(url_path)


def registration_monitoring(request):
    username = request.user
    dep = Deployment.objects.filter(user=username)
    dep_path = dep[0].dep_path
    url_path = "/admin/" + dep_path + "/registration/"
    return HttpResponseRedirect(url_path)


def scanAlert_monitoring(request):
    username = request.user
    dep = Deployment.objects.filter(user=username)
    dep_path = dep[0].dep_path
    url_path = "/admin/" + dep_path + "/scanalertdetails/"
    return HttpResponseRedirect(url_path)


def cmonitoring(request):
    username = request.user
    dep = Deployment.objects.filter(user=username)
    dep_path = dep[0].dep_path
    #from django.db.models.loading import get_model
    from django.apps import apps
    Verification = apps.get_model(dep_path, 'Verification')
    if request.method == 'POST':
        form = DateRangeForm(request.POST)
        if form.is_valid():
            d1 = form.cleaned_data['day1']
            d2 = (form.cleaned_data['day2'] + datetime.timedelta(days=1))
            #store = form.cleaned_data['Store']
            if d1 < d2:
                nosort = "Remove Filter"
                vdata = Verification.objects.filter(scan_time__range=(d1, d2)).order_by('-scan_time')
                c = str(vdata.count())
                paginator = Paginator(vdata, 20)
                page = request.GET.get('page')
                try:
                    data = paginator.page(page)
                except PageNotAnInteger:
                    data = paginator.page(1)
                except EmptyPage:
                    data = paginator.page(paginator.num_pages)
                total_records = "Total records: " + c
                return render(request,'admin/cmonitoring.html',{'data': data,'form': form,'pdata': vdata,'nosort': nosort,"total_records": total_records},)
            else:
                vdata = Verification.objects.all().order_by('-scan_time')
                c = str(vdata.count())
                paginator = Paginator(vdata, 20)
                page = request.GET.get('page')
                try:
                    data = paginator.page(page)
                except PageNotAnInteger:
                    data = paginator.page(1)
                except EmptyPage:
                    data = paginator.page(paginator.num_pages)
                total_records = "Total records: " + c
                nosort = "Remove Filter"
                wrange = "Incorrect date range-no filter applied"
                return render(request,'admin/cmonitoring.html', {
                    'data': data,
                    'pdata': vdata,
                    'form': form,
                    'wrange': wrange,
                    'nosort': nosort,
                    "total_records": total_records
                },)
        else:
            vdata = Verification.objects.all().order_by('-scan_time')
            c = str(vdata.count())
            paginator = Paginator(vdata, 20)
            page = request.GET.get('page')
            try:
                data = paginator.page(page)
            except PageNotAnInteger:
                data = paginator.page(1)
            except EmptyPage:
                data = paginator.page(paginator.num_pages)
            total_records = "Total records: " + c
            nosort = "Remove Filter"
            error_message = "Invalid date-no filter applied"
            form = DateRangeForm()
            return render(request,'admin/cmonitoring.html', {
                'data': data,
                'pdata': vdata,
                'error_message': error_message,
                'form': form,
                'nosort': nosort,
                "total_records": total_records
            },)
    else:
        vdata = Verification.objects.all().order_by('-scan_time')
        c = str(vdata.count())
        total_records = "Total records: " + c
        paginator = Paginator(vdata, 20)
        page = request.GET.get('page')
        form = DateRangeForm()
        try:
            data = paginator.page(page)
        except PageNotAnInteger:
            data = paginator.page(1)
        except EmptyPage:
            data = paginator.page(paginator.num_pages)
        return render(request,'admin/cmonitoring.html', {
            'data': data,
            'pdata': vdata,
            'form': form,
            "total_records": total_records
        },)


def scanmonitoring(request):
    username = request.user
    dep = Deployment.objects.filter(user=username)
    dep_path = dep[0].dep_path
    print(dep_path)
    #from django.db.models.loading import get_model
    from django.apps import apps
    from django.db import connection
    cursor = connection.cursor()
    Verification = apps.get_model(dep_path, 'Verification')
    d1 = datetime.date.today() - datetime.timedelta(days=30)
    d2 = datetime.date.today() + datetime.timedelta(days=1)
    cursor.execute(
        '''select asset_code, ver_count from (select asset_code, count(asset_code) as ver_count from smartdna_verification where status != 1 group by asset_code) sq where sq.ver_count >10'''
    )
    assets = cursor.fetchall()
    #asset_list=[]
    pdata = []
    title = 'Scan Analysis'
    for p in assets:
        #asset_list.append(p[0])
        try:
            v = Verification.objects.filter(asset_code=p[0], scan_time__range=(d1, d2)).exclude(status=1).order_by('-scan_time')[0]
            pdata.append(v)
        except:
            print('no records in selected criteria')
    if request.method == 'POST':
        form = ScanAnalysisForm(request.POST)
        if form.is_valid():
            d1 = form.cleaned_data['day1']
            d2 = (form.cleaned_data['day2'] + datetime.timedelta(days=1))
            scan_count = str(form.cleaned_data['scan_count'])
            #store = form.cleaned_data['Store']
            if d1 < d2:
                cursor.execute(
                    '''select asset_code, ver_count from (select asset_code, count(asset_code) as ver_count from smartdna_verification where status != 1 group by asset_code) sq where sq.ver_count >%s'''
                    % (scan_count))
                assets = cursor.fetchall()
                #asset_list=[]
                pdata = []
                for p in assets:
                    #asset_list.append(p[0])
                    try:
                        v = Verification.objects.filter(asset_code=p[0], scan_time__range=(d1, d2)).exclude(status=1).order_by('-scan_time')[0]
                        pdata.append(v)
                    except:
                        print('no records in selected criteria')
                #print pdata
                paginator = Paginator(pdata, 50)
                page = request.GET.get('page')
                try:
                    data = paginator.page(page)
                except PageNotAnInteger:
                    data = paginator.page(1)
                except EmptyPage:
                    data = paginator.page(paginator.num_pages)
                total_records = str(len(pdata))
                #return render_to_response('admin/scanmonitoring.html', {
                #    'data': data,
                #    'form': form,
                #    'pdata': pdata,
                #    'total_records': total_records,
                #    'title': title
                #},
                 #                         context_instance=RequestContext(request))
                context={}
                return render(request,'admin/scanmonitoring.html',{'data':data,'form':form,'pdata':pdata,'total_records':total_records,'title':title},context)
            else:
                total_records = str(len(pdata))
                wrange = "Incorrect date range "
                #return render_to_response('admin/scanmonitoring.html', {
                 #   'pdata': pdata,
                  #  'form': form,
                  #  'wrange': wrange,
                  #  'total_records': total_records,
                  #  'title': title
               # }, context_instance=RequestContext(request))
                context = {}
                return render(request,'admin/scanmonitoring.html',{'pdata':pdata,'form':form,'wrange':wrange,'total_records':total_records,'title':title},context)
        else:
            error_message = "Invalid date entered"
            total_records = str(len(pdata))
            form = ScanAnalysisForm()
            return render(request,'admin/scanmonitoring.html', {
                'pdata': pdata,
                'error_message': error_message,
                'form': form,
                'total_records': total_records,
                'title': title
            },)
    else:
        d1 = datetime.date.today() - datetime.timedelta(days=30)
        d2 = datetime.date.today() + datetime.timedelta(days=1)
        cursor.execute(
            '''select asset_code, ver_count from (select asset_code, count(asset_code) as ver_count from smartdna_verification where status != 1 group by asset_code) sq where sq.ver_count >10'''
        )
        assets = cursor.fetchall()
        #asset_list=[]
        pdata = []
        for p in assets:
            #asset_list.append(p[0])
            try:
                v = Verification.objects.filter(asset_code=p[0], scan_time__range=(d1, d2)).exclude(status=1).order_by('-scan_time')[0]
                pdata.append(v)
            except:
                print('no records in selected criteria')
        paginator = Paginator(pdata, 50)
        page = request.GET.get('page')
        form = ScanAnalysisForm()
        try:
            data = paginator.page(page)
        except PageNotAnInteger:
            data = paginator.page(1)
        except EmptyPage:
            data = paginator.page(paginator.num_pages)
        total_records = str(len(pdata))
        #return render_to_response('admin/scanmonitoring.html', {
        #    'data': data,
         #   'pdata': pdata,
          #  'form': form,
          #  'total_records': total_records,
          #  'title': title
        #}, context_instance=RequestContext(request))
        context = {}
        return render(request,'admin/scanmonitoring.html',{'data': data, 'pdata': pdata,'form': form,'total_records': total_records,'title': title}, context)

def asset_status(request, code):
    username = request.user
    dep = Deployment.objects.filter(user=username)
    dep_path = dep[0].dep_path
    print(dep_path)
    #from django.db.models.loading import get_model
    from django.apps import apps
    Verification = apps.get_model(dep_path, 'Verification')
    data = Verification.objects.filter(asset_code__exact=code).order_by('-scan_time')
    asset_code = code
    total_records = str(data.count())  #+" records"
    return render(request,'admin/asset_status.html', {
        'data': data,
        'asset_code': asset_code,
        'total_records': total_records
    },)


def orr_status(request, asset_code):
    username = request.user
    dep = Deployment.objects.filter(user=user)
    dep_path = dep[0].dep_path
    print(dep_path)
    #from django.db.models.loading import get_model
    from django.apps import apps
    OrrVerification = apps.get_model(dep_path, 'OrrVerification')
    pdata = OrrVerification.objects.filter(asset_code=asset_code, image_type="Audit").order_by('-id')
    vdata = OrrVerification.objects.filter(asset_code=asset_code, image_type="Audit").order_by('-id')
    c = str(vdata.count())
    nosort = "Remove Filter"
    error_message = ""
    if vdata.count() < 1:
        error_message = "NO Reocrds Found!"
    total_records = "Total Records: " + c
    paginator = Paginator(vdata, 24)
    page = request.GET.get('page')
    try:
        data = paginator.page(page)
    except PageNotAnInteger:
        data = paginator.page(1)
    except EmptyPage:
        data = paginator.page(paginator.num_pages)
    return render(request,'admin/orr_status.html', {
        'data': data,
        'pdata': pdata,
        'error_message': error_message,
        'nosort': nosort,
        'total_records': total_records
    },)


def batch_report(request):
    from django.apps import apps
    from smartdna.models import Loyalty
    username = request.user
    dep = Deployment.objects.filter(user=username)
    dep_path = dep[0].dep_path
    #from django.db.models.loading import get_model
    Verification = apps.get_model(dep_path, 'Verification')
    title = 'Batch Report'
    if request.method == 'POST':
        message = ""
        form = BatchReportForm(request.POST)
        if form.is_valid():
            try:
                prefix = str(form.cleaned_data['batch_prefix'])
                start = str(form.cleaned_data['first_batch_id'])
                end = str(form.cleaned_data['last_batch_id'])
                start_date = form.cleaned_data['start_date']
                end_date = (form.cleaned_data['end_date'] + datetime.timedelta(days=1))
                status = form.cleaned_data['status']
                action = form.cleaned_data['action']
                if not prefix:
                    prefix = ""
                if int(status) == 1:
                    Verification = apps.get_model(dep_path, 'Registration')
                import xlwt
                book = xlwt.Workbook()
                sheet1 = book.add_sheet('sheet1')
                if start_date < end_date:
                    if len(start) == len(end):
                        if (int(end) > int(start)):
                            data = []
                            i = 0
                            for ids in range(int(start), int(end) + 1):
                                asset_id = str(ids).zfill(len(str(start)))
                                print("asset id ", asset_id)
                                if not Verification.objects.filter(asset_code=prefix + asset_id, status=status,
                                                               scan_time__range=(start_date, end_date)).exists():
                                    sheet1.write(i, 0, prefix + asset_id)
                                    data.append(prefix + asset_id)
                                    i = i + 1
                            if i > 0:
                                if action == "View":
                                    # return render_to_response('admin/batch_report.html', {
                                    #    'form': form,
                                    #    'message': message,
                                    #    'data': data,
                                    #    'title': title
                                    #},
                                     #                         context_instance=RequestContext(request))
                                    context ={}
                                    return render(request,'admin/batch_report.html',{'form':form,'message':message,'data':data,'title':title},context)
                                else:
                                    response = HttpResponse(content_type='application/vnd.ms-excel')
                                    response['Content-Disposition'] = 'attachment; filename=missing-ids.xls'
                                    book.save(response)
                                    return response
                            else:
                                uptodate_message = "Complete batch exist in database under provided filter"
                                form = BatchReportForm()
                                return render(request,'admin/batch_report.html', {
                                    'form': form,
                                    'uptodate_message': uptodate_message,
                                    'title': title
                                },)
                        else:
                            message = "Batch End ID should be greater than Batch Start ID"
                            form = BatchReportForm()
                            return render(request,'admin/batch_report.html', {
                                'form': form,
                                'message': message,
                                'title': title
                            },)
                    else:
                        message = "Invalid batch: Use same length for start and end ids. Use '0' to prepend."
                        form = BatchReportForm()
                        return render(request,'admin/batch_report.html', {
                            'form': form,
                            'message': message,
                            'title': title
                        },)
                else:
                    message = "To date should be greater than or equal to From date"
                    form = BatchReportForm()
                    return render(request,'admin/batch_report.html', {
                        'form': form,
                        'message': message,
                        'title': title
                    },)
            except ValueError:
                message = "Invalid Entry"
                form = BatchReportForm()
                return render(request,'admin/batch_report.html', {
                    'form': form,
                    'message': message,
                    'title': title
                },)
        else:
            message = "Invalid Entry"
            form = BatchReportForm()
            return render(request,'admin/batch_report.html', {
                'form': form,
                'message': message,
                'title': title
            },)
    else:
        form = BatchReportForm()
        #return render_to_response('admin/batch_report.html', {'form': form, 'title': title}, context_instance=RequestContext(request))
        context = {}
        return render(request,'admin/batch_report.html', {'form': form, 'title': title}, context)



def postmortem_status(request, asset_code):
    username = request.user
    dep = Deployment.objects.filter(user=username)
    dep_path = dep[0].dep_path
    print(dep_path)
    #from django.db.models.loading import get_model
    from django.apps import apps
    PostmortemImage = apps.get_model(dep_path, 'PostmortemImage')
    vdata = PostmortemImage.objects.filter(asset_code__exact=asset_code).order_by('-scan_time')
    c = str(vdata.count())
    total_records = "Total records: " + c
    paginator = Paginator(vdata, 20)
    page = request.GET.get('page')
    try:
        data = paginator.page(page)
    except PageNotAnInteger:
        data = paginator.page(1)
    except EmptyPage:
        data = paginator.page(paginator.num_pages)
    return render(request,'admin/postmortem_status.html', {
        'data': data,
        'pdata': vdata,
        "total_records": total_records
    },)


def download_mediabook(request):
    dep = Deployment.objects.filter(user=request.user)
    dep_path = dep[0].dep_path
   # from django.db.models.loading import get_model
    from django.apps import apps
    Verification =apps.get_model(dep_path, 'Verification')
    Registration = apps.get_model(dep_path, 'Registration')
    ActivityLog = apps.get_model(dep_path, 'ActivityLog')
    title = 'Export Media'
    from core.utils import get_ip, get_address
    if request.method == 'POST':
        form = DateRangeForm(request.POST)
        if form.is_valid():
            username = str(request.user)
            d1 = form.cleaned_data['day1']
            d2 = form.cleaned_data['day2']
            status = form.cleaned_data['status']
            if d1 <= d2:
                if status == 'Registration':
                    queryset = Registration.objects.filter(scan_time__range=(d1, d2)).order_by(
                        '-scan_time')  #+datetime.timedelta(days=1))).order_by('-scan_time')
                elif status == 'Verification':
                    queryset = Verification.objects.filter(scan_time__range=(d1, d2)).order_by('-scan_time').exclude(status=1)
                print("counter:", queryset.count())
                if queryset.count() > 0 and queryset.count() < 10000:
                    c = get_address(request)
                    response = export_media2(queryset, username)
                    al = ActivityLog(staff=str(request.user),
                                     activity_time=datetime.datetime.strftime(datetime.datetime.now(), '%Y-%m-%d %H:%M:%S'),
                                     ip_address=get_ip(request),
                                     city=c['city'],
                                     postal_code=c['postal_code'],
                                     remark="media records exported!")
                    al.save()
                    return response
                elif queryset.count() > 10000:
                    message = "File size for this range will be too big to export, please select lower date-time range"
                    return render(request,'admin/export_media.html', {
                        'form': form,
                        'message': message,
                        'title': title
                    },)
                else:
                    message = "No data found with in the range!"
                    #return render_to_response('admin/export_media.html', {
                   #     'form': form,
                  #      'message': message,
                 #       'title': title
                #    },
               #                               context_instance=RequestContext(request))
                    context = {}
                    return render(request,'admin/export_media.html',{'form':form,'message':message,'title':title},context)
            else:
                message = "Invalid date-time entry"
               # return render_to_response('admin/export_data.html', {
               #     'form': form,
               #     'message': message,
                #    'title': title
               # },
                                      #    context_instance=RequestContext(request))
                context={}
                return render(request,'admin/export_data.html', {
                    'form': form,
                    'message': message,
                    'title': title
                },context)
        else:
            message = "Invalid date-time entry"
            return render(request,'admin/export_data.html', {
                'form': form,
                'message': message,
                'title': title
            },)
    else:
        form = DateRangeForm()
        context={}
        return render(request,'admin/export_media.html',{'form':form, 'title':title},context)
#        return render_to_response('admin/export_media.html', {'form': form, 'title': title}, context_instance=RequestContext(request))


from core.utils import queryset_to_workbook


def download_workbook(request):
    dep = Deployment.objects.filter(user=request.user)
    dep_path = dep[0].dep_path
    from smartdna.models import Loyalty
    #from django.db.models.loading import get_model
    Verification = apps.get_model(dep_path, 'Verification')
    Registration = apps.get_model(dep_path, 'Registration')
    ActivityLog = apps.get_model(dep_path, 'ActivityLog')
    title = 'Export Data'
    from core.utils import get_ip, get_address
    if request.method == 'POST':
        form = DateRangeForm(request.POST)
        if form.is_valid():
            d1 = form.cleaned_data['day1']
            d2 = form.cleaned_data['day2']
            status = form.cleaned_data['status']
            if d1 <= d2:
                if status == 'Registration':
                    print('Registration')
                    queryset = Registration.objects.filter(scan_time__range=(d1, d2)).order_by(
                        '-scan_time')  #+datetime.timedelta(days=1))).order_by('-scan_time')
                elif status == 'Verification':
                    print('Verification')
                    queryset = Verification.objects.filter(scan_time__range=(d1, d2)).order_by('-scan_time').exclude(status=1)
                columns = ('asset_code', 'scan_date', 'scan_time', 'status', 'city', 'auth_code', 'product_details', 'dispatch_id', 'operator',
                           'bit_mask', 'image')
                ##SNEHITH LOYALTY
                if status == "Loyalty":
                    print("Loyalty")
                    queryset = Loyalty.objects.filter(scan_time__range=(d1,d2),loyalty_enabled=True,loyalty_claimed=True).order_by('-scan_time')
                    columns = ('asset_code','sku','scan_time','phone_number','loyalty_enabled','loyalty_claimed')
                ##Snehith Loyalty END
                print("counter:", queryset.count())
                if queryset.count() > 0 and queryset.count() < 65535:
                    c = get_address(request)
                    message = "Total " + str(queryset.count()) + " records found in provided range"
                    workbook = queryset_to_workbook(queryset, columns)
                    response = HttpResponse(content_type='application/vnd.ms-excel')
                    response['Content-Disposition'] = 'attachment; filename="export_data.xls"'
                    workbook.save(response)
                    al = ActivityLog(staff=str(request.user),
                                     activity_time=datetime.datetime.strftime(datetime.datetime.now(), '%Y-%m-%d %H:%M:%S'),
                                     ip_address=get_ip(request),
                                     city=c['city'],
                                     postal_code=c['postal_code'],
                                     remark="data records exported!")
                    al.save()
                    if 'Display' in request.POST:
                        return render(request,'admin/export_data.html', {
                            'form': form,
                            'message': message,
                            'title': title
                        },)
                    else:
                        return response
                elif queryset.count() > 65536:
                    if 'Display' in request.POST:
                        message = "Total " + str(queryset.count()) + " records found in provided range"
                    else:
                        message = "File size for this range will be too big to export, please select lower date-time range"
                    return render(request,'admin/export_data.html', {
                        'form': form,
                        'message': message,
                        'title': title
                    },)
                else:
                    message = "No data found with in the range!"
                    #return render_to_response('admin/export_data.html', {
                    #    'form': form,
                    #    'message': message,
                    #    'title': title
                    #},
                    #                          context_instance=RequestContext(request))
                    context={}
                    return render(request,'admin/export_data.html', {
                        'form': form,
                        'message': message,
                        'title': title
                    },context)
            else:
                message = "Invalid date-time entry"
            return render(request,'admin/export_data.html', {
                'form': form,
                'message': message,
                'title': title
            },)
        else:
            message = "Invalid date-time entry"
            return render(request,'admin/export_data.html', {
                'form': form,
                'message': message,
                'title': title
            },)
    else:
        form = DateRangeForm()
        context = {}
        #return render_to_response('admin/export_data.html', {'form': form, 'title': title}, context_instance=RequestContext(request))
        return render(request,'admin/export_data.html',{'form': form,'title' : title},context)

def settings(request):
    url_path = "/admin/core/configuration/"
    return HttpResponseRedirect(url_path)


def nfc_monitoring(request):
    username = request.user
    dep = Deployment.objects.filter(user=username)
    dep_path = dep[0].dep_path
    url_path = "/admin/" + dep_path + "/nfc/"
    return HttpResponseRedirect(url_path)


def detail_view_verification(request, id):
    username = request.user
    dep = Deployment.objects.filter(user=username)
    dep_path = dep[0].dep_path
#    from django.db.models.loading import get_model
    Verification = apps.get_model(dep_path, "Verification")
    data = Verification.objects.filter(id__exact=id)
    return render(request,'admin/detail_view.html', {'data': data},)


def detail_view_registration(request, code):
    username = request.user
    dep = Deployment.objects.filter(user=username)
    dep_path = dep[0].dep_path
#    from django.db.models.loading import get_model
    Registration = apps.get_model(dep_path, "Registration")
    asset_code = code[:-1]  # last digit is for status_code
    status_code = code[-1]
    data = Registration.objects.filter(asset_code__exact=asset_code, status=status_code)
    return render(request,'admin/detail_view.html', {'data': data},)


def settings_configure(request):
    if request.method == 'POST':
        message = ""
        form = SettingsForm(request.POST)
        print("form object")
        if form.is_valid():
            dep_name = str(form.cleaned_data['dep_name'])
            dep_type = str(form.cleaned_data['dep_type'])
            email_host = str(form.cleaned_data['email_host'])
            email_port = str(form.cleaned_data['email_port'])
            email_username = str(form.cleaned_data['email_username'])
            email_password = str(form.cleaned_data['email_password'])
            data = {}
            data['email_host'] = email_host
            data['email_port'] = email_port
            data['email_username'] = email_username
            data['email_password'] = email_password
            data['dep_name'] = dep_name
            data['dep_type'] = dep_type
            print(dep_name, dep_type, email_host, email_port, email_username, email_password)
            print(data)
            # Writing JSON data
            from core.get_json import getJSON
            getJSON(email_host, email_port, email_username, email_password, dep_name, dep_type)
            return HttpResponseRedirect("/settings/")
        else:
            message = "Invalid Entry"
            form = SettingsForm()
            return render(request,'admin/settings_configure.html', {
                'form': form,
                'message': message,
            },)
    else:
        form = SettingsForm()
        return render(request,'admin/settings_configure.html', {
            'form': form,
        },)

def get_cell_string(cell):
    try:
        if not cell.value or cell.ctype == xlrd.XL_CELL_BLANK or cell.ctype == xlrd.XL_CELL_ERROR:
            return None
        elif cell.ctype == xlrd.XL_CELL_BOOLEAN:
            return 1 if cell.value else 0
        elif cell.ctype == xlrd.XL_CELL_DATE or cell.ctype == xlrd.XL_CELL_TEXT:
            return str(cell.value)
        elif cell.ctype == xlrd.XL_CELL_EMPTY:
            return ""
        elif cell.ctype == xlrd.XL_CELL_NUMBER:
            return str(int(cell.value))
    except:
        return ""
    return None


def update_product_details(request):
    from core.utils import addUserActions
    message = ''
    title = 'Import Data'
    if request.method == 'POST':
        form = UpdateProductDetailsForm(request.POST, request.FILES)
        if form.is_valid():
            dep_path = Deployment.objects.filter(user=request.user)[0].dep_path
            #from django.db.models.loading import get_model
            from django.apps import apps
            Registration = apps.get_model(dep_path, 'Registration')
            update_method = form.cleaned_data['update_method']
            print ('beforedynamics')
            if update_method == "dynamic":
                print('dynamicccccccccccccccc')
                excel_file = request.FILES['excel_file']
                i = 0
                book = xlrd.open_workbook(file_contents=excel_file.read())
                sh = book.sheet_by_index(0)
                print('numofshellsss ',sh.ncols)
                if sh.ncols ==2:
                    print('upd1')
                    if sh.nrows < 10002:
                        failed_asset_codes = ""
                        for rx in range(1, sh.nrows):
                            asset_code = ""
                            try:
                                pd_max_length = Registration._meta.get_field('product_details').max_length
                                asset_code = get_cell_string(sh.cell(rx, 0))
                                obj = Registration.objects.get(asset_code=asset_code, status=1)
                                obj.product_details = get_cell_string(sh.cell(rx, 1))[:pd_max_length]
                                parent_id = None
                                try:
                                    parent_id = get_cell_string(sh.cell(rx, 2))
                                except IndexError:
                                    pass
                                if parent_id:
                                    obj.child_of = parent_id
                                obj.save()
                                i = i + 1
                            except Registration.DoesNotExist:
                                failed_asset_codes = failed_asset_codes + asset_code + ","
                                obj = None
                        message = 'Product details of ' + str(i) + ' row(s) updated successfully.'
                        if failed_asset_codes:
                            failed_asset_codes = failed_asset_codes[:len(failed_asset_codes) - 1]
                            message = message + ' Failed codes: ' + failed_asset_codes
                    else:
                        message = 'Batch size is too big, file contains ' + str(sh.nrows - 1) + ' records, please try less than 10000'
                elif sh.ncols ==3:
                    print('upd2')
                    if sh.nrows < 10002:
                        failed_asset_codes = ""
                        for rx in range(1, sh.nrows):
                            asset_code = ""
                            print('upd21111')
                            try:
                              print('upd2222222')
                              print(sh.cell(0,0),sh.cell(0,1),sh.cell(0,2), "3333333333333333")
                              strcell = str(sh.cell(0,2))
                              print(strcell)
                              if (str(sh.cell(0,2)) == str("text:'PRODUCT DETAILS'")):
                                print("4444444444444444444444  ",str(sh.cell(0,2))) 
                                pd_max_length = Registration._meta.get_field('product_details').max_length
                                start_asset_code = str(get_cell_string(sh.cell(rx, 0)))
                                end_asset_code = str(get_cell_string(sh.cell(rx, 1)))
                                if "_" in start_asset_code or "_" in end_asset_code:
                                 try:
                                       a=[]
                                       a = start_asset_code.split('_')
                                       start_asset_code = a[len(a)-1]
                                       b=[]
                                       b = end_asset_code.split('_')
                                       end_asset_code = b[len(b)-1]
                                 except:
                                        message = 'Invalid start and end asset code'
                                batch_size = int(end_asset_code) - int(start_asset_code) + 1
                                for i in range(0, batch_size):
                                    asset_code = str(int(start_asset_code) + i)   
                                    obj = Registration.objects.get(asset_code=asset_code, status=1)
                                    obj.product_details = get_cell_string(sh.cell(rx, 2))[:pd_max_length]
                                    obj.save()
                              else: 					
                               try:
                                pd_max_length = Registration._meta.get_field('product_details').max_length
                                asset_code = get_cell_string(sh.cell(rx, 0))
                                obj = Registration.objects.get(asset_code=asset_code, status=1)
                                obj.product_details = get_cell_string(sh.cell(rx, 1))[:pd_max_length]
                                parent_id = None
                                try:
                                    parent_id = get_cell_string(sh.cell(rx, 2))
                                except IndexError:
                                    pass
                                if parent_id:
                                    obj.child_of = parent_id
                                obj.save()
                                i = i + 1
                               except Registration.DoesNotExist:
                                failed_asset_codes = failed_asset_codes + asset_code + ","
                                obj = None	
                            except Registration.DoesNotExist:
                                failed_asset_codes = failed_asset_codes + asset_code + ","
                                obj = None
                        message = 'Product details of ' + str(i) + ' row(s) updated successfully.'
                        if failed_asset_codes:
                            failed_asset_codes = failed_asset_codes[:len(failed_asset_codes) - 1]
                            message = message + ' Failed codes: ' + failed_asset_codes
                    else:
                        message = 'Batch size is too big, file contains ' + str(sh.nrows - 1) + ' records, please try less than 10000'                    
                            
            else:
                prefix = form.cleaned_data['prefix']
                start_id = form.cleaned_data['start_id']
                end_id = form.cleaned_data['end_id']
                product_detail = form.cleaned_data['product_detail']
                i = 0
                #Registration = apps.get_model(dep_path, 'Registration')
                #print('test_kishor')
                if len(start_id) == len(end_id) and str(start_id).isdigit() and str(end_id).isdigit():
                    if int(end_id) >= int(start_id):
                        batch_count = int(end_id) - int(start_id)
                        if batch_count <= 100000:
                            for ids in range(int(start_id), int(end_id) + 1):
                                asset_id = prefix+str(ids).zfill(len(str(start_id)))
                                print('assetid_k is = ', asset_id)
                                try:
                                   from django.apps import apps
                                   reg = apps.get_model(dep_path, "Registration")
                                   print ('ksihor')
                                   obj = reg.objects.get(asset_code=asset_id, status=1)
                                   print('product_dets ==== ',obj)
                                   obj.product_details = product_detail
                                   obj.save()
                                   i = i + 1
                                except Registration.DoesNotExist:
                                   obj = None
                            message = 'Product details of static ' + str(i) + ' row(s) updated successfully'
                        else:
                            message = 'Batch size is too big, please try less than 100000'
                    else:
                        message = 'End ID should be bigger than Start ID'
                else:
                    message = 'Invalid Start ID or End ID, length of both should be same and only numbers allowed'
        else:
            message = 'Invalid Entries'
    else:
        form = UpdateProductDetailsForm()
    #return render_to_response('admin/import_data.html', {'form': form, 'message': message, 'title': title}, context_instance=RequestContext(request))
    #context={} # added by kishor
    #return render_to_response('admin/import_data.html', {'form': form, 'message': message, 'title': title}, context)
    context={}
    context['form']= UpdateProductDetailsForm()
    if OTP_ENABLED:
        addUserActions(request,'Update Product Detials',message)
    return render(request,'admin/import_data.html',{'form':form,'message':message,'title':title})


@csrf_exempt
def data_analytics(request):
    if request.is_ajax():
        #from django.db.models import Count
        from django.db.models import Count
        sku = request.POST.get('sku', False)
        region = request.POST.get('region', False)
        period = request.POST.get('period', False)
        all_states = region.split(',')
        states = [str(x) for x in all_states[:(len(all_states) - 1)]]
        print(states)
        if period == "month":
            time_period = 30
        elif period == "quater":
            time_period = 90
        elif period == "halfyear":
            time_period = 180
        else:
            time_period = 365
        #lat_start = float(lat) - 0.01
        #lat_end = float(lat) + 0.01
        #lon_start = float(lon) - 0.01
        #lon_end = float(lon) + 0.01
        #print geo_location
        dep = Deployment.objects.filter(user=request.user)
        dep_path = dep[0].dep_path
        #from django.db.models.loading import get_model
        try:
            start_date = datetime.datetime.now()
            end_date = datetime.datetime.now() - datetime.timedelta(days=time_period)
            print(end_date)
            Verification = apps.get_model(dep_path, 'Verification')

            res = Verification.objects.filter(Q(state__in=states), Q(product_details=sku), Q(scan_time__gte=end_date),
                                              Q(status=2)).values('dispatch_id').annotate(dcount=Count('dispatch_id'))
            print(res.query)
            Registration = apps.get_model(dep_path, 'Registration')
            res2 = Registration.objects.filter(Q(state__in=states), Q(product_details=sku),
                                               Q(scan_time__gte=end_date)).values('dispatch_id').annotate(dcount=Count('dispatch_id'))

            print(res)
            print(res2)
            L1_in = 0
            L1_out = 0
            L2_in = 0
            L2_out = 0
            L3_in = 0
            L3_out = 0
            M_in = 0
            M_out = 0
            RL1_in = 0
            RL1_out = 0
            RL2_in = 0
            RL2_out = 0
            for obj in res:
                print(obj)
                dispatch = obj['dispatch_id']
                if dispatch == 'L1+':
                    L1_in = obj['dcount']
                elif dispatch == 'L1-':
                    L1_out = obj['dcount']
                elif dispatch == 'L2+':
                    L2_in = obj['dcount']
                elif dispatch == 'L2-':
                    L2_out = obj['dcount']
                elif dispatch == 'L3+':
                    L3_in = obj['dcount']
                elif dispatch == 'L3-':
                    L3_out = obj['dcount']
                elif dispatch == 'M-':
                    M_out = obj['dcount']
                elif dispatch == 'RL1+':
                    RL1_in = obj['dcount']
                elif dispatch == 'RL1-':
                    RL1_out = obj['dcount']
                elif dispatch == 'RL2+':
                    RL2_in = obj['dcount']
                elif dispatch == 'RL2-':
                    RL2_out = obj['dcount']

            for obj in res2:
                dispatch = obj['dispatch_id']
                if dispatch == 'M+':
                    M_in = obj['dcount']

            ver = json.dumps({
                "M_in": M_in,
                "M_out": M_out,
                "L1_in": L1_in,
                "L1_out": L1_out,
                "L2_in": L2_in,
                "L2_out": L2_out,
                "L3_in": L3_in,
                "L3_out": L3_out,
                "RL1_in": RL1_in,
                "RL1_out": RL1_out,
                "RL2_in": RL2_in,
                "RL2_out": RL2_out
            })
            print(ver)
            return HttpResponse(ver, content_type="application/json")
        except:
            return HttpResponse('none', content_type="application/json")


@csrf_exempt
def erp_sync_records(request):
    print("ERP SYNC STARTED")
    from smartdna.models import Registration
    from django.db import transaction
    from django.core.serializers.json import DjangoJSONEncoder

    if request.method != "POST":
        return render(request,'raw.html', {'data': "Invalid Request"})

    username = request.POST['username']
    password = request.POST['password']
    last_id = 0
    if 'last_id' in request.POST:
        last_id = request.POST['last_id']
    user = authenticate(username=username, password=password)
    if not user:
        return render(request,'raw.html', {'data': "Wrong username or password"})
    with transaction.atomic():
        reg_objs = list(Registration.objects.select_for_update().filter(pk__gt=last_id)[:20000].values())
        max_id = last_id
        scan_time = None
        if len(reg_objs) > 0:
            max_id = reg_objs[-1]['id']
            scan_time = reg_objs[-1]['scan_time']
        data = json.dumps({'data': reg_objs, 'last_scan_time': scan_time, 'last_id': max_id}, cls=DjangoJSONEncoder)
        return HttpResponse(data, content_type='application/json')

    return render(request,'raw.html', {'data': 'Unknown error'})

@csrf_exempt
def erp_sync_records_old(request):
    print("ERP SYNC STARTED")
    from smartdna.models import Registration
    from django.db import transaction
    data2 = "authorized user"
    if request.method == "POST":
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(username=username, password=password)
        if not user:
            return render(request,'raw.html',{'data': "Wrong username or password",})
        print(request)
        global del_var
        del_var = False
        last_updated_id = ""
        if LastSyncId.objects.all().count() > 0:
            updatedId = LastSyncId.objects.all().order_by('-id')
            last_updated_id = updatedId[0].last_updated_id
            print(last_updated_id)
            with transaction.atomic():
                v = Registration.objects.select_for_update().filter(pk__gt=last_updated_id)[:20000]
                data = serializers.serialize("json", v)
                import ast
                data1 = ast.literal_eval(data)
                l = []
                for f in data1:
                    l.append(f['fields'])
                scan_time = l[-1]['scan_time']
                data_py = json.loads(data)
                last = data_py[-1]
                max_id = last["pk"]
                ud = LastSyncId(last_updated_id=max_id)
                ud.save()
                print(last_updated_id)

                data2 = [{"data ": l, "Scan Time ": scan_time, "Last Updated Id ": max_id}]

        else:
            with transaction.atomic():
                from smartdna.models import Verification
                v = Registration.objects.select_for_update().order_by('id')[:20000]
                stime = Registration.objects.values_list('scan_time', flat=True).order_by('-id')[:20000]
                scan_time_time = stime[0]
                data = serializers.serialize("json", v)
                import ast
                data1 = ast.literal_eval(data)
                print((type(data1)))
                l = []
                for f in data1:
                    l.append(f['fields'])
                scan_time = l[-1]['scan_time']
                data_py = json.loads(data)
                last = data_py[-1]
                max_id = last["pk"]
                ud = LastSyncId(last_updated_id=max_id)
                ud.save()
                print(last_updated_id)
                data2 = [{"data ": l, "Scan Time ": scan_time, "Last Updated Id ": max_id}]

        del_var = True
        print(del_var)
    else:
        data2 = "Invalid Request"
    print("ERP SYNC FINISHED")
    return render(request,'raw.html', {'data': data2})


@csrf_exempt
def add_region(request):

    if request.is_ajax():
        #from django.db.models import Count
        from django.db.models import Count
        state = request.POST.get('state', False)
        # Load existing data
        with open(PROJECT_PATH + 'smartDNA/static/json/state_data.json') as f:
            data = json.load(f)

        with open(PROJECT_PATH + 'smartDNA/static/json/all_state_data.json') as m:
            data2 = json.load(m)

        tmp = data2[state]
        print("len")
        print(len(data['features']))
        state_exist = False
        #Remove
        for i in range(len(data["features"])):
            if data["features"][i]["properties"]["state"] == state:
                state_exist = True
        if state_exist == False:
            feature = {}
            feature["type"] = "Feature"
            feature["geometry"] = {
                "type": "Polygon",
                "coordinates": [tmp],
            }
            feature["properties"] = {"state": state}
            data['features'].append(feature)

        with open(PROJECT_PATH + 'smartDNA/static/json/state_data.json', 'w', 777) as f:
            f.write(json.dumps(data))

        return HttpResponse('ok', content_type="application/json")


@csrf_exempt
def remove_region(request):
    if request.is_ajax():
        #from django.db.models import Count
        state = request.POST.get('state', False)
        # Load existing data
        with open(PROJECT_PATH + 'smartDNA/static/json/state_data.json') as f:
            data = json.load(f)

        with open(PROJECT_PATH + 'smartDNA/static/json/all_state_data.json') as m:
            data2 = json.load(m)

        try:
            tmp = data2[state]
        except:
            print("State Does not exist")
        print("len")
        print(len(data['features']))

        print("removing state")
        #Remove
        for i in range(len(data["features"])):
            if data["features"][i]["properties"]["state"] == state:
                data["features"].pop(i)
                print(state)
                print("deleted")
                break

        with open(PROJECT_PATH + 'smartDNA/static/json/state_data.json', 'w', 777) as f:
            f.write(json.dumps(data))

        return HttpResponse('ok', content_type="application/json")


@csrf_exempt
def update_chart_data(request):
    if request.is_ajax():
        print("chart")
        try:
            list_count = []
            dist_count = []
            from smartdna.models import Verification
            from smartdna.models import chartData

            verification = Verification.objects.values('asset_code').distinct().order_by('-id')
            for s in [3, 5, 8, 2]:
                dist_count.append(verification.filter(status=s).count())
                verification = verification.exclude(asset_code__in=verification.filter(status=s).values_list('asset_code'))

            verification1 = Verification.objects.filter(status__in=['1', '2', '3', '5', '8', '10'])
            for s in [1, 2, 3, 5, 8, 10]:
                list_count.append(verification1.filter(status=s).count())

            Verified = dist_count[3]
            Discrepant = dist_count[1]
            Tampered = dist_count[0]
            Label_Error = dist_count[2]
            rRows = list_count[0]
            vRows = list_count[1]
            tRows = list_count[2]
            dRows = list_count[3]
            eRows = list_count[4]
            aRows = list_count[5]
            cd = chartData(
                Verified=Verified,
                Discrepant=Discrepant,
                Tampered=Tampered,
                Label_Error=Label_Error,
                rRows=rRows,
                vRows=vRows,
                tRows=tRows,
                dRows=dRows,
                eRows=eRows,
                aRows=aRows,
            )
            cd.save()
            print("end")
            var = json.dumps({"status": "ok"})
            print(var)
            return HttpResponse(var, content_type="application/json")
        except:
            var = json.dumps({"status": "Failed"})
            print(var)
            return HttpResponse(var, content_type="application/json")


#sched = Scheduler()
#sched.add_interval_job(update_chart_data, seconds=10)
#sched.start()


def logo_img(request):
    if request.is_ajax():
        print("logo")
        try:
            with open(PROJECT_PATH +'smartDNA/media/settings.json') as f:
                data1 = json.load(f)
                s = data1["dep_name"]

            import requests
            #dep_list = get_dep_list()

            #New Dep_list code below
            from core.utils import read_dep_list
            dep_list = read_dep_list()
            data = dep_list["verification_response"]["verification_logo"]
            ##New Dep_list_code
            print("LOGOGOGOGO",data)
            ver = json.dumps({"data": data})
            return HttpResponse(ver, content_type="application/json")
        except Exception as e:
            print ("logo error",e)
            return HttpResponse('none', content_type="application/json")


def is_pre_packaging_registration_locked():
    locked = False
    with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
        data = json.load(f)
        if 'pre_registration_lock' in data:
            locked = data["pre_registration_lock"] == "True"

    return locked


def pre_reg_lock(request):
    ver = ""
    if request.is_ajax():
        try:
            lock = "False"
            data = {}
            with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
                data = json.load(f)
                if 'pre_registration_lock' in data:
                    lock = data["pre_registration_lock"]
            if lock == "True":
                data["pre_registration_lock"] = "False"
            else:
                data["pre_registration_lock"] = "True"

            with open(PROJECT_PATH + 'smartDNA/static/json/settings.json', 'w', 777) as f:
                f.write(json.dumps(data))

            ver = json.dumps({"data": lock})
        except:
            logger.error("Permission denied to write file settings.json")
            ver = json.dumps({"data": "None"})
    return HttpResponse(ver, content_type="application/json")


def reg_lock(request):
    ver = ""
    lock = "False"
    if request.is_ajax():
        try:
            data = {}
            with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
                data = json.load(f)
                if "registration_lock" in data:
                        lock = data["registration_lock"]
            if lock == "True":
                data["registration_lock"] = "False"
            else:
                data["registration_lock"] = "True"

            with open(PROJECT_PATH + 'smartDNA/static/json/settings.json', 'w', 777) as f:
                f.write(json.dumps(data))

            ver = json.dumps({"data": lock})
        except:
                logger.error("Permission denied to write file settings.json")	
                ver = json.dumps({"data": "None"})
    return HttpResponse(ver, content_type="application/json")


@csrf_exempt
def anomaly_blink(request):
    if request.is_ajax():
        print("anomaly_blink")
        # with open(PROJECT_PATH+'smartDNA/static/json/anomaly_alert.json') as f:
        with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
            data1 = json.load(f)
            l = data1["anomaly"]
            print(l)
            if data1["anomaly"] == "True":
                data = "True"
            else:
                data = "False"

            ver = json.dumps({'data': data})
            return HttpResponse(ver, content_type="application/json")


@csrf_exempt
def anomaly_read(request):
    if request.is_ajax():
        print("anomaly_read")
        from django.contrib.admin.models import LogEntry, CHANGE
        from django.contrib.contenttypes.models import ContentType
        from smartdna.models import AnomalyRegistrations
        with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
            data1 = json.load(f)
            l = data1["anomaly"]
            data = data1["anomaly"]
            ver = json.dumps({"data": data})
            if data1["anomaly"] == "True":
                data1["anomaly"] = "False"
                with open(PROJECT_PATH + 'smartDNA/static/json/settings.json', 'w', 777) as f:
                    f.write(json.dumps(data1))
                    print(data1["anomaly"])
                LogEntry.objects.log_action(  # log_entry --> log_action
                    user_id=request.user.id,
                    content_type_id=ContentType.objects.get_for_model(AnomalyRegistrations).pk,
                    object_id=1,
                    object_repr="Read Anamoly",
                    # object_repr = unicode(ContentType.objects.get_for_model(Dup_Registration)),
                    action_flag=CHANGE,  # actions_flag --> action_flag
                    change_message='Anomaly Read')
            return HttpResponse(ver, content_type="application/json")


def iqr_re_reg(request):
    a = [
        '000060061535003027490', '000060001535003027310', '000060011535003027350', '000060021535003027380', '000060031535003027410',
        '000060041535003027430', '000060051535003027460', '000060061535003027490', '000090001535355775060', '000090011535355775090',
        '000090021535355775120', '000090031535355775150', '000090041535355775180', '000090051535355775210', '000090061535355775240',
        '000090071535355775270'
    ]
    #from django.db.models.loading import get_model
    from django.apps import apps
    model_name = 'Registration'
    Registration = apps.get_model('smartdna', model_name)

    for i in a:
        print(i)
        print("1111111")
        try:
            x = Registration(asset_code=i,
                             scan_time='2018-07-27 15:23:30.000000',
                             credential="Internal",
                             orr_credential=0,
                             d1="0",
                             d2="0",
                             d3="0",
                             h1="0",
                             h2="0",
                             h3="0",
                             j1="0",
                             j2="0",
                             j3="0",
                             angle="888",
                             status=1,
                             geo_location='0.0|0.0',
                             street='street',
                             locality='locality',
                             city='city',
                             state='state',
                             postal_code='postal_code',
                             country='country',
                             operator='operator',
                             auth_code='scan_auth',
                             product_details='product_details',
                             bit_mask='bit_mask',
                             color_profile='color_profile',
                             image='img_link',
                             email_id='email_id',
                             company_name='Linksmart',
                             dispatch_id='dispatch_id',
                             comments='comments',
                             copy_proof='')
            x.save()
        except:
            pass

    return render(request,'raw.html',{'data': "Registered IQR",})


def find_match(matches):
    matches = sorted(matches, key=len)
    # Check settings json
    with open(PROJECT_PATH + 'smartDNA/media/settings.json') as f:
        data = json.load(f)
        if 'pre_registration_angle' in data and 'pre_registration_type' in data:
            angle = data['pre_registration_angle']
            type = data['pre_registration_type']

            for match in matches[0]:
                if match['angle'] == angle and match['type'] == type:
                    print(match)
                    return match
            return None

    # ret = matches[0][0]
    # for match in matches[0]:
    #     for m in matches[1]:
    #         if m['angle'] == match['angle'] and m['type'] == match['type']:
    #             for m2 in matches[2]:
    #                 if m['angle'] == m2['angle'] and m['type'] == m2['type']:
    #                     return m2
    # return ret
    return None


def get_match(matches, type, angle):
    for match in matches:
        if angle == match['angle'] and type == match['type']:
            return match
    return None


# Filter and send proper start, second and end, by taking in start, second, mid, second last and end
def filter_matches(matches, json_data, angle, label_type, cred_count):
    new_matches = []
    reason = "Credentials not matching with asset codes"
    error = False
    start_asset_code = 0
    second_asset_code = 0
    mid_asset_code = 0
    second_last_code = 0
    last_code = 0
    start_id = 0
    second_id = 0
    mid_id = 0
    second_last_id = 0
    last_id = 0

    for idx, match in enumerate(matches):
        for m in match:
            if m['angle'] == angle and m['type'] == label_type:
                if idx == 0:
                    start_asset_code = int(json_data[idx]['asset_code'])
                    start_id = int(m['cred_id'])
                elif idx == 1:
                    second_asset_code = int(json_data[idx]['asset_code'])
                    second_id = int(m['cred_id'])
                elif idx == 2:
                    mid_asset_code = int(json_data[idx]['asset_code'])
                    mid_id = int(m['cred_id'])
                elif idx == 3:
                    second_last_code = int(json_data[idx]['asset_code'])
                    second_last_id = int(m['cred_id'])
                elif idx == 4:
                    last_code = int(json_data[idx]['asset_code'])
                    last_id = int(m['cred_id'])
                break

    # Normal case, try using first, second and last
    fetch_id = get_id_from_pre_packaging(last_code,
                                         start_asset_code,
                                         second_asset_code,
                                         last_code,
                                         start_id,
                                         second_id,
                                         last_id,
                                         cred_count)
    if fetch_id == last_id: # Check with mid as well
        fetch_id = get_id_from_pre_packaging(mid_asset_code,
                                             start_asset_code,
                                             second_asset_code,
                                             last_code,
                                             start_id,
                                             second_id,
                                             last_id,
                                             cred_count)
        print(("New fetch: %d, %d"%(fetch_id, last_id)))
        if fetch_id != mid_id:
            fetch_id = 0
            logger.info("Pre-Packaging: Inconsistent data Start, Second and Mid not matching, while last matched")
        else:
            fetch_id = last_id


    if fetch_id == last_id: # Success
        error = False
        new_matches.append({
            'cred_id': start_id,
            'asset_code': start_asset_code,
            'angle': angle,
            'type': label_type
        })
        new_matches.append({
            'cred_id': second_id,
            'asset_code': second_asset_code,
            'angle': angle,
            'type': label_type
        })
        new_matches.append({
            'cred_id': last_id,
            'asset_code': last_code,
            'angle': angle,
            'type': label_type
        })
    else:
        logger.info("Pre-Packaging: Start, Second and Last not matching")
        error = True
    # Try using first, second and mid
    if error:
        fetch_id = get_id_from_pre_packaging(mid_asset_code,
                                             start_asset_code,
                                             second_asset_code,
                                             mid_asset_code,
                                             start_id,
                                             second_id,
                                             mid_id,
                                             cred_count)
        if fetch_id == mid_id:
            error = False
            new_matches.append({
                'cred_id': start_id,
                'asset_code': start_asset_code,
                'angle': angle,
                'type': label_type
            })
            new_matches.append({
                'cred_id': second_id,
                'asset_code': second_asset_code,
                'angle': angle,
                'type': label_type
            })
            # Find/Create the last entry
            last_id = get_id_from_pre_packaging(last_code,
                                                start_asset_code,
                                                second_asset_code,
                                                mid_asset_code,
                                                start_id,
                                                second_id,
                                                mid_id,
                                                cred_count)
            new_matches.append({
                'cred_id': last_id,
                'asset_code': last_code,
                'angle': angle,
                'type': label_type
            })
        else:
            error = True
            logger.info("Pre-Packaging: Start, Second and Mid not matching")
    # Try using last, second last and mid
    if error:
        fetch_id = get_id_from_pre_packaging(last_code,
                                             mid_asset_code,
                                             second_last_code,
                                             last_code,
                                             mid_id,
                                             second_last_id,
                                             last_id,
                                             cred_count)
        if fetch_id == last_id:
            error = False
            # Create the first entry
            start_id = get_id_from_pre_packaging(start_asset_code,
                                                 mid_asset_code,
                                                 second_last_code,
                                                 last_code,
                                                 mid_id,
                                                 second_last_id,
                                                 last_id,
                                                 cred_count)
            new_matches.append({
                'cred_id': start_id,
                'asset_code': start_asset_code,
                'angle': angle,
                'type': label_type
            })
            new_matches.append({
                'cred_id': second_last_id,
                'asset_code': second_last_code,
                'angle': angle,
                'type': label_type
            })
            new_matches.append({
                'cred_id': last_id,
                'asset_code': last_code,
                'angle': angle,
                'type': label_type
            })
        else:
            error = True
            logger.info("Pre-Packaging: Last, Second Last and Mid not matching")

    if error:
        new_matches = []
    return new_matches, reason


@csrf_exempt
def pre_packaging_register(request):
    print("Pre Packaging register")
    data = ""
    error_code = 0
    global error_codes
    if request.method == "POST":
        if request.META['HTTP_USER_AGENT'] != 'LinkSmart/1.0' and testing_var == False:
            return render(request,'raw.html',{'data': error_codes[5],})

        username = request.POST['username']
        password = request.POST['password']
        auth_code = request.POST['scan_auth']
        if RegPhoneNo:  #Global Variable
            auth_code = int(auth_code)
            ac1 = Reg_phoneNumber.objects.values_list('PhoneNumber', flat=True)
            ac = list(map(int, ac1))
            for number in ac:
                if auth_code != number:
                    return render(request,'raw.html',{'data': error_codes[3],})

        user = authenticate(username=username, password=password)
        if user is not None:
            from operator import itemgetter
            print("pre packaging api")
            json_file = request.FILES['json_file']
            json_data = json.load(json_file)

            print("Json Data Set")
            print(json_data)
            logger.info("pre packaging api")
            logger.info(json_data)
            logger.info("Pre-Packaging: Found %d scans data", len(json_data))
            logger.info("Pre-Packaging: Status: %s", json_data[0]['status'])
            if json_data[0]['status'] == "Registered":
                start_assetcode = 0
                second_assetcode = 0
                end_assetcode = 0
                start_id = 0
                second_id = 0
                end_id = 0
                angle = 0
                label_type = "47mm"
                prev_angle = 0
                prev_type = ""
                reason = "Unknown"

                json_data = sorted(json_data, key=lambda x: int(x['asset_code']))

                with open(PROJECT_PATH + 'smartDNA/media/settings.json') as f:
                    d = json.load(f)
                    if 'pre_registration_angle' in d and 'pre_registration_type' in d:
                        angle = d['pre_registration_angle']
                        label_type = d['pre_registration_type']
                    if 'prev_pre_registration_angle' in d and 'prev_pre_registration_type' in d:
                        prev_angle = d['prev_pre_registration_angle']
                        prev_type = d['prev_pre_registration_type']

                try:
                    start_assetcode = int(json_data[0]['asset_code'])
                    second_assetcode = int(json_data[1]['asset_code'])
                    # mid_assetcode = json_data[2]['asset_code']
                    # second_last_assetcode = json_data[3]['asset_code']
                    end_assetcode = int(json_data[4]['asset_code'])

                    #------- Check for the case of duplicate registration in offline mode
                    dep = Deployment.objects.filter(user=user)
                    dep_path = dep[0].dep_path
                    from smartdna.models import Automated_Registration, Verification, General_Label_47mm
                    r1count = 0
                    for i in range(0, 5):  # for pre packaging, there are 5 scans -> first two packets, one mid and last two packets
                        r1 = Automated_Registration.objects.filter(Q(start_assetcode__lte=int(json_data[i]['asset_code'])),
                                                                   Q(end_assetcode__gte=int(json_data[i]['asset_code'])))
                        print((r1.count(), "R1.count"))
                        r1count = r1count + r1.count()

                    # Check if any of the earlier registrations are a subset
                    r1 = Automated_Registration.objects.filter(Q(start_assetcode__gte=int(json_data[0]['asset_code'])),
                                                                   Q(end_assetcode__lte=int(json_data[4]['asset_code'])))
                    print((r1.count(), "R1.count"))
                    r1count = r1count + r1.count()

                    if r1count > 0:
                        reason = "Overlapping registration ranges. Or a super set of already registered block."
                        logger.info("Pre-Packaging: %s", reason)

                    # Check for duplicate asset_codes
                    if (int(json_data[0]['asset_code']) == int(json_data[1]['asset_code']) or
                        int(json_data[1]['asset_code']) == int(json_data[2]['asset_code']) or
                        int(json_data[2]['asset_code']) == int(json_data[3]['asset_code']) or
                        int(json_data[3]['asset_code']) == int(json_data[4]['asset_code'])):
                        r1count = r1count + 1
                        reason = "Duplicate asset codes"
                        logger.info("Pre-Packaging: %s", reason)

                    if is_pre_packaging_registration_locked():
                        reason = "Pre packaging registration is locked"
                        r1count = r1count + 1
                        logger.info("Pre-Packaging: %s", reason)

                    #--------------------------------
                    if r1count == 0:
                        match_index = []
                        for j in range(0, 5):
                            from smartdna.models import General_Label_47mm
                            fetchd1 = float(json_data[j]['d1'])
                            print(("fetchd1", fetchd1))
                            r = General_Label_47mm.objects.filter(Q(d1__lte=float(fetchd1 + 1)), Q(d1__gte=float(fetchd1 - 1)))
                            print(("arr", r))
                            for i in r:
                                print((i.d1))
                                matches = []
                                if (match_cred(d1=float(json_data[j]['d1']),
                                               fd1=float(i.d1),
                                               d2=float(json_data[j]['d2']),
                                               fd2=float(i.d2),
                                               d3=float(json_data[j]['d3']),
                                               fd3=float(i.d3),
                                               h1=float(json_data[j]['h1']),
                                               fh1=float(i.h1),
                                               h2=float(json_data[j]['h2']),
                                               fh2=float(i.h2))):
                                    print(("match found", i.d1))
                                    print(("match id", i.id))
                                    matches.append({
                                        'id': i.id,
                                        'cred_id': i.cred_id,
                                        'angle': i.angle,
                                        'type' : i.type
                                    })
                                if len(matches) > 0:
                                    match_index.append(matches)
                        # Check & Get matches
                        cred_count = General_Label_47mm.objects.filter(angle=angle, type=label_type).count()
                        (match_index, reason) = filter_matches(match_index, json_data, angle, label_type, cred_count)
                        logger.info("Pre-Packaging: Matches:")
                        logger.info(match_index)
                        # Try with previous label angle/type
                        if len(match_index) < 3 and prev_angle != 0:
                            prev_cred_count = General_Label_47mm.objects.filter(angle=prev_angle,
                                                                                type=prev_type).count()
                            logger.info("Pre-Packaging: Trying with previous angle/type")
                            (match_index, reason) = filter_matches(match_index, json_data, prev_angle, prev_type, prev_cred_count)
                            logger.info("Pre-Packaging: Prev-Matches:")
                            logger.info(match_index)
                        if len(match_index) == 3:
                            start_id = int(match_index[0]['cred_id'])
                            second_id = int(match_index[1]['cred_id'])
                            end_id = int(match_index[2]['cred_id'])
                            angle = match_index[0]['angle']
                            label_type = match_index[0]['type']
                            cred_count = General_Label_47mm.objects.filter(angle=angle, type=label_type).count()
                            print((cred_count, "cred count"))
                            start_assetcode = int(match_index[0]['asset_code'])
                            second_assetcode = int(match_index[1]['asset_code'])
                            end_assetcode = int(match_index[2]['asset_code'])


                            if (second_assetcode != start_assetcode + 1) and (second_assetcode + 1 != end_assetcode):
                                error_code = 8
                                reason = "Second asset code must be a consecutive one"
                            else:
                                # Check for distance between start and end asset codes with corresponding distance between ids
                                fetch_id = get_id_from_pre_packaging(end_assetcode,
                                                                     start_assetcode,
                                                                     second_assetcode,
                                                                     end_assetcode,
                                                                     start_id,
                                                                     second_id,
                                                                     end_id,
                                                                     cred_count)

                                if fetch_id != end_id:
                                    error_code = 8
                                    reason = "Credentials not matching for start and end asset codes"

                            if error_code == 0:
                                from smartdna.models import Automated_Registration
                                Automated_Registration(start_assetcode=start_assetcode,
                                                       second_assetcode=second_assetcode,
                                                       end_assetcode=end_assetcode,
                                                       start_id=start_id,
                                                       second_id=second_id,
                                                       end_id=end_id,
                                                       angle=angle,
                                                       type=label_type).save()

                                error_code = 0
                                print((data, "Inserted"))
                        else:
                            error_code = 8
                            if not reason:
                                reason = "Non matching index"
                            print(reason)

                    else:
                        error_code = 8

                except Exception as e:
                    print(e)
                    print("Inconsistent Data")
                    error_code = 8
                    reason = "Inconsistent Data or Label not configured"

                if error_code != 0:
                    from smartdna.models import Anomaly_Automated_Registration
                    Anomaly_Automated_Registration(start_assetcode=start_assetcode,
                                                   second_assetcode=second_assetcode,
                                                   end_assetcode=end_assetcode,
                                                   start_id=start_id,
                                                   second_id=second_id,
                                                   end_id=end_id,
                                                   angle=angle,
                                                   type=label_type,
                                                   reason=reason).save()
            else:

                inconsistent = False
                alreadyReg = False
                dep = Deployment.objects.filter(user=user)
                dep_path = dep[0].dep_path
                dep_name = dep[0].dep_name
                #from django.db.models.loading import get_model
                from django.apps import apps
                #json_data = json.load(json_file)
                json_data_copy = copy.deepcopy(json_data)
                geo_location = json_data[0]['location']
                location = "not found"
                location = getAddress(geo_location,dep_name)
                Verification = apps.get_model(dep_path, "Verification")
                Registration = apps.get_model(dep_path, "Registration")
                is_dispatch_mode = False
                bulk_upload_error = False
                data_skip_error = False
                inconsistent = False
                reg_lock = False
                while True:
                    obj_list_ver = []
                    obj_list_reg = []
                    obj_list_anom = []
                    set_dispatch_id = set()
                    set_city = set()
                    if bulk_upload_error == True:
                        json_array = json_data_copy
                    else:
                        json_array = json_data
                    for records in json_array:
                        print("json register")
                        print(records)
                        loyalty_scan_check = False
                        time_millis = str(records['time_millis'])
                        scan_time = str(datetime.datetime.fromtimestamp(float(time_millis) / 1e3).strftime('%Y-%m-%d %H:%M:%S'))
                        asset_code = records['asset_code']
                        operator = records['operator']
                        bit_mask = records['bit_mask']
                        status = records['status']
                        productDetails = records['productDetails']
                        nfc_id = records['nfc_id']
                        nfc_data = records['nfc_data']
                        if '|' in productDetails:
                            if status == 'Registered':
                                product_details, comments = productDetails.split('|')
                                dep = Deployment.objects.filter(user=user)
                                user_role = dep[0].user_role
                                dispatch_id = user_role + '+'
                            else:
                                is_dispatch_mode = True
                                dep_path = dep[0].dep_path
                                Registration = get_model(dep_path, 'Registration')
                                try:
                                    v = Registration.objects.get(asset_code__exact=asset_code, status=1)
                                    product_details = v.product_details
                                except:
                                    product_details = "NA"
                                user_role = dep[0].user_role
                                dispatch_mode, comments = productDetails.split('|')
                                if dispatch_mode == 'r':
                                    dispatch_id = user_role + '+'
                                elif dispatch_mode == 'Rr':
                                    dispatch_id = 'R' + user_role + '+'
                                elif dispatch_mode == 'd':
                                    dispatch_id = user_role + '-'
                                elif dispatch_mode == 'Rd':
                                    dispatch_id = 'R' + user_role + '-'
                        else:
                            dispatch_id = 'NA'
                            product_details = 'NA'
                            comments = productDetails
                            is_dispatch_mode = False
                        company_name = records['company_name']
                        img_link = "/media/documents/signature-not-found-4.png"
                        bm = []

                        try:
                            bm = bit_mask.split('|')
                        except:
                            print("bit mask parsing error")

                        if len(bm) > 7 and bm[5] == 'true':
                            img_link = '/media/documents/' + asset_code + "_" + operator + "_" + time_millis + ".jpg"
                        credential = records['credential']
                        status_code = getStatusCode(status)
                        records['child_of'] = 'NA'
                        records['scan_time'] = scan_time
                        records['status'] = status_code
                        records['geo_location'] = geo_location
                        records['street'] = location['street']
                        records['locality'] = location['locality']
                        records['city'] = location['city']
                        records['state'] = location['state']
                        records['postal_code'] = location['postal_code']
                        records['country'] = location['country']
                        records['auth_code'] = auth_code
                        records['product_details'] = product_details
                        records['dispatch_id'] = dispatch_id
                        records['image'] = img_link
                        records['comments'] = comments
                        del records['nfc_id']
                        del records['nfc_data']
                        del records['location']
                        del records['time_millis']
                        del records['username']
                        del records['password']
                        del records['productDetails']
                        set_city.add(records['city'])
                        set_dispatch_id.add(records['dispatch_id'])
                        print((request.META['REMOTE_ADDR']))
                        remote_add = request.META['REMOTE_ADDR']
                        match = "NZ"
                        print(match)
                        if match is not None:
                            client_timezone = match.timezone
                            import pytz
                            tz = pytz.timezone(client_timezone)

                            client_time_now = datetime.datetime.now(tz).replace(tzinfo=None)
                            print(client_time_now)
                            client_scan_time = datetime.datetime.fromtimestamp(float(time_millis) / 1e3)
                            if client_scan_time > client_time_now:
                                elapsedTime = client_scan_time - client_time_now
                            else:
                                elapsedTime = client_time_now - client_scan_time
                            diff_time = divmod(elapsedTime.total_seconds(), 60)
                            diff_minutes = diff_time[0]
                            if diff_minutes >= 120:
                                records['orr_credential'] = 2000
                            print(diff_minutes)
                        else:
                            pass
                        from smartdna.models import Registration, NFC, Verification, Distinct_City, Distinct_DispatchId
                        try:
                            with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
                                data1 = json.load(f)
                                s = data1["registration_lock"]
                            if status_code == 1 and s == "True":
                                error_code = 9
                                reg_lock = True
                                AnomalyRegistrations = apps.get_model(dep_path, 'AnomalyRegistrations')
                                v = AnomalyRegistrations(**records)
                                obj_list_anom.append(v)
                                continue
                            regCount = 0

                            dep = Deployment.objects.filter(user=user)
                            company_dep_name = dep[0].dep_name
                            if company_dep_name != company_name:
                                error_code = 4
                                AnomalyRegistrations = apps.get_model(dep_path, 'AnomalyRegistrations')
                                v = AnomalyRegistrations(**records)
                                obj_list_anom.append(v)
                                inconsistent = True
                                continue

                            elif not bulk_upload_error:

                                # appending verification record data to obj_list_ver
                                Verification = apps.get_model(dep_path, "Verification")
                                v = Verification(**records)
                                if is_dispatch_mode:
                                    try:
                                        vcnt = Verification.objects.filter(asset_code=asset_code, status=2, dispatch_id=dispatch_id).count(
                                        )  #checking if asset has been received or dispatched at the particular supply chain level
                                    except:
                                        vcnt = 0
                                    is_dispatch_mode = False  # reset is_dispatch_mode
                                    print(vcnt)
                                    if vcnt > 0 and status_code == 2:
                                        print("Wrong Dispatch id for the product: Please recheck the consignment mode")
                                    else:
                                        v.save()
                                else:
                                    obj_list_ver.append(v)
                        except:
                            inconsistent = True
                            print("inconsistent data")

                    try:
                        print("Bulk create running..")
                        if len(obj_list_ver) > 0 and bulk_upload_error == False:
                            print("bulk create for Verification")
                            Verification = apps.get_model(dep_path, "Verification")
                            Verification.objects.bulk_create(obj_list_ver, batch_size=10000)
                            error_code = 0
                            print("SUCCESFULLY UPLOADED VERIFICATION DATA")
                        if len(obj_list_anom) > 0:
                            print("bulk creaate for Anomaly Registration")
                            print(obj_list_anom)
                            AnomalyRegistrations = apps.get_model(dep_path, "AnomalyRegistrations")
                            AnomalyRegistrations.objects.bulk_create(obj_list_anom, batch_size=10000)
                            error_code = 0
                            with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
                                print("open file")
                                data1 = json.load(f)
                                l = data1["anomaly"]
                                if data1["anomaly"] == "False":
                                    data1["anomaly"] = "True"
                                    with open(PROJECT_PATH + 'smartDNA/static/json/settings.json', 'w', 777) as j:
                                        j.write(json.dumps(data1))
                            print("SUCCESFULLY UPLOADED ANOMALY REGISTRATION DATA")

                        #Saving unique city and dispatch id in the respective table

                        if len(set_city) > 0:
                            from smartdna.models import Distinct_City
                            for a in set_city:
                                citycnt = Distinct_City.objects.filter(city__exact=a).count()
                                if citycnt == 0:
                                    Distinct_City(city=a).save()
                                else:
                                    print(" city already exist in filter")
                        if len(set_dispatch_id) > 0:
                            from smartdna.models import Distinct_DispatchId
                            for a in set_dispatch_id:
                                dispatchcnt = Distinct_DispatchId.objects.filter(dispatch_id__exact=a).count()
                                if dispatchcnt == 0:
                                    Distinct_DispatchId(dispatch_id=a).save()
                                else:
                                    print(" disptach id already exist in filter")
                        if inconsistent:
                            error_code = 8
                        elif data_skip_error:
                            error_code = 7
                        elif reg_lock:
                            error_code = 9
                        else:
                            error_code = 0
                        print((error_codes[error_code]))
                        break
                    except:
                        bulk_upload_error = True
                        print("bulk upload error")

        else:
            error_code = 6
    else:
        error_code = 2
    print(error_code)
    return render(request,'raw.html',{'data': error_codes[error_code],})


def match_cred(d1, fd1, d2, fd2, d3, fd3, h1, fh1, h2, fh2):
    tol = 0.5
    if ((abs(d1 - fd1) + abs(d2 - fd2) <= 1.1 * tol) and (abs(d3 - fd3) <= 0.9 * tol) and ((abs(h1 - fh1) + abs(h2 - fh2)) <= 1.1 * tol)):
        return True
    else:
        return False


@csrf_exempt
def pre_packaging_verification(request):
    print("Pre Packaging Verify API")
    global error_codes
    error_code = 0
    from datetime import timedelta
    username = request.POST['username']
    password = request.POST['password']
    user = authenticate(username=username, password=password)
    if user is None:
        return render(request,'raw.html',{'data': error_codes[6],})
    if request.method == "POST":
        if (request.META['HTTP_USER_AGENT'] != 'LinkSmart/1.0' and testing_var == False):
            return render(request,'raw.html',{'data': error_codes[5],})

        form = CheckForm(request.POST)  # A form bound to the POST data
        if form.is_valid():  # All validation rules pass
#            from django.db.models.loading import get_model
            from django.apps import apps
            #from django.utils.importlib import import_module
            from importlib import import_module
            asset_code = str(form.cleaned_data['asset_code'])
            print(asset_code)
            print('regular scan mode: register')
            data_entry = True
            company_name = str(form.cleaned_data['company_name'])
            time_millis = str(form.cleaned_data['scan_time'])
            scan_time = str(datetime.datetime.fromtimestamp(float(time_millis) / 1e3).strftime('%Y-%m-%d %H:%M:%S'))
            credential = str(form.cleaned_data['credential'])
            orrcredential = str(form.cleaned_data['orrcredential'])
            d1 = form.cleaned_data['d1']
            d2 = form.cleaned_data['d2']
            d3 = form.cleaned_data['d3']
            h1 = form.cleaned_data['h1']
            h2 = form.cleaned_data['h2']
            h3 = form.cleaned_data['h3']
            j1 = form.cleaned_data['j1']
            j2 = form.cleaned_data['j2']
            j3 = form.cleaned_data['j3']
            angle = form.cleaned_data['angle']
            status = str(form.cleaned_data['status'])
            operator = str(form.cleaned_data['operator'])
            geoLoc = str(form.cleaned_data['location'])
            scan_auth = str(form.cleaned_data['scan_auth'])
            if RegPhoneNo == True:
                ac1 = Reg_phoneNumber.objects.values_list('PhoneNumber', flat=True)
                ac = list(map(int, ac1))
                for number in ac:
                    print(number)
                    if scan_auth != number:
                        return render(request,'raw.html',{'data': error_codes[3],})

            productDetails = str(request.POST['productDetails'])
            dispatch_id = 'NA'
            product_details = 'NA'
            comments = 'NA'
            bit_mask = str(form.cleaned_data['bit_mask'])
            color_profile = str(form.cleaned_data['color_profile'])
            img_link = "/media/documents/signature-not-found-4.png"
            email_id = str(form.cleaned_data['email_id'])
            nfc_id = str(form.cleaned_data['nfc_id'])
            nfc_data = str(form.cleaned_data['nfc_data'])
            print(request.META['REMOTE_ADDR'])
            remote_add = request.META['REMOTE_ADDR']
            match = "NZ"
            print(match)
            if match is not None:
                client_timezone = match.timezone
                import pytz
                tz = pytz.timezone(client_timezone)

                client_time_now = datetime.datetime.now(tz).replace(tzinfo=None)
                print(client_time_now)
                client_scan_time = datetime.datetime.fromtimestamp(float(time_millis) / 1e3)
                if client_scan_time > client_time_now:
                    elapsedTime = client_scan_time - client_time_now
                else:
                    elapsedTime = client_time_now - client_scan_time
                diff_time = divmod(elapsedTime.total_seconds(), 60)
                diff_minutes = diff_time[0]
                if diff_minutes >= 120:
                    orrcredential = 2000
                print(diff_minutes)
            else:
                pass
            bm = []
            try:
                bm = bit_mask.split('|')
                #print bm
            except:
                print("bit mask parsing error")
            #parsing address from geo-codes.
            if len(bm) > 6 and bm[5] == 'true':
                img_link = '/media/documents/' + asset_code + "_" + operator + "_" + time_millis + ".jpg"
            dep = Deployment.objects.filter(user=user)
            dep_path = dep[0].dep_path
            dep_name = dep[0].dep_name    
            location = getAddress(geoLoc,dep_name)
            model_name = 'Verification'
            #from django.db.models.loading import get_model
            from django.apps import apps
            #from django.utils.importlib import import_module
            from importlib import import_module
            from core.utils import alert_tm
            if status == 'Registered':
                model_name = 'Registration'
            else:
                model_name = 'Verification'
            Verification = apps.get_model(dep_path, model_name)

            status_code = apps.getStatusCode(status)
            anomaly_reg = apps.get_model(dep_path, "AnomalyRegistrations")

            # check if company name is correct
            dep = Deployment.objects.filter(user=user)
            company_dep_name = dep[0].dep_name
            if company_dep_name != company_name:
                error_code = 4
                x = anomaly_reg(asset_code=asset_code,
                                scan_time=scan_time,
                                credential=credential,
                                orr_credential=int(orrcredential),
                                d1=d1,
                                d2=d2,
                                d3=d3,
                                h1=h1,
                                h2=h2,
                                h3=h3,
                                j1=j1,
                                j2=j2,
                                j3=j3,
                                angle=angle,
                                status=status_code,
                                geo_location=geoLoc,
                                street=location['street'],
                                locality=location['locality'],
                                city=location['city'],
                                state=location['state'],
                                postal_code=location['postal_code'],
                                country=location['country'],
                                operator=operator,
                                auth_code=scan_auth,
                                product_details=product_details,
                                bit_mask=bit_mask,
                                color_profile=color_profile,
                                image=img_link,
                                email_id=email_id,
                                company_name=company_name,
                                dispatch_id=dispatch_id,
                                comments=comments)
                x.save()
                return render(request,'raw.html',{'data': error_codes[error_code],})

            # check if Registration Table is locked or unlocked
            with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
                data1 = json.load(f)
                s = data1["registration_lock"]
            if status_code == 1 and s == "True":
                error_code = 9
                x = anomaly_reg(asset_code=asset_code,
                                scan_time=scan_time,
                                credential=credential,
                                orr_credential=int(orrcredential),
                                d1=d1,
                                d2=d2,
                                d3=d3,
                                h1=h1,
                                h2=h2,
                                h3=h3,
                                j1=j1,
                                j2=j2,
                                j3=j3,
                                angle=angle,
                                status=status_code,
                                geo_location=geoLoc,
                                street=location['street'],
                                locality=location['locality'],
                                city=location['city'],
                                state=location['state'],
                                postal_code=location['postal_code'],
                                country=location['country'],
                                operator=operator,
                                auth_code=scan_auth,
                                product_details=product_details,
                                bit_mask=bit_mask,
                                color_profile=color_profile,
                                image=img_link,
                                email_id=email_id,
                                company_name=company_name,
                                dispatch_id=dispatch_id,
                                comments=comments)
                x.save()
                return render(request,'raw.html',{'data': error_codes[error_code],})

            else:

                if credential == "External" and status_code == 1:
                    print("Exterrnal")
                    #from django.db.models.loading import get_model
                    Registration = apps.get_model(dep_path, 'Registration')
                    Verification = apps.get_model(dep_path, 'Verification')
                    #dep_list = get_dep_list()
                    #dep = Deployment.objects.filter(user=user)
                    #dep_name = dep[0].dep_name

                    #New Dep_list code below
                    from core.utils import read_dep_list
                    dep_list = read_dep_list()
                    Loyalty_scan = dep_list["loyalty_scan"]
                    #new dep_list end

                    #Loyalty_scan = True
                    if Loyalty_scan == "true":
                        print("Loyalty scan True")
                        ext_count = Registration.objects.filter(asset_code__exact=asset_code, credential="External", status=1).count()
                        int_cnt = Registration.objects.filter(asset_code__exact=asset_code, credential="Internal", status=1).count()
                        print(ext_count)
                        if ext_count == 0 and int_cnt > 0:
                            ext_count = 0
                            r = Registration.objects.filter(asset_code__exact=asset_code, credential="Internal", status=1)
                            r.delete()
                            x = Registration(asset_code=asset_code,
                                             scan_time=scan_time,
                                             credential=credential,
                                             orr_credential=int(orrcredential),
                                             d1=d1,
                                             d2=d2,
                                             d3=d3,
                                             h1=h1,
                                             h2=h2,
                                             h3=h3,
                                             j1=j1,
                                             j2=j2,
                                             j3=j3,
                                             angle=angle,
                                             status=status_code,
                                             geo_location=geoLoc,
                                             street=location['street'],
                                             locality=location['locality'],
                                             city=location['city'],
                                             state=location['state'],
                                             postal_code=location['postal_code'],
                                             country=location['country'],
                                             operator=operator,
                                             auth_code=scan_auth,
                                             product_details=product_details,
                                             bit_mask=bit_mask,
                                             color_profile=color_profile,
                                             image=img_link,
                                             email_id=email_id,
                                             company_name=company_name,
                                             dispatch_id=dispatch_id,
                                             comments=comments)
                            x.save()
                            error_code = 0
                            data_entry = False
                        elif ext_count > 0:
                            error_code = 7
                            data_entry = False
                            anomaly_reg = apps.get_model(dep_path, "AnomalyRegistrations")
                            x = anomaly_reg(asset_code=asset_code,
                                            scan_time=scan_time,
                                            credential=credential,
                                            orr_credential=int(orrcredential),
                                            d1=d1,
                                            d2=d2,
                                            d3=d3,
                                            h1=h1,
                                            h2=h2,
                                            h3=h3,
                                            j1=j1,
                                            j2=j2,
                                            j3=j3,
                                            angle=angle,
                                            status=status_code,
                                            geo_location=geoLoc,
                                            street=location['street'],
                                            locality=location['locality'],
                                            city=location['city'],
                                            state=location['state'],
                                            postal_code=location['postal_code'],
                                            country=location['country'],
                                            operator=operator,
                                            auth_code=scan_auth,
                                            product_details=product_details,
                                            bit_mask=bit_mask,
                                            color_profile=color_profile,
                                            image=img_link,
                                            email_id=email_id,
                                            company_name=company_name,
                                            dispatch_id=dispatch_id,
                                            comments=comments)
                            x.save()
                            with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
                                print("open file")
                                data1 = json.load(f)
                                l = data1["anomaly"]
                                if data1["anomaly"] == "False":
                                    data1["anomaly"] = "True"
                                    with open(PROJECT_PATH + 'smartDNA/static/json/settings.json', 'w', 777) as j:
                                        j.write(json.dumps(data1))
                        elif int_cnt == 0:
                            error_code = 14
                            data_entry = False
                            anomaly_reg = apps.get_model(dep_path, "AnomalyRegistrations")
                            x = anomaly_reg(asset_code=asset_code,
                                            scan_time=scan_time,
                                            credential=credential,
                                            orr_credential=int(orrcredential),
                                            d1=d1,
                                            d2=d2,
                                            d3=d3,
                                            h1=h1,
                                            h2=h2,
                                            h3=h3,
                                            j1=j1,
                                            j2=j2,
                                            j3=j3,
                                            angle=angle,
                                            status=status_code,
                                            geo_location=geoLoc,
                                            street=location['street'],
                                            locality=location['locality'],
                                            city=location['city'],
                                            state=location['state'],
                                            postal_code=location['postal_code'],
                                            country=location['country'],
                                            operator=operator,
                                            auth_code=scan_auth,
                                            product_details=product_details,
                                            bit_mask=bit_mask,
                                            color_profile=color_profile,
                                            image=img_link,
                                            email_id=email_id,
                                            company_name=company_name,
                                            dispatch_id=dispatch_id,
                                            comments=comments)
                            x.save()
                            with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
                                print("open file")
                                data1 = json.load(f)
                                l = data1["anomaly"]
                                if data1["anomaly"] == "False":
                                    data1["anomaly"] = "True"
                                    with open(PROJECT_PATH + 'smartDNA/static/json/settings.json', 'w', 777) as j:
                                        j.write(json.dumps(data1))
                        else:
                            error_code = 0
                            data_entry = False
                elif credential == "Internal" and status_code == 1:
                    print("Internal Again")
                    data_entry = False
                    anomaly_reg = apps.get_model(dep_path, "AnomalyRegistrations")
                    x = anomaly_reg(asset_code=asset_code,
                                    scan_time=scan_time,
                                    credential=credential,
                                    orr_credential=int(orrcredential),
                                    d1=d1,
                                    d2=d2,
                                    d3=d3,
                                    h1=h1,
                                    h2=h2,
                                    h3=h3,
                                    j1=j1,
                                    j2=j2,
                                    j3=j3,
                                    angle=angle,
                                    status=status_code,
                                    geo_location=geoLoc,
                                    street=location['street'],
                                    locality=location['locality'],
                                    city=location['city'],
                                    state=location['state'],
                                    postal_code=location['postal_code'],
                                    country=location['country'],
                                    operator=operator,
                                    auth_code=scan_auth,
                                    product_details=product_details,
                                    bit_mask=bit_mask,
                                    color_profile=color_profile,
                                    image=img_link,
                                    email_id=email_id,
                                    company_name=company_name,
                                    dispatch_id=dispatch_id,
                                    comments=comments)
                    x.save()
                    error_code = 10

                elif credential == "Internal" and status_code == 2:
                    #from django.db.models.loading import get_model
                    from django.apps import apps
                    Verification = apps.get_model(dep_path, 'Verification')
                    Registration = apps.get_model(dep_path, 'Registration')
                    #dep_list = get_dep_list()
                    #dep = Deployment.objects.filter(user=user)
                    #dep_name = dep[0].dep_name

                    #New Dep_list code below
                    from core.utils import read_dep_list
                    dep_list = read_dep_list()
                    Loyalty_scan = dep_list["loyalty_scan"]
                    #new Dep_list_code end

                    scan_time_dt = datetime.datetime.strptime(scan_time, '%Y-%m-%d %H:%M:%S')
                    time_dt = scan_time_dt - timedelta(days=30)
                    try:
                        loyalty_int_count = Verification.objects.filter(asset_code__exact=asset_code, status=2, credential=credential).count()
                    except:
                        loyalty_int_count = 0
                    if Loyalty_scan == "false":
                        layalty_int_count = 0
                    try:
                        loyalty_ext = Verification.objects.filter(asset_code__exact=asset_code, status=2, credential="External").order_by("-id")[0]
                        loyalty_ext_count = 1
                    except:
                        loyalty_ext_count = 0
                    if loyalty_int_count > 0:
                        error_code = 11  #already claimed loyalty
                        data_entry = False
                    elif loyalty_ext_count > 0 and (loyalty_ext.scan_time < time_dt):
                        data_entry = False
                        error_code = 12  #loyalty timw window expired
                    elif Registration.objects.filter(asset_code__exact=asset_code, credential="External", status=1).count() == 0:
                        #from django.db.models.loading import get_model
                        from django.apps import apps
                        if Loyalty_scan == "true":
                            error_code = 15
                            data_entry = False
                            print("Loyalty Cannot be claimed if external registration not done")
                    else:
                        error_code = 13
                        r = Registration.objects.filter(asset_code__exact=asset_code, credential="External", status=1)[0]
                        r.h1 = '100'
                        r.save()

                if status_code in (3, 4, 5, 8, 12, 15):

                    alert_tm(asset_code, status, scan_time, location, operator, company_name, dep_path, get_model)
                save_data = import_module(dep_path + '.save_data')
                Verification = apps.get_model(dep_path, model_name)
                #if status_code==1 and Verification.objects.filter(asset_code__exact=asset_code,status=1).count()>0 and data_entry != False:
                # data="Success-P1"
                if data_entry == True:
                    copy_proof = ""
                    t_id = save_data.saveData(asset_code, scan_time, time_millis, credential, int(orrcredential), d1, d2, d3, h1, h2, h3,
                                              angle, status, status_code, geoLoc, location['street'], location['locality'], location['city'],
                                              location['state'], location['postal_code'], location['country'], operator, username, password,
                                              scan_auth, product_details, bit_mask, color_profile, img_link, email_id, company_name, dispatch_id,
                                              comments, copy_proof, j1, j2, j3)

                    if nfc_id == 'NA' and nfc_data == 'NA':
                        print("Non NFC mode")
                    else:
                        try:
                            NFC = get_model(dep_path, "NFC")
                            NFC(asset_code=asset_code, nfc_id=nfc_id, nfc_data=nfc_data, status=status_code, scan_time=scan_time).save()
                        except:
                            print("Duplicate nfc data")
                    if error_code != 13:
                        error_code = 0
        else:
            error_code = 1
    else:
        error_code = 2
    print(error_code)
    return render(request,'raw.html',{'data': error_codes[error_code],})


@csrf_exempt
def otp_resend(request):
    print("sending otp")
    import boto3
    # Initialize SNS client
    sns_client = boto3.client(
        "sns",
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
        region_name=settings.region_name
    )
    phonenumber = str(request.POST["phonenumber"])
    if '+' in phonenumber:
        phonenumber = phonenumber[1:]
    phonenumber = phonenumber.lstrip('0')
    app_hash = request.POST["hash"]
    print(phonenumber)
    print("otp generation")
    import random
    from random import sample
    from smartdna.models import otp
    try:
        rec_data = otp.objects.filter(phonenumber=phonenumber, status="unused").order_by('-id')[0]
        otp_generated = rec_data.otp
    except:
        otp_generated = random.randint(1000, 9999)
        otp(phonenumber=phonenumber, otp=otp_generated, status="unused").save()
    response = sns_client.publish(PhoneNumber="+" + str(phonenumber),
                                  Message='<#> OTP for smartDNA app verification is :' + str(otp_generated) + ' ' + str(app_hash),
                                  MessageAttributes={
                                      'AWS.SNS.SMS.SenderID': {
                                          'DataType': 'String',
                                          'StringValue': 'SENDERID'
                                      },
                                      'AWS.SNS.SMS.SMSType': {
                                          'DataType': 'String',
                                          'StringValue': 'Transactional'
                                      }
                                  })

    print("sms sent")
    print(response)

    return render(request,'raw.html',{'data': "otp sent",})

@csrf_exempt
def otp_match(request):
    from smartdna.models import OTP
    phonenumber = str(request.POST["mobile_number"])
    if '+' in phonenumber:
        phonenumber = phonenumber[1:]
    phonenumber = phonenumber.lstrip('0')
    otp_rec = str(request.POST["otp"])
    res = "false"
    try:
        cur = OTP.objects.filter(phone_number=phonenumber).order_by('-id')[0]
        otp_gen = cur.otp
        if otp_gen == otp_rec:
            res = "true"
            r = OTP.objects.filter(phone_number=phonenumber).order_by('-id')[0]

            r.save()
    except Exception as e:
        print("faaaaaaaaaaaaaaaaale",e)
        res = "false"
    return render(request,'raw.html',{'data': res,})

@csrf_exempt
def otp_gen(request):
    print("sending otp")
    print(request.POST)
    import boto3
    from smartdna.models import OTP
    # Initialize SNS client
    sns_client = boto3.client(
        "sns",
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
        region_name=settings.region_name
    )
    phonenumber = str(request.POST["phonenumber"])
    if '+' in phonenumber:
        phonenumber = phonenumber[1:]
    phonenumber = phonenumber.lstrip("0")
    app_hash = request.POST["hash"]
    print(phonenumber)
    print("otp generation")
    import random
    from random import sample
    otp_generated = random.randint(1000, 9999)
    print(otp_generated)
    res = " OTP NOT SENT"
    OTP(phonenumber=phonenumber, otp=otp_generated).save()
    response = sns_client.publish(PhoneNumber="+" + str(phonenumber),
                                  Message='<#> OTP for smartDNA app verification is :' + str(otp_generated) + ' ' + str(app_hash),
                                  MessageAttributes={
                                      'AWS.SNS.SMS.SenderID': {
                                          'DataType': 'String',
                                          'StringValue': 'SENDERID'
                                      },
                                      'AWS.SNS.SMS.SMSType': {
                                          'DataType': 'String',
                                          'StringValue': 'Transactional'
                                      }
                                  })

    print("sms sent")
    print(response)

    return render(request,'raw.html',{'data': "otp sent",})


def get_status_color(status):
    if status == 1:
        return "blue"
    if status == 12:
        return "yellow"
    if status == 2 or status == 13:
        return "green"
    if status == 3 or status == 4 or status == 5 or status == 14 or status == 15:
        return "red"
    return "grey"


'''def get_dep_list():
    #dep_list_data = requests.get('http://linksmartdna.com/deployments/dep_list.json')
    dep_list_data = requests.get('https://deplist-bucket.s3.amazonaws.com/dep_list.json')
    dep_list_tmp = dep_list_data.text
    dep_list_tmp = json.loads(dep_list_tmp)
    return dep_list_tmp["dep_list"]'''

#New deplist function below
def get_dep_list():
    with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
         data1 = json.load(f)
         dep_list_url = data1["deplist"]
    dep_list_data = requests.get(dep_list_url)
    #dep_list_data = requests.get('https://d2z7pfyqf5j5sl.cloudfront.net/dep_list.json')
    #dep_list_data = requests.get('https://deplist-bucket.s3.amazonaws.com/dep_list.json')

    dep_list_tmp = dep_list_data.text
    dep_list_tmp = json.loads(dep_list_tmp)
    data = dep_list_tmp["dep_list"]
    print (data["smartdna_prod"]["default_value"]["live_tracking"])
    return dep_list_tmp["dep_list"]


'''
@csrf_exempt
def verification_details(request, asset_code):
    username = request.POST['username']
    password = request.POST['password']
    user = authenticate(username=username, password=password)
    if not user:
        return render(request,'raw.html',{'data': "unauthorised access",})
    dep = Deployment.objects.filter(user=user)
    dep_path = dep[0].dep_path
    #dep_name = dep[0].dep_name
    #dep_list = get_dep_list()[dep_name]

    #New Dep_list code below
    from core.utils import read_dep_list
    dep_list = read_dep_list()

    product_info_link = []
    #from django.db.models.loading import get_model
    from django.apps import apps
    Verification = apps.get_model(dep_path, "Verification")
    Registration = apps.get_model(dep_path, "Registration")
    try:
     if 'verification_response' in dep_list and 'link_url' in dep_list['verification_response']:
        #product_info_link = dep_list['verification_response']['link_url'] + "/" + asset_code
        r = Registration.objects.filter(asset_code=asset_code)[0]
        product_details_string = r.comments
        a = product_details_string.split(" ")
        for i in range(0,len(a)):
              print("prod info 11111111111111111111")
              if 'http://' in a[i] or 'https://' in a[i]:
                product_info_link.append(a[i])
    except:
        product_info_link.append("http://www.linksmartdna.com/bosch-prod-1/")
        product_info_link.append("http://www.linksmartdna.com/bosch-prod-2/")
    if len(product_info_link)==0:
        product_info_link.append("http://www.linksmartdna.com/bosch-prod-1/")
        product_info_link.append("http://www.linksmartdna.com/bosch-prod-2/")


    #from django.db.models.loading import get_model
    from django.apps import apps
    # dep_path = "smartdna"
    data = []

    # Registration data
    for v in Registration.objects.filter(asset_code=asset_code):
        loc = v.geo_location.split("|")
        data.append({'lat': loc[0], 'lon': loc[1], 'color': get_status_color(v.status)})

    # Verification data
    for v in Verification.objects.filter(asset_code=asset_code):
        loc = v.geo_location.split("|")
        if loc[0].strip() == "0.0" and loc[1].strip() == "0.0":
            continue
        data.append({'lat': loc[0].strip(), 'lon': loc[1].strip(), 'color': get_status_color(v.status)})
    return render(request,'map_verification.html', {'data': data, 'product_info_link': product_info_link})
'''

@csrf_exempt
def verification_details(request, asset_code):
    username = request.POST['username']
    password = request.POST['password']
    user = authenticate(username=username, password=password)
    if not user:
        return render(request,'raw.html',{'data': "unauthorised access",})
    dep = Deployment.objects.filter(user=user)
    dep_path = dep[0].dep_path
    #dep_name = dep[0].dep_name
    #dep_list = get_dep_list()[dep_name]

    #New Dep_list code below
    from core.utils import read_dep_list
    dep_list = read_dep_list()

    product_info_link = []
    #from django.db.models.loading import get_model
    from django.apps import apps
    Verification = apps.get_model(dep_path, "Verification")
    Registration = apps.get_model(dep_path, "Registration")
    try:
     if 'verification_response' in dep_list and 'link_url' in dep_list['verification_response']:
        #product_info_link = dep_list['verification_response']['link_url'] + "/" + asset_code
        r = Registration.objects.filter(asset_code=asset_code)[0]
        product_details_string = r.comments
        a = product_details_string.split(" ")
        for i in range(0,len(a)):
              print("prod info 11111111111111111111")
              if 'http://' in a[i] or 'https://' in a[i]:
                product_info_link.append(a[i])
    except:
        product_info_link.append("http://www.linksmartdna.com/bosch-prod-1/")
        product_info_link.append("http://www.linksmartdna.com/bosch-prod-2/")
    if len(product_info_link)==0:
        product_info_link.append("http://www.linksmartdna.com/bosch-prod-1/")
        product_info_link.append("http://www.linksmartdna.com/bosch-prod-2/")


    #from django.db.models.loading import get_model
    from django.apps import apps
    # dep_path = "smartdna"
    data = []

    # Registration data
    for v in Registration.objects.filter(asset_code=asset_code):
        loc = v.geo_location.split("|")
        data.append({'lat': loc[0], 'lon': loc[1], 'color': get_status_color(v.status)})

    # Verification data
    for v in Verification.objects.filter(asset_code=asset_code):
        loc = v.geo_location.split("|")
        if loc[0].strip() == "0.0" and loc[1].strip() == "0.0":
            continue
        data.append({'lat': loc[0].strip(), 'lon': loc[1].strip(), 'color': get_status_color(v.status), 'city':v.city ,'time':v.scan_time, 'status':v.status})
    return render(request,'map_verification.html', {'data': data, 'product_info_link': product_info_link})


def mail_alert(request):
    data = scan_alert()

    return render(request,'raw.html',{'data': data,})


@csrf_exempt
def get_reg_image(request, asset_code):
    username = request.POST['username']
    password = request.POST['password']
    try:
        user = authenticate(username=username, password=password)
        if not user:
            return HttpResponse(status=401)

        dep = Deployment.objects.filter(user=user)
        dep_path = dep[0].dep_path
        dep_name = dep[0].dep_name
        #from django.db.models.loading import get_model
        from django.apps import apps
        #from django.core.servers.basehttp import FileWrapper
        from wsgiref.util import FileWrapper
        from django.http import StreamingHttpResponse
        Registration = apps.get_model(dep_path, "Registration")
        for v in Registration.objects.filter(asset_code=asset_code):
            filename = PROJECT_PATH + "smartDNA" + v.image.name
            wrapper = FileWrapper(open(filename, 'rb'))
            response = StreamingHttpResponse(wrapper)
            response['Content-Length'] = os.path.getsize(filename)
            response['Content-Disposition'] = 'attachment; filename=image.jpg'
            return response
    except Exception as e:
        print("Errror",e)
        return HttpResponse(status=404)

@csrf_exempt
def repopulate_prepackaging(request):
    response = "complete"
    import requests
    from django.db import connection
    r = requests.get('http://ec2-54-188-117-39.us-west-2.compute.amazonaws.com:8001/pre_pack_cred')
    with connection.cursor() as cursor:
        for line in r.text.split(";"):
            if len(line.strip()) <= 0:
                continue
            cursor.execute(line)
        cursor.execute("""ALTER TABLE smartdna_general_label_47mm
                ADD COLUMN angle varchar(20) not null default '5'""")
        cursor.execute("""ALTER TABLE smartdna_general_label_47mm
                ADD COLUMN `type` varchar(5) not null default '47mm'""")
        cursor.execute("""ALTER TABLE smartdna_general_label_47mm
                        ADD COLUMN `cred_id` int(11) not null default '0'""")
        # TODO: Remove below line
        cursor.execute("""update smartdna_general_label_47mm set cred_id = id""")
        cursor.execute("""alter table smartdna_general_label_47mm modify column angle double default 5""")

    return render(request,'raw.html',{'data': response})

@csrf_exempt
def appless_verify(request,company_name,asset_code):
    print (company_name , asset_code)
    cp = company_name
    return  render(request,'admin/appless_verify.html',{"asset_code":asset_code,"company_name":cp} ,)


@csrf_exempt
def verify_qr(request,company_name,asset_code,phonenumber,lat,lon):
        location = str(lat)+"|"+str(lon)
        asset_code_2 = asset_code
#        asset_code="https://ec2-34-211-241-55.us-west-2.compute.amazonaws.com:8005/verify_qr/smartdna_prod/"+asset_code+"/"
        #from django.db.models.loading import get_model
        from django.apps import apps
        print("appless verification")
        print("request meta", request.META['HTTP_USER_AGENT'])
        print("remote address", request.META['REMOTE_ADDR'])
        remote_addr= request.META['REMOTE_ADDR']
        meta_data =  request.META['HTTP_USER_AGENT']
        meta_data = meta_data[meta_data.find("(")+1 : meta_data.find(")")]
        save_data = True
     #   if "Windows" in meta_data:
      #   return render_to_response('raw.html', { 'data': "Access to url only allowed from mobile devices"})

        Registration = apps.get_model("smartdna", "Registration")
        Verification = apps.get_model("smartdna", "Verification")
        Appless_Verification = apps.get_model("smartdna", "Appless_Verification")
        message="NA"
        title="NA"
        v_count_app=0
        try:
                obj = Registration.objects.get(asset_code=asset_code, status=1)
                v_count_verified = Verification.objects.filter(asset_code=asset_code, status=2).count()
                v_count_duplicate = Verification.objects.filter(asset_code=asset_code, status=5).count()
                v_count_validqr = Verification.objects.filter(asset_code=asset_code, status=15).count()
                v_count_tampered = Verification.objects.filter(asset_code=asset_code, status=3).count()
                if v_count_verified > 1:
                   v_count_app = v_count_app + 1

                if v_count_duplicate > 1:
                   v_count_app = v_count_app + 1

                if v_count_validqr > 1:
                   v_count_app = v_count_app + 1

                if v_count_tampered > 1:
                   v_count_app = v_count_app + 1

                v_count_app = v_count_app + Verification.objects.filter(asset_code=asset_code, status__in=[5,15]).count()
                loyalty=0
                loyalty = Verification.objects.filter(asset_code=asset_code, orr_credential=10).count()

                try:
                    obj_appless =  Appless_Verification.objects.filter(asset_code=asset_code)[0]
                    v_count_appless = obj_appless.hit_count
                except IndexError:
                    v_count_appless = 0
                    obj_appless = None
                print("v_count_appless",v_count_appless)
                print("v_count_app",v_count_app)
                v_count = v_count_app + v_count_appless
                if obj_appless is not None:

                 date_2= obj_appless.last_hit_time
                 date_1 = datetime.datetime.now()
                 diff = date_1 - date_2
                 print("11111111111111111111111111111111111111")
                 print(diff.seconds)
                 print(diff.days)
                 '''if obj_appless.last_source_ip==remote_addr and obj_appless.last_device_config==meta_data and diff.seconds<600 and diff.days==0:
                  date_2= datetime.datetime.now()
                  date_1 = datetime.datetime.now() + datetime.timedelta(minutes = 10)
                  diff = date_1 - date_2
                  print(date_1)
                  print(date_1 - date_2)
                  print(diff.seconds)
                  print(diff.days)

                  print("No count+  increase")
                  save_data = False
                 else:'''
                 obj_appless.hit_count = v_count_appless+1
                 obj_appless.last_source_ip = remote_addr
                 print("meta data save",meta_data)
                 obj_appless.last_device_config=meta_data
                 obj_appless.auth_code = phonenumber
                 obj_appless.geo_location = location
                 obj_appless.save()
                else:
                 Appless_Verification(asset_code=asset_code,hit_count=1,last_source_ip=remote_addr,company_name=company_name,last_device_config=meta_data).save()
                if v_count > 2:
#                       return render_to_response('raw.html', {'data': 'Anomaly'}
                      if save_data:
                        scan_time= datetime.datetime.now(tz=None)
                        x = Verification(asset_code=asset_code,
                                            scan_time=scan_time,
                                            credential="none",
                                            orr_credential=0,
                                            d1="0.0",
                                            d2="0.0",
                                            d3= "0.0",
                                            h1= "0.0",
                                            h2= "0.0",
                                            h3= "0.0",
                                            j1= "0.0",
                                            j2= "0.0",
                                            j3= "0.0",
                                            angle= "0" ,
                                            status= 19,
                                            geo_location= location,
                                            street= "NA",
                                            locality= "NA",
                                            city= "NA",
                                            state= "NA",
                                            postal_code= "NA",
                                            country= "NA",
                                            operator= "operator",
                                            auth_code= phonenumber,
                                            product_details= "NA",
                                            bit_mask= "NA",
                                            color_profile= "NA",
                                            image= "NA",
                                            email_id= "NA",
                                            company_name= company_name,
                                            dispatch_id= "NA",
                                            comments= "NA",
                                            copy_proof= "NA")
                        x.save()
                      message="anomaly"
                      print("anomaly")
                      return render(request,'admin/verify_qr.html', {'message': message, 'asset_code': asset_code_2,'phonenumber':phonenumber,'location':location,'company_name':company_name})
                else:
#                   return render_to_response('raw.html', {'data': 'Valid'})
                      if save_data:
                        scan_time= datetime.datetime.now(tz=None)
                        status= 17
                        x = Verification(asset_code=asset_code,
                                            scan_time=scan_time,
                                            credential="none",
                                            orr_credential=0,
                                            d1="0.0",
                                            d2="0.0",
                                            d3= "0.0",
                                            h1= "0.0",
                                            h2= "0.0",
                                            h3= "0.0",
                                            j1= "0.0",
                                            j2= "0.0",
                                            j3= "0.0",
                                            angle= "0" ,
                                            status= status,
                                            geo_location= location,
                                            street= "NA",
                                            locality= "NA",
                                            city= "NA",
                                            state= "NA",
                                            postal_code= "NA",
                                            country= "NA",
                                            operator= "operator",
                                            auth_code= phonenumber,
                                            product_details= "NA",
                                            bit_mask= "NA",
                                            color_profile= "NA",
                                            image= "NA",
                                            email_id= "NA",
                                            company_name= company_name,
                                            dispatch_id= "NA",
                                            comments= "NA",
                                            copy_proof= "NA")
                        x.save()
                      message="valid"
                      print("valid")
                      #return render(request,'admin/verify_qr.html', {'message': message, 'asset_code': asset_code_2},)
                      return render(request,'admin/verify_qr.html', {'message': message, 'asset_code': asset_code_2,'phonenumber':phonenumber,'location':location,"company_name":company_name})

        except Registration.DoesNotExist:
                      if save_data:
                        obj = None
#            return render_to_response('raw.html', {'data': 'Invalid'})
                        status= 18
                        time_millis = time.time()
                        scan_time = str(datetime.datetime.fromtimestamp(float(time_millis) / 1e3).strftime('%Y-%m-%d %H:%M:%S'))
                        x = Verification(asset_code=asset_code,
                                            scan_time=scan_time,
                                            credential="none",
                                            orr_credential=0,
                                            d1="0.0",
                                            d2="0.0",
                                            d3= "0.0",
                                            h1= "0.0",
                                            h2= "0.0",
                                            h3= "0.0",
                                            j1= "0.0",
                                            j2= "0.0",
                                            j3= "0.0",
                                            angle= "0" ,
                                            status= status,
                                            geo_location= location,
                                            street= "NA",
                                            locality= "NA",
                                            city= "NA",
                                            state= "NA",
                                            postal_code= "NA",
                                            country= "NA",
                                            operator= "operator",
                                            auth_code= phonenumber,
                                            product_details= "NA",
                                            bit_mask= "NA",
                                            color_profile= "NA",
                                            image= "NA",
                                            email_id= "NA",
                                            company_name= company_name,
                                            dispatch_id= "NA",
                                            comments= "NA",
                                            copy_proof= "NA")
                        x.save()
                        message = "invalid"
                        print("invalid")
                        #return render(request,'admin/verify_qr.html', {'message': message, 'asset_code': asset_code},)
                        return render(request,'admin/verify_qr.html', {'message': message, 'asset_code': asset_code_2,'phonenumber':phonenumber,'location':location,"company_name":company_name})

#        return render_to_response('raw.html', {'data': 'Invalid'})
        message = "invalid"
        #return render(request,'admin/verify_qr.html', {'message': message, 'asset_code': asset_code},)
        return render(request,'admin/verify_qr.html', {'message': message, 'asset_code': asset_code_2,'phonenumber':phonenumber,'location':location,"company_name":company_name})


@csrf_exempt
def appless_num_update(request):
        #from django.db.models.loading import get_model
        from django.apps import apps
        print("Appless Num Update")
        if request.is_ajax():
                number = request.POST.get('number', False)
                asset_code = request.POST.get('code', False)
 #               asset_code="https://ec2-34-211-241-55.us-west-2.compute.amazonaws.com:8005/verify_qr/smartdna_prod/"+asset_code+"/" 
                print("number",number)
                print("asset_code",asset_code)
                Verification = apps.get_model("smartdna", "Verification")
                obj_ver = Verification.objects.filter(asset_code=asset_code).order_by("-id")[0]
                if obj_ver.auth_code == 'NA':
                        print(obj_ver)
                        obj_ver.auth_code = number
                        obj_ver.save()
                print("Success")
                ver = json.dumps({"data":"ok"})
                return HttpResponse(ver, content_type="application/json")	


@csrf_exempt
def appless_loyalty(request):
    print("Claiming Loyalty")
    from django.apps import apps
    if request.is_ajax():
        number = request.POST.get('number', False)
        asset_code = request.POST.get('code', False)
        print(number, asset_code)
        Verification = apps.get_model("smartdna", "Verification")
        try:
         obj_appless =  Verification.objects.filter(asset_code=asset_code,status=17)[0]
        except:
         obj_appless = None
        try:
         claimed_loyalty =  Verification.objects.filter(asset_code=asset_code, orr_credential=10)[0]
        except:
         claimed_loyalty=None
        if obj_appless is not None and claimed_loyalty is None:
                        status= 18
                        time_millis = time.time()
                        scan_time = str(datetime.datetime.fromtimestamp(float(time_millis) / 1e3).strftime('%Y-%m-%d %H:%M:%S'))
                        x = Verification(asset_code=asset_code,
                                            scan_time=scan_time,
                                            credential="none",
                                            orr_credential=10, #setting loyalty claimed
                                            d1="0.0",
                                            d2="0.0",
                                            d3= "0.0",
                                            h1= "0.0",
                                            h2= "0.0",
                                            h3= "0.0",
                                            j1= "0.0",
                                            j2= "0.0",
                                            j3= "0.0",
                                            angle= "0" ,
                                            status= 17,
                                            geo_location= "0.0|0.0",
                                            street= "NA",
                                            locality= "NA",
                                            city= "NA",
                                            state= "NA",
                                            postal_code= "NA",
                                            country= "NA",
                                            operator= "operator",
                                            auth_code= number,
                                            product_details= "NA",
                                            bit_mask= "NA",
                                            color_profile= "NA",
                                            image= "NA",
                                            email_id= "NA",
                                            company_name= "NA",
                                            dispatch_id= "NA",
                                            comments= "NA",
                                            copy_proof= "NA")
                        x.save()

                        print("Success")
                        ver = json.dumps({"data":"ok"})
                        return HttpResponse(ver, content_type="application/json")
        elif claimed_loyalty is not None:
         print("Loyalty already claimed")
         ver= json.dumps({"data":"already_registered"})
         return HttpResponse(ver, content_type="application/json")
        else:
          return HttpResponse('none', content_type="application/json")

@csrf_exempt
def get_whitelisted_phones(request):
        #from django.db.models.loading import get_model	
        from django.apps import apps
        BitmaskRegistrations = apps.get_model("smartdna", "BitmaskRegistrations")
        whitelisted_phones = set()
        data = BitmaskRegistrations.objects.filter()
        v_data=0
        for records in data:
          bm=[]
          bitmask = records.bit_mask
          bm = bitmask.split('|')
          if len(bm) >15:
                a= []
                a= bm[17].split('-')
                
                if bm[16]=="Verified" and a[1]>88 and a[3]>81:
                 whitelisted_phones.add(records.phone_model)
                 v_data= v_data+1
        print(whitelisted_phones)
        return render(request,'raw.html',{'data': whitelisted_phones,})

@csrf_exempt
def verify_qr2(request,company_name, asset_code):
        asset_code_2 = asset_code
#        asset_code="https://ec2-34-211-241-55.us-west-2.compute.amazonaws.com:8005/verify_qr/smartdna_prod/"+asset_code+"/"
        #from django.db.models.loading import get_model

        print("appless verification")
        print("request meta", request.META['HTTP_USER_AGENT'])
        print("remote address", request.META['REMOTE_ADDR'])
        remote_addr= request.META['REMOTE_ADDR']
        meta_data =  request.META['HTTP_USER_AGENT']
        if "iPhone" in meta_data:
          return render(request,'raw.html', { 'data': "Scan By Android Device"})
        meta_data = meta_data[meta_data.find("(")+1 : meta_data.find(")")]
        save_data = True
     #   if "Windows" in meta_data:
      #   return render_to_response('raw.html', { 'data': "Access to url only allowed from mobile devices"})

        Registration = apps.get_model("smartdna", "Registration")
        Verification = apps.get_model("smartdna", "Verification")
        Appless_Verification = apps.get_model("smartdna", "Appless_Verification")
        message="NA"
        title="NA"
        v_count_app=0
        try:
                obj = Registration.objects.get(asset_code=asset_code, status=1)
                v_count_verified = Verification.objects.filter(asset_code=asset_code, status=2).count()
                v_count_duplicate = Verification.objects.filter(asset_code=asset_code, status=5).count()
                v_count_validqr = Verification.objects.filter(asset_code=asset_code, status=15).count()
                v_count_tampered = Verification.objects.filter(asset_code=asset_code, status=3).count()
                if v_count_verified > 1:
                   v_count_app = v_count_app + 1

                if v_count_duplicate > 1:
                   v_count_app = v_count_app + 1

                if v_count_validqr > 1:
                   v_count_app = v_count_app + 1

                if v_count_tampered > 1:
                   v_count_app = v_count_app + 1

                v_count_app = v_count_app + Verification.objects.filter(asset_code=asset_code, status__in=[5,15]).count()
                loyalty=0
                loyalty = Verification.objects.filter(asset_code=asset_code, orr_credential=10).count()

                try:
                    obj_appless =  Appless_Verification.objects.filter(asset_code=asset_code)[0]
                    v_count_appless = obj_appless.hit_count
                except IndexError:
                    v_count_appless = 0
                    obj_appless = None
                print("v_count_appless",v_count_appless)
                print("v_count_app",v_count_app)
                v_count = v_count_app + v_count_appless
                if obj_appless is not None:

                 date_2= obj_appless.last_hit_time
                 date_1 = datetime.datetime.now()
                 diff = date_1 - date_2
                 print("11111111111111111111111111111111111111")
                 print(diff.seconds)
                 print(diff.days)
                 if obj_appless.last_source_ip==remote_addr and obj_appless.last_device_config==meta_data and diff.seconds<600 and diff.days==0:
                  date_2= datetime.datetime.now()
                  date_1 = datetime.datetime.now() + datetime.timedelta(minutes = 10)
                  diff = date_1 - date_2
                  print(date_1)
                  print(date_1 - date_2)
                  print(diff.seconds)
                  print(diff.days)

                  print("No count+  increase")
                  save_data = False
                 else:
                  obj_appless.hit_count = v_count_appless+1
                  obj_appless.last_source_ip = remote_addr
                  print("meta data save",meta_data)
                  obj_appless.last_device_config=meta_data
                  obj_appless.save()
                else:
                 Appless_Verification(asset_code=asset_code,hit_count=1,last_source_ip=remote_addr,company_name=company_name,last_device_config=meta_data).save()
                if v_count > 3:
#                       return render_to_response('raw.html', {'data': 'Anomaly'}
                      if save_data:
                        scan_time= datetime.datetime.now(tz=None)
                        x = Verification(asset_code=asset_code,
                                            scan_time=scan_time,
                                            credential="none",
                                            orr_credential=0,
                                            d1="0.0",
                                            d2="0.0",
                                            d3= "0.0",
                                            h1= "0.0",
                                            h2= "0.0",
                                            h3= "0.0",
                                            j1= "0.0",
                                            j2= "0.0",
                                            j3= "0.0",
                                            angle= "0" ,
                                            status= 19,
                                            geo_location= "0.0|0.0",
                                            street= "NA",
                                            locality= "NA",
                                            city= "NA",
                                            state= "NA",
                                            postal_code= "NA",
                                            country= "NA",
                                            operator= "operator",
                                            auth_code= "NA",
                                            product_details= "NA",
                                            bit_mask= "NA",
                                            color_profile= "NA",
                                            image= "NA",
                                            email_id= "NA",
                                            company_name= company_name,
                                            dispatch_id= "NA",
                                            comments= "NA",
                                            copy_proof= "NA")
                        x.save()
                      message="anomaly"
                      print("anomaly")
                      return render(request,'admin/verify_qr2.html', {'message': message, 'asset_code': asset_code_2},)
                else:
#                   return render_to_response('raw.html', {'data': 'Valid'})
                      if save_data:
                        scan_time= datetime.datetime.now(tz=None)
                        status= 17
                        x = Verification(asset_code=asset_code,
                                            scan_time=scan_time,
                                            credential="none",
                                            orr_credential=0,
                                            d1="0.0",
                                            d2="0.0",
                                            d3= "0.0",
                                            h1= "0.0",
                                            h2= "0.0",
                                            h3= "0.0",
                                            j1= "0.0",
                                            j2= "0.0",
                                            j3= "0.0",
                                            angle= "0" ,
                                            status= status,
                                            geo_location= "0.0|0.0",
                                            street= "NA",
                                            locality= "NA",
                                            city= "NA",
                                            state= "NA",
                                            postal_code= "NA",
                                            country= "NA",
                                            operator= "operator",
                                            auth_code= "NA",
                                            product_details= "NA",
                                            bit_mask= "NA",
                                            color_profile= "NA",
                                            image= "NA",
                                            email_id= "NA",
                                            company_name= company_name,
                                            dispatch_id= "NA",
                                            comments= "NA",
                                            copy_proof= "NA")
                        x.save()
                      message="valid"
                      print("valid")
                      return render(request,'admin/verify_qr2.html',{'message': message, 'asset_code': asset_code_2},)
        except Registration.DoesNotExist:
                      if save_data:
                        obj = None
#            return render_to_response('raw.html', {'data': 'Invalid'})
                        status= 18
                        time_millis = time.time()
                        scan_time = str(datetime.datetime.fromtimestamp(float(time_millis) / 1e3).strftime('%Y-%m-%d %H:%M:%S'))
                        x = Verification(asset_code=asset_code,
                                            scan_time=scan_time,
                                            credential="none",
                                            orr_credential=0,
                                            d1="0.0",
                                            d2="0.0",
                                            d3= "0.0",
                                            h1= "0.0",
                                            h2= "0.0",
                                            h3= "0.0",
                                            j1= "0.0",
                                            j2= "0.0",
                                            j3= "0.0",
                                            angle= "0" ,
                                            status= status,
                                            geo_location= "0.0|0.0",
                                            street= "NA",
                                            locality= "NA",
                                            city= "NA",
                                            state= "NA",
                                            postal_code= "NA",
                                            country= "NA",
                                            operator= "operator",
                                            auth_code= "NA",
                                            product_details= "NA",
                                            bit_mask= "NA",
                                            color_profile= "NA",
                                            image= "NA",
                                            email_id= "NA",
                                            company_name= company_name,
                                            dispatch_id= "NA",
                                            comments= "NA",
                                            copy_proof= "NA")
                        x.save()
                        message = "invalid"
                        print("invalid")
                        return render(request,'admin/verify_qr2.html',{'message': message, 'asset_code': asset_code},)
#        return render_to_response('raw.html', {'data': 'Invalid'})
        message = "invalid"
        return render(request,'admin/verify_qr2.html', {'message': message, 'asset_code': asset_code},)

@csrf_exempt
def qr_batch_reg(request):
    print("QR code batch registration")
    message = ''
    title = 'Import Data'
    if request.method == 'POST':
        form = qrRegForm(request.POST)
        if form.is_valid():
            dep_path = Deployment.objects.filter(user=request.user)[0].dep_path
            #from django.db.models.loading import get_model
            Registration = apps.get_model(dep_path, 'Registration')
            Iqr_Spatial = apps.get_model(dep_path, 'iqr_spartial')
            records = {}
            obj_reg = []
            if True:
                start_id = str(form.cleaned_data['start_id'])
                print(start_id)
                start_id_spatial = int(form.cleaned_data['start_id_spatial'])
                second_id = str(form.cleaned_data['second_id'])
                if "_" in start_id or "_" in second_id:
                 print("11111111111111111111111111")
                 try:		
                        a=[]
                        a = start_id.split('_')
                        start_id = a[len(a)-1]
                        b=[]
                        b = second_id.split('_')
                        second_id = b[len(b)-1]
                 except:
                        message = "Invaid Start ID and Second ID"
                        render(request,'admin/iqr_reg.html', {'form': form, 'message': message, 'title': title},)
                
                try :
                        start_id_spatial = int(form.cleaned_data['start_id_spatial'])
                        second_id_spatial = int(form.cleaned_data['second_id_spatial'])
                except:
                        message = "Invaid Start smartDNA ID and Second smartDNA ID"
                        render(request,'admin/iqr_reg.html', {'form': form, 'message': message, 'title': title},)
                batch_count = int(form.cleaned_data['batch_size'])
                spatial_obj_count = Iqr_Spatial.objects.filter().count()
                print("start id", start_id)
                print("second id", second_id)
                start_id = int(start_id)
                second_id = int(second_id)	
                if ((second_id_spatial-start_id_spatial)==1): 
                    if int(second_id) == int(start_id)+1:
                        if int(start_id_spatial) > int(second_id_spatial):
                           r=-1
                        else:
                           r=1    
                        if batch_count <= 1000000:
                            spatial_obj_count = Iqr_Spatial.objects.filter().count()
                            start_id_spatial = start_id_spatial % spatial_obj_count
                            for ids in range(0, int(batch_count)):
                                asset_id = str(start_id + ids)
                                spatial_id = (start_id_spatial + ids) % spatial_obj_count
                                print(spatial_id , "spatial id")
                                if spatial_id ==0:
                                        spatial_id = spatial_obj_count
                                spatial_obj_temp = Iqr_Spatial.objects.filter(spatial_id=spatial_id)[0]
                                spatial_orientation = spatial_obj_temp.spatial_orientation
                                print(spatial_orientation, asset_id)
                                time_millis = time.time()
                                scan_time = str(datetime.datetime.fromtimestamp(float(time_millis) / 1e3).strftime('%Y-%m-%d %H:%M:%S'))

                                try:
                                    records['asset_code'] = str(asset_id)
                                    records['scan_time'] = scan_time
                                    records['credential'] = "none"
                                    records['orr_credential']=0
                                    records['d1']="0.0"
                                    records['d2']="0.0"
                                    records['d3']="0.0"
                                    records['h1']="0.0"
                                    records['h2']="0.0"
                                    records['h3']=spatial_orientation
                                    records['j1']="0.0"
                                    records["j2"]="0.0"
                                    records["j3"]="0.0"
                                    records["angle"]="0"
                                    records["status"]=1
                                    records["geo_location"]="0.0|0.0"
                                    records["street"]="NA"
                                    records["locality"]="NA"
                                    records["city"]="NA"
                                    records["state"]="NA"
                                    records["postal_code"]="NA"
                                    records["country"]="NA"
                                    records['operator']="operator"
                                    records['auth_code']="NA"
                                    records['product_details']="NA"
                                    records['bit_mask']="NA"
                                    records['color_profile']='NA'
                                    records['image']="NA"
                                    records['email_id']="NA"
                                    records['company_name']="smartdna_prod"
                                    records["dispatch_id"]="NA"
                                    records['comments']="NA"
                                    records['copy_proof']="NA"
                                    v= Registration(**records)
                                    obj_reg.append(v)
                                except:
                                    print("Obj Reg Error") 
                                    obj_reg = None
                            if obj_reg is not None:
                                try:
                                        print("Bulk Registration")
                                        Registration.objects.bulk_create(obj_reg,batch_size=10000)
                                        message = ' Batch QR codes Registration Successful'
                                except:
                                        message = 'QR code Batch ALready Registered'
                                        print("Already Registered")  
                        else:
                            message = 'Batch size is too big, please try less than 100000'
                    else:
                        message = ' Inavlid Second ID or Start ID'
                else:
                    message = 'Invaid smartDNA start spatial ID or second spatial ID'
        else:
            message = 'Invalid Entries'
    else:
        form = qrRegForm()
    return render(request,'admin/iqr_reg.html', {'form': form, 'message': message, 'title': title},)

@csrf_exempt
def release_asset(request):
    print ('printing requestpost ',request.POST)
    from django.apps import apps
    from importlib import import_module
    assetcode = request.POST['asset_code']
    username = request.POST['username']
    password = request.POST['password']
    user = authenticate(username=username, password=password)
    if not user:
       return render(request,'raw.html', {'data': "unauthorised access"})
    phonenumber = str(request.POST["MOBILE_NUMBER"])
    if '+' in phonenumber:
        phonenumber = phonenumber[-10:]
        phonenumber = phonenumber.lstrip('0')
    print ('release phonenumber is '+ phonenumber)
    
    if not phonenumber == 'none':
      print ('Phone NUm:',phonenumber)  
      if not phonenumber.isdigit() or len(phonenumber)<10:
        data =str(phonenumber)+' Not a Valid Phone Number'
        return render(request,'raw.html',{'data':'Release Unauthorized'})
    
    from smartdna.models import Registration
    from smartdna.models import Reg_Nums
    from datetime import datetime,timedelta
    num_count = Reg_Nums.objects.all().count()
    if(phonenumber == 'none' and  num_count==0):
      try:
       reg = Registration.objects.filter(asset_code__exact=assetcode,status=1)[0]
       check_release_count = Registration.objects.filter(asset_code__exact=assetcode,status=10).count()
       if check_release_count > 0:
         try:
           check_release = Registration.objects.filter(asset_code__exact=assetcode,status=10).delete()
         except:
           return render(request,'raw.html',{'data':"Release Unsuccessful",})
       reg.status = 10
       reg.save()
      except:
       return render(request,'raw.html',{'data':"Release Unsuccessful"})

      from smartdna.models import Released_History
      from django.forms import model_to_dict
      try:
       kwargs = model_to_dict(reg, exclude=['id'])
       new_instance = Released_History.objects.create(**kwargs)
       new_instance.save()
      except:
       print ("could not add to released history")
      return render(request,'raw.html', {'data': assetcode+" Released Successfully",})

    try:
      regnums = Reg_Nums.objects.filter(auth_code=phonenumber)[0]
    except:
      return render(request,'raw.html',{'data':"Release Unauthorized"})
    ### SNheith diff release asset only after 2 hrs
    try:
      with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
          data1 = json.load(f)
          s = int(data1["release_interval"])
      time_diff = datetime.now() - timedelta(minutes = s)
      reg_asset = Registration.objects.filter(asset_code__exact=assetcode,status=1,scan_time__lt=time_diff)[0]
      print("Reg time passed 2 hrs",reg_asset.asset_code)
    except Exception as e:
      print ("Cannot be Released - reg time less than 2 hrs ", e)
      return render(request,'raw.html',{'data':"Release Timeout",})
    ## release asseet
    try:
      reg = Registration.objects.filter(asset_code__exact=assetcode,status=1)[0]
      check_release_count = Registration.objects.filter(asset_code__exact=assetcode,status=10).count()      
      if check_release_count > 0:
       try:
        print ('trying',assetcode)
        check_release = Registration.objects.filter(asset_code__exact=assetcode,status=10).delete()
       except:
        print ("could not release asset")
        return render(request,'raw.html',{'data':"Release Unsuccessful",})
      reg.status = 10
      reg.save()
    except:
       return render(request,'raw.html',{'data':"Release Unsuccessful",})
       
    from smartdna.models import Released_History
    #Released_History(**reg).save()
    from django.forms import model_to_dict
    try:
       kwargs = model_to_dict(reg, exclude=['id'])
       new_instance = Released_History.objects.create(**kwargs)
       new_instance.scan_time = datetime.now()
       new_instance.save()
    except:
       print ("could not add to released history")
       #return render_to_response('raw.html',{'data':"Released_History_Unsuccessful",})
    return render(request,'raw.html',{'data': assetcode+" Released Successfully",})


@csrf_exempt
def upload_target_branch(request):
    from core.utils import addUserActions
    if request.method == "POST":
      form = UpdateTargetBranchForm(request.POST,request.FILES)
      if form.is_valid():
         dep_path = Deployment.objects.filter(user=request.user)[0].dep_path
         excel = request.FILES['excel_file']
         book =  xlrd.open_workbook(file_contents=excel.read())
         sh = book.sheet_by_index(0)
         from core.models import Location
         if(sh.ncols!=2):
            title ='Upload Target Branches'
            message = 'Invalid Excel Format - Download Sample Excel from link Above for Reference'
            form = UpdateTargetBranchForm()
            if OTP_ENABLED:
                addUserActions(request,'Target Branches','Invalid Excel Format')
            return render(request,'admin/target_branch.html', {'form': form, 'message': message, 'title': title})
         try:
            Location.objects.all().delete()
            for rx in range(0, sh.nrows):
               geo_location = get_cell_string(sh.cell(rx,0))
               branch_code  = get_cell_string(sh.cell(rx,1))
               Location(geo_location=geo_location,location_name = branch_code).save()
         except:
            title ='Upload Target Branches'
            message = 'Could not upload Target branch'
            form = UpdateTargetBranchForm()
            if OTP_ENABLED:
                addUserActions(request,'Target Branches','Could Not Upload Target Branch')
            return render(request,'admin/target_branch.html', {'form': form, 'message': message, 'title': title})
         print ('shncols - ',sh.ncols,' shnrows - ',sh.nrows)
         form = UpdateTargetBranchForm()
         title = 'Upload Target Branch'
         message = 'Target Branches Updated!!'
         if OTP_ENABLED:
            addUserActions(request,'Target Branches','Updated Target Branch!')
         return render(request,'admin/target_branch.html', {'form': form, 'message': message, 'title': title})
      else:
         form = UpdateTargetBranchForm()
         title = 'Upload Target Branch'
         message = 'No File Chosen'
         if OTP_ENABLED:
            addUserActions(request,'Target Branches','No File Chosen')
         return render(request,'admin/target_branch.html', {'form': form, 'message': message, 'title': title})
    else:
      form = UpdateTargetBranchForm()
      title = 'Upload Target Branch'
      message = ''
      return render(request,'admin/target_branch.html', {'form': form, 'message': message, 'title': title})

@csrf_exempt
def interlink_qr(request):
    from core.utils import addUserActions
    import datetime
    form = UpdateInterlinkQrForm(request.POST, request.FILES)
    title = "Interlink QR"
    validexcel = False
    dep = Deployment.objects.filter(user=request.user)
    dep_path = dep[0].dep_path
    dep_name = dep[0].dep_name
    #dep_list = get_dep_list()[dep_name]

    #New Dep_list code below
    from core.utils import read_dep_list
    dep_list = read_dep_list()
    iqr_reg = dep_list["iqr_reg"]
    #New Dep_list code end

    print("IQR Reg -",iqr_reg)
    if request.method == "POST":
       if iqr_reg == "false":
           title = "Interlink QR"
           message = "Inetrlinking Is Not Enabled In This Deployment!"
           if OTP_ENABLED:
               addUserActions(request,message)
           return render(request,'admin/import_interlink_excel.html',{'data':'none','form':form,'message':message,'title':title})

       if form.is_valid():
          message = "valid"
          excel_file = request.FILES['excel_file']
          reel_size = request.POST['reel_size']
          i = 0
          book = xlrd.open_workbook(file_contents=excel_file.read())
          sh = book.sheet_by_index(0)
          #if sh.ncols ==2:
          print ('number of col in excel = ', sh.ncols,' rows = ', sh.nrows)
          i=0
          lastval=0
          
          number_of_rows  =0
          for mn in sh.col(0):
            number_of_rows += 1
          if int(number_of_rows) != int(reel_size):
            title = "Interlink QR"
            message = "Reel Size and Excel Colunms Do Not Match!"
            if OTP_ENABLED:
                addUserActions(request,message)
            return render(request,'admin/import_interlink_excel.html',{'data':'none','form':form,'message':message,'title':title})
           
          for rx in range(sh.nrows-1,-1,-1):
              print ('artid ',get_cell_string(sh.cell(rx,2)), ' rx = ',rx)
              try:
                 if lastval==0:
                    lastval=int(get_cell_string(sh.cell(rx,2)))
                 elif lastval!=0:
                    check_val = int(lastval-int(get_cell_string(sh.cell(rx,2))))
                    if (check_val<0 and i==1) :
                       val = 1
                       absval = abs(int(lastval-int(get_cell_string(sh.cell(rx,2)))))
                       lastval = int(get_cell_string(sh.cell(rx,2)))
                       nextval = int(get_cell_string(sh.cell(rx-1,2)))
                       valuediff = lastval - nextval
                       if not valuediff == -1:
                          print("Next val is",nextval)
                          title= "Interlink QR"
                          message = "Artefact Sequence Violation!"
                          if OTP_ENABLED:
                              addUserActions(request,"Interlink QR","Invalid Excel Format")
                          return render(request,'admin/import_interlink_excel.html',{'data':'none', 'form':form,'message':message,'title':title})
                    if check_val>0 and (i==1):
                       val = -1
                       absval = abs(int(lastval-int(get_cell_string(sh.cell(rx,2)))))
                       lastval = int(get_cell_string(sh.cell(rx,2)))
                       nextval = int(get_cell_string(sh.cell(rx-1,2)))
                       valuediff = lastval - nextval
                       if not valuediff == 1:
                          print("Next val is",nextval)
                          title= "Interlink QR"
                          message = "Artefact Sequence Violation!"
                          if OTP_ENABLED:
                              addUserActions(request,"Interlink QR","Invalid Excel Format")
                          return render(request,'admin/import_interlink_excel.html',{'data':'none', 'form':form,'message':message,'title':title})
                    elif i==2:
                      abs(int(get_cell_string(sh.cell(rx,2))))==absval
                      print ('validexcel1111')
                      validexcel = True
                      break
              except:
                 title= "Interlink QR" 
                 message = "Artefact Sequence Violation!"
                 if OTP_ENABLED:
                    addUserActions(request,"Interlink QR","Invalid Excel Format")
                 return render(request,'admin/import_interlink_excel.html',{'data':'none', 'form':form,'message':message,'title':title})
              i=i+1
          if validexcel == False:
             message = "Invalid Excel"
             if OTP_ENABLED:
                addUserActions(request,"Interlink QR","Invalid Excel File")
             return render(request,'admin/import_interlink_excel.html',{'data':'none', 'form':form,'message':message,'title':title})
          elif validexcel == True:
             from smartdna.models import Registration
####################################################################################
             for rx in range(sh.nrows-1,-1,-1):
                 if(get_cell_string(sh.cell(rx,1))) != None:
                    check_asset_code = get_cell_string(sh.cell(rx,1))
                    check_asset_code = check_asset_code.strip()
                    print (check_asset_code, ' checking if already registered')
                    check_reg_exits = Registration.objects.filter(asset_code=check_asset_code, status=1).count()
                    if(check_reg_exits>0):
                      message = 'This Asset is  Already Registered : ',check_asset_code
                      action_string = "Asset is Already Registered ",check_asset_code
                      if OTP_ENABLED:
                        addUserActions(request,"Interlink QR",action_string)
                      return render(request,'admin/import_interlink_excel.html',{'data':'none', 'form':form,'message':message,'title':title})
###################################################################################
             for rx in range(sh.nrows-1,-1,-1):
                 if(get_cell_string(sh.cell(rx,2))) != None:
                    modval = get_cell_string(sh.cell(rx,2))
                    modval = modval.strip()
                    modval = int(modval)%120
                    print ('modval is = ',modval)
                    angle = ((modval-1)*3)+3
                    asset_code = get_cell_string(sh.cell(rx,1))
                    asset_code = asset_code.strip()
                    print (asset_code, ' assetcodessss')
                    reg_exits = Registration.objects.filter(asset_code=asset_code, status=1).count()
                    time_millis = (datetime.datetime.now())
                    import time
                    time_millis = time.time()
                    scan_time = str(datetime.datetime.fromtimestamp(time_millis).strftime('%Y-%m-%d %H:%M:%S'))
                    if(reg_exits>0):
                      message = 'Asset Already Registered : ',asset_code
                      action_string = "Asset is Already Registered", asset_code
                      if OTP_ENABLED:
                        addUserActions(request,"Interlink QR",action_string)
                      return render(request,'admin/import_interlink_excel.html',{'data':'none', 'form':form,'message':message,'title':title})
                    else:
                      x = Registration(asset_code=asset_code,
                                             scan_time=scan_time,
                                             credential='0.0',
                                             orr_credential=int(1000),
                                             d1='0.0',
                                             d2='0.0',
                                             d3='0.0',
                                             h1=angle,
                                             h2='0.0',
                                             h3='0.0',
                                             j1='0.0',
                                             j2='0.0',
                                             j3='0.0',
                                             angle=angle,
                                             status='1',
                                             geo_location='0.0|0.0',
                                             street='NA',
                                             locality='NA',
                                             city='NA',
                                             state='NA',
                                             postal_code='NA',
                                             country='NA',
                                             operator='admin',
                                             auth_code='999999999',
                                             product_details='NA',
                                             bit_mask='NA',
                                             color_profile='nft',
                                             image='/media/documents/signature-not-found-4.png',
                                             email_id='NA',
                                             company_name=dep_name,
                                             dispatch_id='NA',
                                             comments='justcheck',
                                             copy_proof='1000,1000')
                      x.save()
                    last_art_id = int(get_cell_string(sh.cell(rx,2)))
                    last_art_id = last_art_id
                 elif(get_cell_string(sh.cell(rx,2))) == None:
                    print ('noneeeeee ',last_art_id, ' val = ',val)
                    if val<0:
                       modval = int(last_art_id-absval)%120
                       last_art_id = last_art_id-absval
                       angle = ((modval-1)*3)+3
                       asset_code = get_cell_string(sh.cell(rx,1))
                       asset_code = asset_code.strip()
                       print (asset_code, ' assetcodessss')
                       reg_exits = Registration.objects.filter(asset_code=asset_code, status=1).count()
                       import time
                       time_millis = time.time()
                       scan_time = str(datetime.datetime.fromtimestamp(time_millis).strftime('%Y-%m-%d %H:%M:%S'))
                       if(reg_exits>0):
                         print ('data already exists')
                       else:
                         x = Registration(asset_code=asset_code,
                                             scan_time=scan_time,
                                             credential='0.0',
                                             orr_credential=int(1000),
                                             d1='0.0',
                                             d2='0.0',
                                             d3='0.0',
                                             h1=angle,
                                             h2='0.0',
                                             h3='0.0',
                                             j1='0.0',
                                             j2='0.0',
                                             j3='0.0',
                                             angle=angle,
                                             status='1',
                                             geo_location='0.0|0.0',
                                             street='NA',
                                             locality='NA',
                                             city='NA',
                                             state='NA',
                                             postal_code='NA',
                                             country='NA',
                                             operator='admin',
                                             auth_code='999999999',
                                             product_details='NA',
                                             bit_mask='NA',
                                             color_profile='nft',
                                             image='/media/documents/signature-not-found-4.png',
                                             email_id='NA',
                                             company_name=dep_name,
                                             dispatch_id='NA',
                                             comments='justcheck',
                                             copy_proof='1000,1000')
                         x.save()
                    elif val>0:
                       modval = int(last_art_id+absval)%120
                       last_art_id = last_art_id+absval
                       angle = ((modval-1)*3)+3
                       asset_code = get_cell_string(sh.cell(rx,1))
                       print (asset_code, ' assetcodessss')
                       reg_exits = Registration.objects.filter(asset_code=asset_code, status=1).count()
                       import time
                       time_millis = time.time()
                       scan_time = str(datetime.datetime.fromtimestamp(time_millis).strftime('%Y-%m-%d %H:%M:%S'))
                       if(reg_exits>0):
                         print ('data already exists')
                       else:
                         x = Registration(asset_code=asset_code,
                                             scan_time=scan_time,
                                             credential='0.0',
                                             orr_credential=int(1000),
                                             d1='0.0',
                                             d2='0.0',
                                             d3='0.0',
                                             h1=angle,
                                             h2='0.0',
                                             h3='0.0',
                                             j1='0.0',
                                             j2='0.0',
                                             j3='0.0',
                                             angle=angle,
                                             status='1',
                                             geo_location='0.0|0.0',
                                             street='NA',
                                             locality='NA',
                                             city='NA',
                                             state='NA',
                                             postal_code='NA',
                                             country='NA',
                                             operator='admin',
                                             auth_code='999999999',
                                             product_details='NA',
                                             bit_mask='NA',
                                             color_profile='nft',
                                             image='/media/documents/signature-not-found-4.png',
                                             email_id='NA',
                                             company_name=dep_name,
                                             dispatch_id='NA',
                                             comments='justcheck',
                                             copy_proof='1000,1000 ')
                         x.save()
                       print ('modval is = ',modval,' absval ',absval)
             message = "Process Completed"
             if OTP_ENABLED:
                addUserActions(request,"Interlink QR","Successfully Interlinked QR")
             return render(request,'admin/import_interlink_excel.html',{'data':'none', 'form':form,'message':message,'title':title})
       else:
          form= UpdateInterlinkQrForm()
          message = ""
          title = 'Interlink QR'
          return render(request,'admin/import_interlink_excel.html',{'data':'none', 'form':form,'message':message,'title':title})
    else:
       form = UpdateInterlinkQrForm()
       title = 'Interlink QR'
       message = " "
       return render(request,'admin/import_interlink_excel.html',{'data':'none', 'form':form,'message':message,'title':title})


def upload_reg_nums(request):
   from core.utils import addUserActions
   if not request.user.is_superuser:
      raise Http404('Permission Denied')
  
   if request.method == "POST":
      form = UploadRegNumsForm(request.POST, request.FILES)
      title = 'Upload Excel'
      if form.is_valid():
         dep_path = Deployment.objects.filter(user=request.user)[0].dep_path
         #from django.db.models.loading import get_model
         from django.apps import apps
         #Registration = get_model(dep_path, 'Registration')
         #update_method = form.cleaned_data['update_method']
         #if update_method == "dynamic":
         from smartdna.models import Reg_Nums
         excel_file = request.FILES['excel_file']
         i = 0
         book = xlrd.open_workbook(file_contents=excel_file.read())
         sh = book.sheet_by_index(0)
         try:
          Reg_Nums.objects.all().delete()
          for rx in range(0, sh.nrows):
            auth_code_new = get_cell_string(sh.cell(rx, 0))
            if not auth_code_new.isdigit():
              form=UploadRegNumsForm()
              message = "Not A Valid Phone Number ",auth_code_new
              title = 'uploadExcel'
              if OTP_ENABLED:
                addUserActions(request,"Authorised Phone Number","Invalid Phone Number")
              return render(request,'admin/import_phonenumber.html', {'form': form, 'message': message, 'title': title})
               #Reg_Nums(auth_code=auth_code_new).save()
            if len(auth_code_new)!=10:
              form=UploadRegNumsForm()
              message = "Not A Valid Phone Number ",auth_code_new
              title = 'uploadExcel'
              if OTP_ENABLED:
                addUserActions(request,"Authorised Phone Number","Invalid Phone Number")
              return render(request,'admin/import_phonenumber.html', {'form': form, 'message': message, 'title': title})
            Reg_Nums(auth_code=auth_code_new).save()
            print ('Numb updated')
         except:
          form=UploadRegNumsForm()
          message = "Could not Upload"
          title = 'uploadExcel'
          if OTP_ENABLED:
            addUserActions(request,"Authorised Phone Number","Excel Upload Failed")
          return render(request,'admin/import_phonenumber.html', {'form': form, 'message': message, 'title': title})  
         form=UploadRegNumsForm()
         message = "Phone Numbers Updated Successfully"
         title = 'uploadExcel'
         if OTP_ENABLED:
            addUserActions(request,"Authorised Phone Number","Updated Authorised Phone Numbers")
         return render(request,'admin/import_phonenumber.html', {'form': form, 'message': message, 'title': title})
      else:
         form=UploadRegNumsForm()
         message = "Invalid Excel"
         title = 'uploadExcel'
         if OTP_ENABLED:
            addUserActions(request,"Authorised Phone Number","Invalid Excel Upload")
         return render(request,'admin/import_phonenumber.html', {'form': form, 'message': message, 'title': title})
   else:
      form=UploadRegNumsForm()
      message = "Upload Authorised Phone Numbers"
      title = 'uploadExcel'
      isSuperUser = request.user.is_superuser
      print (isSuperUser, "Super User 22222222222222222222222222222222222")
      return render(request,'admin/import_phonenumber.html', {'form': form, 'title':title})

 #context={}
 #   context['form']= UpdateProductDetailsForm()
 #   return render(request,'admin/import_data.html',{'form':form,'message':message,'title':title})


def email_otp(request):
   return render(request,'admin/email_otp.html',{'message':"otpis live"}, )

@csrf_exempt
def update_phonenumber(request):
    form = UpdatePhonenumberForm
    return render(request,'admin/import_phonenumber.html',{'data':'none', 'form':form},)


def redirect_2_alerts(request):
    num_days = 2 # shows result which more than 7days old (assests to be checked if they are num_days old)
    urlpath = "/admin/smartdna/not_scanned_alerts/"
    from smartdna.models import Registration,Verification
    from smartdna.models import Not_Scanned_Alerts
    print ('redirecting to alerts')
    rg_assets = Registration.objects.values_list('asset_code')
    print (len(rg_assets))
    Not_Scanned_Alerts.objects.all().delete()
    count = 0
    reg_days = 4 #from todays's date go back reg_days and get all the rg_assests till current date (these are the assests to be checked)
    reg_time_diff = None
    for i in rg_assets:
        #print "all assets ", i[0]
        barcode = i[0]
        count = count+1
        print ('barcodes = ',barcode,'  count ',count)
        #try:
        if(1 == 1):
         R =  Registration.objects.filter(asset_code__exact = barcode , status=1)[0]
         try:
           reg_time_diff = datetime.now() - R.scan_time #getting the time difference  between today's date and the date when the assest was registered
         except:
           print ("no scan time")
         if reg_time_diff.days < reg_days:
           print ('reg_time_diff =================== ',reg_time_diff)
           v_count = Verification.objects.filter(asset_code__exact=barcode,status=2).count()
           if v_count >= 0:#Checking if the registered objects have been verified or not
             ver_asset = Verification.objects.filter(asset_code__exact = barcode,status=2).last() #if the asset was verified when was the last time it was verified
             time_diff = datetime.now() - ver_asset.scan_time  #getting the differece between the last today's time and last verification time

             print ('record is 1 week older------- ',time_diff.days)
             if time_diff.days >num_days: # remove hardcoding (checking if the time difference is greater than num_days old)
               count = Not_Scanned_Alerts.objects.filter(asset_code = ver_asset.asset_code).count()
               if(count == 0):
                 days = str(time_diff.days)
                 reg_ast = Registration.objects.filter(asset_code__exact = ver_asset.asset_code)[0]
                 try:
                   print ('comments ', reg_ast.comments)
                 except:
                   reg_ast.comments = "Not Provided"
             Not_Scanned_Alerts(asset_code=R.asset_code,branch_code=R.comments,last_scanned=0).save()
       # except:
        else:
         print ('nothing')
    return HttpResponseRedirect(urlpath)



from math import radians, cos, sin, asin, sqrt

def haversine(lon1, lat1, lon2, lat2):
    """
    Calculate the great circle distance in kilometers between two points
    on the earth (specified in decimal degrees)
    """
    # convert decimal degrees to radians
    lon1, lat1, lon2, lat2 = map(radians, [lon1, lat1, lon2, lat2])

# haversine formula
    dlon = lon2 - lon1
    dlat = lat2 - lat1
    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * asin(sqrt(a))
    r = 6371 # Radius of earth in kilometers. Use 3956 for miles. Determines return value units.
    return c * r


# insert livetrack code here
@csrf_exempt
def live_track(request):
   if request.method == "POST":
       from django.apps import apps
       codes = request.POST['asset_code']
       battery_percentage = request.POST['battery_percentage']
       geo_loc = request.POST['geo_location']
       m_number = request.POST['m_number']
       p_time = request.POST["timemillis"]
       nfc_value = request.POST.get("nfc_value","NA")
       nfcAssetCode = request.POST["nfcAssetCodes"]
       pkt_verified = "NA"
       data = ""
       reg_time_diff = ''
       reg_loc = ''
       check_reg = 0
       save_data = True
       unreg_codes = []
       import time
       time.sleep(2)
       try:
         import datetime
         p_time =  str(datetime.datetime.fromtimestamp(float(p_time) / 1e3).strftime('%Y-%m-%d %H:%M:%S'))
       except:
         print ("Error in datetime")
       asset_codes = []
       if '|' in codes:
        asset_codes = codes.split('|')
       else:
        asset_codes.append(codes)

       print ('Live Track assetes:',asset_codes)
       #from django.db.models.loading import get_model
       LiveTracking = apps.get_model("smartdna", 'LiveTracking')
       from smartdna.models import Registration
       number = ''
       try:
         for obj in asset_codes:
           save_data = True  
           print ("NFC Asset :" ,nfcAssetCode,"Asset :",obj, 'Ping Time :',p_time)
           try:
             print ("objjjjjjjjjjjjjjjjjj ============= ",obj, type(obj))
             check_reg = Registration.objects.filter(asset_code=obj,status=1).count()
             print ("check_reg count ",check_reg)
             if(check_reg==0):
                 unreg_codes.append(obj)
           except Exception as e:
             check_reg = 0 
             print ('unreg_assets ', obj)
             unreg_codes.append(obj)
           if check_reg == 0:
               data = 'success'
               print ('No registration found for!',obj)
               save_data = False
           detail_count =  LiveTracking.objects.filter(asset_code=obj,phone_time=p_time).count()

           if(nfcAssetCode != "None"):
             if(nfc_value == nfcAssetCode == obj):
               pkt_verified ="Yes"
             elif(obj == nfcAssetCode != nfc_value):
               pkt_verified = "No"
             else:
               pkt_verified = "NA"
           else:
             pkt_verified = "NA"
           
           print ("detail_count ============= ",detail_count, " save_data =========== ",save_data)
           if detail_count == 0 and save_data:
              n = Registration.objects.get(asset_code=obj,status = 1)
              number = n.auth_code
              reg_time = n.scan_time
              cur_time = datetime.datetime.now()
              reg_time_diff = (cur_time - reg_time).total_seconds()/60
              reg_loc = n.geo_location

              if number == m_number and save_data:
                LiveTracking(asset_code=obj,geo_location=geo_loc, m_number=m_number,pkt_verified=pkt_verified ,battery_percentage=battery_percentage,phone_time=p_time).save()
         str_lst = '|'.join(unreg_codes)
         data = "success" + "|" + str_lst
         return render(request,'raw.html',{'data':data})
       except Exception as e:
        print(e)
   else:
    return render(request,'raw.html',{'data': "Incorrect Request",})



@csrf_exempt
def live_tracking_details(request, asset_code):
    import json
    current_user = 'admin'
    password = 'admindna$'
    assetReleased = False;
    if not request.user.is_superuser:
        return render(request,'raw.html',{'data': "unauthorised access",})
    dep = Deployment.objects.filter(user=request.user)
    dep_path = dep[0].dep_path
    from core.utils import read_dep_list
    dep_list = read_dep_list()
    key = dep_list["mapapi_key"]   
    use_gmap = MAP_API
    print(dep_list)
    try:
      if dep_list['use_gmap'] == 'false':
         use_gmap = False
    except Exception as e:
      use_gmap =False
      print('Error -> ',e)
    product_info_link = None
    if 'verification_response' in dep_list and 'link_url' in dep_list['verification_response']:
        product_info_link = dep_list['verification_response']['link_url'] + "/" + asset_code
    from django.apps import apps
    LiveTracking = apps.get_model(dep_path, "LiveTracking")
    Registration = apps.get_model(dep_path, "Registration")
    from smartdna.models import Verification
    data = []
    verificationData = []
    pingtime= []
    regTime = ''
    regData = {}
    mssg =""
    count = 0
    new_data = []
    for n in Verification.objects.filter(asset_code=asset_code):
        try:
           reg_count = Registration.objects.filter(asset_code=asset_code,status=1).count()
           if reg_count >0:
              reg_obj = Registration.objects.get(asset_code=asset_code,status=1)
              reg_time = reg_obj.scan_time
              time_diff = n.scan_time - reg_time
              time_hrs = time_diff.total_seconds()/3600
              print ("Verification", n.geo_location.split("|"))
              if time_hrs <= 2.0 and time_hrs > 0.0:
                 location = n.geo_location.split("|")
                 #print "Verification Location ",location
                 verificationData.append({'lat':location[0], 'lon':location[1]})
                 count = count + 1
        except Exception as e:
           print (e)
    print ("Verification Count :",count)
    #Checking for registration data
    try:
       reg = Registration.objects.filter(asset_code=asset_code).count() #Remove Status Check Snehith 2/10/23
       if reg > 0:
          for n in Registration.objects.filter(asset_code=asset_code): #Remove Status Check Snehith 2/10/23
             location = n.geo_location.split("|")
             regData = {'lat':location[0], 'lng':location[1]}
             regTime = n.created
       else:
          mssg = "No data found for the selected QR code in the Registration"
    except:
       mssg = "No data found for the QR code!"
       print ("Report :" ,mssg)

    #Taking LiveTracking detatils for the asset_code
    for v in LiveTracking.objects.filter(asset_code=asset_code).order_by('phone_time'):
        loc = v.geo_location.split("|")
        data.append({'lat': loc[0], 'lon': loc[1]})
        new_data.append(loc[1] + ',' + loc[0])
        print ("sorted lat & lot: ", loc[0] , loc[1])

    #Taking ping time for the live tracking
    for v in LiveTracking.objects.filter(asset_code=asset_code):
      time = str(v.phone_time)
      time = time.split(" ")[1:][0]
      time = time[0:5]
      pingtime.append(time)

    sortedPingTime = sorted(pingtime)
    print("ASSET CODE " +str(asset_code))
    return render(request,'map.html',{'data':data,'v_points':verificationData,'pingtime':sortedPingTime,'regData':regData,'message':mssg,'asset_code':asset_code,'key':key,'new_data':new_data,'gmap_active':use_gmap,'released':assetReleased})
    #snehith code end

@csrf_exempt
def ntl_iqrVal(request):
    if request.method == "POST":
        qr_value = request.POST["qr_value"]
        from core.models import ntl_iqr,ntl_domestic,ntl_transition
        print ("Fetching Reel ID:")
        print("qr value :" ,qr_value)
        s_no = ''
        try:
            qr_code = ntl_domestic.objects.get(qr_value=qr_value)
            s_no = qr_code.sequence_number
            return render(request,'raw.html',{'data':s_no})
        except:
            s_no = ''
        try:
            qr_code = ntl_transition.objects.get(qr_value=qr_value)
            s_no = qr_code.sequence_number
            return render (request,'raw.html',{'data':s_no})
        except:
            s_no = ''
        try:
          qr_code = ntl_iqr.objects.get(qr_value = qr_value)
          s_no = qr_code.sequence_number
          print ("Sequence Number :",s_no)
          return render(request,'raw.html',{'data':s_no}) 
        except Exception as e:
          s_no = ""
        s_no ="QR Not Found"  
        return render(request,'raw.html',{'data':s_no})

#SNEHITH OTP LOGIN
@csrf_exempt
def Gen_email_otp(request):
    import random
    import smtplib
    from email.message import EmailMessage
    from core.models import Session_tracking
    from datetime import datetime, timedelta
    from django.conf import settings
    email = ""
    domain_names =""
    otp = random.randint(1000, 9999)
    otp = str(otp)
    email_host = settings.EMAIL_HOST
    email_port = settings.EMAIL_PORT

    if request.method == "POST":
        email = request.POST.get("email","none")
        current_email = email
        s = smtplib.SMTP(email_host ,email_port)
        s.starttls()
        s.login(settings.EMAIL_HOST_USER,settings.EMAIL_HOST_PASSWORD)
        msg = EmailMessage()
        msg['From'] = settings.EMAIL_HOST_USER
        msg['To'] = email
        msg['Subject'] = "OTP - One Time Password smartDNA Login"
        message_content = " Your One-Time-Password is :" + otp
        msg.set_content(message_content)
        request.session["email"] = email
        request.session["value"] = otp

        with open(PROJECT_PATH + 'smartDNA/static/json/allowed_domains.json') as f:
             data = json.load(f)
             domain_names = data["domain_names"]
             domain_names = domain_names.split(',')
             email_domain = email.split("@")[1].rstrip(".com")
             if email_domain in domain_names:
                print (email_domain)
                try:
                    s.send_message(msg)
                    print("OTP sent successfully",otp)
                    s.quit()
                    return HttpResponse(otp)
                except Exception as e:
                    print ("OTP MAIL ERROR :", e)
                    return HttpResponse("Not OK")
             else:
                 return HttpResponse("Invalid Domain")

#SNEHITH Session Access Log
def addSession(request):
    from core.models import Session_tracking
    from datetime import datetime,timedelta
    s_id = request.session._session_key
    s_email = request.session.get("email")
    total_sessions = Session_tracking.objects.all().count()
    session_objects = Session_tracking.objects.order_by('id')
    ##Checking if the max_sessions are reached
    try:
        if total_sessions >500:
            for obj in session_objects:
                login_time = obj.session_login
                session_timeout = request.session.get_expiry_age()
                diff = (datetime.now()-login_time).total_seconds()
                if diff > session_timeout or obj.logged_out:
                    obj.delete()
                    ##Adding the new session to table
                    Session_tracking.objects.create(session_id=s_id,session_email=s_email,logged_out=False,user=request.user)
                    return
        else:
            ##Create a new session
            Session_tracking.objects.create(session_id=s_id,session_email=s_email,logged_out=False,user=request.user)
    except Exception as e:
        print("Session Error",e)


#testing api to get all parent  asset code
@csrf_exempt
def get_parent_code(request):
    if request.method == 'POST':
        asset_code = request.POST['Reel_ID']
        from smartdna.models import Registration
        from datetime import datetime
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(username=username, password=password)
        if user:
            with open(PROJECT_PATH + 'smartDNA/media/settings.json') as f:
                data = json.load(f)
                today = datetime.today().strftime('%Y-%m-%d')
                if 'end_date' in data:
                    val = data['end_date']
                    if val > today:
                        print("API is live")
                        try:
                            asset = Registration.objects.get(asset_code=asset_code,status=1)
                            parent = asset.child_of
                            data = json.dumps({'carton_id':parent})
                            return HttpResponse(data, content_type="application/json")
                        except Exception as e:
                            print("ERROR _----",e)
                            asset = ''
                            asset = 'Carton ID Not found'
                            data = json.dumps({'carton_id':asset})
                            return HttpResponse(data, content_type="application/json")
                    else:
                        print("errorr")
                        er_code = 'API time limit expired'
                        data = json.dumps({'error':er_code})
                        return HttpResponse(data, content_type="application/json")
        else:
            print("Unauthorised")
            un_kn = 'Invalid user'
            data = json.dumps({'error':un_kn})
            return HttpResponse(data, content_type="application/json")


@csrf_exempt
def ocr_reg(request):
    from core.utils import sequence_interlink,nonsequential_interlink

    try:
        reel_size = request.POST['reel_size']
        reel_size = int(reel_size.lstrip('0'))
        ocr_values = request.POST["ocr_values"]
        dep_name = request.POST["company_name"]
        excel_file = request.FILES.get("excel_file","none")
        username = request.POST['username']
        password = request.POST['password']
        mobile_number = request.POST['mobile_number']
        lat=request.POST["lat"]
        lon=request.POST["longi"]

        user = authenticate(username=username, password=password)
        print(str(user) + " " + mobile_number)
        ocr_values = ocr_values.split(",")
        first_val = ocr_values[0].split("-")
        second_val = ocr_values[1].split("-")
        third_val = ocr_values[2].split("-")

        if request.method == "POST" and user is not None:
            if excel_file == 'none':
                msg = sequence_interlink(request,reel_size,first_val,second_val,third_val,dep_name,mobile_number,lat,lon)
                print("API res", msg)
                return HttpResponse(msg)
            else:
                msg = nonsequential_interlink(request,reel_size,first_val,second_val,third_val,dep_name,excel_file,mobile_number,lat,lon)
                print("Resp -",msg)
                return HttpResponse(msg)
        else:
            msg = "Invalid Method Call"
            return HttpResponse(msg)
    except Exception as e:
        print(e)
        msg = "Unexpected Error Occured!Please try again later."
        return HttpResponse(msg)

@csrf_exempt
def Gen_mobile_otp(request):
    from smartdna.models import Reg_Nums
    print("Sending OTP")
    if request.POST.get("user") == "admin":
        otp_generated = "0000"
        phone_number = request.POST.get("mobile_number")
        from smartdna.models import OTP
        OTP(phone_number=phone_number, otp=otp_generated).save()
        print("OTP set to 0000 for admin")
        return render(request, 'raw.html', {'data': "OTP set to 0000 for admin"})

    # Initialize SNS client
    sns_client = boto3.client(
        "sns",
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
        region_name=settings.region_name
    )

    phone_number = request.POST.get("mobile_number")
    user = request.POST.get("user")
    x=Reg_Nums.objects.filter(auth_code=phone_number).count()
    if not phone_number:
        return HttpResponse("Mobile number not provided", status=400)
    if x >=1:
        if '+' in phone_number:
            phone_number = phone_number[1:]
        phone_number = phone_number.lstrip("0")
        otp_generated = random.randint(1000, 9999)
        app_hash = hashlib.sha256((str(otp_generated) + settings.SECRET_KEY).encode()).hexdigest()

        from smartdna.models import OTP
        OTP(phone_number=phone_number, otp=otp_generated).save()
        response = sns_client.publish(
            PhoneNumber="+91" + str(phone_number),
            Message=f"OTP for smartDNA app verification is: {otp_generated}. App hash: {app_hash}",
            MessageAttributes={
                'AWS.SNS.SMS.SenderID': {
                    'DataType': 'String',
                    'StringValue': 'SENDERID'
                },
                'AWS.SNS.SMS.SMSType': {
                    'DataType': 'String',
                    'StringValue': 'Transactional'
                }
            }
        )
        return render(request, 'raw.html', {'data': "OTP sent"})
    else:
        return HttpResponse("NotAuthorized")

def generate_captcha_image(request):
    captcha_text = generate_random_text(4)
    print("cap", captcha_text)
    request.session['captcha_text'] = captcha_text
    image = ImageCaptcha()
    captcha_image = image.generate(captcha_text)
    # Generate a PIL image from the CAPTCHA data
    image_data = captcha_image.getvalue()
    captcha_pil_image = Image.open(io.BytesIO(image_data))
    # Create a buffer to hold the image data
    image_buffer = io.BytesIO()
    captcha_pil_image.save(image_buffer, format='PNG')
    image_buffer.seek(0)
    # Encode the image data as base64
    encoded_image_data = base64.b64encode(image_buffer.getvalue()).decode('utf-8')
    # Return the image data as a JSON response
    response_data = {
        'url': 'data:image/png;base64,' + encoded_image_data,
        'captcha_text': captcha_text
    }
    return JsonResponse(response_data)

def generate_random_text(length):
    min_value = 10 ** (length - 1)
    max_value = (10 ** length) - 1
    return str(random.randint(min_value, max_value))

@csrf_exempt
def release_interval(request):
    settings_file_path = PROJECT_PATH + 'smartDNA/static/json/settings.json'
    with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
        data1 = json.load(f)
        s = data1["release_interval"]
    return render(request, 'admin/release_interval.html',{"value":s})

@csrf_exempt
def update_interval(request):
    from core.utils import addUserActions
    try:
        if request.method == 'POST':
            minutes = request.POST.get('minutes', '')
            print("minnnnnnn",minutes)
            # Update the value in settings.json
            settings_file_path = PROJECT_PATH + 'smartDNA/static/json/settings.json'
            with open(settings_file_path, 'r') as f:
                data = json.load(f)
                data["release_interval"]=minutes
            with open(settings_file_path, 'w') as f:
                json.dump(data, f)
            if OTP_ENABLED:
                print("eeeeeeeee")
                addUserActions(request,"Release Time","Release Timeout updated")
            return render(request, 'admin/release_interval.html',{"value":minutes})
        else:
            if OTP_ENABLED:
                addUserActions(request,"Release Time","Release Timeout Failed to update")
            return render(request, 'admin/release_interval.html',{"value":minutes})
    except Exception as e:
        print("Error occured! - " + str(e))
        mintues= ''
        settings_file_path = PROJECT_PATH + 'smartDNA/static/json/settings.json'
        with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
            data1 = json.load(f)
            minutes = data1["release_interval"]

        if OTP_ENABLED:
            addUserActions(request,"Release Time","Release Timeout Failed to update")
        return render(request, 'admin/release_interval.html',{"value":minutes})

""" @csrf_exempt
def verificationApi(request):
    from smartdna.models import applessVerification
    try:
        print("Method Called ------------------------------------>")
        if request.method == "POST":
            data = json.loads(request.body.decode('utf-8'))
            asset_code = data.get('asset_code')
            scan_time = request.POST.get("scan_time", datetime.datetime.now())
            status = data.get('status')
            geo_loc = data.get('geo_location')
            session_id = data.get('session_id')
            location = getAddress(geo_loc,None)
            imageData = data.get('img')
            scan_type = data.get('scan_type')
            fname = "/media/appless_scan_images/" + session_id +".png"
            
            pic = imageData.replace("data:image/png;base64,", "")
            pic = base64.b64decode(pic)
            
            name = PROJECT_PATH + "smartDNA/media/appless_scan_images/" + session_id +".png"
            with open(name, 'wb+' , 777) as destination:
                destination.write(pic)

            code = asset_code 
            if code.endswith('/'):
                segments = code.split('/')
                asset_code = segments[-2]
                company_name = segments[-3]
            elif '/' in code:
	            parts = code.split('/')
	            asset_code=parts[-1]
	            company_name=parts[-2]
            else:
                asset_code = code
                company_name = "NA"
            print("asser " + str(code))
            
            x = applessVerification(
                asset_code=asset_code,
                status=status,
                geo_location=geo_loc,  # Corrected variable name
                scan_time=scan_time,
                company_name=company_name,
                street=location['street'],
                locality=location['locality'],
                city=location['city'],
                state=location['state'],
                postal_code=location['postal_code'],
                country=location['country'],
                image = fname,
                scan_type = scan_type
            )
            x.save()
            msg = "Success"
            print("APPLESS DATA " + msg)
            return HttpResponse(msg)
        else:
            msg = "Invalid request method"
            return HttpResponse(msg)
    except Exception as e:
        print("error", e)
        msg = f"Error: {e}"
        return HttpResponse(msg)
 """
 
@csrf_exempt
def verificationApi(request):
    from smartdna.models import applessVerification
    try:
        print("Method Called ------------------------------------>")
        if request.method == "POST":
            data = json.loads(request.body.decode('utf-8'))
            asset_code = data.get('asset_code')
            scan_time = request.POST.get("scan_time", datetime.datetime.now())
            status = data.get('status')
            geo_loc = data.get('geo_location')
            session_id = data.get('session_id')
            location = getAddress(geo_loc,None)
            imageData = data.get('img')
            scan_type = data.get('scan_type')
            fname = "/media/appless_scan_images/" + session_id +".png"
            email_id = data.get('email_id',"None")
            
            pic = imageData.replace("data:image/png;base64,", "")
            pic = base64.b64decode(pic)
            
            name = PROJECT_PATH + "smartDNA/media/appless_scan_images/" + session_id +".png"
            with open(name, 'wb+' , 777) as destination:
                destination.write(pic)

            code = asset_code 
            if code.endswith('/'):
                segments = code.split('/')
                asset_code = segments[-2]
                company_name = segments[-3]
            elif '/' in code:
	            parts = code.split('/')
	            asset_code=parts[-1]
	            company_name=parts[-2]
            else:
                asset_code = code
                company_name = "NA"
            print("asser " + str(code))
            
            x = applessVerification(
                asset_code=asset_code,
                status=status,
                geo_location=geo_loc,  # Corrected variable name
                scan_time=scan_time,
                company_name=company_name,
                street=location['street'],
                locality=location['locality'],
                city=location['city'],
                state=location['state'],
                postal_code=location['postal_code'],
                country=location['country'],
                image = fname,
                scan_type = scan_type,
                email_id = email_id
            )
            x.save()
            msg = "Success"
            print("APPLESS DATA " + msg)
            return HttpResponse(msg)
        else:
            msg = "Invalid request method"
            return HttpResponse(msg)
    except Exception as e:
        print("error", e)
        msg = f"Error: {e}"
        return HttpResponse(msg) 


@csrf_exempt
def uploadApplessImage(request):
    # Image Name format -> session_id+".png"
    # PROJECT_PATH + 'smartDNA/media/documents/' + filename, 'wb+', 777
    try:
        print("image file --------------------------------")
        if request.method == 'POST':
            data = json.loads(request.body.decode('utf-8'))
            asset_code = data.get('asset_code')
            session_id = data.get('session_id')
            imageData = data.get('img')
            pic = imageData.replace("data:image/png;base64,", "")
            pic = base64.b64decode(pic)
            # name = os.path.join(PROJECT_PATH, "media", "appless_scan_images")
            name = PROJECT_PATH + "smartDNA/media/appless_scan_images/" + session_id +".png"
            with open(name, 'wb+' , 777) as destination:
                destination.write(pic)
            # print(filename, "Uploaded Successfully")
            return HttpResponse("OK")
        else:
            return HttpResponse("Invalid Method")
    except Exception as e:
        print("Eroorr --------------> ",e)
        return HttpResponse("Error ")

def iqr_gen(request):

    try:
        # settings_file_path = PROJECT_PATH + 'smartDNA/static/json/settings.json'
        # with open(PROJECT_PATH + 'smartDNA/iqrGeneration/status.json') as f:
        #     data1 = json.load(f)
        #     s = data1["qrGenerating"]
        
        return render(request,'admin/generateIQR.html',{'enablegeneration':ENABLE_GENERATION})
    except Exception as e:
        print("Error " + str(e))
        return render(request,'admin/generateIQR.html',{'enablegeneration':ENABLE_GENERATION})
    
@csrf_exempt
def startGeneration(request):
    from core.tasks import genNonSeqQrCodes,genSeqQrCodes,addJsonData,readJsonData,writeExcel,check_excel
    try:
        if request.method == 'POST':
            settings_file_path = PROJECT_PATH + 'smartDNA/iqrGeneration/status.json'
            print("++++++++++++Starting Generation-+++++++++++++++++")
            sequential = request.POST.get('Data', None)
            sessionId = request.POST.get('sessionId', None)
            svgType = request.POST.get('svgType', "default")
            email = request.POST.get('email',None)
            labelSize = request.POST.get('labelSize',None)
            color = request.POST.get('color',None)
            baseURL = request.POST.get('url',None)
            print("COLOR " + color)
                        
            response = {"startGen": True}
            if sequential == "Yes":
                print("Sequential QR")
                startQr = int(request.POST.get('startQR', None))
                reelSize = int(request.POST.get('reelSize', None))
                #reelId = request.POST.get('reelID', None)
                totalLabels = int(request.POST.get('totalLabels', None))
                data = {"sessionId":sessionId,"svgType":svgType,"sequential":sequential,"startQr":startQr,"reelSize":reelSize,"generating":"No","email":email,"totalLabels":totalLabels,"labelSize":labelSize,"color":color,"baseURL":baseURL}
                
                oldJson = readJsonData()
                json_data = json.loads(oldJson) if oldJson else None
                if not json_data:
                    jsonList = []
                    jsonList.append(data)
                    json_string = json.dumps(jsonList, indent=4)
                    addJsonData(json_string)
                else:
                    json_data.append(data)
                    json_string = json.dumps(json_data, indent=4)
                    addJsonData(json_string)
                # genSeqQrCodes(sessionId,startQr,reelSize,reelId,svgType)
            else:
                print("Non-Sequential QR")
                excelFile = request.FILES['excelFile']
                qrColumn = int(request.POST.get('qrColumn', None))
                reelSize = int(request.POST.get('reelSize', None))
                reelIdColumn = int(request.POST.get('reelIdColumn', None))
                totalLabels = int(request.POST.get('totalLabels', None))
                filePath = writeExcel(excelFile)
                checkData = check_excel(filePath,qrColumn,reelIdColumn,totalLabels)
                print("DATA CHECK " + checkData)
                if not checkData == "Valid Excel":
                    return JsonResponse({"startGen": False,"errorCode":checkData})
                print(excelFile)
                data = {"sessionId":sessionId,"svgType":svgType,"sequential":sequential,"qrColumn":qrColumn,"reelSize":reelSize,"reelIdColumn":reelIdColumn,"generating":"No","excelFile":filePath,"email":email,"labelSize":labelSize,"color":color,"baseURL":baseURL}
                # addJsonData(json_string)
                oldJson = readJsonData()
                json_data = json.loads(oldJson) if oldJson else None
                if not json_data:
                    jsonList = []
                    jsonList.append(data)
                    json_string = json.dumps(jsonList, indent=4)
                    addJsonData(json_string)
                else:
                    json_data.append(data)
                    json_string = json.dumps(json_data, indent=4)
                    addJsonData(json_string)
                # genNonSeqQrCodes(sessionId,excelFile,qrColumn,reelSize,reelIdColumn,svgType)
            response = {"startGen": True,"errorCode":"None"}
            return JsonResponse(response)
        else:
            return JsonResponse({"startGen": False,"errorCode":"Invalid Request"})
    except Exception as e:
        print("Error:", str(e))
        return JsonResponse({"startGen": False, "Error": str(e)})  # Include error message
        
def download_zipfile(request, filename):
    # from django.core.files.base import FileWrapper
    WORK_PATH = os.path.join(PROJECT_PATH,"smartDNA")
    MEDIA_PATH = os.path.join(WORK_PATH,"media")
    base_directory = os.path.join(MEDIA_PATH,"generatedIQR")
    file_path = os.path.join(base_directory, filename)
    # file_path = "/home/ubuntu/smartdna/smartdna_prod3/smartDNA/media/generatedIQR/lrapxrbomgwhuk8bzoj.zip"
    fileName = file_path.split("/")
    fileName = fileName[-1]
    zip_file = open(file_path, 'rb')
    response = HttpResponse(zip_file, content_type='application/force-download')
    response['Content-Disposition'] = 'attachment; filename='+fileName
    return response

@csrf_exempt
def eventRegistration(request):
    import random
    import smtplib
    from email.message import EmailMessage
    from core.models import Session_tracking
    from datetime import datetime, timedelta
    from django.conf import settings
    email = ""

    otp = random.randint(1000, 9999)
    otp = str(otp)
    email_host = settings.EMAIL_HOST
    email_port = settings.EMAIL_PORT

    if request.method == "POST":
        email = request.POST.get("email","none")
        current_email = email
        s = smtplib.SMTP(email_host ,email_port)
        s.starttls()
        s.login(settings.EMAIL_HOST_USER,settings.EMAIL_HOST_PASSWORD)
        msg = EmailMessage()
        msg['From'] = settings.EMAIL_HOST_USER
        msg['To'] = email
        msg['Subject'] = "OTP - One Time Password smartDNA Login"
        message_content = " Your One-Time-Password is :" + otp
        msg.set_content(message_content)
        request.session["email"] = email
        request.session["value"] = otp
        try:
            s.send_message(msg)
            print("OTP sent successfully",otp)
            s.quit()
            return HttpResponse(otp)
        except Exception as e:
            print ("OTP MAIL ERROR :", e)
            return HttpResponse("Not OK")
        # else:
        #     return HttpResponse("Invalid Domain")
        
from django.http import HttpResponseNotFound, FileResponse
def serve_assetlinks_txt(request):
    assetlinks_txt_path = '/home/ubuntu/.well-known/pki-validation/47B68C411C7FFE3C0349D61416564E95.txt'
    if os.path.exists(assetlinks_txt_path):
        with open(assetlinks_txt_path, 'r') as f:
            content = f.read()
        response = HttpResponse(content, content_type='text/plain')
        return response
    else:
        return HttpResponseNotFound('assetlinks.txt not found')

@csrf_exempt
def fetchAuthEmails(request):
    from smartdna.models import allowedEmails
    try:
        emails = allowedEmails.objects.all()
        val = ''
        for i in emails:
            val += i.email_id + ","
            print("Email " + str(i.email_id))
        json_data = {"domain_names":val}
        return JsonResponse({"domain_names":val,"error":False})
    except Exception as e:
        print("Fetch Error Occured ",e)
        return JsonResponse({"domain_names":val,"error":True})