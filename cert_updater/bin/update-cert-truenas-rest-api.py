#!/usr/bin/env python3

import configparser
import requests
import json
import os
import sys
import time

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

BASE_API_URL = f"http://{deploy['target']}/api/v2.0"
CERT_API_URL = BASE_API_URL + "/certificate/"
GENERAL_API_URL = BASE_API_URL + "/system/general/"
RESTART_UI_API_URL = BASE_API_URL + "/system/general/ui_restart"

def read_file(file_path):
    with open(file_path, "r") as file:
        return file.read()


def upload_certificate(session, cert_path, key_path):
    session.headers.update({
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"Bearer {deploy['api_key']}"
    })

    cert_data = read_file(cert_path)
    key_data = read_file(key_path)

    now = datetime.now()
    cert_name = "letsencrypt" + f"-%s-%s-%s-%s" % (now.year, now.strftime('%m'), 
        now.strftime('%d'), ''.join(c for c in now.strftime('%X') if c.isdigit()))

    payload = {
        "create_type": "CERTIFICATE_CREATE_IMPORTED",
        "name": cert_name,
        "certificate": cert_data,
        "privatekey": key_data
    }

    response = session.post(CERT_API_URL, verify=False, data=json.dumps(payload))
    if response.status_code != 200:
        raise RuntimeError(f"Error importing certificate: {response.text}.")
    return cert_name


def get_all_certificates(session):
    payload = { "limit": 0 }
    response = session.get(CERT_API_URL, verify=False, params=payload)
    if response.status_code != 200:
        raise RuntimeError(f"Error retrieving certificate list: {response.text}.")
    return response.json()

def find_certificate(session, cert_name):
    cert_list = get_all_certificates(session)
    for cert in cert_list:
        if cert["name"] == cert_name:
            return cert
    return None

def set_default_certificate(session, cert_id):
    payload = { "ui_certificate": cert_id }
    response = session.put(GENERAL_API_URL, verify=False, data=json.dumps(payload))
    if response.status_code != 200:
        raise RuntimeError(f"Error setting certificate {cert_id} active: {response.text}.")

def restart_ui(session):
    response = session.post(RESTART_UI_API_URL, verify=False)
    if response.status_code != 200:
        raise RuntimeError("Error restarting UI: {response.text}.")


#
# Main
#
session = requests.Session()

print("Importing new certificate...")
cert_name = upload_certificate(session, deploy["cert_path"], deploy["key_path"])

attempt = 1
cert_data = None
for attempt in range(1, 6):
    print(f"Checking for new certificate (attempt #{attempt})...")
    time.sleep(1)
    cert_data = find_certificate(session, cert_name)
    if cert_data:
        break

if not cert_data:
    print("Cound't find newly imported certificate in certificate list.")
    sys.exit(1)

print("Setting new certificate as the default...")
set_default_certificate(session, cert_data["id"])

print("Restarting UI...")
restart_ui(session)
