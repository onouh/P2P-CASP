import unittest
from unittest.mock import patch

import run_experiments as runner
from casp import protocol


class ExperimentTests(unittest.TestCase):
    def test_wire_example(self):
        request = protocol.pack(protocol.MSG_CHUNK_REQ, 42, 1, protocol.enc_chunk_req(17))
        self.assertEqual(request.hex(), "ca5b01070000002a000000010002454e0011")

    def test_delay_only_affects_first_two_clients(self):
        nodes, _ = runner.scenario_config("asym")
        self.assertEqual([runner.netem_args(nodes[n]) for n in ("server", "c1", "c2", "c3", "c4")],
                         ["", "delay 100ms 20ms", "delay 100ms 20ms", "", ""])

    def setUp(self):
        self.rows = [dict(peer_id=str(i), completed="1", completion_time_ms="3200",
                          chunks_from_each_peer="", duplicate_chunk_count="0",
                          chunks_from_server="64", chunks_from_peers="192", corrupt_chunks="0",
                          mean_rtt_per_peer_ms="", p2p_transfer_ratio="0.75", signaling_overhead="1",
                          chunk_timeouts="0", peer_timeouts_detected="1", killed="0")
                     for i in range(1, 5)]

    def result(self, scenario):
        _, deaths = runner.scenario_config(scenario)
        with patch.object(runner, "read_one", side_effect=self.rows + [dict(valid_peers="1;2;3;4")]), \
                patch.object(runner, "server_peak_kbps", return_value=49):
            return runner.summarise(scenario, 1, 42, ".", deaths, "sim")[0]

    def test_missing_metrics_do_not_reduce_expected_count(self):
        self.rows[3] = None
        result = self.result("loss5")
        self.assertEqual(result["clients_expected"], 4)
        self.assertEqual(result["completion_time_ms"], "")
        self.assertEqual(result["acceptance"], "FAIL")

    def test_loss_checks_each_client(self):
        self.rows[0]["duplicate_chunk_count"] = "5"
        self.assertEqual(self.result("loss5")["acceptance"], "PASS")
        self.rows[0]["duplicate_chunk_count"] = "6"
        self.assertEqual(self.result("loss5")["acceptance"], "FAIL")
        self.rows[0].update(duplicate_chunk_count="0", corrupt_chunks="1")
        self.assertEqual(self.result("loss5")["acceptance"], "FAIL")

    def test_churn_requires_kill_and_detection(self):
        self.assertEqual(self.result("churn")["acceptance"], "FAIL")
        self.rows[1].update(killed="1", completed="0")
        self.assertEqual(self.result("churn")["acceptance"], "PASS")
        self.rows[2]["peer_timeouts_detected"] = "0"
        self.assertEqual(self.result("churn")["acceptance"], "FAIL")
