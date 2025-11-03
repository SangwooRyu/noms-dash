#!/bin/bash

CONTAINER_NAME="vv-dash-server"
LOG_FILE="server_cpu_usage.csv"
INTERVAL=0

echo "UnixMillis,CPUPerc" > $LOG_FILE
echo "Monitoring CPU for '$CONTAINER_NAME'. Press [CTRL+C] to stop."

while true
do
    # Unix timestamp(milli)
    TIMESTAMP=$(date +%s%3N) 
    
    STATS=$(docker stats $CONTAINER_NAME --no-stream --format "{{.CPUPerc}}" | tr -d '%')
    
    echo "$TIMESTAMP,$STATS" >> $LOG_FILE
    sleep $INTERVAL
done