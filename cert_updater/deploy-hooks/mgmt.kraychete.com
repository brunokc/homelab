#!/bin/bash
#
set -x

if [ -z "$RENEWED_LINEAGE" ]; then
    echo "Var RENEWED_LINEAGE is empty. Please set it before running this script."
    exit 1
fi

cert_path=${RENEWED_LINEAGE}/fullchain.pem
key_path=${RENEWED_LINEAGE}/privkey.pem

##/usr/local/lib/letsencrypt/bin/update-cert-opnsense.py $cert_path $key_path
##/usr/local/lib/letsencrypt/bin/update-cert-portainer.py $cert_path $key_path
#/usr/local/lib/letsencrypt/bin/update-cert-supermicro-ipmi.py $cert_path $key_path
#/usr/local/lib/letsencrypt/bin/update-cert-trunas.py $cert_path $key_path
#/usr/local/lib/letsencrypt/bin/update-certs-pve.sh $cert_path $key_path

SCRIPTS="update-cert-supermicro-ipmi.py update-cert-truenas.py update-certs-proxmox.sh update-cert-npm.py"
for script in $SCRIPTS; do
    /usr/local/lib/letsencrypt/bin/$script $cert_path $key_path
done
