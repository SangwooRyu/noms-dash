#!/bin/bash


if [ -z "$1" ]; then
    echo "[Network Emulator] Error: Trace file not provided via command!"
    sleep infinity
    exit 1
fi
TRACE_FILE="$1"
REAL_IFACE="eth0"
IFACE_TO_SHAPE="ifb0"
PIPE_PATH="/signals/start_pipe"

if [ ! -p "$PIPE_PATH" ]; then
    mkfifo "$PIPE_PATH"
fi

echo "[Network Emulator] Waiting ${IFACE} to be activated..."
while ! ip link show "$REAL_IFACE" > /dev/null 2>&1; do
    sleep 0.1
done

ip link add "$IFACE_TO_SHAPE" type ifb
ip link set "$IFACE_TO_SHAPE" up

tc qdisc add dev "$REAL_IFACE" handle ffff: ingress 2>/dev/null
tc filter add dev "$REAL_IFACE" parent ffff: protocol all u32 match u32 0 0 \
  action mirred egress redirect dev "$IFACE_TO_SHAPE"

if [ ! -f "$TRACE_FILE" ]; then
    echo "[Network Emulator] Error: no trace file ${TRACE_FILE}"
    echo "[Network Emulator] Waiting to maintain network stack.."
    sleep infinity
    exit 1
fi

tc qdisc add dev "$IFACE_TO_SHAPE" root handle 1: htb default 10
tc class add dev "$IFACE_TO_SHAPE" parent 1: classid 1:1 htb rate 1000mbit

echo "[Network Emulator] Waiting start signal.."
read -r signal_data < "$PIPE_PATH"
echo "[Network Emulator] Start!"

START_TIME=$(date +%s.%N)
IS_FIRST_RULE=true

sort -n -t, -k1 "$TRACE_FILE" | while IFS=, read -r scheduled_time rate || [[ -n "$line" ]]; do
    if [[ -z "$scheduled_time" || "$scheduled_time" == \#* ]]; then
        continue
    fi

    CURRENT_TIME=$(date +%s.%N)

    WAIT_TIME=$(gawk -v sched="$scheduled_time" -v current="$CURRENT_TIME" -v start="$START_TIME" \
                'BEGIN { print sched - (current - start) }')

    IS_WAIT_NEEDED=$(gawk -v wait="$WAIT_TIME" 'BEGIN { print (wait > 0) }')

    if [ "$IS_WAIT_NEEDED" -eq 1 ]; then
        echo "[Network Emulator] -> T=${scheduled_time}s. Waiting ${WAIT_TIME}s"
        sleep "$WAIT_TIME"
    else
        echo "[Network Emulator] -> T=${scheduled_time}s. (Run now)"
    fi

    if [[ "$rate" == "unlimited" || "$rate" == "none" ]]; then
        echo "[Network Emulator] -> [tc] ${IFACE_TO_SHAPE} unlimit bandwidth"
        tc qdisc del dev "$REAL_IFACE" ingress 2>/dev/null
        tc qdisc del dev "$IFACE_TO_SHAPE" root 2>/dev/null
        ip link del "$IFACE_TO_SHAPE" 2>/dev/null
        IS_FIRST_RULE=true
    else
        echo "[Network Emulator] -> [tc] Set ${IFACE_TO_SHAPE} bandwidth to ${rate} Mbps"
        if $IS_FIRST_RULE; then
            tc class add dev "$IFACE_TO_SHAPE" parent 1: classid 1:10 htb rate "$rate" ceil 1000mbit burst 128k
            IS_FIRST_RULE=false
        else
            tc class change dev "$IFACE_TO_SHAPE" parent 1: classid 1:10 htb rate "$rate" ceil 1000mbit burst 128k
        fi
    fi
done

rm "$PIPE_PATH"
echo "[Network Emulator] Trace finished. Waiting until client finish to maintain network stack."
sleep infinity