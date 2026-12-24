# Robot_shitoujiandaobu

**Q1 人形机器人脸部表情屏「石头剪刀布」独立技能包**

`Q1 22-DoF` · `MuJoCo` · `脸部表情屏` · `中文语音` · `随机三局对战`

这是一个独立的新技能，不包含也不修改 `Robot_skill_Mutouren`。本技能刻意
只使用 Q1 的脸部显示屏和语音：机器人保持稳定的 22 自由度直立姿态，
动作全部发生在头部计算表情屏中，不训练行走或手臂动作。

![Q1 石头剪刀布预览](docs/images/q1_shitoujiandaobu_preview.jpg)

**▶ 播放完整 19 秒渲染视频：**
[q1_shitoujiandaobu_demo.mp4](media/videos/q1_shitoujiandaobu_demo.mp4)

---

## 效果

- 两台 Q1 并排站立在圆形舞台上，正面面对镜头
- 中文女声随机播放三轮「石头，剪刀，布！」
- 语音报词期间，两张脸部显示屏依次同步显示石头、剪刀、布
- 语音结束后屏幕进入“随机出招”状态
- 双方分别亮出随机手势，并在屏幕角标显示胜、负、平
- 屏幕保留实际手势图标和中文名称，结果一目了然
- 没有背景音乐，只有报数语音
- 渲染规格：**1280×720、50 FPS、19.05 秒、952 帧**

演示使用的固定随机种子为 `2000`，复现结果如下：

| 局数 | Q1-A 表情屏 | Q1-B 表情屏 | 结果 |
|---|---|---|---|
| 第 1 局 | 布 | 石头 | Q1-A 获胜 |
| 第 2 局 | 石头 | 布 | Q1-B 获胜 |
| 第 3 局 | 剪刀 | 剪刀 | 平局 |
| 最终 |  |  | **Q1-A 1 : 1 Q1-B** |

完整结果和时间记录位于
[manifest.json](media/videos/manifest.json)。

---

## 脸部表情屏

所有屏幕素材均为 5:3 画幅。仓库同时提供：

- 模拟渲染使用的 320×192 纹理
- 真机 `PlayEmotion` 接口使用的 **800×480 PNG**

| 状态 | 文件 | 显示内容 |
|---|---|---|
| 准备 | `ready.png` | 机器人眼睛与“准备” |
| 随机等待 | `thinking.png` | 问号与“随机出招” |
| 石头 | `rock.png` | 拳头图标与“石头” |
| 剪刀 | `scissors.png` | 剪刀图标与“剪刀” |
| 布 | `paper.png` | 手掌图标与“布” |
| 胜利 | `win.png` | 胜利表情与“胜利” |
| 失败 | `lose.png` | 失败表情与“失败” |
| 平局 | `draw.png` | 中性表情与“平局” |

仿真中还包含“手势 + 胜/负/平角标”的组合画面，保证亮出手势并判定后，
玩家仍能同时看到自己出了什么。

重新生成全部 800×480 真机图片：

```bash
PYTHONPATH=. python scripts/generate_face_assets.py
```

### 真机屏幕接口

Q1 官方 SDK 通过 ROS 2 服务 `/aimdk_5Fmsgs/srv/PlayEmotion` 显示自定义
图片。`type="image"` 支持 JPG、PNG、WebP、BMP 和本地绝对路径或
HTTP/HTTPS 图片 URL，推荐分辨率与屏幕一致，为 800×480。

将 `assets/faces/*.png` 复制到机器人上的目录后，可使用仓库脚本：

```bash
python scripts/q1_play_emotion.py \
  --state rock \
  --robot-dir /robot/software/aimrt_agent/bin/cfg/q1/faces \
  --priority 10
```

官方接口定义：

- [PlayEmotion.srv](https://github.com/QyroTech/qyro-q1-sdk/blob/main/aimdk_msgs/interaction/srv/PlayEmotion.srv)
- [Python 播放示例](https://github.com/QyroTech/qyro-q1-sdk/blob/main/examples/python/play_emotion.py)

---

## 语音

语音文件：

```text
assets/audio/shi_tou_jian_dao_bu.wav
```

规格为 24 kHz、16-bit、单声道 WAV，内容为「石头，剪刀，布！」。
它使用 `edge-tts` 的 `zh-CN-XiaoxiaoNeural` 合成并裁掉静音。

真机可通过 `/aimdk_5Fmsgs/srv/PlayAudioFile` 播放。将 WAV 复制到机器人
音频目录后运行：

```bash
python scripts/q1_play_audio.py \
  --robot-dir /robot/software/aimrt_agent/bin/cfg/q1/audio
```

---

## 游戏时间线

| 回合内时间 | 脸部显示屏 | 界面/语音 |
|---:|---|---|
| 0.00–0.20 s | 准备 | 等待开始 |
| 0.20–0.95 s | 石头 | 语音开始「石头」 |
| 0.95–1.72 s | 剪刀 | 语音「剪刀」 |
| 1.72–2.06 s | 布 | 语音「布」 |
| 2.06–2.56 s | 随机出招 | 双方独立完成随机选择 |
| 2.56–3.16 s | 双方随机手势 | 揭晓双方选择 |
| 3.16–4.95 s | 手势 + 胜/负/平 | 显示本局结果与比分 |
| 4.95–5.35 s | 准备 | 进入下一局 |

随机顺序采用可复现的「洗牌式随机」：每三局中，每台 Q1 都会把石头、
剪刀、布各演示一次，但出现顺序由 `--seed` 随机决定，避免演示视频连续
出现相同手势。

---

## 渲染

### 环境

本仓库复用 QyroTech 的 `mjlab` 场景接口进行离屏 MuJoCo 渲染：

```bash
# 先在 ../mjlab 安装 QyroTech 的 mjlab
pip install -e ../mjlab
pip install -r requirements.txt

export MUJOCO_GL=egl
export PYOPENGL_PLATFORM=egl
```

### 重新渲染成片

```bash
PYTHONPATH=. python scripts/render_shitoujiandaobu.py
```

自定义随机顺序：

```bash
PYTHONPATH=. python scripts/render_shitoujiandaobu.py \
  --seed 2026 \
  --rounds 3 \
  --output media/videos/my_rps_demo.mp4
```

可选参数：

```text
--rounds 3
--seed 2000
--width 1280
--height 720
--fps 50
--camera-distance 1.68
--camera-fov 34
```

渲染脚本会自动：

1. 生成 800×480 真机 PNG 表情素材
2. 生成三局洗牌式随机顺序
3. 渲染两张 Q1 脸部显示屏动画
4. 在三个回合开头对齐中文语音
5. 合成 H.264 + AAC 的 MP4
6. 输出四格预览图和 `manifest.json`

---

## 仓库结构

```text
Robot_shitoujiandaobu/
├── README.md
├── LICENSE
├── THIRD_PARTY_NOTICES.md
├── assets/
│   ├── audio/
│   │   └── shi_tou_jian_dao_bu.wav
│   ├── faces/
│   │   ├── ready.png
│   │   ├── thinking.png
│   │   ├── rock.png
│   │   ├── scissors.png
│   │   ├── paper.png
│   │   ├── win.png
│   │   ├── lose.png
│   │   ├── draw.png
│   │   └── quad.obj
│   └── fonts/
├── docs/images/
│   └── q1_shitoujiandaobu_preview.jpg
├── media/videos/
│   ├── q1_shitoujiandaobu_demo.mp4
│   └── manifest.json
├── scripts/
│   ├── render_shitoujiandaobu.py
│   ├── generate_face_assets.py
│   ├── q1_play_emotion.py
│   └── q1_play_audio.py
└── src/
    ├── assets/robots/q1_v3/
    └── game/
        ├── env.py
        ├── faces.py
        ├── poses.py
        └── rules.py
```

---

## 与 `Robot_skill_Mutouren` 的区别

| 项目 | `Robot_skill_Mutouren` | `Robot_shitoujiandaobu` |
|---|---|---|
| 目标 | 行走中随机刹停并保持姿态 | 用脸部显示屏玩石头剪刀布 |
| 身体策略 | 官方 Walk + PPO 冻结残差 | 固定 HOME 直立姿态 |
| 核心输出 | 22 个关节控制目标 | 脸部显示屏图片与胜负状态 |
| 语音 | 1、2、3、木头人 | 石头，剪刀，布 |
| 训练依赖 | 冻结策略训练权重 | 随机游戏逻辑，无新增 RL 权重 |
| 交互重点 | 全身刹停与恢复 | 屏幕动画、语音、随机出招和比分 |

## License

代码使用 MIT License。Q1 模型、字体和语音素材的说明见
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
