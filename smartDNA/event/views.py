from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from event.models  import Registeration
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
import mailtrap as mt
import json
import time
import threading
from event.utils import send_email

# Create your views here.

@csrf_exempt
def registerView(request):
    stat = 0
    response = JsonResponse({'message':'Success!'}, safe=False,content_type='application/json')
    if request.method == 'POST':
        print("IIITT HITTT")
        name = request.POST.get('Name')
        number = request.POST.get('Number')
        company_name = request.POST.get('CompanyName')
        company_email = request.POST.get('CompanyEmail')
        sheet_id = request.POST.get('SheetID')

        #MAIL CONFIGS


        if(name == '' or number =='' or company_name=='' or company_email=='' or sheet_id==''):
            print("Incomplete fields")
            html = '<!DOCTYPE html><html><head></head><body>INCOMPLETE FIELDS</body></html>'
            return JsonResponse(html, content_type='application/x-www-from-urlencoded')   
        
        else:
            try:
                Registeration.objects.create(
                        name=name, 
                        number=number,
                        company_name=company_name,
                        company_email=company_email,
                        sheet_id=sheet_id,
                        time=timezone.now()
                        )
                # html = '<!DOCTYPE html><html><head></head><body>Success!</body></html>'
                response = JsonResponse({'message':'Registered Successfully!'},content_type='application/json')
                #response = json.dumps({'message':'Success'})
                stat = 1
            except Exception as e:
                # html = '<!DOCTYPE html><html><head></head><body>Duplicate Entry</body></html>'
                print(e)
                response = JsonResponse({'message':'Duplicate Entry!'}, content_type='application/json')
                stat = 0
        
        if(stat==1):
            email = threading.Thread(daemon=True, args=(company_email,), target=send_email)
            email.start()
            return response
        else:
            return response

    elif request.method == 'GET':
        # Retrieve the data from the database
        data = Registeration.objects.filter(sheet_id=request.GET.get('SheetID')).values()
        print(data[0]['time'])
        return JsonResponse({'message':data[0]['time']}, content_type='application/json')
 
@csrf_exempt
def viewform(request):
   return render(request, "event/Final_Form.html")

@csrf_exempt
def newForm(request):
   return render(request, "event/event_form.html")