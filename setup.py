#!/usr/bin/env python3
"""
Linksmart SmartDNA Portal - automated server setup (Ubuntu 18.04 / Python 3.6 / MySQL 5.7)

Automates everything in README.md:
  1. System update + packages (pip, virtualenv, build libs, Apache + mod_wsgi, MySQL)
  2. Clone repo into <base>/<deployment>/<servername>
  3. Virtualenv (shared, reused if it exists) + requirements
  4. MySQL hardening (replaces interactive mysql_secure_installation), root password,
     tuning in mysqld.cnf, database creation
  5. Apache vhost (.conf), a2ensite, ports.conf Listen, mod_wsgi
  6. settings.py patch (DB name/password, ALLOWED_HOSTS)
  7. collectstatic / makemigrations / migrate
  8. Permissions, admin superuser + demo user, Apache restart

Usage (run as root, e.g. `sudo python3 setup.py ...`):
  sudo python3 setup.py --servername smartdna_prod3 --port 8005 --db-name sampledb
Passwords are asked for interactively unless given via flags/env vars
(MYSQL_ROOT_PASSWORD, ADMIN_PASSWORD, DEMO_PASSWORD).

Safe to re-run: every step checks whether it is already done.
"""
import argparse
import getpass
import glob
import os
import pwd
import re
import shutil
import subprocess
import sys
import urllib.request

REPO_URL_DEFAULT = "https://gitlab.com/kishorvb/smartdna_prod3.git"
MYSQL_CNF = "/etc/mysql/mysql.conf.d/mysqld.cnf"
APACHE_PORTS = "/etc/apache2/ports.conf"

PACKAGES = [
    "python3-pip", "python3-dev", "git",
    "build-essential", "libssl-dev", "libcurl4-gnutls-dev", "libexpat1-dev",
    "gettext", "zip", "unzip", "pkg-config", "zlib1g-dev",
    "libjpeg-dev", "libjpeg8", "libfreetype6", "libfreetype6-dev",
    "libmysqlclient-dev",
    "apache2", "libapache2-mod-wsgi-py3",
    "mysql-server",
]

MYSQL_TUNING = [
    ("key_buffer_size", "32M"),
    ("max_allowed_packet", "32M"),
    ("innodb_file_per_table", None),
    ("innodb_flush_method", "O_DIRECT"),
    ("innodb_log_file_size", "128M"),
    ("innodb_buffer_pool_size", "512M"),
]

VHOST_TEMPLATE = """<VirtualHost *:{port}>
        WSGIScriptAlias / {project}/smartDNA/smartdna.wsgi
        Alias /static {project}/smartDNA/static

        ErrorLog ${{APACHE_LOG_DIR}}/{name}_error.log
        #Possible values include: debug, info, notice, warn, error, crit, alert, emerg.
        LogLevel error
        CustomLog ${{APACHE_LOG_DIR}}/{name}_access.log combined

        <Directory {project}/smartDNA>
                <Files smartdna.wsgi>
                        Require all granted
                </Files>
        </Directory>

        <Directory {project}/smartDNA/static>
                Require all granted
        </Directory>

        # Use wsgi in daemon mode
        WSGIDaemonProcess {name} processes=1 threads=15 display-name=%{{GROUP}} python-path={project}/smartDNA:{site_packages}
        WSGIProcessGroup {name}

</VirtualHost>
"""


# ----------------------------------------------------------------- helpers
def log(msg):
    print("\n==> " + msg, flush=True)


def die(msg):
    print("\nERROR: " + msg, file=sys.stderr)
    sys.exit(1)


def run(cmd, user=None, env=None, check=True, cwd=None, capture=False, shell=False):
    """subprocess wrapper that actually fails on non-zero exit (unlike os.system)."""
    if user and user != "root":
        cmd = ["sudo", "-u", user, "-H"] + (cmd if isinstance(cmd, list) else [cmd])
    full_env = dict(os.environ, DEBIAN_FRONTEND="noninteractive")
    if env:
        full_env.update(env)
    res = subprocess.run(
        cmd, env=full_env, cwd=cwd, shell=shell,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.STDOUT if capture else None,
        universal_newlines=True,
    )
    if check and res.returncode != 0:
        out = res.stdout if capture else ""
        die("Command failed (%s): %s\n%s" % (res.returncode, cmd, out))
    return res


def sql_quote(value):
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def ask_password(label, env_name, supplied):
    if supplied:
        return supplied
    if os.environ.get(env_name):
        return os.environ[env_name]
    if not sys.stdin.isatty():
        die("%s required: pass the flag or set %s" % (label, env_name))
    while True:
        p1 = getpass.getpass("%s: " % label)
        if p1 and p1 == getpass.getpass("Confirm %s: " % label):
            return p1
        print("Empty or mismatching, try again.")


def detect_public_host():
    """EC2 public DNS (IMDSv2 first, then v1). Returns None if not on EC2."""
    try:
        req = urllib.request.Request(
            "http://169.254.169.254/latest/api/token", method="PUT",
            headers={"X-aws-ec2-metadata-token-ttl-seconds": "60"})
        token = urllib.request.urlopen(req, timeout=2).read().decode()
        hdr = {"X-aws-ec2-metadata-token": token}
    except Exception:
        hdr = {}
    try:
        req = urllib.request.Request(
            "http://169.254.169.254/latest/meta-data/public-hostname", headers=hdr)
        host = urllib.request.urlopen(req, timeout=2).read().decode().strip()
        return host or None
    except Exception:
        return None


# ------------------------------------------------------------------- steps
def step_system(args):
    log("Updating system and installing packages")
    run(["apt-get", "-y", "update"])
    if not args.skip_upgrade:
        run(["apt-get", "-y", "upgrade"])
    run(["apt-get", "-y", "install"] + PACKAGES)
    run(["pip3", "install", "virtualenv"])
    ver = sys.version_info
    if (ver.major, ver.minor) != (3, 6):
        print("WARNING: README targets Python 3.6.x, found %d.%d.%d" % ver[:3])


def step_repo(args):
    log("Cloning repository")
    os.makedirs(args.deploy_dir, exist_ok=True)
    shutil.chown(args.deploy_dir, args.user, args.user)
    if os.path.isdir(args.project):
        print("Already present: %s (skipping clone)" % args.project)
        return
    tmp = os.path.join(args.deploy_dir, "_clone_tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    run(["git", "clone", "--branch", args.branch, args.repo, tmp], user=args.user)
    os.rename(tmp, args.project)  # replaces `mv linksmartdemo/ servername/`


def step_venv(args):
    log("Preparing virtualenv at %s" % args.venv)
    if not os.path.isfile(os.path.join(args.venv, "bin", "activate")):
        run(["virtualenv", "-p", "python3", args.venv], user=args.user)
    pip = os.path.join(args.venv, "bin", "pip")
    for req in (os.path.join(args.project, "requirements.txt"),
                os.path.join(args.project, "smartDNA", "requirements.txt")):
        if os.path.isfile(req):
            run([pip, "install", "-r", req], user=args.user)
            break
    else:
        print("No requirements.txt found - install Python deps manually if needed.")


def mysql(args, sql, check=True):
    """Run SQL as root. Tries unix-socket auth first (fresh install), then password."""
    res = run(["mysql", "-uroot", "-e", sql], check=False, capture=True)
    if res.returncode != 0:
        res = run(["mysql", "-uroot", "-e", sql], check=False, capture=True,
                  env={"MYSQL_PWD": args.mysql_root_password})
    if check and res.returncode != 0:
        die("MySQL statement failed: %s\n%s" % (sql, res.stdout))
    return res


def step_mysql(args):
    log("Configuring MySQL")
    run(["systemctl", "enable", "--now", "mysql"])

    # VALIDATE PASSWORD plugin, STRONG policy (README answers: Y / 2)
    plugin_ok = False
    if args.validate_password:
        mysql(args, "INSTALL PLUGIN validate_password SONAME 'validate_password.so';", check=False)
        r = mysql(args, "SET GLOBAL validate_password_policy=STRONG;", check=False)
        plugin_ok = r.returncode == 0
        if not plugin_ok:
            print("WARNING: validate_password plugin unavailable; skipping.")

    # Root password (README: ALTER USER ... mysql_native_password) + secure_installation steps
    mysql(args, "ALTER USER 'root'@'localhost' IDENTIFIED WITH mysql_native_password BY %s;"
          % sql_quote(args.mysql_root_password))
    stmts = [
        "DELETE FROM mysql.user WHERE User='';",                       # remove anonymous users
        "DROP DATABASE IF EXISTS test;",                                # remove test db
        "DELETE FROM mysql.db WHERE Db='test' OR Db='test\\\\_%';",
    ]
    if args.disallow_remote_root:                                       # README answers N by default
        stmts.append("DELETE FROM mysql.user WHERE User='root' "
                     "AND Host NOT IN ('localhost','127.0.0.1','::1');")
    stmts.append("FLUSH PRIVILEGES;")
    for s in stmts:
        mysql(args, s)

    # Tuning in mysqld.cnf under [mysqld]
    with open(MYSQL_CNF) as fh:
        text = fh.read()
    lines = []
    for key, val in MYSQL_TUNING:
        if not re.search(r"^\s*%s\b" % re.escape(key), text, re.M):
            lines.append(key if val is None else "%s = %s" % (key, val))
    if plugin_ok and not re.search(r"^\s*validate_password_policy\b", text, re.M):
        lines.append("validate_password_policy = STRONG")
    if lines:
        shutil.copy(MYSQL_CNF, MYSQL_CNF + ".bak")
        text = re.sub(r"^\[mysqld\]\s*$", "[mysqld]\n" + "\n".join(lines),
                      text, count=1, flags=re.M)
        with open(MYSQL_CNF, "w") as fh:
            fh.write(text)
        run(["systemctl", "restart", "mysql"])

    # Database
    mysql(args, "CREATE DATABASE IF NOT EXISTS `%s` CHARACTER SET utf8 COLLATE utf8_general_ci;"
          % args.db_name.replace("`", ""))


def step_apache(args):
    log("Configuring Apache")
    run(["a2enmod", "wsgi"], check=False)
    sp = glob.glob(os.path.join(args.venv, "lib", "python3*", "site-packages"))
    site_packages = sp[0] if sp else os.path.join(args.venv, "lib/python3.6/site-packages")
    conf_path = "/etc/apache2/sites-available/%s.conf" % args.servername
    with open(conf_path, "w") as fh:
        fh.write(VHOST_TEMPLATE.format(port=args.port, project=args.project,
                                       name=args.servername, site_packages=site_packages))
    # NameVirtualHost is deprecated/ignored in Apache 2.4, only Listen is needed.
    with open(APACHE_PORTS) as fh:
        ports = fh.read()
    if not re.search(r"^\s*Listen\s+%s\s*$" % args.port, ports, re.M):
        with open(APACHE_PORTS, "a") as fh:
            fh.write("\nListen %s\n" % args.port)
    run(["a2ensite", "%s.conf" % args.servername])


def step_settings(args):
    log("Patching settings.py")
    path = os.path.join(args.project, "smartDNA", "settings.py")
    if not os.path.isfile(path):
        die("settings.py not found at %s" % path)
    with open(path) as fh:
        text = fh.read()
    shutil.copy(path, path + ".bak")

    def set_db_key(txt, key, value):
        pat = r"(['\"]%s['\"]\s*:\s*)(['\"]).*?\2" % key
        if not re.search(pat, txt):
            print("WARNING: could not find DATABASES %s in settings.py - set it manually" % key)
            return txt
        return re.sub(pat, lambda m: "%s%s%s%s" % (m.group(1), "'", value.replace("\\", "\\\\").replace("'", "\\'"), "'"),
                      txt, count=1)

    text = set_db_key(text, "NAME", args.db_name)
    text = set_db_key(text, "PASSWORD", args.mysql_root_password)

    host = args.allowed_host or detect_public_host()
    if host:
        m = re.search(r"ALLOWED_HOSTS\s*=\s*\[(.*?)\]", text, re.S)
        if m and host not in m.group(1):
            inner = m.group(1).rstrip()
            sep = "," if inner and not inner.endswith(",") else ""
            text = text[:m.start(1)] + inner + sep + " '%s'" % host + text[m.end(1):]
        elif not m:
            print("WARNING: ALLOWED_HOSTS not found - add '%s' manually" % host)
    else:
        print("WARNING: no public host detected; pass --allowed-host to add to ALLOWED_HOSTS")
    with open(path, "w") as fh:
        fh.write(text)
    shutil.chown(path, args.user, args.user)


def manage(args, *cmd, **kw):
    py = os.path.join(args.venv, "bin", "python")
    return run([py, "manage.py"] + list(cmd), user=args.user,
               cwd=os.path.join(args.project, "smartDNA"), **kw)


def step_django(args):
    log("collectstatic / makemigrations / migrate")
    for d in ("static", "static/json", "media"):
        os.makedirs(os.path.join(args.project, "smartDNA", d), exist_ok=True)
    manage(args, "collectstatic", "--noinput")
    manage(args, "makemigrations")
    manage(args, "migrate")


def step_permissions(args):
    log("Setting permissions")
    if args.chmod_777:  # exactly what the README does (insecure)
        for sub in ("", "smartDNA/static", "smartDNA/static/json", "smartDNA/media"):
            run(["chmod", "-R", "777", os.path.join(args.project, sub)])
    else:
        # Apache (www-data) needs write access to static/media only; code stays owner-writable.
        run(["chown", "-R", "%s:www-data" % args.user, args.project])
        run(["chmod", "-R", "u=rwX,g=rX,o=", args.project])
        for sub in ("smartDNA/static", "smartDNA/media"):
            p = os.path.join(args.project, sub)
            run(["chmod", "-R", "ug=rwX,o=rX", p])
        run(["chmod", "o+x", os.path.dirname(args.project), os.path.expanduser("~" + args.user)],
            check=False)
        run(["chmod", "-R", "o+rX", os.path.join(args.project, "smartDNA", "static")])


USER_SCRIPT = """
from django.contrib.auth import get_user_model
U = get_user_model()
name, pw, admin = {name!r}, {pw!r}, {admin!r}
u, created = U.objects.get_or_create(**{{U.USERNAME_FIELD: name}})
u.set_password(pw)
if admin:
    u.is_active = u.is_staff = u.is_superuser = True
u.save()
print(('created ' if created else 'updated ') + name)
"""


def step_users(args):
    log("Creating admin and demo users")
    for name, pw, admin in ((args.admin_user, args.admin_password, True),
                            (args.demo_user, args.demo_password, False)):
        manage(args, "shell", "-c", USER_SCRIPT.format(name=name, pw=pw, admin=admin))


def step_restart(args):
    log("Restarting Apache")
    run(["apache2ctl", "configtest"])
    run(["service", "apache2", "restart"])


# -------------------------------------------------------------------- main
def parse_args():
    p = argparse.ArgumentParser(description="Automated SmartDNA portal setup")
    p.add_argument("--servername", required=True, help="Project/server folder name (also WSGI process name)")
    p.add_argument("--port", type=int, required=True, help="Apache port for this vhost")
    p.add_argument("--db-name", required=True, help="MySQL database name")
    p.add_argument("--user", default=os.environ.get("SUDO_USER") or "ubuntu", help="Linux owner (default: ubuntu)")
    p.add_argument("--deployment-name", default="smartdna", help="Parent folder under home (default: smartdna)")
    p.add_argument("--repo", default=REPO_URL_DEFAULT)
    p.add_argument("--branch", default="master")
    p.add_argument("--venv", help="Virtualenv path (default: /home/<user>/VENV)")
    p.add_argument("--allowed-host", help="Host/DNS for ALLOWED_HOSTS (default: EC2 public DNS)")
    p.add_argument("--mysql-root-password")
    p.add_argument("--admin-user", default="admin")
    p.add_argument("--admin-password")
    p.add_argument("--demo-user", default="demo_operator")
    p.add_argument("--demo-password")
    p.add_argument("--no-validate-password", dest="validate_password", action="store_false")
    p.add_argument("--disallow-remote-root", action="store_true",
                   help="README answers N (keeps remote root); this flag removes it (safer)")
    p.add_argument("--chmod-777", action="store_true", help="Use README's insecure chmod 777")
    p.add_argument("--skip-upgrade", action="store_true", help="Skip `apt upgrade`")
    p.add_argument("--skip-system", action="store_true", help="Skip apt packages (existing instance)")
    p.add_argument("--skip-mysql", action="store_true", help="Skip MySQL install/hardening, only create DB")
    return p.parse_args()


def main():
    if os.geteuid() != 0:
        die("Run as root: sudo python3 setup.py ...")
    args = parse_args()
    try:
        home = pwd.getpwnam(args.user).pw_dir
    except KeyError:
        die("Linux user %r does not exist" % args.user)
    args.deploy_dir = os.path.join(home, args.deployment_name)
    args.project = os.path.join(args.deploy_dir, args.servername)
    args.venv = args.venv or os.path.join(home, "VENV")

    args.mysql_root_password = ask_password("MySQL root password", "MYSQL_ROOT_PASSWORD",
                                            args.mysql_root_password)
    args.admin_password = ask_password("Django admin password", "ADMIN_PASSWORD", args.admin_password)
    args.demo_password = ask_password("Demo user password", "DEMO_PASSWORD", args.demo_password)

    if not args.skip_system:
        step_system(args)
    step_repo(args)
    step_venv(args)
    if args.skip_mysql:
        mysql(args, "CREATE DATABASE IF NOT EXISTS `%s`;" % args.db_name.replace("`", ""))
    else:
        step_mysql(args)
    step_apache(args)
    step_settings(args)
    step_django(args)
    step_permissions(args)
    step_users(args)
    step_restart(args)

    log("DONE")
    print("""Remaining manual step (needs the app's models, see README 'Creating Users Configuration'):
  In /admin (port %s) add for each of admin and %s:
    - Deployments:   User Type (Auditor / Operator), Deployment Name = %s,
                     Deployment path = %s, User Role = M
    - Configurations: Dep name, Deployment Name = %s, Deployment type = Track-Trace,
                     Email Host / User / Password
""" % (args.port, args.demo_user, args.servername, args.deployment_name, args.servername))


if __name__ == "__main__":
    main()
