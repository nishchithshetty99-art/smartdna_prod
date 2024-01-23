from apscheduler.schedulers.background import BackgroundScheduler
import os
import time

PROJECT_PATH = os.path.dirname(os.path.realpath(__file__)).split("smartDNA")[0]

def remove_interlink_excel():

    current_time = time.time()
    dir= PROJECT_PATH + "smartDNA/media/interlink_excels/"
    for f in os.listdir(dir):
        path=os.path.join(dir,f)
        creation_time = os.path.getctime(path)
        if (current_time - creation_time) // (24 * 3600) >= 180:
            os.remove(path)
            print('{} removed'.format(f))


def start():
    print("-----------------INterlink Sched")
    sched = BackgroundScheduler()
    sched.add_job(remove_interlink_excel,'interval',days=180)
    sched.start()

