import os, time
from datetime import datetime,timedelta

PROJECT_PATH = os.path.dirname(os.path.realpath(__file__)).split("smartDNA")[0]

path  = PROJECT_PATH+"smartDNA/media/documents/"
print("project path is :",path)
now = time.time()

for filename in os.listdir(path):
    filestamp = os.stat(os.path.join(path, filename)).st_mtime
    compareTime = timedelta(days = 90)
    filecompare = now -0.5  * 86400
#    print(filecompare, filestamp, compareTime)
    if  filestamp < filecompare:
        #if ( "") in filename:
            #x = filename.split("_")
            #if len(x)==3:
            #    print ("xxxxxxxxx ", x[2])
        if "jpg" in filename:    
            if not "signature" in filename:
                print ("success ", filename)
            #os.remove(path+filename)
