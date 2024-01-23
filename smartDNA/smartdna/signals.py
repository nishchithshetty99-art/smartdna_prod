from django.db.models.signals import post_save
from django.dispatch import receiver
from smartdna.models import Verification, Distinct_City, Distinct_DispatchId


@receiver(post_save, sender=Verification)
def save_customfilterdata(sender, instance, **kwargs):
    print("saving custom filter data")
    citycnt = Distinct_City.objects.filter(city__exact=instance.city).count()
    if citycnt == 0:
        Distinct_City(city=instance.city).save()
    else:
        print(" city already exist in filter")
    dispatchcnt = Distinct_DispatchId.objects.filter(dispatch_id__exact=instance.dispatch_id).count()
    if dispatchcnt == 0:
        Distinct_DispatchId(dispatch_id=instance.dispatch_id).save()
    else:
        print(" disptach id already exist in filter")
