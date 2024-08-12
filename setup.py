import os
import json
import subprocess

def setup():
    os.system('echo "setting up instance....."')
    os.system('sudo apt-get -y update')
    os.system('sudo apt -y upgrade')
    os.system('echo "--------UPDATED SYSTEM SUCCESSFULLY------"')
    os.system('Starting installation of libraries..............')
    try:
        os.system('sudo apt-get -y install python3-pip')
    except:
        os.system('echo "Failed to install python3-pip, INSTALL IT MANUALLY"')
    try:
        os.system('pip3 install virtualenv')
    except:
        os.system('ERROR WHILE INSTALLING virtualenv FOR PYTHON3')
    try:
        os.system('sudo apt-get -y install build-essential libssl-dev libcurl4-gnutls-dev  libexpat1-dev gettext zip unzip')
        os.system('sudo apt-get -y build-dep python-imaging')
        os.system('sudo apt-get -y install libjpeg8 libjpeg62-dev libfreetype6 libfreetype6-dev libmysqlclient-dev')
        os.system('sudo apt-get -y install python-dev')
    except:
        os.system('echo "Failed to install one of the libraries..."')
    try:
        os.system('echo INTALLING APACHE SERVER AND MOD_WSGI FOR PYTHON3')
        os.system('sudo apt -y install apache2')
        os.system('sudo apt-get -y  install libapache2-mod-wsgi-py3')
    except:
        os.system('echo "ERROR OCCURED WHILE INSTALLING APACHE & MOD_WSGI_PY3"')
    try:
        os.system('echo "UNZIPPING VIRTUAL ENVIRONMENT"')
        #os.system('sudo unzip venv.zip -d ../../')
    except:
        os.system('Unzip ERROR check the project directory structure and unzip manually!!!')
    try:
        os.system('echo "Installing Mysql-server..."')
        os.system('sudo apt-get -y install mysql-server')
    except:
        os.system('----------ERROR OCCURED WHILE INSTALLING MYSQL-SERVER--------')
    os.system('echo "Running mysql setup for first time "')
    os.system('sudo mysql_secure_installation')

setup()
