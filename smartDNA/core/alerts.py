#from apscheduler.scheduler import Scheduler
from apscheduler.schedulers.background import BackgroundScheduler
from smartdna.models import scanAlertDetails
from smartdna.models import Verification
from smartdna.models import Registration
from core.models import CustomUser
from datetime import datetime
from datetime import timedelta
from core.utils import send_confirmation_scanAlert2,mapConfirmation
import os,os.path
import json
import requests
import shutil

from concurrent.futures import ThreadPoolExecutor

PROJECT_PATH = os.path.dirname(os.path.realpath(__file__)).split("smartDNA")[0]
DEP_LIST_PATH = PROJECT_PATH + 'smartDNA/static/dep_list.json'

def get_dep_list():
    with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
         data1 = json.load(f)
         dep_list_url = data1["deplist"]
    dep_list_data = requests.get(dep_list_url)
    dep_list_tmp = dep_list_data.text
    dep_list_tmp = json.loads(dep_list_tmp)
    data = dep_list_tmp["dep_list"]
    print (data["smartdna_prod"]["default_value"]["live_tracking"])
    return dep_list_tmp["dep_list"]

def scan_alert():
    missed_scans_details = []
    missed_scans = []
    # Get two list of data -> one that was verified at least once, the other that was not at all verified
    assets_not_verified = scanAlertDetails.objects.raw('select * from ' + scanAlertDetails.objects.model._meta.db_table +
                                                       " where barcode in (select distinct(asset_code) from " +
                                                       Registration.objects.model._meta.db_table + " where status = 1) and " +
                                                       "barcode not in (select distinct(asset_code) from " +
                                                       Verification.objects.model._meta.db_table + ") and scan_stop > now()")
    assets_verified = scanAlertDetails.objects.raw('select * from ' + scanAlertDetails.objects.model._meta.db_table +
                                                   " where barcode in (select distinct(asset_code) from " +
                                                   Registration.objects.model._meta.db_table + " where status = 1) and " +
                                                   "barcode in (select distinct(asset_code) from " + Verification.objects.model._meta.db_table +
                                                   ") and scan_stop > now()")

    for asset in assets_not_verified:
        t = datetime.now() - timedelta(seconds=asset.scan_interval)
        r = Registration.objects.filter(asset_code=asset.barcode).order_by('-scan_time')[0]
        if r.scan_time < t:
            missed_scans.append(r.asset_code)
            missed_scans_details.append([asset.barcode, asset.scan_interval, r.scan_time], )
    for asset in assets_verified:
        t = datetime.now() - timedelta(seconds=asset.scan_interval)
        r = Verification.objects.filter(asset_code=asset.barcode).order_by('-scan_time')[0]
        if r.scan_time < t:
            missed_scans.append(r.asset_code)
            missed_scans_details.append([asset.barcode, asset.scan_interval, r.scan_time], )
    admin_email1 = CustomUser.objects.filter(username='admin').values_list('email', flat='true')[0]
    admin_email = str(admin_email1)

    if len(missed_scans) > 0:
        send_confirmation_scanAlert2(admin_email, missed_scans_details)
    return missed_scans_details

def remove_3days_livetrackdata():
    from smartdna.models import LiveTracking
    import time
    print ("Removing old data")
    print (PROJECT_PATH)
    with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
       datas = json.load(f)
       print (datas)
       max_days = datas["podimages&verificationdays"]
       live_trackdays = datas["livetrack_days"]
       print ("Max Days :",max_days)
    try:
       LiveTracking.objects.exclude(asset_code__exact="demo_qr").filter(created__lte=datetime.now()-timedelta(days=live_trackdays)).delete()
       print ("deleting livetrackdata from scheduler")
    except:
       print ("could not delete")
    
    try:
       from smartdna.models import Released_History
       R_data = Released_History.objects.all()
       for r in R_data:
           today = datetime.now()
           diff_days = (today - r.scan_time)
           if diff_days.days > max_days:
              Released_History.objects.filter(asset_code__exact=r.asset_code).delete()
       print ("Release History data deleted successfully!!!")
    except Exception as e:
       print (e)
       print ("Error deleting Release History")
    import os,time,sys
    path = PROJECT_PATH + "smartDNA/media/documents/"
    
    for f in os.listdir(path):
      f = os.path.join(path, f)
      if os.path.getmtime(f) < time.time() - max_days * 86400 and (".jpg" in f):
         print ("file name ",f)
         os.remove(f)
        
##Snehith Changed for customer return
def sendMailAlerts():
    from smartdna.models import Registration,Verification,LiveTracking, Target_Branch_data
    from datetime import datetime, timedelta
    from core.models import Deployment
    from django.contrib.auth import get_user_model

    now = datetime.now() - timedelta(hours = 2, minutes = 0)#to get asset code registered before 2 hours
    reg_data = Registration.objects.filter(scan_time__gte=now,status=1).distinct()
    print(reg_data)
    User = get_user_model()
    user = User.objects.first()
    dep = Deployment.objects.filter(user=user)
    dep_path = dep[0].dep_path
    dep_name = dep[0].dep_name
    ##New Dep_list code below
    from core.utils import read_dep_list
    dep_list = read_dep_list()
    #new dep_list code end

    #dep_list = get_dep_list()[dep_name]
    is_livetrack = dep_list['default_value']["live_tracking"]
    list_asset = []
    if is_livetrack == "true":
        is_livetrack = True
    else:
        is_livetrack = False

    print (is_livetrack)
    if is_livetrack:
        try:
            for i in reg_data:
                    data= Target_Branch_data.objects.filter(asset_code=i.asset_code).count()
                    if data >0:
                        print("Verified at Target Branch")
                    else:
                        ping_track = LiveTracking.objects.filter(asset_code=i.asset_code).latest('phone_time')
                        last_pingtime = ping_track.phone_time
                        print ("last ping ", last_pingtime)
                        ping_time_diff = datetime.now() - last_pingtime
                        print ("ping time diff ", ping_time_diff)
                        ping_min_diff = divmod(ping_time_diff.total_seconds(),60)[0]
                        print ("Ping diff in min",ping_min_diff)
                        if ping_min_diff < 9.0:
                            print ("Location tracking is active")
                        else:
                            print ("-----------------------Pinging has Stopped sending mail alerts-----------------------------")
                            if ping_track.asset_code not in list_asset:
                                list_asset.append(ping_track.asset_code)
            if (list_asset):
                for n in User.objects.all():
                        print ("Sper user", n.is_superuser)
                        print ("user ",n)
                        if n.is_superuser:
                            n_mail = n.email
                            print ("email id :",n_mail)
                            if n_mail:
                                mapConfirmation(n_mail,list_asset)
                            else:
                                print ("No email id given")
        except Exception as e:
            print ("No live track available",e)

def delete_audit_images():
    print ("delete_audit_images")
    import os, time
    from datetime import datetime,timedelta
    #path = PROJECT_PATH+"smartDNA/media/documents/"
    #print ("path is : ",path)
    #now = time.time()
    from smartdna.models import Verification
    from smartdna.models import Registration,Target_Branch_data
    with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
       datas = json.load(f)
       reg_img_days = datas["reg_image_days"]
       ver_img_days = datas["ver_image_days"]
       print ("reg_image_days",reg_img_days, " ver_image_days ",ver_img_days)
    Reg = Registration.objects.all()
    import time
    for regs in Reg:
        now = datetime.now()
        diffdays = now- regs.scan_time
        if diffdays.days > reg_img_days:
            default_img = str(regs.image)
            if not "signature" in default_img:
                img_path = PROJECT_PATH+"smartDNA"+str(regs.image)
                print ("imagepath------ ",img_path)
                try:
                    os.remove(img_path)
                    print("reg image deleted successfully")
                except Exception as e:
                    print("EXCEPTIONNN ",e)

    Ver = Verification.objects.all()
    for vers in Ver:
        now = datetime.now()
        diffdays = now- vers.scan_time
        if diffdays.days > ver_img_days:
            default_img = str(vers.image)
            if not "signature" in default_img:
                img_path = PROJECT_PATH+"smartDNA"+str(vers.image)
                print ("verifi --imagepath------ ",img_path)
                try:
                    os.remove(img_path)
                    print("vers image deleted successfully")
                except Exception as e:
                    print("EXCEPTIONNN ",e)
    try:               
        current_time = datetime.now()
        target_objects = Target_Branch_data.objects.all()
        for obj in target_objects:
           target_time = obj.scan_time
           time_diff = current_time - target_time
           if time_diff.days > 1:
              Target_Branch.objects.filter(asset_code__exact=obj.asset_code).delete()
    except Exception as e:
        print("Exception ",e)

def remove_old_records():
    from smartdna.models import Registration,Verification
    from datetime import datetime
    current_time = datetime.now()
    reg_records_limit = ''
    ver_records_limit = ''
    try:
        with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
            datas = json.load(f)
            reg_records_limit = datas["reg_record_max_days"]
            ver_records_limit = datas["ver_record_max_days"]
        print("Removing old records")
        #Registration.objects.exclude(asset_code__exact="demo_qr").filter(created__lte=datetime.now()-timedelta(days=reg_records_limit)).delete()
        print("Reg Not deleted ")
        Verification.objects.filter(created__lte=datetime.now()-timedelta(days=ver_records_limit)).delete()
        print("Ver deleted Successful")
    except Exception as e:
        print ("Error in remove_old_records ---",e)

def fetch_dep_list():
    from core.models import Deployment
    from django.contrib.auth import get_user_model
    try:
      User = get_user_model()
      user = User.objects.first()
      dep = Deployment.objects.filter(user=user)
      dep_name = dep[0].dep_name
      if not os.path.isfile(DEP_LIST_PATH):
        f = open(DEP_LIST_PATH,'w')
        os.system("sudo chmod -R 777 %s" %DEP_LIST_PATH)
        f.close()
      with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
         data1 = json.load(f)
         dep_list_url = data1["deplist"]
      dep_list_data = requests.get(dep_list_url)
      dep_list_tmp = dep_list_data.text
      dep_list_tmp = json.loads(dep_list_tmp)
      data = dep_list_tmp["dep_list"]
      with open(DEP_LIST_PATH,'w') as f:
         current_dep = json.dumps(dep_list_tmp["dep_list"][dep_name],indent=4, sort_keys=True)
         f.write(current_dep)
      print("Successfully fetcted dep_list")
      return dep_list_tmp["dep_list"]
    except Exception as e:
      tmp_dep = "/home/ubuntu/smartdna/smartdna_prod3/smartDNA/media/dep_list.json"
      dep_path = "/home/ubuntu/smartdna/smartdna_prod3/smartDNA/static/dep_list.json"
      shutil.copy(tmp_dep, dep_path)
      print("Failed to Fetch dep_list",e)

def map_count_reset():
    try:
        with open(PROJECT_PATH + 'smartDNA/static/json/settings.json','w') as f:
            data = json.load(f)
            count = data["map_count"]
            if not count==2:
                rem_count = 2-count
                data['bal_count']+=rem_count
            data["map_count"]=0
            data_dump =json.dumps(data)
            f.write(data_dump)
    except Exception as e:
        print("errror",e)

from core.tasks import genNonSeqQrCodes,genSeqQrCodes,addJsonData,readJsonData

def generate_non_sequential(session_id, excel_file, qr_column, reel_size, reel_id_column, svg_type, email,labelSize,color,baseURL):
    genNonSeqQrCodes(session_id, excel_file, qr_column, reel_size, reel_id_column, svg_type, email,labelSize,color,baseURL)

def generate_sequential(session_id, start_qr, reel_size, reel_id, svg_type, email,labelSize,color,baseURL):
    genSeqQrCodes(session_id, start_qr, reel_size, reel_id, svg_type, email,labelSize,color,baseURL)

def checkGenerating():
    try:
        print("----------------Checking Generation--------------")
        json_string = readJsonData()
        jsonData = json.loads(json_string)
        thread_pool = ThreadPoolExecutor()
        for data in jsonData:
            isGenerating = data['generating']
            sessionId = data['sessionId']
            sequential = data['sequential']
            email = data['email']
            labelSize = data['labelSize']
            color = data['color']
            baseURL = data['baseURL']
            
            if (isGenerating == "No"):
                data['generating'] = "Yes"
                if sequential == "Yes":
                    print("Started Generating for seqential " + str(sessionId))
                    startQr = data['startQr']
                    reelSize = data['reelSize']
                    #reelId = data['reelId']
                    svgType = data['svgType']
                    totalLabels = data['totalLabels']
                    thread_pool.submit(generate_sequential, sessionId, startQr, reelSize, svgType, email,totalLabels,labelSize,color,baseURL)
                    # genSeqQrCodes(sessionId,startQr,reelSize,reelId,svgType,email)
                else:
                    print("Started Generating for Non-seqential " + str(sessionId))
                    svgType = data["svgType"]
                    qrColumn = data["qrColumn"]
                    reelSize = data["reelSize"]
                    reelIdColumn = data["reelIdColumn"]
                    excelFile = data["excelFile"]
                    thread_pool.submit(generate_non_sequential, sessionId, excelFile, qrColumn, reelSize, reelIdColumn, svgType, email,labelSize,color,baseURL)
                    # genNonSeqQrCodes(sessionId,excelFile,qrColumn,reelSize,reelIdColumn,svgType,email)
            else:
                print("Already Started Generating for " + str(sessionId))
    except Exception as e:
        print("errror",e)

def appless_images_delete():
    print ("Delete Appless Verification Img")
    import os, time
    from datetime import datetime,timedelta
    from smartdna.models import applessVerification
    try:
        Ver = applessVerification.objects.all()
        reg_img_days = 2
        for vers in Ver:
            now = datetime.now()
            diffdays = now- vers.scan_time
            if diffdays.days > reg_img_days:
                
                default_img = str(vers.image)
                if not "signature" in default_img:
                    img_path = PROJECT_PATH+"smartDNA"+str(vers.image)                    
                    try:
                        os.remove(img_path)
                        print("Appless Verification image deleted successfully")
                    except Exception as e:
                        print("EXCEPTIONNN ",e)
    except Exception as e:
        print("Error " , e)

def start():
    print("------------------------------------------------Starting scheduler")
    sched = BackgroundScheduler()
    sched.add_job(delete_audit_images,'interval',days=1)
    sched.add_job(scan_alert,'interval' ,seconds=120)
    sched.add_job(sendMailAlerts,'interval',seconds=600)
    sched.add_job(remove_3days_livetrackdata,'interval',seconds=5000)
    sched.add_job(remove_old_records,'cron',day='1st sun')
    #sched.add_job(fetch_dep_list,'interval',seconds=900)
    sched.add_job(map_count_reset,'interval',days=1)
    sched.add_job(appless_images_delete,'interval',minutes=60)
    sched.add_job(checkGenerating,'interval',seconds=2)
    sched.start()
    #sched.print_jobs(sys.stdout)
