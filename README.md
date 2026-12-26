# Robot_shitoujiandaobu

启元 Q1 **纯脸部**石头剪刀布技能。机器人只使用脸部 800×480 屏幕和中文语音，不控制手臂或腿部动作。
脸部画面全程无文字：纯黑背景上只显示居中的彩色图标。
图标保持原始比例并放大到接近屏幕边界，四周保留至少 12 像素安全边距。

![Q1 脸部石头剪刀布预览](docs/images/q1_face_rps_5rounds_preview.jpg)

**▶ 播放 5 回合完整演示：**
[q1_face_rps_5rounds.mp4](media/videos/q1_face_rps_5rounds.mp4)

## 玩法

1. 开场语音播放“小朋友，我们来玩游戏吧”，此时脸部屏幕保持纯黑。
2. 开场和播报使用相同音色与语速；每回合播报“石头、剪刀、布”时保持上一帧出拳。
3. 第一回合播报期间保持黑屏；第二回合起，播报期间继续显示上一轮结果图标。
4. 每次播报结束后，机器人从石头、剪刀、布中均匀随机产生一个新结果并切换图标。
5. 结果图标持续保持，直到下一回合播报结束被新结果替换。
6. 每次启动默认连续进行 **4 回合**，最后一回合结果保持在屏幕上。

全程不调用手臂或腿部动作。

## RPK

[Robot_skill_FaceShitoujiandaobu.rpk](dist/Robot_skill_FaceShitoujiandaobu.rpk)

RPK 包含随机状态机、开场和播报语音、纯黑开场视频以及石头/剪刀/布结果视频。

## ROS2 兼容桥接

如果 RPK 的 `robot.play_emotion()` 不支持直接播放自定义 MP4，项目会自动
回退到 `127.0.0.1:58122` 的本地桥接服务，由它调用官方 ROS2：

- `/aimdk_5Fmsgs/srv/PlayEmotion`，`type="file"`
- `/aimdk_5Fmsgs/srv/PlayAudioFile`

桥接源码和安装说明：
[deploy/robot/README.md](deploy/robot/README.md)

## 目录

```text
assets/audio/shi_tou_jian_dao_bu.wav
assets/audio/xiaopengyou_lai_wan_youxi_ba.wav
assets/faces/rock.png
assets/faces/scissors.png
assets/faces/paper.png
assets/faces/videos/intro.mp4
assets/faces/videos/rock.mp4
assets/faces/videos/scissors.mp4
assets/faces/videos/paper.mp4
src/rps_game.py
scripts/render_face_videos.py
scripts/render_icon_only_preview.py
scripts/render_demo.py
scripts/package_rpk.py
deploy/rpk/
dist/Robot_skill_FaceShitoujiandaobu.rpk
```

## 生成脸部视频

```bash
python3 scripts/render_face_videos.py
```

无文字图标预览：

```bash
python3 scripts/render_icon_only_preview.py
```

## 渲染演示

```bash
python3 scripts/render_demo.py
```

渲染 5 回合版本：

```bash
python3 scripts/render_demo.py \
  --rounds 5 \
  --output media/videos/q1_face_rps_5rounds.mp4 \
  --preview docs/images/q1_face_rps_5rounds_preview.jpg
```

演示默认使用与真机相同的随机选择逻辑，每次渲染都会生成新的结果序列。
随机种子和实际结果会写入同名 JSON；需要复现某次渲染时可追加
`--seed <整数>`。

## 打包 RPK

```bash
python3 scripts/package_rpk.py
```

## 演示视频

- 5 回合、22.88 秒
- 1280×720、25 fps
- 包含同步中文语音，无背景音乐
- 开场语音：“小朋友，我们来玩游戏吧”
- 脸部画面为纯黑背景、单一居中图标，全程无文字
- 演示和真实运行均每回合独立、均匀随机选择
- 当前 5 回合视频结果：剪刀 → 石头 → 布 → 布 → 剪刀
- 当前视频随机种子：`52`

4 回合随机演示仍保留在
[q1_face_rps_demo.mp4](media/videos/q1_face_rps_demo.mp4)。
