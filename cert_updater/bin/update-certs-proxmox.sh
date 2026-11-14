#!/bin/bash
#
set -x

TOKEN_PATH=/usr/local/lib/letsencrypt/etc

cert_path=$1
key_path=$2

function update_cert() {
    server=$1
    node=$2
    cert_path=$3
    key_path=$4
    auth_token=$5

    curl --silent --insecure -X POST \
        -H "Authorization: $auth_token" \
        https://${server}/api2/json/nodes/${node}/certificates/custom \
        -d "restart=1" -d "force=1" \
        --data-urlencode certificates@${cert_path} \
        --data-urlencode key@${key_path} | jq
}

echo Updating cert for PVE01...
token=$(cat $TOKEN_PATH/pve01.certupdater.token)
auth_token="PVEAPIToken=root@pam!CertUpdate=$token"
#update_cert 10.1.20.50:8006 pvemain $cert_path $key_path $auth_token
update_cert pve01.mgmt.kraychete.com:8006 pve01 $cert_path $key_path $auth_token

echo Updating cert for PVE02...
token=$(cat $TOKEN_PATH/pve02.certupdater.token)
auth_token="PVEAPIToken=root@pam!CertUpdate=$token"
update_cert pve02.mgmt.kraychete.com:8006 pve02 $cert_path $key_path $auth_token

echo Updating cert for PVE03...
token=$(cat $TOKEN_PATH/pve03.certupdater.token)
auth_token="PVEAPIToken=root@pam!CertUpdate=$token"
update_cert pve03.mgmt.kraychete.com:8006 pve03 $cert_path $key_path $auth_token

# Skip updating PVEMini since it is now part of the cluster
#echo Updating cert for PVEMini...
#token=$(cat $TOKEN_PATH/pvemini.certupdater.token)
#auth_token="PVEAPIToken=root@pam!CertUpdate=$token"
#update_cert 10.1.20.51:8006 pvemini $cert_path $key_path $auth_token

echo Updating cert for PBS...
token=$(cat $TOKEN_PATH/pbs.certupdater.token)
auth_token="PBSAPIToken=root@pam!CertUpdate:$token"
#update_cert 10.1.20.100:8007 pbs $cert_path $key_path $auth_token
update_cert pbs.mgmt.kraychete.com:8007 pbs $cert_path $key_path $auth_token
