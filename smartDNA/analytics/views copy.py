from django.shortcuts import render_to_response, HttpResponse, HttpResponseRedirect
from django.template.context import RequestContext
from django.views.decorators.csrf import csrf_exempt
from core.models import Deployment
from smartdna.models import chartData
from django.shortcuts import render
import json,os
from datetime import datetime,timedelta
PROJECT_PATH = os.path.dirname(os.path.realpath(__file__)).split("smartDNA")[0]
def map_load_count():
    count ='' 
    try:
        with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
            data = json.load(f)
            count = data["map_count"]
            if count >2:
                pass
            else:
                count+=1
        with open(PROJECT_PATH + 'smartDNA/static/json/settings.json','w') as f:
            data["map_count"]=count
            count_dmp = json.dumps(data)
            f.write(count_dmp)
            f.close()
        return count
    except Exception as e:
        print("errorr load_count",e)
        return count

def balance_count():
    from datetime import datetime
    dateformat = "%Y-%m-%d %H:%M:%S.%f"
    try:
        with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
            data = json.load(f)
            quota = data["map_count"]
            cur_time = data['c_time']
            pre_time = data['p_time']
            print("C",cur_time,"P", pre_time)

        with open(PROJECT_PATH + 'smartDNA/static/json/settings.json','w') as f:
            if cur_time == 0 and pre_time ==0:
                print("yes")
                data['p_time']=str(datetime.now())
                data['c_time']=str(datetime.now())
            else:
                data['p_time']=data['c_time']
                data['c_time']=str(datetime.now())
                print (type(data['p_time']))
                diff = datetime.strptime(data['c_time'],dateformat)-datetime.strptime(data['p_time'],dateformat)
                seconds = diff.total_seconds()
                hours = seconds//3600
                val = hours//24
                data['bal_count']+=val
            if(data['bal_count'] >6):
                data['bal_count']=5
            print("map",data['map_count'])
            print('bal',data['bal_count'])

            dat_dump = json.dumps(data)
            f.write(dat_dump)
            f.close()
    except Exception as e:
        print("error bal",e)

            
            
from django.conf import settings
MAP_API = settings.MAP_API
from core.utils import read_dep_list
dep_list = read_dep_list()
key = dep_list["mapapi_key"]
use_gmap = MAP_API

def get_last_status(request):
    try:
        data = chartData.objects.all().order_by('-id')
        Verified = data[0].Verified
        Discrepant = data[0].Discrepant
        Tampered = data[0].Tampered
        Label_Error = data[0].Label_Error
        raw_string = '{"cols": [{"id":"","label":"Topping","pattern":"","type":"string"},{"id":"","label":"Slices","pattern":"","type":"number"}],"rows": [{"c":[{"v":"Registered","f":null},{"v":%s,"f":null}]},{"c":[{"v":"Tampered","f":null},{"v":%s,"f":null}]},{"c":[{"v":"Discrepant","f":null},{"v":%s,"f":null}]},{"c":[{"v":"Verified","f":null},{"v":%s,"f":null}]},{"c":[{"v":"Label Error","f":null},{"v":%s,"f":null}]},{"c":[{"v":"Released","f":null},{"v":%s,"f":null}]}]}' % (
            '0', Tampered, Discrepant, Verified, Label_Error, '0')
        return HttpResponse(raw_string, content_type="application/json")
    except:
        return HttpResponse('none', content_type="application/json")

def analytics(request):
    context = {'foo': 'bar'}
    return render(request,'analytics/analytics.html',context)

@csrf_exempt
def main(request):
    from smartdna.models import Registration,Verification
    import gc
    from math import floor
    final_lst =[['State','Registered','Verified','Tampered','Discrepant','Valid_qr','Latitude','Longitude','sku']]
    data_lst =[["Latitude","Longitude","status",'Marker']]
    diff_state1 = Registration.objects.exclude(state="none").order_by().values('state').distinct()
    diff_state2 = Verification.objects.exclude(state="none").order_by().values('state').distinct()
    diff_state =[]
    lst = []
    cust_lst =[]
    state_lst= []
    city_lst =[]
    country_lst = []
    sku_lst =[]
    sku_lstt =[]

    try:
        quota_exp = False
        with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
            data = json.load(f)
            count = data["map_count"]+data['bal_count']
        if data["map_count"]>2 and data['bal_count']==0.0:
            quota_exp = True
        for oa in diff_state1:
            diff_state.append(oa)
        for pa in diff_state2:
            if pa not in diff_state:
                diff_state.append(pa)

        diff_country1 = Registration.objects.exclude(country="none").exclude(country="NA").order_by().values('country').distinct()
        diff_country2 = Verification.objects.exclude(country="none").exclude(country="NA").order_by().values('country').distinct()
        diff_city = Verification.objects.exclude(city="none").order_by().values('city').distinct()
        sku_data =  Verification.objects.exclude(product_details="NA").order_by().values('product_details').distinct()
        for i in sku_data:
            sku_lstt.append(i['product_details'])
        for z in diff_city:
            city_lst.append(z['city'])
        for m in diff_country1:
            lst.append(m['country'])
        for j in diff_country2:
            lst.append(j['country'])
        for input in lst:
            if input not in cust_lst:
                cust_lst.append(input)
        for p in diff_state:
            state_lst.append(p['state'])
        for k in cust_lst:
            if k.replace(' ', '').isalpha():
                country_lst.append(k)
            else:
                continue
        all_data = {}
        for i in diff_state:
            r = Registration.objects.order_by().filter(state=i['state'],status='1').count()
            v = Verification.objects.order_by().filter(state=i['state'],status='2').count()
            t = Verification.objects.order_by().filter(state= i['state'],status = '3').count()
            d = Verification.objects.order_by().filter(state= i['state'],status = '5').count()
            v_qr = Verification.objects.order_by().filter(state= i['state'],status = '16').count()
            try:
                geo_loc = Registration.objects.filter(state=i['state'])[0]
            except:
                geo_loc = Verification.objects.filter(state=i['state'])[0]
            geo_loc = geo_loc.geo_location.split("|")
            lat = geo_loc[0]
            lon = geo_loc[1]
            sku_state_data = Verification.objects.filter(state=i['state']).exclude(product_details='NA').order_by().values('product_details').distinct()
            for n in sku_state_data:
                sku_lst.append(n['product_details'])

            if i['state'] not in all_data:
                try:
                    n_state = {}
                    n_state[i['state']]= {"Registered":r,"Verified":v,"Tampered":t,"Discrepant":d,"Valid_qr":v_qr,"Latitude":lat,"Longitude":lon,"sku":sku_lst}
                    all_data.update(n_state)
                    
                except Exception as e:
                    print("Errrrrror11111111",e)
            else:
                all_data[i['state']["Registered"]]+= r
                all_data[i['state']["Verified"]]+= v
                all_data[i['state']["Tampered"]]+= t
                all_data[i['state']["Discrepant"]]+= d
                all_data[i['state']["Valid_qr"]]+= v_qr
        for i in all_data:
            tmp_lst = []
            tmp_lst.append(i)
            tmp_lst.append(all_data[i]['Registered'])
            tmp_lst.append(all_data[i]['Verified'])
            tmp_lst.append(all_data[i]['Tampered'])
            tmp_lst.append(all_data[i]['Discrepant'])
            tmp_lst.append(all_data[i]['Valid_qr'])
            tmp_lst.append(all_data[i]['Latitude'])
            tmp_lst.append(all_data[i]['Longitude'])
            tmp_lst.append(all_data[i]['sku'])
            final_lst.append(tmp_lst)
        all_city_data =[]
        for ll in diff_city:
            tt = Verification.objects.exclude(city="none").exclude(city="Na").order_by().filter(city=ll['city'],status = '3')
            if len(tt)>0:
                for yy in tt:
                    n_city ={}
                    geo_loc=yy.geo_location
                    geo_loc = geo_loc.split("|")
                    n_city= {"status":"Tampered","Latitude":float(geo_loc[0]),"Longitude":float(geo_loc[1])}
                    all_city_data.append(n_city)
            dd = Verification.objects.exclude(city="none").exclude(city="Na").order_by().filter(city=ll['city'],status = '5')
            if len(dd)>0:
                for zz in dd:
                    n_city ={}
                    geo_loc=zz.geo_location
                    geo_loc = geo_loc.split("|")
                    n_city= {"status":"Duplicate","Latitude":float(geo_loc[0]),"Longitude":float(geo_loc[1])}
                    all_city_data.append(n_city)
        for kk in all_city_data:
            tmp_lstt = []
            tmp_lstt.append(kk['Latitude'])
            tmp_lstt.append(kk['Longitude'])
            tmp_lstt.append(kk['status'])
            if (kk['status']=='Tampered'):
                tmp_lstt.append('red')
            else:
                tmp_lstt.append('brown')
            data_lst.append(tmp_lstt)
    except Exception as e:
        print("Errrrrror22222222 main",e)
    return render(request,'admin/gmap_analytics.html',{'data':final_lst,'data_city':data_lst,'country':country_lst,'state':state_lst,'sku':sku_lstt,'city':city_lst,"key":key,"use_gmap":use_gmap,'daily_limit':quota_exp})


@csrf_exempt
def get_country_data(request):
    count_value =map_load_count()
    quota = balance_count()
    from smartdna.models import Registration,Verification
    from django.db.models.functions import ExtractMonth, ExtractYear,TruncMonth
    try:
        final_lst =[['State','Registered','Verified','Tampered','Discrepant','Valid_qr','Latitude','Longitude','Sku']]
        quota_exp = False
        with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
            data = json.load(f)
            count = data["map_count"]+data['bal_count']
        with open(PROJECT_PATH + 'smartDNA/static/json/settings.json','w') as f:
            if data['bal_count']>0 and data['map_count']>2:
                #if data['map_count']>2:
                data['bal_count'] -=1
            dat_dump = json.dumps(data)
            f.write(dat_dump)
            if data["map_count"]>2 and data['bal_count']==0.0:
                quota_exp = True
        if request.method == "POST":
            #final_lst =[['State','Registered','Verified','Tampered','Discrepant','Valid_qr','Latitude','Longitude','Sku']]
            all_data ={}
            lat = ''
            lon = ''
            met = []
            sku_lst =[]
            country = request.POST.getlist('country[]')
            monthh = request.POST.get('monthh',12)
            if country:
                for ct in country:
                    month = Registration.objects.annotate(month=ExtractMonth('scan_time')).filter(country=ct,status='1').values('month')
                    country_state_data1 = Registration.objects.filter(country=ct).exclude(state="none").order_by().values('state').distinct()
                    country_state_data2 = Verification.objects.filter(country=ct).exclude(state="none").order_by().values('state').distinct()
                    country_state_data = []
                    for va in country_state_data1:
                        country_state_data.append(va)
                    for ca in country_state_data2:
                        if ca not in country_state_data:
                            country_state_data.append(ca)

                    for i in country_state_data:
                        today=datetime.today()
                        long_ago = today + timedelta(days=30*int(monthh))
                        r = Registration.objects.filter(state=i['state'],scan_time__lte=long_ago,status='1').count()
                        v = Verification.objects.filter(state=i['state'],status='2',scan_time__lte=long_ago).count()
                        t = Verification.objects.filter(state= i['state'],status = '3',scan_time__lte=long_ago).count()
                        d = Verification.objects.filter(state= i['state'],status = '5',scan_time__lte=long_ago).count()
                        v_qr = Verification.objects.filter(state= i['state'],status = '16',scan_time__lte=long_ago).count()
                        sku_state_data = Verification.objects.filter(state=i['state'],scan_time__lte=long_ago).exclude(product_details='NA').order_by().values('product_details').distinct()
                        for n in sku_state_data:
                            sku_lst.append(n['product_details'])
                        if r >0:
                            try:
                                geo_loc = Registration.objects.order_by("-id").filter(state=i['state'])[0]
                            except:
                                geo_loc = Verification.objects.order_by("-id").filter(state=i['state'])[0]
                            geo_loc = geo_loc.geo_location.split("|")
                            lat = geo_loc[0]
                            lon = geo_loc[1]
                        if i['state'] not in all_data:
                            try:
                                n_state = {}
                                n_state[i['state']]= {"Registered":r,"Verified":v,"Tampered":t,"Discrepant":d,"Valid_qr":v_qr,"Latitude":lat,"Longitude":lon,"Sku":sku_lst}
                                all_data.update(n_state)
                                sku_lst =[]
                            except Exception as e:
                                print("Errrrrror33333",e)
                        else:
                            all_data[i['state']["Registered"]]+= r
                            all_data[i['state']["Verified"]]+= v
                            all_data[i['state']["Tampered"]]+= t
                            all_data[i['state']["Discrepant"]]+= d
                            all_data[i['state']["Valid_qr"]]+= v_qr
                    for i in all_data:
                        tmp_lst = []
                        tmp_lst.append(i)
                        tmp_lst.append(all_data[i]['Registered'])
                        tmp_lst.append(all_data[i]['Verified'])
                        tmp_lst.append(all_data[i]['Tampered'])
                        tmp_lst.append(all_data[i]['Discrepant'])
                        tmp_lst.append(all_data[i]['Valid_qr'])
                        tmp_lst.append(all_data[i]['Latitude'])
                        tmp_lst.append(all_data[i]['Longitude'])
                        tmp_lst.append(all_data[i]['Sku'])
                        final_lst.append(tmp_lst)
    except Exception as e:
        print("Errrrrror2222",e)
    unique_list =[]
    [unique_list.append(x) for x in final_lst if x not in unique_list]
    modified_data = json.dumps(unique_list)
    data = {'modified_data':modified_data,'daily_limit':quota_exp}
    data= json.dumps(data)
    return HttpResponse(data)

@csrf_exempt
def get_sku(request):
    quota_exp = False
    with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
        data = json.load(f)
        count = data["map_count"]+data['bal_count']
    with open(PROJECT_PATH + 'smartDNA/static/json/settings.json','w') as f:
        if data['bal_count']>0 and data['map_count']>2:
            #if data['map_count']>2:
            data['bal_count'] -=1
        dat_dump = json.dumps(data)
        f.write(dat_dump)
        if data["map_count"]>2 and data['bal_count']==0.0:
            quota_exp = True

    count_val =map_load_count()
    quota = balance_count()
    from smartdna.models import Verification,Registration
    sku_lst =[]
    m_pls = 0
    m_mus = 0
    l1_pls =0
    l1_mus = 0
    l2_pls = 0
    l2_mus = 0
    l3_pls = 0
    l3_mus = 0
    l4_pls = 0
    l4_mus = 0
    rm_pls = 0
    rm_mus = 0
    rl1_pls = 0
    rl1_mus = 0
    rl2_pls = 0
    rl2_mus = 0
    rl3_pls = 0
    rl3_mus = 0
    rl4_pls = 0
    rl4_mus = 0
    met_lst_data= [['dispatch_id','count',{'role':'style'},{'role': 'annotation' }]]
    
    try:
        if request.method == "POST":
            states = request.POST['state']
            sku = request.POST['p_det']
            if (states=='NA'):
                sku_data =  Verification.objects.exclude(product_details="NA").filter(product_details=sku).order_by().values('dispatch_id')
            else:
                sku_data =  Verification.objects.exclude(product_details="NA").filter(state=states,product_details=sku).order_by().values('dispatch_id')
            val = {"M+":m_pls,"M-":m_mus,"L1+":l1_pls,"L1-":l1_mus,"L2+":l2_pls,"L2-":l2_mus,"L3+":l3_pls,"L3-":l3_mus,"L4+":l4_pls,"L4-":l4_mus,"RM+":rm_pls,"RM-":rm_mus,"RL1+":rl1_pls,"RL1-":rl1_mus,"RL2+":rl2_pls,"RL2-":rl2_mus,"RL3+":rl3_pls,"RL3-":rl3_mus,"RL4+":rl4_pls,"RL4-":rl4_mus}
            for id in sku_data:
                if id['dispatch_id']=='M+':
                    m_pls+=1
                    val['M+']=m_pls
                elif id['dispatch_id']=='M-':
                    m_mus+=1
                    val['M-']=m_mus
                elif id['dispatch_id']=='L1+':
                    l1_pls+=1
                    val['L1+']=l1_pls
                elif id['dispatch_id']=='L1-':
                    l1_mus+=1
                    val['L1-']=l1_mus
                elif id['dispatch_id']=='L2+':
                    l2_pls+=1
                    val['L2+']=l2_pls
                elif id['dispatch_id']=='L2-':
                    l2_mus+=1
                    val['L2-']=l2_mus
                elif id['dispatch_id']=='L3+':
                    l3_pls+=1
                    val['L3+']=l3_pls
                elif id['dispatch_id']=='L3-':
                    l3_mus+=1
                    val['L3-']=l3_mus
                elif id['dispatch_id']=='L4+':
                    l4_pls+=1
                    val['L4+']=l4_pls
                elif id['dispatch_id']=='L4-':
                    l4_mus+=1
                    val['L4-']=l4_mus
                elif id['dispatch_id']=='RM+':
                    rm_pls+=1
                    val['RM+']=rm_pls
                elif id['dispatch_id']=='RM-':
                    rm_mus+=1
                    val['RM-']=rm_mus
                elif id['dispatch_id']=='RL1+':
                    rl1_pls+=1
                    val['RL1+']=rl1_pls
                elif id['dispatch_id']=='RL1-':
                    rl1_mus+=1
                    val['RL1-']=rl1_mus
                elif id['dispatch_id']=='RL2+':
                    rl2_pls+=1
                    val['RL2+']=rl2_pls
                elif id['dispatch_id']=='RL2-':
                    rl2_mus+=1
                    val['RL2-']=rl2_mus
                elif id['dispatch_id']=='RL3+':
                    rl3_pls+=1
                    val['RL3+']=rl3_pls
                elif id['dispatch_id']=='RL3-':
                    rl3_mus+=1
                    val['RL3-']=rl3_mus
                elif id['dispatch_id']=='RL4+':
                    rl4_pls+=1
                    val['RL4+']=rl4_pls
                elif id['dispatch_id']=='RL4-':
                    rl4_mus+=1
                    val['RL4-']=rl4_mus

            for key in val:
                tp_lst =[]
                tp_lst.append(key)
                tp_lst.append(val[key])
                res =list(val.keys()).index(key)
                if (res%2==0):
                    tp_lst.append('#03a1fc')
                else:
                    tp_lst.append('#f7546d')
                tp_lst.append(key)
                met_lst_data.append(tp_lst)
    except Exception as e:
        print("hooooiii",e)
    mod_dat = json.dumps(met_lst_data)
    data = {'mod_dat':mod_dat,'daily_limit':quota_exp}
    data = json.dumps(data)
    return HttpResponse(data)

@csrf_exempt
def get_action(request):
    from smartdna.models import Verification
    data_lst =[["Latitude","Longitude","Status",'Marker']]
    tampered_lst =[["Latitude","Longitude","Status",'Marker']]
    duplicate_lst =[["Latitude","Longitude","Status",'Marker']]
    try:
        map_load_count()
        balance_count()
        quota_exp = False
        with open(PROJECT_PATH + 'smartDNA/static/json/settings.json') as f:
            data = json.load(f)
            count = data["map_count"]+ data['bal_count']
        with open(PROJECT_PATH + 'smartDNA/static/json/settings.json','w') as f:
            if data['bal_count']>0 and data['map_count']>2:
                #if data['map_count']>2:
                data['bal_count'] -=1
            dat_dump = json.dumps(data)
            f.write(dat_dump)
            if data["map_count"]>2 and data['bal_count']==0.0:
                quota_exp = True

        diff_city = Verification.objects.exclude(city="none").order_by().values('city').distinct()
        if request.method=="POST":
            city = request.POST['city']
            month = request.POST.get('month',12)
            print(city,month)
            all_city_data =[]
            if city:
                today=datetime.today()
                long_ago = today + timedelta(days=30*int(month))
                tt = Verification.objects.exclude(city="none").exclude(city="Na").order_by().filter(city= city,status = '3',scan_time__lte=long_ago)
                if len(tt)>0:
                    for yy in tt:
                        n_city ={}
                        geo_loc=yy.geo_location
                        geo_loc = geo_loc.split("|")
                        n_city= {"Status":"Tampered","Latitude":float(geo_loc[0]),"Longitude":float(geo_loc[1])}  
                        all_city_data.append(n_city)
                dd = Verification.objects.exclude(city="none").exclude(city="Na").order_by().filter(city= city,status = '5',scan_time__lte=long_ago)
                if len(dd)>0:
                    for zz in dd:
                        n_city ={}
                        geo_loc=zz.geo_location
                        geo_loc = geo_loc.split("|")
                        n_city= {"Status":"Duplicate","Latitude":float(geo_loc[0]),"Longitude":float(geo_loc[1])}
                        all_city_data.append(n_city)
            for kk in all_city_data:
                tmp_lstt = []
                tmp_lstt.append(kk['Latitude'])
                tmp_lstt.append(kk['Longitude'])
                tmp_lstt.append(kk['Status'])
                if(kk['Status']=='Tampered'):
                    tmp_lstt.append('red')
                    #tmp_lstt.append('#ff0000')
                    tampered_lst.append(tmp_lstt)
                else:
                    tmp_lstt.append('brown')
                    #tmp_lstt.append('#7300e6')
                    duplicate_lst.append(tmp_lstt)
                data_lst.append(tmp_lstt)
            print(data_lst)
    except Exception as e:
        print("eroror action",e)
    mod_data = json.dumps(data_lst)
    temporary_tampered  =json.dumps(tampered_lst)
    temporary_duplicate = json.dumps(duplicate_lst)
    print(mod_data)
    my_data = {'mod_data':mod_data,'daily_limit':quota_exp,'tamp_data':temporary_tampered,'dup_data':temporary_duplicate}
    mod_data = json.dumps(my_data)
    print(mod_data)
    return HttpResponse(mod_data)

