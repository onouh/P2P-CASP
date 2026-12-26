FROM python:3.12-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends iproute2 tcpdump && rm -rf /var/lib/apt/lists/*
RUN python -m pip install --no-cache-dir matplotlib
WORKDIR /app
COPY casp/*.py ./casp/
COPY run_experiments.py server.py client.py analyze.py ./
ENTRYPOINT ["python", "-u", "run_experiments.py", "--mode", "netns", "--out", "/results"]
