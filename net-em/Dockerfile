# dash/netem-sidecar/Dockerfile

FROM alpine:latest

RUN apk add --no-cache iproute2 bash gawk

WORKDIR /app
COPY run_trace.sh .
RUN chmod +x run_trace.sh

ENTRYPOINT ["./run_trace.sh"]