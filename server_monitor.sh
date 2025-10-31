#!/bin/bash

# --- 설정 ---
# 1. 모니터링할 컨테이너의 이름 또는 ID
CONTAINER_NAME="vv-dash-server"

# 2. 저장할 로그 파일 이름
LOG_FILE="server_cpu_usage.csv"

# 3. 측정 간격 (초)
INTERVAL=0
# ------------

echo "UnixMillis,CPUPerc" > $LOG_FILE
echo "Monitoring CPU for '$CONTAINER_NAME'. Press [CTRL+C] to stop."

while true
do
    # Unix 타임스탬프(밀리초)로 변경
    TIMESTAMP=$(date +%s%3N) 
    
    STATS=$(docker stats $CONTAINER_NAME --no-stream --format "{{.CPUPerc}}" | tr -d '%')
    
    echo "$TIMESTAMP,$STATS" >> $LOG_FILE
    sleep $INTERVAL
done