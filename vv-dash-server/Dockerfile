FROM golang:1.25.1-alpine AS builder

# Possible Traffic Shaping check
RUN apk add --no-cache curl iperf3

WORKDIR /app

ENTRYPOINT ["go", "run", "/app/dash_server.go"]