#!/usr/bin/env python3
"""
Redeploy a renewed Let's Encrypt certificate to Nginx Proxy Manager (NPM)
via its REST API. Intended to be called from a certbot/acme.sh
renewal-hooks/deploy script.

Usage:
    update-cert-npm.py --domain mgmt.kraychete.com --cert-id 5
    update-cert-npm.py --domain mgmt.kraychete.com   # resolves cert ID by domain name

Config (env vars, or edit the defaults below):
    NPM_URL        e.g. https://npm.mgmt.kraychete.com/api
    NPM_EMAIL      NPM login identity
    NPM_PASSWORD   NPM login secret
"""

import argparse
#import configparser
import os
import sys
#from dotenv import load_dotenv
from pathlib import Path

#from . import dotenv
import dotenv

import requests

CONFIG_LOCATIONS = ["/etc", "/usr/local/lib/letsencrypt/etc"]
#config = configparser.ConfigParser()
#deploy = None
config_loaded = False
for location in CONFIG_LOCATIONS:
    config_file_name = os.path.splitext(os.path.basename(__file__))[0] + ".conf"
    config_file = os.path.join(location, config_file_name)
    print(f"Trying config file {config_file}")
    if os.path.isfile(config_file):
        #config.read(config_file)
        #deploy = config['deploy']
        dotenv.loadenv(config_file)
        config_loaded = True

#if not deploy:
if not config_loaded:
    print(f"Config file not found in locations {CONFIG_LOCATIONS}")
    sys.exit(1)

# URL in the form https://<server>:<port>/api
NPM_URL = os.environ.get("NPM_URL")
NPM_EMAIL = os.environ.get("NPM_EMAIL")
NPM_PASSWORD = os.environ.get("NPM_PASSWORD")

TIMEOUT = 15

LETSENCRYPT_DIR = Path("/etc/letsencrypt/live")

def get_token() -> str:
    resp = requests.post(
        f"{NPM_URL}/tokens",
        json={"identity": NPM_EMAIL, "secret": NPM_PASSWORD},
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    token = resp.json().get("token")
    if not token:
        sys.exit("Auth succeeded but no token returned by NPM API")
    return token


def resolve_cert_id(token: str, domain: str) -> int:
    """Find the numeric certificate ID whose domain_names includes `domain`."""
    resp = requests.get(
        f"{NPM_URL}/nginx/certificates",
        headers={"Authorization": f"Bearer {token}"},
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    for cert in resp.json():
        if domain in cert.get("domain_names", []):
            return cert["id"]
    sys.exit(f"No NPM certificate found matching domain: {domain}")


def upload_cert(token: str, name: str, cert_path: Path, cert_key: Path) -> None:
    for f in (cert_path, cert_key):
        if not f.is_file():
            sys.exit(f"Expected file not found: {f}")

    with cert_path.open("rb") as cert, cert_key.open("rb") as key:
        resp = requests.post(
            f"{NPM_URL}/nginx/certificates",
            headers={"Authorization": f"Bearer {token}"},
            json={"provider": "other", "nice_name": name},
            timeout=TIMEOUT,
        )
        resp.raise_for_status()

        cert_id = resp.json().get("id")

        resp = requests.post(
            f"{NPM_URL}/nginx/certificates/{cert_id}/upload",
            headers={"Authorization": f"Bearer {token}"},
            files={
                "certificate": (cert.name, cert, "application/x-pem-file"),
                "certificate_key": (key.name, key, "application/x-pem-file"),
            },
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        j = resp.json()

    #print(f"NPM certificate {cert_id} updated successfully for {name} ({j['domain_names'].join(', ')})")
    print(f"NPM certificate {cert_id} updated successfully for {name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    #parser.add_argument("--domain", required=True, help="Domain name (e.g. mgmt.kraychete.com)")
    #parser.add_argument("--cert-id", type=int, help="NPM certificate ID (skips lookup if given)")
    #parser.add_argument(
    #    "--cert-dir",
    #    type=Path,
    #    help=f"Override cert source dir (default: {LETSENCRYPT_DIR}/<domain>)",
    #)
    parser.add_argument("name")
    parser.add_argument("cert_path")
    parser.add_argument("cert_key")
    args = parser.parse_args()

    if not NPM_PASSWORD:
        sys.exit("NPM_PASSWORD not set (env var or edit script defaults)")

    token = get_token()
    #cert_id = args.cert_id or resolve_cert_id(token, args.domain)
    upload_cert(token, args.name, Path(args.cert_path), Path(args.cert_key))


if __name__ == "__main__":
    main()
