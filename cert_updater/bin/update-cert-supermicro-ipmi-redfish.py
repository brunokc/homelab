#!/usr/bin/env python3

import requests
import json
import os
import sys
import time
import re
import configparser

from datetime import datetime

from urllib3.exceptions import InsecureRequestWarning
requests.packages.urllib3.disable_warnings(category=InsecureRequestWarning)

AUTH_TOKEN_NAME = "X-Auth-Token"


class CertificateUpdater:
    def __init__(self, target):
        self._base_api_url = f"https://{target}/redfish/v1"
        self._licenses_api_url = self._base_api_url + "/LicenseService/Licenses"
        self._login_api_url = self._base_api_url + "/SessionService/Sessions"
        self._cert_api_url = self._base_api_url + "/UpdateService/SSLCert"
        self._add_cert_api_url = self._cert_api_url + "/Actions/SSLCert.Upload"
        self._session = requests.Session()

    def _read_file(self, file_path):
        with open(file_path, "r") as file:
            return file.read()

    def login(self, username, password):
        headers = {
            "Content-Type": "application/json",
        }
        data = {
            "UserName": username,
            "Password": password,
        }
        response = self._session.post(self._login_api_url, verify=False, headers=headers, json=data)
        if response.status_code not in (200, 201):
            raise RuntimeError(f"Error authenticating: {response.status_code}: {response.text}.")

        if AUTH_TOKEN_NAME not in response.headers:
            raise RuntimeError(f"Error authenticating: unable to find {AUTH_TOKEN_NAME} in the response.")

        print(f"Auth token: {response.headers[AUTH_TOKEN_NAME]}")
        print(f"Location: {response.headers['Location']}")
        self._session.headers.update({
            AUTH_TOKEN_NAME: response.headers[AUTH_TOKEN_NAME]
        })
        self._session.custom_data = {
            "Location": response.headers["Location"]
        }

    #def upload_certificate(session, description, cert_path, key_path):
    def upload_certificate(self, cert_path, key_path):
        cert_data = self._read_file(cert_path)
        key_data = self._read_file(key_path)

        data = {
            "cert_file": cert_data,
            "key_file": key_data,
        }
        print(f"data: {data}")
        response = self._session.post(self._add_cert_api_url, verify=False, data=data)
        if response.status_code != 200:
            raise RuntimeError(f"Error uploading certificate: {response.status_code}: {response.text}.")

    def get_licenses(self):
        response = self._session.get(self._licenses_api_url, verify=False)
        if response.status_code != 200:
            raise RuntimeError(f"Error retrieving licenses: {response.status_code}: {response.text}.")

        print(response.text)

    def get_certificate(self):
        response = self._session.get(self._cert_api_url, verify=False)
        if response.status_code != 200:
            raise RuntimeError(f"Error retrieving certificate: {response.status_code}: {response.text}.")

        print(response.text)

    def find_certificate(self, cert_name):
        certs = self.get_all_certificate_refs(session)
        for name, ref in certs.items():
            if name == cert_name:
                return ref
        return None

    def set_web_gui_certificate(self, cert_ref):
        tokens = self.get_tokens(self._session, self._web_gui_cert_url)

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
        response = self._session.post(self._web_gui_cert_url, verify=False, headers=headers, data=data)
        if response.status_code != 200:
            raise RuntimeError(f"Error setting web gui certificate: {response.status_code}: {response.text}.")


def read_config():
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

    return deploy


#
# Main
#
def main():
    config = read_config()
    for target in config["targets"].split():
        print(f"Updating IPMI on {target}...")
        updater = CertificateUpdater(target)

        print("Authenticating...")
        updater.login(config["user"], config["password"])

        print("Current certificate:")
        updater.get_certificate()
        sys.exit(0)

        print("Importing new certificate...")
        #now = datetime.now()
        #cert_name = "letsencrypt" + f"-%s-%s-%s-%s" % (now.year, now.strftime('%m'),
        #    now.strftime('%d'), ''.join(c for c in now.strftime('%X') if c.isdigit()))
        #upload_certificate(cert_name, config["cert_path"], config["key_path"])
        updater.upload_certificate(config["cert_path"], config["key_path"])

if __name__ == "__main__":
    main()
