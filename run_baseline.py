#!/usr/bin/env python3
"""
Phase 1 'Baseline local' test: starts 1 server + 4 clients on localhost (no impairment),
waits for them to finish and prints each client's result.

    python3 run_baseline.py            (Linux, macOS or Windows)

Logs for the run are written to logs/baseline_<timestamp>/ :
    console.log, server_packets.csv, client<N>_packets.csv, metrics_*.csv, *.pcap
"""
import csv
import datetime
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PORT, SEED, CLIENTS = 9000, 42, 4


def main():
    out = os.path.join(HERE, "logs", "baseline_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
    os.makedirs(out)
    console = open(os.path.join(out, "console.log"), "w")
    py = [sys.executable, "-u"]
    procs = [subprocess.Popen(py + [os.path.join(HERE, "server.py"), "--bind", "127.0.0.1",
                                    "--port", str(PORT), "--seed", str(SEED), "--expect", str(CLIENTS),
                                    "--out", out, "--pcap", "--max-time", "30"],
                              stdout=console, stderr=subprocess.STDOUT)]
    time.sleep(0.4)
    for cid in range(1, CLIENTS + 1):
        procs.append(subprocess.Popen(py + [os.path.join(HERE, "client.py"), "--id", str(cid),
                                            "--server", "127.0.0.1:%d" % PORT, "--bind", "127.0.0.1",
                                            "--seed", str(SEED), "--out", out, "--pcap", "--max-time", "30"],
                                      stdout=console, stderr=subprocess.STDOUT))
    for p in procs:
        try:
            p.wait(timeout=40)
        except subprocess.TimeoutExpired:
            p.kill()
    console.close()

    ok = True
    for cid in range(1, CLIENTS + 1):
        with open(os.path.join(out, "metrics_client%d.csv" % cid), newline="") as f:
            m = next(csv.DictReader(f))
        done = m["completed"] == "1" and m["validated"] == "1"
        ok = ok and done and float(m["completion_time_ms"]) < 5000
        print("client %d: %s  completion_time_ms=%s  p2p_transfer_ratio=%s  duplicate_chunk_count=%s"
              % (cid, "complete+validated" if done else "NOT complete", m["completion_time_ms"],
                 m["p2p_transfer_ratio"], m["duplicate_chunk_count"]))
    with open(os.path.join(out, "metrics_server.csv"), newline="") as f:
        s = next(csv.DictReader(f))
    ok = ok and float(s["max_1s_window_kbps"]) <= 50
    print("server: peak %s kbps in any 1 s window (limit 50), %s chunks sent" % (s["max_1s_window_kbps"], s["chunks_sent"]))
    print("BASELINE %s   logs: %s" % ("PASS" if ok else "FAIL", out))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
