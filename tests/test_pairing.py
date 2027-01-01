"""Tests for offline QR generation and explicit local-LAN phone pairing."""

import unittest
from types import SimpleNamespace

from scroll_annotator import pairing, qr


class QrTests(unittest.TestCase):
    def test_svg_renders_valid_qr(self):
        url = "http://192.168.1.42:8643/pair?t=AbCdEf1234567890"
        s = qr.svg(url)
        self.assertTrue(s.startswith("<svg "))
        self.assertIn("<rect ", s)
        self.assertTrue(s.endswith("</svg>"))

    def test_matrix_size_scales_with_length(self):
        m_small = qr.matrix("http://10.0.0.5:8643/pair?t=abc")
        m_large = qr.matrix("http://192.168.100.200:8643/pair?t=" + "x" * 60)
        self.assertEqual(len(m_small), len(m_small[0]))
        self.assertGreater(len(m_large), len(m_small))


class PairingFlowTests(unittest.TestCase):
    def _make_pairing(self):
        # Stub out LAN socket bind so unit tests run cleanly inside any sandbox
        fake_app = SimpleNamespace(
            settings={"port": 8642},
            names={"127.0.0.1", "localhost", "[::1]"},
            books=None,
            found={},
            RequestHandlerClass=None,
        )
        pr = pairing.Pairing(fake_app)
        pr._ensure_lan = lambda: (setattr(pr, "lan_server", SimpleNamespace(shutdown=lambda: None, server_close=lambda: None)), setattr(pr, "lan_ip", "192.168.1.50"), setattr(pr, "lan_port", 8643)) and ("192.168.1.50", 8643)
        return pr

    def test_explicit_allow_flow_and_revocation(self):
        pr = self._make_pairing()
        st = pr.start("Paris4-demo")
        self.assertTrue(st["active"])
        self.assertTrue(st["url"].startswith("http://192.168.1.50:8643/pair?t="))
        self.assertIn("<svg ", st["qr_svg"])
        tok = st["url"].split("t=")[1]

        # Phone scans QR -> enters pending state (cannot access app yet)
        rid, code = pr.request_from_phone(tok, "Mozilla/5.0 (Linux; Android 15) Chrome/140", "192.168.1.99")
        self.assertIsNotNone(rid)
        self.assertEqual(code, st["code"])
        self.assertEqual(pr.poll_phone(rid), "wait")
        self.assertFalse(pr.check_cookie(""))
        self.assertFalse(pr.check_cookie("sa_pair=forged"))

        # Desktop explicitly clicks Allow
        self.assertTrue(pr.approve(rid, allow=True))
        self.assertEqual(pr.poll_phone(rid), "ok")

        # Phone claims its HttpOnly session cookie once
        cookie_tok, scan_id = pr.claim_phone(rid)
        self.assertIsNotNone(cookie_tok)
        self.assertEqual(scan_id, "Paris4-demo")
        self.assertTrue(pr.check_cookie(f"sa_pair={cookie_tok}"))
        # Second claim is rejected
        self.assertEqual(pr.claim_phone(rid), (None, ""))

        # Revoke / Disconnect all invalidates cookie immediately
        pr.stop()
        self.assertFalse(pr.check_cookie(f"sa_pair={cookie_tok}"))

    def test_deny_blocks_pairing(self):
        pr = self._make_pairing()
        st = pr.start()
        tok = st["url"].split("t=")[1]
        rid, _ = pr.request_from_phone(tok, "iPhone Safari", "192.168.1.77")
        self.assertTrue(pr.approve(rid, allow=False))
        self.assertEqual(pr.poll_phone(rid), "no")
        self.assertEqual(pr.claim_phone(rid), (None, ""))


if __name__ == "__main__":
    unittest.main()
