FROM nvidia/opengl:1.2-glvnd-devel-ubuntu22.04

ENV NVIDIA_DRIVER_CAPABILITIES=graphics,compute,utility
ENV NVIDIA_VISIBLE_DEVICES=all

# Install python and others (iperf3 for possible traffic shaping)
RUN apt update \
    && apt install -y \
    libgomp1 \
    python3.10-venv \
    python3.10-dev \
    python3-pip \
    netcat-openbsd \
    iperf3 \
    && rm -rf /var/lib/apt/lists/*

# Install Open3D from the PyPI repositories
RUN python3.10 -m pip install --no-cache-dir --upgrade pip && \
    python3.10 -m pip install --no-cache-dir --upgrade open3d==0.19.0 && \
    python3.10 -m pip install --no-cache-dir --upgrade aiohttp && \
    python3.10 -m pip install --no-cache-dir --upgrade DracoPy

# Configure Mesa EGL for headless rendering
ENV EGL_PLATFORM=surfaceless
WORKDIR /app/
ENTRYPOINT ["python3.10", "/app/run_client.py"]