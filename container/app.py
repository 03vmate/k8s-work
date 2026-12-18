import os
import signal
import socket
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import requests
from flask import Flask, request

VERSION = "2.0"
HOSTNAME = socket.gethostname()

app = Flask(__name__)


def stop(_, _1):
    sys.exit(0)

signal.signal(signal.SIGTERM, stop)


@app.get("/api/message")
def message():
    return {"message": "Hello from Python! Version 2", "application": "Kubernetes homework"}


@app.get("/api/info")
def info():
    return {"hostname": HOSTNAME, "version": VERSION}


@app.get("/api/compute")
def compute():
    seconds = float(request.args.get("seconds", 5))
    seconds = min(seconds, 15)

    start = time.time()
    count = 0
    while time.time() - start < seconds:
        count += 1

    return {
        "hostname": HOSTNAME,
        "execution_time": round(time.time() - start, 2),
        "calculation": "counting",
        "result": count,
    }


@app.get("/health")
def health():
    return "OK"


def send_request(url, duration):
    try:
        response = requests.get(url, params={"seconds": duration})
        print(response.json(), flush=True)
    except Exception as e:
        print("ERROR:", e, flush=True)


def load_generator():
    url = os.environ["BACKEND_URL"] + "/api/compute"
    interval = float(os.environ["REQUEST_INTERVAL"])
    duration = float(os.environ["COMPUTE_DURATION"])
    concurrency = int(os.environ["CONCURRENT_REQUESTS"])

    pool = ThreadPoolExecutor(concurrency)
    while True:
        futures = []
        for i in range(concurrency):
            futures.append(pool.submit(send_request, url, duration))
        for future in futures:
            future.result()
        time.sleep(interval)


if __name__ == "__main__":
    if os.environ.get("APP_MODE") == "load-generator":
        load_generator()
    else:
        app.run(host="0.0.0.0", port=5000)