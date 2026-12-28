# P2P-CASP

Four peers reconstruct a 64 × 64 map over UDP while sharing a single **50 kbps seeder**. The Content-Addressable Chunk Streaming Protocol lets each peer serve verified chunks as soon as they arrive. The tracker checks the final map from each peer.

[Mini-RFC (PDF)](documentation/Mini-RFC.pdf) · [Technical report (PDF)](documentation/Technical-Report.pdf) · [Demo slides (PDF)](documentation/Demo.pdf) · [Packet walkthrough (MP4, 2:06, silent)](documentation/Demo.mp4)

## Quickstart

Run from the repository root on Linux, macOS or Windows with Python 3.8+. The protocol, baseline and tests use only the standard library.

```sh
python3 run_baseline.py
python3 -m unittest discover -s tests
```

On Windows, replace `python3` with `py -3` or `python` if Python 3 is on PATH. On macOS and Linux, `./run_baseline.sh` also runs the baseline.

The baseline starts the tracker and four clients on localhost. Look for `BASELINE PASS` after all four finish in under five seconds with a peak server rate at or below 50 kbps. Inspect the per-client times and packet traces in `logs/baseline_<time>/`.

### Docker experiments

Use a local Docker engine running Linux containers and Python on the host. Start Docker Desktop if the CLI cannot launch it automatically. The first build needs internet access.

```sh
# Smoke test all four scenarios
python3 run_experiments.py --mode docker --reps 1

# Full batch with five trials per scenario and analysis
python3 run_experiments.py --mode docker
```

The runner builds the [image](Dockerfile) with Matplotlib, iproute2 and tcpdump. The temporary container runs as root with `NET_ADMIN` and `SYS_ADMIN` for network namespaces, a bridge and veth links. It has no external network during trials. Only the output directory mounts read-write. The kernel must support namespace mounts and `sch_netem`. Setup failures stop the run.

Docker removes the container and caches the image. Paths under `/results` map to `results/` on the host, or the directory supplied with `--out`. Look for the printed `netns` batch path and open its `analysis/` directory.

## Experimental Results

The release batch ran four clients and one tracker in isolated Linux network namespaces with `tc netem`. Each scenario used seeds 42–46. Completion time measures when the last surviving client finished. The table shows medians across complete runs, including runs that missed a timing target.

| Scenario | Acceptance criterion | Passed | Median |
| --- | --- | ---: | ---: |
| Baseline | All four finish in under 5 s | 4/5 | 3.25 s |
| 5% loss on all nodes | Each client receives at most 2% duplicates | 5/5 | 3.82 s |
| 100 ms delay ± 20 ms jitter on clients 1 and 2 | Clients 3 and 4 serve over 75% of accepted peer chunks | 5/5 | 4.05 s |
| Client 2 exits halfway through | All three survivors detect the departure and finish | 5/5 | 3.47 s |

Every scenario also requires server validation of all surviving maps, zero corrupt chunks and a peak server rate of at most 50 kbps. **Baseline seed 44 took 5.67 s** despite all four maps validating. A separate baseline rerun with the same seed passed in 3.48 s.

![Median completion and range for each of the four scenarios](docs/figures/completion_by_scenario.png)

| Loss and recovery | Peer selection |
| --- | --- |
| ![Completion times at zero and five percent loss](docs/figures/completion_vs_loss.png) | ![Share of accepted peer chunks by source under asymmetric delay](docs/figures/p2p_sources_asym.png) |
| With 5% loss, median completion increased by 0.57 s. All five runs met the duplicate limit. | Clients 3 and 4 together supplied a median 87.76% of accepted peer chunks when clients 1 and 2 were delayed. |

![Rolling one-second server output in the first baseline trial](docs/figures/server_rate_baseline.png)

The first baseline trial peaked at **49.28 kbps**. Peers provided 75% of the chunks accepted by clients in that trial.

### Regenerate these charts

The [release data](docs/data/) includes [trial metrics](docs/data/results.csv), client metrics, the first baseline server packet log and the [environment](docs/data/environment.txt). Replot the recorded measurements without running the network again.

```sh
python3 -m venv .venv-analysis
.venv-analysis/bin/python -m pip install matplotlib
.venv-analysis/bin/python analyze.py docs/data
```

On Windows, use `py -3` to create the environment and `.venv-analysis\Scripts\python.exe` for the last two commands. The script writes 300 dpi charts and summary tables to `docs/data/analysis/`. Without Matplotlib, `python3 analyze.py docs/data` still produces the tables.

## How the protocol works

The map has 256 chunks, each a 4 × 4 block of one-byte cells. Every chunk must leave the seeder at least once. The five-second budget permits about 31 KB of outbound traffic, including 28 bytes of IPv4 and UDP overhead per datagram.

1. **Join.** A client sends `REGISTER` and receives a `PEER_LIST`. It obtains the `MANIFEST` from the tracker or asks a peer with `MANIFEST_REQ`. Each entry contains the first four bytes of the chunk’s SHA-256 digest.
2. **Discover sources.** Peers exchange `CHUNK_BITMAP` updates to advertise availability. `PEER_HEARTBEAT` and `HEARTBEAT_ACK` measure round-trip time and help detect departed peers.
3. **Pull and verify.** A client sends `CHUNK_REQ` to a peer or the seeder, checks the returned `CHUNK_DATA` against the manifest and places the block in the map.
4. **Finish.** The tracker validates the full map digest in `MAP_COMPLETE`, replies with `COMPLETE_ACK` and signals the end with `SESSION_END`.

### Wire format

Each datagram starts with a 16-byte header in network byte order (`!HBBIIHH`). The maximum CASP datagram size is 1,200 bytes.

| Offset | Bytes | Field | Meaning |
| ---: | ---: | --- | --- |
| 0 | 2 | `Protocol_ID` | `0xCA5B` |
| 2 | 1 | `Version` | 1 |
| 3 | 1 | `Message_Type` | 1–12 |
| 4 | 4 | `Sequence_Num` | Per-sender packet counter |
| 8 | 4 | `Peer_ID` | Sender ID, 0 for the tracker |
| 12 | 2 | `Payload_Length` | Bytes after the header |
| 14 | 2 | `Checksum` | Low 16 bits of CRC-32 over the header with checksum zeroed followed by the payload |

### Run a session by hand

Start the server first. Run each client in a separate terminal from the same directory.

```sh
python3 server.py --port 9000 --seed 42 --expect 4 --out logs/demo
python3 client.py --id 1 --server 127.0.0.1:9000 --out logs/demo
python3 client.py --id 2 --server 127.0.0.1:9000 --out logs/demo
python3 client.py --id 3 --server 127.0.0.1:9000 --out logs/demo
python3 client.py --id 4 --server 127.0.0.1:9000 --out logs/demo
```

## Reproduce the experiments

### Local simulation

```sh
python3 run_experiments.py
python3 run_experiments.py --reps 1 --no-analyze
python3 run_experiments.py --scenarios baseline,loss5,asym,churn
```

The default `sim` mode applies impairments in the application on loopback. For charts, the runner uses an installed Matplotlib or creates `.venv-analysis/` with venv and pip. The first installation requires internet access. Use `--no-analyze` for raw data only. Select a single scenario with `--scenarios loss5` in either Python mode.

The default seed base is 41 plus the one-based trial number. Seeds 42–46 control map generation and simulated impairment. Linux netem has independent random state, so timings and loss patterns vary. Keep simulation and Linux measurements separate.

### Bash and native Linux

```sh
bash run_experiments.sh sim
REPS=1 bash run_experiments.sh sim loss
sudo bash run_experiments.sh netns
```

The wrapper defaults to `netns` and accepts `all`, `baseline`, `loss`, `delay` or `churn` after the mode. Set `REPS` and `SEED_BASE` to override the defaults.

For native `netns`, use a Linux test host with iproute2, tcpdump, network namespaces, veth, bridge and `sch_netem` support. The runner creates `caspbr0` and five namespaces, then stops captures and cleans up on normal exit, Ctrl-C or SIGTERM. The host loopback queue stays unchanged.

<details>
<summary>Example traffic controls for client 1</summary>

The runner applies these controls automatically. For manual inspection in an existing test topology, the second command replaces the first rule and the third removes it.

```sh
sudo ip netns exec casp-c1 tc qdisc replace dev v-c1 root netem loss 5%
sudo ip netns exec casp-c1 tc qdisc replace dev v-c1 root netem delay 100ms 20ms
sudo ip netns exec casp-c1 tc qdisc del dev v-c1 root
```

</details>

### Logs and analysis

Each `results/<batch>/<scenario>/rep<N>_seed<S>/` contains console output, impairment settings, packet logs and node metrics. The runner exits nonzero on a failed scenario.

| Output | What to inspect |
| --- | --- |
| `<node>_packets.csv` | Unix and elapsed time, direction, remote IP and port, message type, sequence, peer ID, payload and datagram lengths, extra information |
| `metrics_client<N>.csv`, `metrics_server.csv` | Per-node results and validation |
| Simulation PCAPs | Application-generated raw IPv4 packets for Wireshark. Simulated drops appear only in the CSV. |
| Linux `trace.pcap`, `tcpdump.log`, `qdisc_before.txt`, `qdisc_after.txt` | Bridge traffic after netem and queue counters, which also include non-UDP traffic |
| Batch `environment.txt` | OS and tool versions from `uname -a`, `python3 --version`, `tc -V` and `tcpdump --version` |
| `analysis/acceptance.csv`, `analysis/summary.csv` | Pass counts and minimum, median and maximum values. Completion statistics omit incomplete trials. |

The technical report covers a separate 20-trial Docker Desktop batch on Linux 7.0.14-linuxkit, Python 3.12.16, iproute2 6.15.0 and tcpdump 4.99.5. Its archived `verification.csv` records SHA-256 capture hashes, frame counts, UDP sends missing at the bridge, queue drops and verified map digest counts. With that original batch available locally, run `python3 analyze.py results/20261220_175805_netns_seed41`. Earlier macOS simulations and original WSL2 measurements are excluded from the release figures.

## Source guide

| File | Responsibility |
| --- | --- |
| [server.py](server.py) | Tracker, rate-limited seeder and final validation |
| [client.py](client.py) | Peer selection, liveness, chunk exchange and map assembly |
| [casp/protocol.py](casp/protocol.py) | Header, message types and payload codecs |
| [casp/mapgen.py](casp/mapgen.py) | Deterministic generator, content tags and map store |
| [casp/net.py](casp/net.py) | UDP endpoint, CSV logging and PCAP writer |
| [run_baseline.py](run_baseline.py) · [tests](tests/) | Local integration check and automated tests |
| [run_experiments.py](run_experiments.py) · [analyze.py](analyze.py) | Scenario orchestration, acceptance checks, tables and charts |

CSE361 Project 1 · Decentralized Cartographer · [MIT License](LICENSE)

The linked Mini-RFC supersedes the Phase 1 draft in the repository root.
