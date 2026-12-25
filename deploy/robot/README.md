# Q1 ROS 2 face/audio bridge

`face_audio_bridge.py` exposes two localhost HTTP endpoints and forwards them
to the official Q1 ROS 2 services:

- `POST /v1/face` → `/aimdk_5Fmsgs/srv/PlayEmotion` with `type="file"`
- `POST /v1/audio` → `/aimdk_5Fmsgs/srv/PlayAudioFile`
- `GET /health` → service readiness

The RPK first tries the runtime's injected `robot` object. If custom file
playback is unavailable, it automatically falls back to
`http://127.0.0.1:58122`.

## Install on the robot

```bash
mkdir -p /home/user/q1_face_rps_bridge
cp face_audio_bridge.py /home/user/q1_face_rps_bridge/
source /opt/ros/humble/setup.bash
source /home/user/qyro_sdk/install/setup.bash
python3 /home/user/q1_face_rps_bridge/face_audio_bridge.py \
  --host 127.0.0.1 --port 58122
```

Check:

```bash
curl http://127.0.0.1:58122/health
```

Example face request:

```bash
curl -X POST http://127.0.0.1:58122/v1/face \
  -H 'Content-Type: application/json' \
  -d '{"path":"/home/user/lumina/packages/robot_skill_face_shitoujiandaobu/media/faces/rock.mp4","loop_count":0}'
```
