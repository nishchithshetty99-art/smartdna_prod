import os
import sys
import xlwt
import datetime
import os
import zipfile
import tempfile
import shutil
import time
import json
from pysimplesoap.client import SoapClient
from django.forms.forms import pretty_name
from django.core.exceptions import ObjectDoesNotExist
from io import StringIO,BytesIO#snehith fix
from django.core.files.base import ContentFile
from django.shortcuts import HttpResponse
from os.path import basename
from PIL import Image
from geopy.geocoders import Nominatim, GoogleV3
from django.core.mail import get_connection, send_mail
from django.core.mail import EmailMessage
from django.core.mail import EmailMultiAlternatives
#from email.MIMEImage import MIMEImage
import urllib.request, urllib.parse, urllib.error
from urllib.request import urlopen, Request
import requests  #Snehith 08/11/23

os.environ['PYTHON_EGG_CACHE'] = "/tmp"
print ("test-ashish")
PROJECT_PATH = os.path.dirname(os.path.realpath(__file__)).split("smartDNA")[0]
DEP_LIST_PATH = PROJECT_PATH + 'smartDNA/static/dep_list.json'

path = PROJECT_PATH + 'smartDNA/'
if path not in sys.path:
    sys.path.append(path)

os.environ['DJANGO_SETTINGS_MODULE'] = 'smartDNA.settings'
from django.conf import settings
#from django.contrib.gis.geoip import GeoIP

WORK_PATH = os.path.dirname(os.path.realpath(__file__)).split("smartDNA")[0] + 'smartDNA/'

HEADER_STYLE = xlwt.easyxf('font: bold on')
DEFAULT_STYLE = xlwt.easyxf()

CELL_STYLE_MAP = (
    (datetime.date, xlwt.easyxf(num_format_str='DD/MM/YYYY h:mm AM/PM')),
    (datetime.time, xlwt.easyxf(num_format_str='HH:MM')),
    (bool, xlwt.easyxf(num_format_str='BOOLEAN')),
)

STATUS_CHOICES = (
    (1, 'Registered'),
    (2, 'Verified'),
    (3, 'Tampered'),
    (4, 'Tampered with line cut'),
    (5, 'Discrepant Label'),
    (6, 'Void'),
    (7, 'Barcode Error'),
    (8, 'Label Error'),
    (9, 'Height Error'),
    (10, 'Released'),
    (11, 'Audited'),
    (12, 'Unregistered'),
    (13, 'Verified-x'),
    (14, 'Tampered-2'),
    (15, 'Anomaly Source '),
    (16, 'Valid QR Only'),
    (17, 'Appless Valid'),
    (18, 'Appless Invalid'),
    (19, 'Appless Suspected')
)


ANOM_REASON = (

    (1, 'Default'),
    (2, 'Already Registered'),
    (3, 'Muliple Registration'),
    (4, 'Inconistent Data'),
    (5, 'Loyalty Scan Error'),
    (6, 'Registration Lock'),
    (7, 'Incorrect Company Name'),
    (8,'Data Re-Upload')
)

##SNEHITH OCR function - 2
def nonsequential_interlink(request,reel_size,first_val,second_val,third_val,dep_name,excel_file,mobile_number,lat,lon):
  from core.utils import addUserActions
  import datetime
  import xlrd
  from xlrd import  XLRDError
  from core.views import get_cell_string
  from interlink.models import UserAudit
  from core.views import get_cell_string
  from openpyxl import Workbook
  import openpyxl,os

  valid_excel = False
  ascend_order = False
  print("Excel file uploaded")

  from core.utils import read_dep_list
  dep_list = read_dep_list()
  iqr_reg = dep_list["iqr_reg"]

  loc = WORK_PATH +"/media/interlink_excels/"
  current_dateTime = datetime.datetime.now()
  yr=str(current_dateTime.year)
  mn=str(current_dateTime.month)
  dy=str(current_dateTime.day)
  now = datetime.datetime.now()
  current_time = now.strftime("%H:%M:%S")
  ss="Nonsequential"+yr+"_"+mn+"_"+dy+"_"+current_time
  filename = ss+"_"+mobile_number+".xlsx";
  loc = WORK_PATH +"/media/interlink_excels/";
  path=os.path.join(loc,filename)
  wb = openpyxl.Workbook()
  sheet1 = wb.active
  scan_time=datetime.datetime.now()
  geoloc = lat + "|" + lon

  if iqr_reg == "false":
    message = "Inetrlinking Is Not Enabled In This Deployment!"
    y=UserAudit(session=mobile_number,status="Anamoly",operator='admin',req_time=scan_time,act_str=message,excel_name=filename,geo_location=geoloc)
    y.save()
    wb.save(path)
    wb.close()
    return message
  try:
      book=xlrd.open_workbook(file_contents=excel_file.read())
  except XLRDError:
      print("ERROR")
      valid_excel = False
  else:
      valid_excel = True

  if valid_excel:
    i = 0
    lastval=0
    number_of_rows = 0
    message = "valid"
    first_asset = second_asset = third_asset = False
    sh = book.sheet_by_index(0)
    first_index =''

    for mn in range(sh.nrows):
      cell = sh.cell(mn,0)
      cell_value = str(cell.value)
      if (cell_value == first_val[1]):
          ascend_order = mn
      if(cell_value == first_val[1] and mn==0 ):
        first_index = 0
        first_asset = True
      elif not (first_asset):
        cell = sh.cell(reel_size-1,0)
        cell_value = str(cell.value)
        if (cell_value == first_val[1]):
            first_asset = True
            first_index = reel_size-1
        else:
            message  = "Scanned Label is not present in the Excel File! Please check the Excel file and Re-try !"
            return message
      elif(cell_value == second_val[1] and(mn==first_index+1 or mn==first_index-1)):
        second_asset = True
      elif(cell_value == third_val[1] and (mn==first_index+2 or mn==first_index-2)):
        third_asset = True
      number_of_rows += 1

    if int(number_of_rows) != int(reel_size):
      message = "Reel Size and Excel Rows Do Not Match!"
      y=UserAudit(session=mobile_number,status="Anamoly",operator='admin',req_time=scan_time,act_str=message,excel_name=filename,geo_location=geoloc)
      y.save()
      wb.save(path)
      wb.close()
      return message

    if not (first_asset and second_asset and third_asset):
      message = "Scanned Label is not present in the Excel File! Please check the Excel file and Re-try!"
      print(message)
      y=UserAudit(session=mobile_number,status="Anamoly",operator='admin',req_time=scan_time,act_str=message,excel_name=filename,geo_location=geoloc)
      y.save()
      wb.save(path)
      wb.close()
      return message
    try:
      for rx in range(reel_size,-1,-1):
        if rx == reel_size:
          lastval=int(first_val[0])
        elif lastval!=0:
          check_val = int(first_val[0])-int(second_val[0])
          if (check_val<0 and i==1):
            val = 1
            absval = abs(int(first_val[0])-int(second_val[0]))
            lastval = int(second_val[0])
            nextval = int(third_val[0])
            valuediff = abs(lastval - nextval)
            if not valuediff == 1:
              message = "Artefact Sequence Violation!"
              y=UserAudit(session=mobile_number,status="Anamoly",operator='admin',req_time=scan_time,act_str=message,excel_name=filename,geo_location=geoloc)
              y.save()
              wb.save(path)
              wb.close()
              return message
          if check_val>0 and (i==1):
            val = -1
            absval = abs(int(first_val[0])-int(second_val[0]))
            lastval = int(second_val[0])
            nextval = int(third_val[0])
            valuediff = abs(lastval - nextval)
            if not valuediff == 1:
              message = "Artefact Sequence Violation!"
              y=UserAudit(session=mobile_number,status="Anamoly",operator='admin',req_time=scan_time,act_str=message,excel_name=filename,geo_location=geoloc)
              y.save()
              wb.save(path)
              wb.close()
              return message
          if i==2:
            break
          i=i+1
    except:
      message = "Artefact Sequence Violation!"
      y=UserAudit(session=mobile_number,status="Anamoly",operator='admin',req_time=scan_time,act_str=message,excel_name=filename,geo_location=geoloc)
      y.save()
      wb.save(path)
      wb.close()
      return message
    try:
      from smartdna.models import Registration
      for rx in range(sh.nrows-1,-1,-1):
        if(get_cell_string(sh.cell(rx,0))) != None:
          check_asset_code = get_cell_string(sh.cell(rx,0))
          check_asset_code = check_asset_code.strip()
          check_reg_exits = Registration.objects.filter(asset_code=check_asset_code, status=1).count()
          if(check_reg_exits>0):
            message = 'This Asset is  Already Registered : ' + str(check_asset_code)
            y=UserAudit(session=mobile_number,status="Anamoly",operator='admin',req_time=scan_time,act_str=message,excel_name=filename,geo_location=geoloc)
            y.save()
            wb.save(path)
            wb.close()
            return message
      print(ascend_order)
      num = first_val[1]
      last_art_id = int(first_val[0])
      bitID = int(first_val[0])
      last_art_id = last_art_id % 10000
      for rx in range(reel_size):
        if ((ascend_order) == reel_size-1):
          asset_code = get_cell_string(sh.cell(reel_size-rx-1,0))
        else:
          asset_code = get_cell_string(sh.cell(rx,0))
        if(asset_code == first_val[1]):
          modval = int(first_val[0]) % 10000
          modval = modval
          modval = int(modval)%120
          angle = ((modval-1)*3)+3
        else:
          if val < 0:
            modval = int(last_art_id-absval)%120
            last_art_id = last_art_id-absval
            bitID = bitID-absval
            angle = ((modval-1)*3)+3
          elif val > 0:
            modval = int(last_art_id+absval)%120
            last_art_id = last_art_id+absval
            bitID = bitID+absval
            angle = ((modval-1)*3)+3
        print(asset_code)
        asset_code = asset_code.strip()
        reg_exits = Registration.objects.filter(asset_code=asset_code, status=1).count()
        if(reg_exits>0):
          message = 'Asset Already Registered : ' + str(asset_code)
          y=UserAudit(session=mobile_number,status="Anamoly",operator='admin',req_time=scan_time,act_str=message,excel_name=filename,geo_location=geoloc)
          y.save()
          wb.save(path)
          wb.close()
          return message
        else:
          time_millis = (datetime.datetime.now())
          import time
          time_millis = time.time()
          scan_time = str(datetime.datetime.fromtimestamp(time_millis).strftime('%Y-%m-%d %H:%M:%S'))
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
                            geo_location=geoloc,
                            street='NA',
                            locality='NA',
                            city='NA',
                            state='NA',
                            postal_code='NA',
                            country='NA',
                            operator='admin',
                            auth_code=mobile_number,
                            product_details='NA',
                            bit_mask='NA',
                            color_profile='nft',
                            image='/media/documents/signature-not-found-4.png',
                            email_id='NA',
                            company_name=dep_name,
                            dispatch_id='NA',
                            comments=bitID,
                            copy_proof='1000,1000 ')
          x.save()
          c1 = sheet1.cell(row = rx+1, column = 1)
          c1.value = asset_code
          c2 = sheet1.cell(row= rx+1 , column = 2)
          c2.value = last_art_id
      message = "Interlink Successfully Completed!"
      y=UserAudit(session=mobile_number,status="Registered",operator='admin',req_time=scan_time,act_str=message,excel_name=filename,geo_location=geoloc)
      y.save()
      wb.save(path)
      wb.close()
      return message
    except Exception as e:
      print("Error -",e)
      message = "Unexcepted Error occured! Please try again after sometime!"
      y=UserAudit(session=mobile_number,status="Anamoly",operator='admin',req_time=scan_time,act_str=message,excel_name=filename,geo_location=geoloc)
      y.save()
      wb.save(path)
      wb.close()
      return message
  else:
    message = 'Please upload a valid Excel file'
    action_string = "Invalid File Extension"
    y=UserAudit(session=mobile_number,status="Anamoly",operator='admin',req_time=scan_time,act_str=message,excel_name=filename,geo_location=geoloc)
    y.save()
    wb.save(path)
    wb.close
    return message

###SNEHITH OCR function - 1
def sequence_interlink(request,reel_size,first_val,second_val,third_val,dep_name,mobile_number,lat,lon):
    import time
    import datetime
    from smartdna.models import Registration
    from interlink.models import UserAudit
    import openpyxl,os

    current_dateTime = datetime.datetime.now()
    yr=str(current_dateTime.year)
    mn=str(current_dateTime.month)
    dy=str(current_dateTime.day)
    now = datetime.datetime.now()
    current_time = now.strftime("%H:%M:%S")
    ss="sequential"+yr+"_"+mn+"_"+dy+"_"+current_time
    filename = ss+"_"+mobile_number+".xlsx";
    loc = WORK_PATH +"/media/interlink_excels/";
    path=os.path.join(loc,filename)
    wb = openpyxl.Workbook()
    sheet = wb.active
    scan_time=datetime.datetime.now()
    geoloc = lat+"|"+lon

    i=0
    print("seq interlink" + str(first_val) + " " + str(second_val)+ " " +str(third_val))
    from core.utils import read_dep_list
    dep_list = read_dep_list()
    iqr_reg = dep_list["iqr_reg"]

    if iqr_reg == "false":
        message = "Inetrlinking Is Not Enabled In This Deployment!"
        y=UserAudit(session=mobile_number,status="Anamoly",operator='admin',req_time=scan_time,act_str=message,excel_name=filename,geo_location=geoloc)
        y.save()
        wb.save(path)
        wb.close()
        return message
    try:
        for rx in range(reel_size,-1,-1):
            if rx == reel_size:
                lastval=int(first_val[0])
            elif lastval!=0:
                check_val = int(first_val[0])-int(second_val[0])
                if (check_val<0 and i==1):
                    val = 1
                    absval = abs(int(first_val[0])-int(second_val[0]))
                    lastval = int(second_val[0])
                    nextval = int(third_val[0])
                    valuediff = abs(lastval - nextval)
                    if not valuediff == 1:
                        print("Next val is",valuediff)
                        title= "Interlink QR"
                        message = "Artefact Sequence Violation!"
                        y=UserAudit(session=mobile_number,status="Anamoly",operator='admin',req_time=scan_time,act_str=message,excel_name=filename,geo_location=geoloc)
                        y.save()
                        wb.save(path)
                        wb.close()
                        return message
                        return message
                if check_val>0 and (i==1):
                    val = -1
                    absval = abs(int(first_val[0])-int(second_val[0]))
                    lastval = int(second_val[0])
                    nextval = int(third_val[0])
                    valuediff = abs(lastval - nextval)
                    if not valuediff == 1:
                        print("Next val is",nextval)
                        title= "Interlink QR"
                        message = "Artefact Sequence Violation!"
                        y=UserAudit(session=mobile_number,status="Anamoly",operator='admin',req_time=scan_time,act_str=message,excel_name=filename,geo_location = geoloc)
                        y.save()
                        wb.save(path)
                        wb.close()
                        return message
                if i==2:
                    validexcel = True
                    break
            i+=1
    except:
        title= "Interlink QR"
        message = "Artefact Sequence Violation!"
        y=UserAudit(session=mobile_number,status="Anamoly",operator='admin',req_time=scan_time,act_str=message,excel_name=filename,geo_location=geoloc)
        y.save()
        wb.save(path)
        wb.close()
        return message
    try:
        v1 = getString(first_val[1])
        v2 = getString(second_val[1])
        v3 = getString(third_val[1])

        asset1 = (first_val[1]).replace(v1,'')
        asset2 = (second_val[1]).replace(v2,'')
        asset3 = (third_val[1]).replace(v3,'')

        asset_diff1 = int(asset1) - int(asset2)
        asset_diff2 = int(asset2) - int(asset3)

        str_num = first_val[1]
        str_num = str_num.replace(v1,'')
        num = v1 + str_num
        print(first_val[1])
        asset_len = len(first_val[1])

        last_art_id = int(first_val[0])
        bitID = int(first_val[0])
        last_art_id = last_art_id % 10000
        for rx in range(reel_size):
            #print(num)
            if(num == first_val[1]):
                modval = int(first_val[0]) % 10000
                modval = modval
                modval = int(modval)%120
                angle = ((modval-1)*3)+3
            else:
                if val < 0:
                    modval = int(last_art_id-absval)%120
                    last_art_id = last_art_id-absval
                    bitID = bitID-absval
                    angle = ((modval-1)*3)+3
                elif val > 0:
                    modval = int(last_art_id+absval)%120
                    last_art_id = last_art_id+absval
                    bitId = bitID+absval
                    angle = ((modval-1)*3)+3
            print(str(num) + " --- "+ str(bitID))        
            asset_code = num
            time_millis = time.time()
            scan_time = str(datetime.datetime.fromtimestamp(time_millis).strftime('%Y-%m-%d %H:%M:%S'))
            reg_exits = Registration.objects.filter(asset_code=asset_code, status=1).count()
            if(reg_exits>0):
                print ('data already exists')
                message = 'Asset Already Registered : ' + str(asset_code)
                y=UserAudit(session=mobile_number,status="Anamoly",operator='admin',req_time=scan_time,act_str=message,excel_name=filename,geo_location=geoloc)
                y.save()
                wb.save(path)
                wb.close()
                return message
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
                                geo_location=geoloc,
                                street='NA',
                                locality='NA',
                                city='NA',
                                state='NA',
                                postal_code='NA',
                                country='NA',
                                operator='admin',
                                auth_code=mobile_number,
                                product_details='NA',
                                bit_mask='NA',
                                color_profile='nft',
                                image='/media/documents/signature-not-found-4.png',
                                email_id='NA',
                                company_name=dep_name,
                                dispatch_id='NA',
                                comments=bitID,
                                copy_proof='1000,1000 ')
                x.save()
                c1 = sheet.cell(row = rx+1, column = 1)
                c1.value = asset_code
                c2 = sheet.cell(row= rx+1 , column = 2)
                c2.value = last_art_id
            if (asset_diff1 < 0 and asset_diff2 <0):
                str_num = int(str_num) + 1
                temp_num = v1 +str(str_num)
                if not asset_len == len(temp_num):
                    num = v1 + str(str_num).zfill(asset_len-len(v1))
                else:
                    num = v1 + str(str_num)
            elif(asset_diff1 >0 and asset_diff2 > 0):
                str_num = int(str_num)-1
                temp_num = v1 +str(str_num)
                if not asset_len == len(temp_num):
                    num = v1 + str(str_num).zfill(asset_len-len(v1))
                else:
                    num = v1 + str(str_num)
        message = "Interlink Successfully Completed!"
        print(message)
        y=UserAudit(session=mobile_number,status="Registered",operator='admin',req_time=scan_time,act_str=message,excel_name=filename,geo_location=geoloc)
        y.save()
        wb.save(path)
        wb.close()
        return message
    except Exception as e:
        print("Error Occured - ",e)
        message = "Unexcepted Error Occured! Please try again later."
        y=UserAudit(session=mobile_number,status="Anamoly",operator='admin',req_time=scan_time,act_str=message,excel_name=filename,geo_location=geoloc)
        y.save()
        wb.save(path)
        wb.close()
        return message

def getString(asset_code):
    string_val =""
    str_num = asset_code
    for l in str_num:
        if not l.isnumeric():
            string_val += l
    return string_val

def read_dep_list():
    from core.models import Deployment
    from django.contrib.auth import get_user_model

    try:
        with open (DEP_LIST_PATH,'r') as f:
            dep_dump = json.load(f)
            print (dep_dump['default_value'])
            return dep_dump
    except Exception as e:
        print("Errror************** failed to read from file dep_list -",e)
        User = get_user_model()
        user = User.objects.first()
        dep = Deployment.objects.filter(user=user)
        dep_path = dep[0].dep_path
        dep_name = dep[0].dep_name

        from core.views import get_dep_list
        dep_list = get_dep_list()[dep_name]
        return dep_list

from math import radians, cos, sin, asin, sqrt

def haversine(lon1, lat1, lon2, lat2):
    """
    Calculate the great circle distance in kilometers between two points
    on the earth (specified in decimal degrees)
    """
    # convert decimal degrees to radians
    lon1, lat1, lon2, lat2 = map(radians, [lon1, lat1, lon2, lat2])
    dlon = lon2 - lon1
    dlat = lat2 - lat1
    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * asin(sqrt(a))
    r = 6371 # Radius of earth in kilometers. Use 3956 for miles. Determines return value units.
    return c * r

def check_target_branch(asset_code,verify_location):
    from core.models import Location
    from smartdna.models import Registration, Verification, LiveTracking
     
    verification_location = verify_location.split('|')
    data = ''
    ##Customer Return
    '''
    ASSUSMPTIONS --->
        1. Loan Account Number Changes for every Registration.
        2. The Customer's Location may change due to change of house or any other reason that scenario is not handeled here.
    '''
    loan_accountnumber = Registration.objects.get(asset_code=asset_code,status=1).comments
    if loan_accountnumber == 'Not provided':
        loan_accountnumber = 'NA'
    print ('LAN :',loan_accountnumber)
    if not loan_accountnumber == 'NA':
        if Registration.objects.filter(comments=loan_accountnumber).count() > 1:
            print ("yes",Registration.objects.filter(comments=loan_accountnumber).count())
            try:
                cust_reg= Registration.objects.filter(comments=loan_accountnumber).order_by('id')[0]
                print('customer reg asset:',cust_reg.asset_code)
            except Exception as e:
                print (e)
                cust_reg = None
                return False
            if not cust_reg == None:
                try:
                    cust_reg_loc = cust_reg.geo_location
                    cust_reg_loc = cust_reg_loc.split('|')
                    dist_1 = haversine(float(verification_location[0]),float(verification_location[1]),float(cust_reg_loc[0]),float(cust_reg_loc[1]))
                    dist_1 *= 1000
                    data = "success"
                    print (dist_1, "distance")
                    if dist_1<=50:
                        data = "branch-detected" +"-"+asset_code
                        print('cust', data)
                        return True
                except Exception as e:
                        return False
                        print ("No Verification Records!!")
    ##Target Branch
    loc = Location.objects.filter()
    reg_loc = ''
    for l in loc:
        ##If Registered At Target Branch
        #for asset_code in asset_codes:
        target_loc = l.geo_location.split('|')
        print ("Chechking Target Branch")
        reg_asset = Registration.objects.get(asset_code = asset_code, status =1 )
        print ("REG",reg_asset.geo_location)
        reg_asset_loc = reg_asset.geo_location
        reg_asset_loc = reg_asset_loc.split('|')
        reg_dist =  haversine(float(reg_asset_loc[0]),float(reg_asset_loc[1]),float(target_loc[0]),float(target_loc[1]))
        reg_dist *= 1000
        print ("REG_DIST-",reg_dist)
        if reg_dist <= 50:
            data = 'success' #+"|"+str_lst
            print (data,'Registered at target brnach')
            return False
        try:
            dist = haversine(float(verification_location[0]),float(verification_location[1]),float(target_loc[0]),float(target_loc[1]))
            dist *= 1000
            data = "success"
            print (dist, "distance",l)
            if dist<=50:
                data = "branch-detected"
                print("-------BRANCH DETECTED-------")
                return True
        except Exception as e:
            return False
            print("No Verification Records!!!!!",e)

#Snehith Loyalty get the decryption key
def call_key():
    return open(path +"pass.key", "rb").read()

#snehith Loyalty
def decryption(qr_value,auth_code):
    from smartdna.models import Loyalty
    from cryptography.fernet import Fernet
    try:
        key = call_key()
        b = Fernet(key)
        dec = b.decrypt(qr_value.encode())
        sku_code = dec[0:4]
        if Loyalty.objects.filter(asset_code=dec,loyalty_claimed=True,loyalty_enabled=True).count()>0:
            return dec
        Loyalty.objects.create(asset_code=dec,sku=sku_code,phone_number=auth_code,loyalty_enabled=True)
        return dec
    except Exception as e:
        print('',e)
        return "NA"

#SNEHITH OTP LOGIN
def addUserActions(request,model_name,action_string):
    from core.models import User_Action_Table
    action_count = User_Action_Table.objects.all().count()
    if action_string == "":
        return
    if action_count >500:
        #delete the first record and add a new one
        action = User_Action_Table.objects.order_by('id').first()
        action.delete()
        User_Action_Table.objects.create(session_id=request.session._session_key,user_name=request.user,
                model_name=model_name,email_id=request.session.get('email'),action=action_string)
    else:
        #create a new record
        User_Action_Table.objects.create(session_id=request.session._session_key,user_name=request.user,
                model_name=model_name,email_id=request.session.get('email'),action=action_string)

def sendSMS(user, senderID, receipientno, msgtxt):
    data = urllib.parse.urlencode({'user': user, 'senderID': senderID, 'receipientno': receipientno, 'msgtxt': msgtxt})
    data = data.encode('utf-8')
    print(data)
    request = Request('http://api.mvaayoo.com/mvaayooapi/MessageCompose?')
    f = urlopen(request, data)
    fr = f.read()
    return (fr)

#Snehith 08/11/23
preciseGeoCode = settings.PRECISE_GEOCODE
def reverse_geocode(lat, lon):
    print("PRECISE GEOCODE --->" + str(preciseGeoCode))
    if preciseGeoCode:
        reverse_geocode_url = "https://api.geoapify.com/v1/geocode/reverse?lat="+str(lat)+"&lon="+str(lon)+"&apiKey=dc0dd6ee427e473b8997da9243e31e9e" #https://www.geoapify.com 
    else:
        reverse_geocode_url ="https://geocode.maps.co/reverse?"+ "lat="+str(lat)+"&lon="+str(lon) +"&api_key=658d45745cd4d184251944olg7b7194" #https://geocode.maps.co/account/ API key is from here

    try:
        response = requests.request("GET", reverse_geocode_url)
    except Exception as e:
        print(e)
        response = None
    return response

def getAddress(geo_location, dep_name):
    try:
        print("alalalalalqalla " + geo_location)
        if "|" in geo_location:
            latLon = geo_location.split('|')
        elif "," in geo_location:
            latLon = geo_location.split(',')
        response = reverse_geocode(latLon[0], latLon[1])
        location = {'street': 'NA',
                'locality': 'NA',
                'city': 'NA', 
                'state': 'NA', 
                'postal_code': 'NA',
                'country': 'NA'}
        
        if response == None:
            location['country'] = "None"
            location['state'] ="None"
            location['city']= "None"
            location['city'] = "None"
            location['postal_code'] = "None"
            location['locality'] = "None"
            location['street'] = "None"
            return location   
        
        response_txt=  response.text
        jsonresult = json.loads(response_txt)
        # print("------------------------Geo Decode response---------------------------", jsonresult['features'][0]['properties']['country'])
        if preciseGeoCode:
            print("GeoAPIFY")
            address = jsonresult['features'][0]['properties']
        else:
            print("GEOCODE MAPS")
            address = jsonresult['address']
        keys =list(address.keys())
        if("error" in keys):
            print("error reverse geocoding")
            location['country'] = "None"
            location['state'] ="None"
            location['city']= "None"
            location['city'] = "None"
            location['postal_code'] = "None"
            location['locality'] = "None"
            location['street'] = "None"
            return location
        

        location['country'] = address['country']
        location['state'] = address['state']
        if('city' in keys):
            location['city']= address['city']
        if('village' in keys):
            location['city'] = address['village']
        if('postcode' in keys):
            location['postal_code'] = address['postcode']
        if('county' in keys):
            location['locality'] = address['county']
        if('state_district' in keys):
            location['street'] = address['state_district']
        return location
    except Exception as e:
        print("------------------Geo Decode Failed--------------------", e)
        location['country'] = "None"
        location['state'] ="None"
        location['city']= "None"
        location['city'] = "None"
        location['postal_code'] = "None"
        location['locality'] = "None"
        location['street'] = "None"
        return location


# def getAddress(geo_location, dep_name):
#     try:
#         latLon = geo_location.split('|')
#         response = reverse_geocode(latLon[0], latLon[1])
#         location = {'street': 'NA',
#                 'locality': 'NA',
#                 'city': 'NA', 
#                 'state': 'NA', 
#                 'postal_code': 'NA',
#                 'country': 'NA'}
#         response_txt=  response.text
#         jsonresult = json.loads(response_txt)
#         print("------------------------Geo Decode response---------------------------", jsonresult)
#         address = jsonresult['address']
#         keys =list(address.keys())
#         if("error" in keys):
#             print("error reverse geocoding")
#             location['city'] = "ERROR"
#             return location
#     # try:
#         location['country'] = address['country']
#         location['state'] = address['state']
#         if('city' in keys):
#             location['city']= address['city']
#         if('village' in keys):
#             location['city'] = address['village']
#         if('postcode' in keys):
#             location['postal_code'] = address['postcode']
#         if('county' in keys):
#             location['locality'] = address['county']
#         if('state_district' in keys):
#             location['street'] = address['state_district']
#         return location
#     except Exception as e:
#         print("------------------Geo Decode Failed--------------------", e)
#         location['country'] = "None"
#         location['state'] ="None"
#         location['city']= "None"
#         location['city'] = "None"
#         location['postal_code'] = "None"
#         location['locality'] = "None"
#         location['street'] = "None"
#         return location
#Snehith 08/11/23

def getStatusCode(status):
    status_code = ''
    for choice in STATUS_CHOICES:
        if status == choice[1]:
            status_code = choice[0]
            break
    return status_code

def get_email_connection():
    from core.models import Configuration
    config = Configuration.objects.filter(dep_name=1)[0]
    use_tls = True
    use_ssl = False
    fail_silently = False
    connection = get_connection(host=settings.EMAIL_HOST,
                                port=settings.EMAIL_PORT,
                                username=settings.EMAIL_HOST_USER,
                                password=settings.EMAIL_HOST_PASSWORD,
                                use_tls=settings.EMAIL_USE_TLS,
                                use_ssl=settings.EMAIL_USE_SSL,
                                fail_silently=fail_silently)
    return connection


def trim_tuple(original_tuple, element_to_remove):
    new_tuple = []
    for s in list(original_tuple):
        if not s == element_to_remove:
            new_tuple.append(s)
    return tuple(new_tuple)


def get_ip(request):
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    if xff:
        return xff.split(',')[0]
    return request.META.get('REMOTE_ADDR')


def get_address(request):
    ip = get_ip(request)
    g = GeoIP()
    c = g.city(ip)
    return c


def zip_file(src, dst):
    zf = zipfile.ZipFile("%s.zip" % (dst), "w", zipfile.ZIP_DEFLATED)
    abs_src = os.path.abspath(src)
    for dirname, subdirs, files in os.walk(src):
        for filename in files:
            absname = os.path.abspath(os.path.join(dirname, filename))
            arcname = absname[len(abs_src) + 1:]
            print(('zipping %s as %s' % (os.path.join(dirname, filename), arcname)))
            zf.write(absname, arcname)
    zf.close()


def zip_file2(src, stream):
    zf = zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED)
    abs_src = os.path.abspath(src)
    for dirname, subdirs, files in os.walk(src):
        for filename in files:
            absname = os.path.abspath(os.path.join(dirname, filename))
            arcname = absname[len(abs_src) + 1:]
            print(('zipping %s as %s' % (os.path.join(dirname, filename), arcname)))
            zf.write(absname, arcname)
    zf.close()
    shutil.rmtree(src)


def multi_getattr(obj, attr, default=None):
    attributes = attr.split(".")
    for i in attributes:
        try:
            obj = getattr(obj, i)
        except AttributeError:
            if default:
                return default
            else:
                raise
    return obj


def get_column_head(obj, name):
    name = name.rsplit('.', 1)[-1]
    return pretty_name(name)


def get_column_cell(obj, name):
    try:
        attr = multi_getattr(obj, name)
    except ObjectDoesNotExist:
        return None
    if hasattr(attr, '_meta'):
        # A Django Model (related object)
        return str(attr).strip()
    elif hasattr(attr, 'all'):
        # A Django queryset (ManyRelatedManager)
        return ', '.join(str(x).strip() for x in attr.all())
    return attr


def queryset_to_workbook(queryset, columns, header_style=None, default_style=None, cell_style_map=None):
    workbook = xlwt.Workbook()
    report_date = datetime.date.today()
    sheet_name = 'Export {0}'.format(report_date.strftime('%Y-%m-%d'))
    sheet = workbook.add_sheet(sheet_name)

    if not header_style:
        header_style = HEADER_STYLE
    if not default_style:
        default_style = DEFAULT_STYLE
    if not cell_style_map:
        cell_style_map = CELL_STYLE_MAP

    obj = queryset[0]
    for y, column in enumerate(columns):
        if str(column) == "scan_date":
            value = "Scan Date"
        elif str(column) == "scan_time":
            value = "Scan Time"
        else:
            value = get_column_head(obj, column)
        sheet.write(0, y, value, header_style)

    for x, obj in enumerate(queryset, start=1):
        for y, column in enumerate(columns):
            #print column
            if str(column) == "image":
                with open(os.path.dirname(os.path.realpath(__file__)).split("smartDNA")[0] + "install/config.json", "r") as f:
                    d = f.read()
                    data = json.loads(d)
                v = str(getattr(obj, "image"))
                if v == "/media/documents/signature-not-found-4.png":
                    value = "Image Not Available"
                else:
                    value = "http://" + str(data["deployment_host"]) + ":" + str(data["deployment_port"]) + str(getattr(obj, "image"))
            elif str(column) == "status":
                #print STATUS_CHOICES[getattr(obj, "status")-1][1]
                value = str(STATUS_CHOICES[getattr(obj, "status") - 1][1])
            elif str(column) == "scan_date":
                temp_value = str(get_column_cell(obj, "scan_time"))
                value = str(temp_value[:11])
            elif str(column) == "scan_time":
                temp_value1 = str(get_column_cell(obj, "scan_time"))
                print(temp_value1)
                value = str(temp_value1[11:])
            else:
                value = get_column_cell(obj, column)
        #print value
            style = default_style
            for value_type, cell_style in cell_style_map:
                if isinstance(value, value_type):
                    style = cell_style
            sheet.write(x, y, value, style)

    return workbook


def queryset_to_mediabook(queryset):
    directory = WORK_PATH + "media/documents/export_media_" + str(time.time())
    if not os.path.exists(directory):
        os.makedirs(directory)
    for obj in queryset:
        d1, d2, d3, file_name = str(obj.image).split('/')
        #print file_name
        #os.chmod(WORK_PATH+"media/documents/"+file_name,0777)
        if os.path.isfile(WORK_PATH + "media/documents/" + file_name):
            shutil.copyfile(WORK_PATH + "media/documents/" + file_name, directory + "/" + file_name)
    zip_file(directory + "/", directory)
    return directory + ".zip"


def export_media2(queryset, username):
    stream =  BytesIO() #snehith fix
    directory = WORK_PATH + "media/documents/exported_media_files_" + username + "_" + str(time.time())
    if not os.path.exists(directory):
        os.makedirs(directory)
    for obj in queryset:
        d1, d2, d3, file_name = str(obj.image).split('/')
        if os.path.isfile(WORK_PATH + "media/documents/" + file_name):
            shutil.copyfile(WORK_PATH + "media/documents/" + file_name, directory + "/" + file_name)
    zip_file2(
        directory + "/",
        stream,
    )
    response = HttpResponse(stream.getvalue(), content_type='application/zip')
    response['Content-Disposition'] = 'attachment;' + 'filename="' + 'exported_media_files_' + username + '_' + str(time.time()) + '.zip"'
    return response


def export_media(queryset):
    directory = WORK_PATH + "media/documents/"
    stream = StringIO()
    temp_zip_file = zipfile.ZipFile(stream, 'w')
    for obj in queryset:
        if os.path.isfile(WORK_PATH + str(obj.image)):
            temp_zip_file.write(WORK_PATH + str(obj.image), directory)

    temp_zip_file.close()
    response = HttpResponse(stream.getvalue(), content_type='application/zip')
    response['Content-Disposition'] = 'attachment; filename="media_files.zip"'
    return response


#Ask any client to create same kind of API where just URL changes and create a URL_CONF.JOSN. Store all
#the URLs in ther and just parse in in the post_data_remote_serever method.
def post_data_2sv(asset_code, time_millis, credential, status, operator, geo_location, location, mobile_number, image, atm_id, bit_mask):
    scan_time = datetime.datetime.fromtimestamp(float(time_millis) / 1e3).strftime('%m/%d/%Y %H:%M:%S')
    #print scan_time, type(scan_time)
    try:
        client = SoapClient(
            wsdl="http://221.135.139.45:8112/LinkSmartWS.asmx?WSDL",
            trace=False,
        )
        response = client.ScanData(asset_code=asset_code,
                                   scan_time=scan_time,
                                   credential=credential,
                                   status=status,
                                   Operator=operator,
                                   geo_location=geo_location,
                                   location=location,
                                   mobile_number=mobile_number,
                                   image=image,
                                   atm_id=atm_id,
                                   bit_mask=bit_mask)
        #print response
        result = response['ScanDataResult']['Remark']
        print(result)
    except:
        result = "server error"
        print(result)


def compress_image(imagefile):
    response = False
    try:
        filename, file_extension = os.path.splitext(imagefile)
        print((basename(filename)))
        im = Image.open(imagefile)
        im.convert('RGB').save(filename + ".jpg", 'JPEG')
        #bg = Image.new("RGBA", im.size, (255,255,255))
        #bg.paste(im,(0,0),im) #OR
        #bg = Image.new("RGB", im.size, (255,255,255))
        #bg.paste(im,im)
        #bg.save(filename+".jpg")#,quality=50)
        #print "image file size "+str(len((StringIO(open(filename+".jpg",'rb').read()).read())))
        response = True
    except:
        response = False
    print(("compression result: " + str(response)))
    return response


def user_details(subject, username, password):
    yield '<div style="background-color:#eaeef0;width:100%;height:100%;">'
    yield '<table style="width:460px;background-color:white;margin: 0 auto;">'
    yield '<tr><td></td><td><h4>%s</h4></td><td></td></tr>' % (subject)
    yield '<tr><td></td><td>%s</td><td></td></tr>' % (
        '---------------------------------------------------------------------------------------------------')
    yield '<tr><td></td><td><strong>%s</strong>%s</td><td></td></tr>' % ('Username: ', username)
    yield '<tr><td></td><td><strong>%s</strong>%s</td><td></td></tr>' % ('Password: ', password)
    yield '<tr><td></td><td>%s</td><td></td></tr>' % (
        '---------------------------------------------------------------------------------------------------')
    yield '<tr><td></td><td>%s</td><td></td><tr>' % ('Please contact your company admin for sAMM in case you have any question regarding this.')
    yield '</table>'
    yield '</div>'

def map_template(subject, mssg_body):
    yield '<div style="background-color:#eaeef0;width:100%;height:100%;">'
    yield '<table style="width:650px;background-color:white;margin: 0 auto;">'
    yield '<tr><td></td><td><h4>%s</h4></td><td></td></tr>' % (subject)
    yield '<tr><td></td><td>%s</td><td></td></tr>' % (
        '---------------------------------------------------------------------------------------------------')
    yield '<tr><td></td><td><strong>%s</strong>%s</td><td></td></tr>' % ("ALERT  ",mssg_body)
    yield '<tr><td></td><td>%s</td><td></td></tr>' % (
        '---------------------------------------------------------------------------------------------------')
    yield '</table>'
    yield '</div>'


def mail_template_generator(subject, details):
    #print details
    yield '<div style="background-color:#eaeef0;width:100%;height:100%;">'
    yield '<div style="width:460px;background-color:white;margin: 0 auto;">'
    yield '<h4 style="padding-left:1.5em;padding-right:1.5em;padding-top:0.5em;">%s</h4>' % (subject)
    yield '<table style="padding-left:1.5em;padding-right:1.5em;">'
    for key in details:
        yield '<tr><td>%s</td><td>%s</td></tr>' % (key, details[key])
    yield '</table>'
    yield '<p style="padding:1.5em;color:#3333ff;"> This is an automatically generated email, please <strong>do not reply.</strong></p>'
    yield '</br>'
    yield '</div>'
    yield '</div>'


def send_confirmation(email_id, asset_code, status, scan_time, geoLoc, locality, city, state, operator, company_name, image):
    from collections import OrderedDict
    connection = get_email_connection()
    details = OrderedDict([
        ('Asset ID:', asset_code),
        ('Status:', status),
        ('Time of Scan:', scan_time),
        ('Location of Scan:', locality + city + state),
        ('Scanned by:', operator),
        ('Company Name:', company_name),
    ])
    subject = "Product authentication details:"
    text_content = "Product authentication details:"
    html_content = "".join(mail_template_generator(subject, details))
    #print html_content,PROJECT_PATH+"smartDNA"+image
    print("222222")
    msg = EmailMultiAlternatives("smartDNA authentication- " + company_name + " - " + asset_code,
                                 text_content,
                                 settings.EMAIL_HOST_USER, [email_id],
                                 connection=connection)
    print("1111")
    msg.attach_alternative(html_content, "text/html")
    try:
        if (image.split("/")[-1] != "signature-not-found-4.png"):
            fp = open(PROJECT_PATH + "smartDNA" + image, 'rb')
            msg_img = MIMEImage(fp.read())
            fp.close()
            msg_img.add_header('Content-ID', '<{}>'.format(fp))
            msg.attach(msg_img)
    except:
        print("send_confirmation,no image found!")
    print("sending email")
    msg.send()


def alert_tm(asset_code, status, scan_time, location, operator, company_name, dep_path, get_model):
    from collections import OrderedDict
    from django.apps import apps
    AlertSubscriber = apps.get_model(dep_path, 'AlertSubscriber')
    Alert = apps.get_model(dep_path, 'Alert')
    scr_list = [scr.email for scr in AlertSubscriber.objects.filter(scr_status="Active")]
    #print "subscriber list ",scr_list
    details = OrderedDict([
        ('Asset ID:', asset_code),
        ('Status:', status),
        ('Time of Scan:', scan_time),
        ('Location of Scan:', location),
        ('Scanned by:', operator),
        ('Company Name:', company_name),
    ])
    heading_text = "Asset Scan Alert"
    html_content = "".join(mail_template_generator(heading_text, details))
    a = Alert(tracking_code=asset_code, alert_message=status)
    a.save()
    connection = get_email_connection()
    try:
        msg = EmailMultiAlternatives("smartDNA product authentication alert- " + company_name,
                                     heading_text,
                                     settings.EMAIL_HOST_USER,
                                     scr_list,
                                     connection=connection)
        msg.attach_alternative(html_content, "text/html")
        msg.content_subtype = "html"
        msg.send()
    except:
        print("alert sending failed")


def email_password(email_id, username, password):
    connection = get_email_connection()
    subject = "Your new login details of sAMM account are mentioned below: "
    text_content = " "
    html_content = "".join(user_details(subject, username, password))
    try:
        msg = EmailMultiAlternatives("sAMM account details", text_content, settings.EMAIL_HOST_USER, [email_id], connection=connection)
        msg.attach_alternative(html_content, "text/html")
        msg.send()
    except:
        print("password mailing failed")


def send_confirmation_scanAlert(admin_email, asset_code_list):
    from collections import OrderedDict
    connection = get_email_connection()
    details = OrderedDict([
        ('Asset ID:', asset_code_list),
    ])
    subject = "Periodic Scan Alert"
    text_content = "Assets for which the verificaiton scans were missed in the last 2 hours:"
    html_content = "".join(mail_template_generator(subject, details))
    #print html_content,PROJECT_PATH+"smartDNA"+image
    msg = EmailMultiAlternatives(subject, text_content, settings.EMAIL_HOST_USER, [admin_email], connection=connection)
    msg.attach_alternative(html_content, "text/html")
    print("sending scan alert")
    msg.send()


def get_alerts_mail_content(asset_code_details):
    table = '<table cellpadding="5" cellspacing="5" border="1">'
    table = table + "<tr><th>Asset Code</th><th>Scan Interval (sec)</th><th>Last Scan Time</th></tr>"
    for asset_code_detail in asset_code_details:
        table = table + "<tr><th>%s</th><th>%s</th><th>%s</th></tr>" % (asset_code_detail[0], asset_code_detail[1], asset_code_detail[2])
    table = table + "</table>"
    email = """
        <html><head></head>
        <body>
        Assets for which the verification scans were missed (as configured):<br>
        %s
        </body>
        </html>
    """ % (table)
    return email


def send_confirmation_scanAlert2(admin_email, asset_code_details):
    connection = get_email_connection()
    subject = "Scan alerts"
    html_content = "".join(get_alerts_mail_content(asset_code_details))
    msg = EmailMessage(subject, html_content, settings.EMAIL_HOST_USER, [admin_email], connection=connection)
    msg.content_subtype = "html"
    print("sending scan alert")
    msg.send()

def mapConfirmation(email_id,asset_code):
    print ("-----------------Sending alert mails--------------")
    try:
      email_host = settings.EMAIL_HOST
      email_port = settings.EMAIL_PORT
      email = email_id
      asset = ','.join(asset_code)
      s = smtplib.SMTP(email_host ,email_port)
      s.starttls()
      s.login(settings.EMAIL_HOST_USER,settings.EMAIL_HOST_PASSWORD)
      msg = EmailMessage()
      msg['From'] = settings.EMAIL_HOST_USER
      msg['To'] = email
      msg['Subject'] = "Asset Alert! No Pings Received"
      message_content = "Asset Number  " + asset + "  has not reached the target branches or the location pings has been stopped!"
      msg.set_content(message_content)
      s.send_message(msg)
      s.quit()
      print("Mail sent successfully")
    except Exception as e:
      print("Failed to send mail -",e)
