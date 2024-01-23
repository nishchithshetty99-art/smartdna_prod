import os
import json
from django.core.checks import Error, register


def check_media_settings(file):
    errors = []
    missing_attributes = ""
    with open(file) as f:
        data = json.load(f)
        if 'dep_name' not in data:
            missing_attributes = missing_attributes + "dep_name,"
        if 'dep_type' not in data:
            missing_attributes = missing_attributes + "dep_type,"
        if 'email_password' not in data:
            missing_attributes = missing_attributes + "email_password,"
        if 'email_username' not in data:
            missing_attributes = missing_attributes + "email_username,"
        if 'email_host' not in data:
            missing_attributes = missing_attributes + "email_host,"
        if 'email_port' not in data:
            missing_attributes = missing_attributes + "email_port,"
        if 'pre_registration_angle' not in data:
            missing_attributes = missing_attributes + "pre_registration_angle,"
        if 'pre_registration_type' not in data:
            missing_attributes = missing_attributes + "pre_registration_type,"
    if missing_attributes:
        errors.append(
            Error(
                file,
                hint='Missing attributes:' + missing_attributes,
                obj=data,
                id='myapp.E001',
            )
        )
    return errors


def check_static_settings(file):
    errors = []
    missing_attributes = ""
    with open(file) as f:
        data = json.load(f)
        if 'registration_lock' not in data:
            missing_attributes = missing_attributes + "registration_lock,"
        if 'anomaly' not in data:
            missing_attributes = missing_attributes + "anomaly,"
        if 'map_api' not in data:
            missing_attributes = missing_attributes + "map_api,"
    if missing_attributes:
        errors.append(
            Error(
                file,
                hint='Missing attributes:' + missing_attributes,
                obj=data,
                id='myapp.E001',
            )
        )
    return errors


def check_config_files():
    errors = []
    PROJECT_PATH = os.path.dirname(os.path.realpath(__file__)).split("smartDNA")[0]
    files = [
        PROJECT_PATH + 'smartDNA/static/json/settings.json',
        PROJECT_PATH + 'smartDNA/media/settings.json',
    ]

    for f in files:
        if not os.path.isfile(f):
            errors.append(
                Error(
                    f,
                    hint='Missing config/settings file',
                    obj={},
                    id='myapp.E001',
                )
            )
        elif not os.access(f, os.W_OK) or not os.access(f, os.R_OK):
            errors.append(
                Error(
                    f,
                    hint='Check if file is readable and writable by django',
                    obj={},
                    id='myapp.E002',
                )
            )

    if not len(errors):
        errors.extend(check_static_settings(files[0]))
        errors.extend(check_media_settings(files[1]))
    return errors
    

@register()
def smartdna_check(app_configs, **kwargs):
    errors = []
    errors += check_config_files()
    return errors
