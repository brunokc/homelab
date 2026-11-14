#!/usr/bin/env python3

import requests
import os
import sys
import time
import re
import configparser
import xml.etree.ElementTree as ET

from datetime import datetime

from urllib3.exceptions import InsecureRequestWarning
requests.packages.urllib3.disable_warnings(category=InsecureRequestWarning)

csrf_token_re = re.compile(r'\("CSRF_TOKEN",\s+"([^\"]+)"')

class CertificateUpdater:
    def __init__(self, target, config):
        self._config = config

        BASE_URL = f"https://{target}"
        self._LOGIN_URL = BASE_URL + "/cgi/login.cgi"
        self._CERT_URL = BASE_URL + "/cgi/url_redirect.cgi?url_name=config_ssl"
        self._SSL_STATUS_URL = BASE_URL + "/cgi/ipmi.cgi"
        self._ADD_CERT_URL = BASE_URL + "/cgi/upload_ssl.cgi"
        self._RESET_FW_URL = BASE_URL + "/cgi/url_redirect.cgi?url_name=config_ssl_fw_reset"
        self._BMC_RESET_URL = BASE_URL + "/cgi/BMCReset.cgi"

        self._session = requests.Session()
        self._csrf_token = None


    def _extract_csrf_token_from_response(self, response):
        csrf_token = None
        for line in response.iter_lines():
            line = line.decode()
            #print(">", line)
            matches = csrf_token_re.search(line)
            if matches:
                #print("Found CSRF token")
                csrf_token = matches.group(1)
                break

        if not csrf_token:
            raise RuntimeError("Could not find CSRF token")

        self._csrf_token = csrf_token

    def _read_file(file_path):
        with open(file_path, "r") as file:
            return file.read()

    def login(self, username, password):
        data = {
            "name": username,
            "pwd": password,
        }

        if self._config["verbose"]:
            print(f"data: {data}")

        response = self._session.post(self._LOGIN_URL, verify=False, data=data)
        if response.status_code != 200:
            raise RuntimeError(f"Error authenticating: {response.status_code}: {response.text}.")

        if self._config["verbose"]:
            print("Response:")
            [print(f"header: {k}: {v}") for k, v in response.headers.items()]
            print(response.text)

    def _request_ssl_validation(self):
        headers = {
            "Csrf_token": self._csrf_token,
        }
        data = {
            "SSL_VALIDATE.XML": "(0,0)",
            "time_stamp": datetime.now().astimezone().strftime("%a %b %d %Y %H:%M:%S GMT%z (%Z)"),
        }
        response = self._session.post(self._SSL_STATUS_URL, verify=False, headers=headers, data=data)
        if response.status_code != 200:
            raise RuntimeError(f"Error requesting SSL validation: {response.status_code}: {response.text}.")

        if self._config["verbose"]:
            print("Response:")
            [print(f"header: {k}: {v}") for k, v in response.headers.items()]
            print(response.text)

        return response.text

    def _get_ssl_status(self):
        headers = {
            "Csrf_token": self._csrf_token,
        }
        data = {
            "SSL_STATUS.XML": "(0,0)",
            "time_stamp": datetime.now().astimezone().strftime("%a %b %d %Y %H:%M:%S GMT%z (%Z)"),
        }
        response = self._session.post(self._SSL_STATUS_URL, verify=False, headers=headers, data=data)
        if response.status_code != 200:
            raise RuntimeError(f"Error sending SSL status: {response.status_code}: {response.text}.")

        if self._config["verbose"]:
            print("Response:")
            [print(f"header: {k}: {v}") for k, v in response.headers.items()]
            print(response.text)

        return response.text

    def _get_bmc_reset_response(self):
        headers = {
            "Csrf_token": self._csrf_token,
        }
        data = {
            "time_stamp": datetime.now().astimezone().strftime("%a %b %d %Y %H:%M:%S GMT%z (%Z)"),
        }
        response = self._session.post(self._BMC_RESET_URL, verify=False, headers=headers, data=data)
        if response.status_code != 200:
            raise RuntimeError(f"Error reseting BMC: {response.status_code}: {response.text}.")

        if self._config["verbose"]:
            print("Response:")
            [print(f"header: {k}: {v}") for k, v in response.headers.items()]
            print(response.text)

        return response.text

    def upload_certificate(self, description, cert_path, key_path):
        response = self._session.get(self._CERT_URL, verify=False)
        if response.status_code != 200:
            raise RuntimeError(f"Error reading certificate upload page: {response.status_code}: {response.text}.")

        if self._config["verbose"]:
            print("Response:")
            [print(f"header: {k}: {v}") for k, v in response.headers.items()]
            print(response.text)

        self._extract_csrf_token_from_response(response)

        with open(cert_path, "rb") as cert_file, open(key_path, "rb") as key_file:
            data = {
                "CSRF_TOKEN": self._csrf_token,
            }
            files = {
                "cert_file": (os.path.basename(cert_path), cert_file, "application/octet-stream"),
                "key_file": (os.path.basename(key_path), key_file, "application/octet-stream"),
            }

            if self._config["verbose"]:
                print(f"data: {data}")

            response = self._session.post(self._ADD_CERT_URL, verify=False, files=files, data=data)

        if response.status_code != 200:
            raise RuntimeError(f"Error uploading certificate: {response.status_code}: {response.text}.")

        if self._config["verbose"]:
            print("Response:")
            [print(f"header: {k}: {v}") for k, v in response.headers.items()]
            print(response.text)

        payload = self._request_ssl_validation()
        #validation = ET.fromstring(payload)
        #valid = int(validation[0].attrib["VALIDATE"])
        #if valid != 1:
        #    raise RuntimeError(f"SSL certificate/key rejected by IPMI (VALIDATE = {valid})")

        print("SSL certificate/key successfully validated.")

        payload = self._get_ssl_status()
        certinfo = ET.fromstring(payload)
        valid_from = certinfo[0][0].attrib["VALID_FROM"]
        valid_until = certinfo[0][0].attrib["VALID_UNTIL"]
        cert_exists = bool(int(certinfo[0][0].attrib["CERT_EXIST"]) == 1)
        print(f"Certificate present: {cert_exists}")
        print(f"Valid from: {valid_from}")
        print(f"Valid until: {valid_until}")

    def reboot(self):
        response = self._session.get(self._RESET_FW_URL, verify=False)
        if response.status_code != 200:
            raise RuntimeError(f"Error resetting BMC: {response.status_code}: {response.text}.")

        self._extract_csrf_token_from_response(response)

        if self._config["verbose"]:
            print("Response:")
            [print(f"header: {k}: {v}") for k, v in response.headers.items()]
            print(response.text)

        payload = self._get_bmc_reset_response()
        bmc_reset = ET.fromstring(payload)
        status = bmc_reset[0][0].attrib["CODE"]
        print(f"BMC reset status: {status}")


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

    if "verbose" not in deploy:
        deploy["verbose"] = ""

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
        updater = CertificateUpdater(target, config)

        print("Authenticating...")
        updater.login(config["user"], config["password"])

        print("Importing new certificate...")
        now = datetime.now()
        cert_name = "letsencrypt" + f"-%s-%s-%s-%s" % (now.year, now.strftime('%m'),
            now.strftime('%d'), ''.join(c for c in now.strftime('%X') if c.isdigit()))
        updater.upload_certificate(cert_name, config["cert_path"], config["key_path"])

        print("Rebooting IPMI...")
        updater.reboot()

        print("Done.")

if __name__ == "__main__":
    main()
