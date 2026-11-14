#!/usr/bin/env python3

import requests
import os
import sys
import time
import re
import configparser

from datetime import datetime

from urllib3.exceptions import InsecureRequestWarning
requests.packages.urllib3.disable_warnings(category=InsecureRequestWarning)

CONFIG_LOCATIONS = ["/etc", "/usr/local/lib/letsencrypt/etc"]
config = configparser.ConfigParser()
deploy = None
for location in CONFIG_LOCATIONS:
    config_file_name = os.path.splitext(os.path.basename(__file__))[0] + ".conf"
    config_file = os.path.join(location, config_file_name)
    print(f"Trying config file {config_file}")
    if os.path.isfile(config_file):
        config.read(config_file)
        deploy = config['deploy']

if not deploy:
    print(f"Config file not found in locations {CONFIG_LOCATIONS}")
    sys.exit(1)

if deploy["verbose"]:
    import logging

    # These two lines enable debugging at httplib level (requests->urllib3->http.client)
    # You will see the REQUEST, including HEADERS and DATA, and RESPONSE with HEADERS but without DATA.
    # The only thing missing will be the response.body which is not logged.
    import http.client as http_client
    http_client.HTTPConnection.debuglevel = 1

    # You must initialize logging, otherwise you'll not see debug output.
    logging.basicConfig()
    logging.getLogger().setLevel(logging.DEBUG)
    requests_log = logging.getLogger("requests.packages.urllib3")
    requests_log.setLevel(logging.DEBUG)
    requests_log.propagate = True

BASE_URL = f"https://{deploy['target']}/"
CERT_URL = BASE_URL + "system_certmanager.php"
ADD_CERT_URL = CERT_URL + "?act=new"
WEB_GUI_CERT_URL = BASE_URL + "system_advanced_admin.php"

csrf_token_re = re.compile(r'\("X-CSRFToken",\s+"([^\"]+)"')
token_re = re.compile(r'<input type="hidden" name="([^\"]+)" value="([^\"]+)"')
cert_ref_re = re.compile(r'<option value="([0-9a-fA-F]+)"\s+>([^<]+?)</option>')
cert_ref_options_re = re.compile(r'<select name="ssl-certref"[^>]+?>(.+?)</select>', re.DOTALL)

def read_file(file_path):
    with open(file_path, "r") as file:
        return file.read()

def get_tokens_from_response(response):
    token_name = None
    token_value = None
    csrf_token = None
    for line in response.iter_lines():
        line = line.decode()
        #print(">", line)
        matches = csrf_token_re.search(line)
        if matches:
            #print("Found CSRF token")
            csrf_token = matches.group(1)
        matches = token_re.search(line)
        if matches:
            #print("Found token")
            token_name = matches.group(1)
            token_value = matches.group(2)

        if token_name and token_value and csrf_token:
            break

    if not token_name or not token_value or not csrf_token:
        raise RuntimeError("Could not find tokens")

    return {
        "CSRFToken": csrf_token,
        "tokenName": token_name,
        "tokenValue": token_value,
    }

def get_tokens(session, url):
    # Prepare for authentication by loading the login form page
    response = session.get(url, verify=False)
    if response.status_code != 200:
        raise RuntimeError(f"Error loading form page:  {response.status_code}: {response.text}.")
    return  get_tokens_from_response(response)

def login(session, username, password):
    # Prepare for authentication by loading the login form page
    tokens = get_tokens(session, CERT_URL)

    # Issue login and save session information
    headers = {
        "X-CSRFToken": tokens["CSRFToken"],
    }
    data = {
        "login": 1,
        tokens["tokenName"]: tokens["tokenValue"],
        "usernamefld": username,
        "passwordfld": password,
    }
    print(f"headers: {headers}")
    print(f"data: {data}")
    response = session.post(CERT_URL, verify=False, headers=headers, data=data)
    if response.status_code != 200:
        raise RuntimeError(f"Error authenticating: {response.status_code}: {response.text}.")

def upload_certificate(session, description, cert_path, key_path):
    tokens = get_tokens(session, ADD_CERT_URL)

    cert_data = read_file(cert_path)
    key_data = read_file(key_path)

    headers = {
        "X-CSRFToken": tokens["CSRFToken"],
    }
    data = {
        tokens["tokenName"]: tokens["tokenValue"],
        "act": "new",
        "certmethod": "import",
        "save": "Save",
        "descr": description,
        "cert": cert_data,
        "key": key_data,
    }
    print(f"headers: {headers}")
    print(f"data: {data}")
    response = session.post(ADD_CERT_URL, verify=False, headers=headers, data=data)
    if response.status_code != 200:
        raise RuntimeError(f"Error uploading certificate: {response.status_code}: {response.text}.")

def get_all_certificate_refs(session):
    response = session.get(WEB_GUI_CERT_URL)
    certs = { }
    options_match = cert_ref_options_re.search(response.text)
    if options_match:
        options = options_match.group(1)
        #print("options:", options)
        matches = cert_ref_re.findall(options)
        for ref, name in matches:
            name = name.strip()
            #print(f"Found cert {name} ({ref})")
            certs[name] = ref
    return certs

def find_certificate(session, cert_name):
    certs = get_all_certificate_refs(session)
    for name, ref in certs.items():
        if name == cert_name:
            return ref
    return None

def set_web_gui_certificate(session, cert_ref):
    tokens = get_tokens(session, WEB_GUI_CERT_URL)

    headers = {
        "X-CSRFToken": tokens["CSRFToken"],
    }
    data = {
        tokens["tokenName"]: tokens["tokenValue"],
        "webguiproto": "https",
        "ssl-certref": cert_ref,
        "Submit": "Save",
    }
    print(f"headers: {headers}")
    print(f"data: {data}")
    response = session.post(WEB_GUI_CERT_URL, verify=False, headers=headers, data=data)
    if response.status_code != 200:
        raise RuntimeError(f"Error setting web gui certificate: {response.status_code}: {response.text}.")

#
# Main
#
session = requests.Session()

print("Authenticating...")
login(session, deploy["user"], deploy["password"])

print("Importing new certificate...")
now = datetime.now()
cert_name = "letsencrypt" + f"-%s-%s-%s-%s" % (now.year, now.strftime('%m'),
    now.strftime('%d'), ''.join(c for c in now.strftime('%X') if c.isdigit()))
upload_certificate(session, cert_name, deploy["cert_path"], deploy["key_path"])

print(f"Checking for new certificate...")
cert_ref = find_certificate(session, cert_name)
if not cert_ref:
    print("Cound't find newly imported certificate in certificate list.")
    sys.exit(1)

print("Setting new certificate as the default...")
set_web_gui_certificate(session, cert_ref)
