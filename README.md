# **Linksmart SmartDNA Portal Setup**

Software verions :
- Ubuntu : 18.04
- Python : 3.6.9
- mysql : Ver 14.14 Distrib 5.7.35

## New Instance setup
- Check python verion - (`python3 --version` **required python3.6.9)<br/>

### Change default python 
1. Get root user privileges. On terminal type - `sudo su` ## not required
2. Write down the root user password.
3. Execute this command to switch to python 3.6. `update-alternatives --install /usr/bin/python python /usr/bin/python3 1`
4. Check python version - `python --version`

- create a directory "mkdir deployment_name"
- go to the directory "cd deployment_name"
- Clone the repository
`git clone --branch master https://gitlab.com/kishorvb/smartdna_prod3.git`

- Change the cloned repo's name `mv linksmartdemo/ servername/` to required name

### Installing required libraries and packages
- cd to the changed repository name and run `sudo python3 setup.py` this will install all the neccessary packages if any error occurs it will notify you.

### Setting up mysql for first
- VALIDATE PASSWORD PLUGIN can be used to test passwords<br />
and improve security. It checks the strength of password<br />
and allows the users to set only those passwords which are<br />
secure enough. Would you like to setup VALIDATE PASSWORD plugin?<br />
Press y|Y for Yes, any other key for No: `Y`<br />
- Please enter 0 = LOW, 1 = MEDIUM and 2 = STRONG: `press 2`<br />
- Enter a password and press y when prompted <br />
- Remove anonymous users? (Press y|Y for Yes, any other key for No) : `Y` <br />
- Disallow root login remotely? (Press y|Y for Yes, any other key for No) : `N` <br />
- Remove test database and access to it? (Press y|Y for Yes, any other key for No) : `Y` <br />
- Reload privilege tables now? (Press y|Y for Yes, any other key for No) : `Y` <br />

### Changing root password for mysql
1. `sudo mysql`
2. `ALTER USER 'root'@'localhost' IDENTIFIED WITH mysql_native_password BY 'Linksmartdna@3';`
3. `FLUSH PRIVILEGES;`
4. `exit`

### mysql optmizations
Add below mentioned lines in file /etc/mysql/mysql.conf.d/mysqld.cnf under [mysqld] tag: <br />
[mysqld] <br />
`key_buffer_size    = 32M`<br />
`max_allowed_packet = 32M`<br />
.<br />
.<br />
.<br />
`innodb_file_per_table`<br />
`innodb_flush_method=O_DIRECT`<br />
`innodb_log_file_size=128M`<br />
`innodb_buffer_pool_size=512M`<br />

- Log in to mysql and create a database. Ex: `create database sampledb;`

### Setting up apache server - creating a .conf file and adding the virtual host to the ports.conf file.
- Go to directory `cd /etc/apache2/sites-available/` & Create a file `vi sample.conf` 
- Copy and paste the sample conf file given in the ReadMe.MD
```
<VirtualHost *:8005>
        WSGIScriptAlias / /home/ubuntu/smartdnaP3/smartdna_prod3/smartDNA/smartdna.wsgi
        Alias /static /home/ubuntu/smartdnaP3/smartdna_prod3/smartDNA/static

        ErrorLog ${APACHE_LOG_DIR}/error.log
        #Possible values include: debug, info, notice, warn, error, crit, alert, emerg.
        LogLevel error
        CustomLog ${APACHE_LOG_DIR}/access.log combined


        <Directory /home/ubuntu/smartdnaP3/smartdna_prod3/smartDNA>
                <Files smartdna.wsgi>
                        Require all granted
                </Files>
        </Directory>

        <Directory /home/ubuntu/smartdnaP3/smartdna_prod3/smartDNA/static>
                Require all granted
        </Directory>

        # Use wsgi in daemon mode
        WSGIDaemonProcess smartdna_prod3 processes=1 threads=15 display-name=%{GROUP} python-path=/home/ubuntu/smartdnaP3/smartdna_prod3/smartDNA:/home/ubuntu/VENV/lib/python3.6/site-packages
        WSGIProcessGroup smartdna_prod3

</VirtualHost>

```
- Change the name of the path to your servername you created (Ex: /home/ubuntu/smartdna/server/smartDNA/) 
- Also change the servername in the WSGI Process (`WSGIDaemonProcess testserver`) then save and quit.
- Enable the Virtualhost `sudo a2ensite sample.conf`
- Open ports.conf file and add your port number to listen to the portnumber<br />
`NameVirtualHost *:8001 `<br />
`Listen 8001`
- Activate virtualenv , go to `cd /home/ubuntu/` then source `VENV/bin/activate` to activate virtualenv
- Go to project directory `cd smartdna/servername/` 

### Giving permisions and creating migrations
- Move into the serverfolder and in 'smartDNA/' directory and open `vi settings.py`
- Change the password and the databasename in the DATABASES object 
- Also add the ec2 instance Public ipv4 DNS in ALLOWED_HOSTS inside quatations save and quit
- Run 
`python3 manage.py collectstatic` type yes when prompted
`python3 manage.py makemigrations` <br />
`python3 manage.py migrate`<br /> 
- cd to the Project directory containing the server folder   
- `sudo chmod -R 777 servername/`
- `sudo chmod -R 777 smartDNA/static/`
- `sudo chmod -R 777 smartDNA/static/json/`
- `sudo chmod -R 777 smartDNA/media/`
- Again move into the server folder and to smartDNA directory then do the following (Virtual Environment should be enabled!)
- Creating superuser - `python3 manage.py createsuperuser` (you wll get an error ignore it)
- Run django server - `python3 manage.py runserver` , then hit crtl + C
- Restart Apache - `sudo service apache2 restart`

## Existing Instance with python3.6.9 and libraries installed 
- Clone the git repository
- Change the cloned repo's name `mv linksmartdemo/ servername/`
- Activate the same virutalenv which was present for other python3 servers first `cd /home/ubuntu/`then `source VENV/bin/activate`
- Create a new database in mysql (Ex: create database sampledb;)

### Set up apache server
- Create a new conf file and copy the contents of the conf file from the repo and change the port number and the servername. (Ex: /home/ubuntu/ smartdna/server/smartDNA/)
```
<VirtualHost *:8005>
        WSGIScriptAlias / /home/ubuntu/smartdnaP3/smartdna_prod3/smartDNA/smartdna.wsgi
        Alias /static /home/ubuntu/smartdnaP3/smartdna_prod3/smartDNA/static

        ErrorLog ${APACHE_LOG_DIR}/error.log
        #Possible values include: debug, info, notice, warn, error, crit, alert, emerg.
        LogLevel error
        CustomLog ${APACHE_LOG_DIR}/access.log combined


        <Directory /home/ubuntu/smartdnaP3/smartdna_prod3/smartDNA>
                <Files smartdna.wsgi>
                        Require all granted
                </Files>
        </Directory>

        <Directory /home/ubuntu/smartdnaP3/smartdna_prod3/smartDNA/static>
                Require all granted
        </Directory>

        # Use wsgi in daemon mode
        WSGIDaemonProcess smartdna_prod3 processes=1 threads=15 display-name=%{GROUP} python-path=/home/ubuntu/smartdnaP3/smartdna_prod3/smartDNA:/home/ubuntu/VENV/lib/python3.6/site-packages
        WSGIProcessGroup smartdna_prod3

</VirtualHost>

```

- Enable the Virtualhost (sudo a2ensite sample.conf)
- In ports.conf add the portnumber for the conf file<br /> 
`NameVirtualHost *: 8001 `<br />
`Listen 8001`

### Giving permisions and creating migrations
- Move into the serverfolder and in 'smartDNA/' directory and open `vi settings.py`
- Change the password and the databasename in the DATABASES object 
- Also add the ec2 instance Public ipv4 DNS in ALLOWED_HOSTS inside quatations save and quit
- Run 
`python3 manage.py collectstatic` type yes when prompted
`python3 manage.py makemigrations` <br />
`python3 manage.py migrate`<br /> 
- cd to the Project directory containing the server folder   
- `sudo chmod - R 777 servername/`
- `sudo chmod -R 777 smartDNA/static/`
- `sudo chmod -R 777 smartDNA/static/json/`
- `sudo chmod -R 777 smartDNA/media/`
- Again move into the server folder and to smartDNA directory then do the following (Virtual Environment should be enabled!)
- Creating superuser - `python3 manage.py createsuperuser` (you wll get an error ignore it)
- Run django server - `python3 manage.py runserver` , then hit crtl + C
- Restart Apache - `sudo service apache2 restart`
 

## Creating Users Configuration
### Admin User
1. Go To Core Application and select admin.
2. In the premissions select Active, Staff status, Superuser status also give choose all user Permissions and save.
3. Next select Deployments, click on admin and add the following values - User Type : Auditor, Deployment Name : servername, Deployment path : smartdna, User Role : M and click on save.
4. Next select Configurations, click on Add Configuration and add the following values - Dep name : Admin's profile, Deployment Name : servername, Deployment type : Track-Trace,Email Host:"VALUE" ,Email User:"VALUE",password:"VALUE" and click on save.

### Demo User
1. Go To Core Application and select add Custom User. User name should be demo_operator and password should be opt10ten.
2. No permisions required here so click save.
3. Next select Deployments, click on demo_operator and add the following values - User Type : Operator, Deployment Name : servername, Deployment path : smartdna, User Role : M and click on save.
4. Next select Configurations, click on Add Configuration and add the following values - Dep name : demo_operator's profile, Deployment Name : servername, Deployment type : Track-Trace,Email Host:"VALUE" ,Email User:"VALUE",password:"VALUE" and click on save.








