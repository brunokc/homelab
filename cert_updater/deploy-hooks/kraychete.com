#!/bin/bash
#
SYSTEMCTL=/usr/bin/systemctl
SERVICES_TO_RESTART="postfix dovecot nginx"

#
# Deploy hook for Certbot that gets run whenever certs are renewed successfully
# 
echo [$0] restarting cert-dependent services: $SERVICES_TO_RESTART
$SYSTEMCTL restart $SERVICES_TO_RESTART
