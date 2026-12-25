from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import queue
import sys
import tempfile
import threading
import unittest
from urllib import error
from urllib import request


ROOT = Path(__file__).resolve().parents[1]
BRIDGE_PATH = ROOT / "deploy" / "robot" / "face_audio_bridge.py"
spec = importlib.util.spec_from_file_location("face_audio_bridge", BRIDGE_PATH)
assert spec is not None and spec.loader is not None
bridge = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = bridge
spec.loader.exec_module(bridge)


class BridgeProtocolTests(unittest.TestCase):
  def setUp(self) -> None:
    self.temp_dir = tempfile.TemporaryDirectory(prefix="face_rps_bridge_")
    self.root = Path(self.temp_dir.name)
    self.face = self.root / "rock.mp4"
    self.audio = self.root / "voice.wav"
    self.face.write_bytes(b"mp4")
    self.audio.write_bytes(b"wav")
    self.requests: queue.Queue = queue.Queue()
    self.health = {"ros_ready": True}
    self.server = bridge.create_http_server(
      "127.0.0.1",
      0,
      request_queue=self.requests,
      health_state=self.health,
    )
    self.port = self.server.server_address[1]
    self.thread = threading.Thread(
      target=self.server.serve_forever,
      daemon=True,
    )
    self.thread.start()

  def tearDown(self) -> None:
    self.server.shutdown()
    self.server.server_close()
    self.thread.join(timeout=2.0)
    self.temp_dir.cleanup()

  def post(self, path: str, payload: dict) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8")
    req = request.Request(
      f"http://127.0.0.1:{self.port}{path}",
      data=data,
      headers={"Content-Type": "application/json"},
      method="POST",
    )
    try:
      with request.urlopen(req, timeout=2.0) as response:
        return response.status, json.loads(response.read().decode("utf-8"))
    except error.HTTPError as exc:
      return exc.code, json.loads(exc.read().decode("utf-8"))

  def test_health(self) -> None:
    with request.urlopen(
      f"http://127.0.0.1:{self.port}/health",
      timeout=2.0,
    ) as response:
      body = json.loads(response.read().decode("utf-8"))
    self.assertEqual(response.status, 200)
    self.assertTrue(body["ok"])
    self.assertTrue(body["ros_ready"])

  def test_face_and_audio_requests_are_forwarded(self) -> None:
    def worker() -> None:
      for _ in range(2):
        pending = self.requests.get(timeout=2.0)
        pending.status = 200
        pending.result = {"ok": True, "kind": pending.kind}
        pending.done.set()

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    status, body = self.post(
      "/v1/face",
      {"path": str(self.face), "loop_count": 0},
    )
    self.assertEqual(status, 200)
    self.assertEqual(body, {"ok": True, "kind": "face"})
    status, body = self.post("/v1/audio", {"path": str(self.audio)})
    self.assertEqual(status, 200)
    self.assertEqual(body, {"ok": True, "kind": "audio"})

  def test_rejects_relative_or_wrong_extension(self) -> None:
    status, body = self.post("/v1/face", {"path": "rock.mp4"})
    self.assertEqual(status, 400)
    self.assertEqual(body["error"], "absolute_path_required")
    status, body = self.post(
      "/v1/face",
      {"path": str(self.audio)},
    )
    self.assertEqual(status, 400)
    self.assertEqual(body["error"], "face_requires_.mp4")


if __name__ == "__main__":
  unittest.main()
