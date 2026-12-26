P2P-CASP - CSE361 Project 1 (Decentralized Cartographer)
============================================================================

Current materials in documentation/
  Mini-RFC.pdf          Wire reference, superseding the Phase 1 draft in the root
  Technical-Report.pdf  Results for the 20-run Linux netem batch
  Demo.pdf              Nine presentation slides
  Demo.mp4              Silent 2 min 6 s packet walkthrough, local only

No public video link or original WSL2 measurements are included.

What this is
------------
Implementation of the P2P Content-Addressable Chunk Streaming Protocol over UDP.
1 tracker/seeder (server.py) + peers (client.py) assemble a 64 x 64 map split into
256 chunks. Python 3.8+, standard library only. Runs on Linux, macOS and Windows.

Files
-----
casp/protocol.py   16-byte header, message types, payload encoders/decoders
casp/mapgen.py     deterministic map generator, chunk tags, map store
casp/net.py        UDP endpoint with packet log (CSV) and pcap writer
server.py          tracker + 50 kbps rate-limited seeder + MAP_COMPLETE validation
client.py          peer: heartbeats, bitmaps, peer selection, chunk pull, assembly
run_baseline.sh    automated 'Baseline local' test (calls run_baseline.py)
tests/             unit tests for the wire format
sample_logs_baseline/   logs of one baseline run

Run all experiments and analysis
--------------------------------
From the project folder, run one command with Python 3.8 or newer.

  macOS                          python3 run_experiments.py
  Windows (PowerShell or cmd)    py -3 run_experiments.py

On Windows, use python run_experiments.py if Python 3 is on PATH without py.
The runner starts the server and four clients on localhost, runs baseline,
5% loss, asymmetric delay and churn five times each, then generates tables
and charts in results/<batch>/analysis/. The terminal prints the exact path.
If Matplotlib is missing, the first run needs internet access to install it
in .venv-analysis/ using Python's venv and pip. Later runs reuse that folder.

Append --reps 1 for a quick run of all four scenarios or --no-analyze for
raw data only without installing plotting dependencies.

Run Linux experiments with Docker Desktop
-----------------------------------------
Install Docker Desktop with Linux containers and Python 3.8+ on the host.
From the project folder, run one command.

  macOS                         python3 run_experiments.py --mode docker
  Windows (PowerShell or cmd)   py -3 run_experiments.py --mode docker

The runner tries to start Docker Desktop if the engine is offline. If your
Docker CLI lacks the desktop command, start the app before running. The first
build needs internet access. Docker caches the Linux image and dependencies,
including Matplotlib. No host plotting packages or separate WSL shell needed.

The temporary container runs as root with NET_ADMIN and SYS_ADMIN to create
network namespaces, a bridge and veth links. It has no external network during
the experiments. Only the output directory is mounted read-write. Use a local
Docker engine with a Linux kernel supporting sch_netem and namespace mounts.
The runner uses tc/netem and tcpdump and exits on setup errors.

Container paths under /results correspond to results/ on the host (or --out).
Each batch uses the netns label. Open results/<batch>/analysis/ for tables
and plots. Docker removes the container after the run and keeps the image.
Append --reps 1 for a quick test or --scenarios loss5 for just packet loss.

Run the automated baseline test
-------------------------------
  ./run_baseline.sh            (Linux / macOS)
  python run_baseline.py       (Windows)

Starts 1 server + 4 clients on localhost, prints each client's completion time and
PASS/FAIL (all 4 complete in < 5 s, server <= 50 kbps). Logs go to logs/baseline_<time>/.

Run by hand (5 terminals)
-------------------------
  python3 server.py --port 9000 --seed 42 --expect 4 --out logs/demo
  python3 client.py --id 1 --server 127.0.0.1:9000 --out logs/demo
  python3 client.py --id 2 --server 127.0.0.1:9000 --out logs/demo
  python3 client.py --id 3 --server 127.0.0.1:9000 --out logs/demo
  python3 client.py --id 4 --server 127.0.0.1:9000 --out logs/demo

Unit tests:  python3 -m unittest discover -s tests

INIT and DATA exchange (what the prototype demonstrates)
--------------------------------------------------------
INIT : client -> server REGISTER ; server -> client PEER_LIST ; MANIFEST (from server or a peer)
DATA : client -> peer/server CHUNK_REQ ; peer/server -> client CHUNK_DATA
Also : PEER_HEARTBEAT / HEARTBEAT_ACK (RTT), CHUNK_BITMAP (availability),
       MAP_COMPLETE / COMPLETE_ACK (validation), SESSION_END

Header (16 bytes, struct format "!HBBIIHH")
-------------------------------------------
offset  bytes  field
0       2      Protocol_ID     0xCA5B
2       1      Version         1
3       1      Message_Type    1..12
4       4      Sequence_Num    per-sender counter
8       4      Peer_ID         0 = server
12      2      Payload_Length  bytes after the header
14      2      Checksum        low 16 bits of CRC-32 over header (checksum zeroed) + payload

Logs
----
<node>_packets.csv  one row per packet sent/received: unix_time, t_ms, dir, remote ip/port,
                    msg_type, seq, peer_id, payload_len, datagram_len, info
metrics_client<N>.csv / metrics_server.csv   per-node results
*.pcap              open in Wireshark (written by the program; raw IPv4 link type)

Notes
-----
- Chunks are 16 bytes (1 byte per cell, 4 x 4 cells): every chunk must leave the 50 kbps
  server once, so only about 31 KB can enter the swarm within the 5 s baseline limit.
- Server bandwidth is counted at IP level (datagram + 28 bytes).

Experiment batches
------------------
  bash run_experiments.sh sim              All four scenarios on loopback
  REPS=1 bash run_experiments.sh sim loss  One local 5% loss trial
  sudo bash run_experiments.sh netns       Linux kernel impairment and tcpdump

The Bash wrapper defaults to netns and accepts baseline, loss, delay or churn
after the mode. The Python runner defaults to sim and accepts --scenarios
with a comma-separated list such as baseline,loss5,asym,churn.
The default five repetitions use seeds 42 through 46
(SEED_BASE=41 plus the one-based repetition number). The seed controls map
generation and simulated impairment. Linux netem has its own random state.

The report uses Linux 7.0.14-linuxkit in Docker Desktop, Python 3.12.16,
iproute2 6.15.0 and tcpdump 4.99.5. The earlier macOS simulation batches
are separate. To rebuild the Linux plots, install
matplotlib in the analysis environment and run
  python3 analyze.py results/20261220_175805_netns_seed41
The tables need only the standard library. Each run directory under
results/<batch>/<scenario>/rep<N>_seed<S>/ contains console.log, packet logs,
metrics and impairment settings. Sim writes application-generated raw IP pcaps.
A simulated drop appears only in the CSV. Netns writes a bridge trace.pcap,
tcpdump.log and qdisc_before.txt / qdisc_after.txt for every trial. The report
batch includes verification.csv with SHA-256 capture hashes, frame counts,
UDP sends absent from the bridge, queue drops and verified map digest counts.
Queue counters include non-UDP traffic. The bridge sees packets after netem.
Check analysis/acceptance.csv for pass counts and analysis/summary.csv for
min/median/max. Completion excludes incomplete runs. A failed scenario makes
the runner exit nonzero. Keep simulation and Linux measurements separate.

Linux setup
-----------
Use a Linux test host with network namespaces, veth, bridge and sch_netem
support. Install iproute2 and tcpdump. Record versions with uname -a,
python3 --version, tc -V and tcpdump --version (also saved in environment.txt).
The runner creates caspbr0 and five isolated namespaces. It stops captures and
removes its namespaces and bridge on normal exit, Ctrl-C or SIGTERM.

Example commands inside the test topology, shown for client 1 only
  sudo ip netns exec casp-c1 tc qdisc replace dev v-c1 root netem loss 5%
  sudo ip netns exec casp-c1 tc qdisc replace dev v-c1 root netem delay 100ms 20ms
  sudo ip netns exec casp-c1 tc qdisc del dev v-c1 root

The runner applies loss to all five nodes and delay only to c1 and c2 in
separate scenarios. Churn stops client 2 at 50% progress. Baseline and churn
use clean interfaces. No changes to the host loopback qdisc are needed.
