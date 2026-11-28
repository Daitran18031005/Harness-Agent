"""Bước A: lượt chạy trước khi khách vừa im — chốt thì dùng kết quả, hủy thì không để lại dấu vết (bộ nhớ, RAM, hội thoại)."""
import json
import threading
import time
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from tests import _helpers  # noqa: F401
from tests.test_pipeline_lifecycle import make_pipeline

from api.app import create_app
from src.harness.speculation import SPEC_GATE, SpecGate, SpeculationAborted, hold_if_speculative, restore, same_utterance, snapshot

TEXT = "TƯ VẤN MÁY LỌC KHÔNG KHÍ CHO PHÒNG HAI MƯƠI LĂM MÉT VUÔNG"


class GateTest(unittest.TestCase):
    def test_commit_abort_timeout(self):
        g = SpecGate()
        g.commit()
        g.wait()
        g = SpecGate()
        g.abort()
        with self.assertRaises(SpeculationAborted):
            g.wait()
        g = SpecGate(timeout_s=0.01)
        with self.assertRaises(SpeculationAborted):
            g.wait()
        self.assertFalse(issubclass(SpeculationAborted, Exception))      # không bị vòng tool bắt nhầm thành lỗi tool

    def test_write_tool_waits_read_only_does_not(self):
        g = SpecGate(timeout_s=5)
        tok = SPEC_GATE.set(g)
        try:
            hold_if_speculative("inventory.check", {"inventory.check"})    # chỉ đọc: chạy ngay
            hold_if_speculative("memory.search", set())
            done = []
            t = threading.Thread(target=lambda: (SPEC_GATE.set(g), hold_if_speculative("order.create", set()), done.append(1)))
            t.start()
            time.sleep(0.05)
            self.assertEqual(done, [])                                     # tool ghi chờ chốt
            g.commit()
            t.join(1)
            self.assertEqual(done, [1])
        finally:
            SPEC_GATE.reset(tok)

    def test_same_utterance_and_snapshot(self):
        self.assertTrue(same_utterance("Còn hàng không em?", "còn hàng không em"))
        self.assertFalse(same_utterance("còn hàng không", "còn hàng không em"))

        class O:
            pass
        o = O()
        o.d, o.lock = {"s": [1]}, threading.Lock()
        snap = snapshot([o])
        o.d["s"].append(2)
        o.d["t"] = 1
        restore(snap)
        self.assertEqual(o.d, {"s": [1]})


class SpeculateApiTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app(make_pipeline(self))
        self.client = TestClient(self.app)
        self.addCleanup(self.client.close)
        self.store = self.app.state.customer_store
        with mock.patch("src.channels.tts.synthesize_wav", return_value=None):
            self.cid = self.client.post("/api/call/start", json={"phone": "0911000333", "name": "Chị Lan"}).json()["conversation_id"]

    def _post(self, path, text, **data):
        with mock.patch("src.channels.offline_asr.is_available", return_value=True), \
                mock.patch("src.channels.offline_asr.transcribe_audio", return_value=text), \
                mock.patch("src.channels.tts.synthesize_wav", return_value=b"RIFFfake"):
            return self.client.post(f"/api/call/{self.cid}/{path}", files={"file": ("t.wav", b"x" * 3000, "audio/wav")}, data=data)

    def _events(self, r):
        return [json.loads(l) for l in r.text.splitlines() if l.strip()]

    def _roles(self):
        return [m["role"] for m in self.store.get_conversation(self.cid)["messages"]]

    def test_committed_draft_is_used(self):
        d = self._post("speculate", TEXT).json()
        self.assertTrue(d["draft_id"])
        ev = self._events(self._post("turn_stream", TEXT.lower() + ".", draft_id=d["draft_id"]))
        agent = next(e for e in ev if e["stage"] == "agent")
        self.assertTrue(agent["speculative"])
        self.assertTrue(agent["answer"])
        self.assertEqual(ev[-1]["stage"], "done")
        self.assertEqual(self._roles(), ["assistant", "user", "assistant"])

    def test_aborted_draft_leaves_no_trace(self):
        p = self.app.state.pipeline
        before = snapshot([p.orchestrator])
        d = self._post("speculate", "TƯ VẤN MÁY LỌC").json()
        self.assertTrue(d["draft_id"])
        self.client.post(f"/api/call/{self.cid}/speculate/abort")
        with p.lock:                                   # luồng nháp đã nhả khóa: hủy xong
            pass
        time.sleep(0.05)
        self.assertEqual(self._roles(), ["assistant"])
        self.assertEqual({n: v for _, n, v in snapshot([p.orchestrator])}.keys(), {n: v for _, n, v in before}.keys())
        heard = json.dumps(getattr(p.orchestrator, "_customer_texts", {}), ensure_ascii=False).lower()
        self.assertNotIn("máy lọc", heard)                     # lời khách của bản nháp đã hủy không còn trong RAM
        ev = self._events(self._post("turn_stream", TEXT))      # không có draft_id → chạy bình thường
        agent = next(e for e in ev if e["stage"] == "agent")
        self.assertFalse(agent["speculative"])
        self.assertEqual(self._roles(), ["assistant", "user", "assistant"])

    def test_different_final_transcript_discards_draft(self):
        d = self._post("speculate", "TƯ VẤN MÁY LỌC").json()
        ev = self._events(self._post("turn_stream", TEXT, draft_id=d["draft_id"]))
        agent = next(e for e in ev if e["stage"] == "agent")
        self.assertFalse(agent["speculative"])
        msgs = self.store.get_conversation(self.cid)["messages"]
        self.assertEqual([m["role"] for m in msgs], ["assistant", "user", "assistant"])
        self.assertIn("25", msgs[1]["content"])                # câu khách lưu là bản cuối, không phải bản nháp


if __name__ == "__main__":
    unittest.main()
