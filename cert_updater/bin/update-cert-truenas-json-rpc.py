#!/usr/bin/env python3

import asyncio
import configparser
import os
import sys

from datetime import datetime

from truenas import TrueNasApi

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


async def main():
    async with TrueNasApi(deploy['target']) as api:
        print("Logging in...")
        await api.login(deploy["api_key"])

        print("Importing new certificate...")
        now = datetime.now()
        cert_name = "letsencrypt" + f"-%s-%s-%s-%s" % (now.year, now.strftime('%m'), 
            now.strftime('%d'), ''.join(c for c in now.strftime('%X') if c.isdigit()))

        cert = await api.upload_certificate(cert_name, deploy["cert_path"], deploy["key_path"])
        print(f"Certificate imported with id {cert['id']}")

        print(f"Setting new certificate (id {cert['id']}) as the default...")
        await api.set_default_certificate(cert["id"])

        print("Restarting UI...")
        await api.restart_ui()

#
# Main
#

if __name__ == "__main__":
    asyncio.run(main())
