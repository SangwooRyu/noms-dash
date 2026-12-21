# Adaptive DASH-based Volumetric Video Streaming

A DASH-based point cloud video streaming system with adaptive bitrate and dynamic segment duration control.

## Data Preparation

See [preprocess/README.md](preprocess/README.md).

## How to Run

### Server

Set the dataset path in `docker-compose.server.yml`.

```bash
docker compose -f docker-compose.server.yml up -d
```

### Client and Network Emulator

Configure the client in `vv-dash-client/config.py`
and select the network trace in `docker-compose.yml`.

```bash
sudo modprobe ifb numifbs=1
docker compose up
```

### Server Resource Monitoring (Optional)

```bash
bash server_monitor.sh
```
