#!/usr/bin/env bash

set -x

channel=$1
title=$2
message=$3
priority=${4:-3}

curl -d "{\"topic\":\"$channel\",\"title\":\"$title\",\"message\":\"$message\",\"priority\":$priority}" https://ntfy.sh/
