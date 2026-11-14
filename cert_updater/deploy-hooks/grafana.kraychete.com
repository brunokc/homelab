#!/bin/bash

LETSENCRYPT_CERT_DIR=/etc/letsencrypt/live/grafana.kraychete.com
GRAFANA_SSL_DIR=/etc/grafana/ssl

echo Copying new cert to Grafana dir...
cp $LETSENCRYPT_CERT_DIR/fullchain.pem $GRAFANA_SSL_DIR/grafana.crt
cp $LETSENCRYPT_CERT_DIR/privkey.pem $GRAFANA_SSL_DIR/grafana.key

echo Restarting Grafana...
docker restart grafana
