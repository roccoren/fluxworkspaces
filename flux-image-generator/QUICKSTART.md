# 🚀 Flux 图像生成器（bfl.ai 版本）快速开始

使用 bfl.ai Flux (Kontext Pro) 接口异步生成图像（提交任务 → 轮询 → 获取结果）。

---

## 1️⃣ 最简示例

```bash
python3 flux_generator.py --prompt "你的提示词"
```

---

## 2️⃣ 常用示例

### 风景：
```bash
python3 flux_generator.py --prompt "壮丽的山脉日落，金色光芒洒在雪峰上"
```

### 赛博城市：
```bash
python3 flux_generator.py --prompt "未来主义城市夜景，霓虹灯光，赛博朋克风格"
```

### 艺术创作：
```bash
python3 flux_generator.py --prompt "抽象艺术作品，流动的色彩，梦幻般的氛围"
```

---

## 3️⃣ 核心流程 (bfl.ai)

```
提交任务 (POST prompt + aspect_ratio)
        ↓
轮询 polling_url (status: Pending → Processing → Ready)
        ↓
获取 result.sample (base64 或 URL)
        ↓
保存并按需缩放
```

---

## 4️⃣ 重要区别（与旧 Azure 版本）

| 项目 | 旧版 (Azure) | 现在 (bfl.ai) |
|------|--------------|---------------|
| 请求方式 | 直接返回图像 | 异步任务 + 轮询 |
| 分辨率字段 | size=WxH | aspect_ratio=W:H |
| 返回数据 | data[].b64_json | result.sample |
| 认证 | api-key 头 | x-key 头 (环境变量 BFL_API_KEY) |

---

## 5️⃣ 宽高与 aspect_ratio

你仍然通过 `--width/--height` 或 `--preset` 指定目标尺寸：
- 工具会把尺寸约分成最简比（如 2560x1440 → 16:9）
- 发送给 API 的是：`aspect_ratio: "16:9"`
- 如果需要特定像素输出，会在下载后本地高质量缩放（Lanczos）

示例（纵向 9:16）：
```bash
python3 flux_generator.py --prompt "时尚人像摄影，电影光效" --width 1080 --height 1920
```

---

## 6️⃣ 预设分辨率 (使用 --preset)

| 预设 | 目标尺寸 | 说明 |
|------|----------|------|
| square-1024 | 1024x1024 | 标准方图 |
| square-2048 | 2048x2048 | 高分辨率方图 |
| landscape-4k | 3840x2160 | 4K 横屏 |
| portrait-4k | 2160x3840 | 4K 竖屏 |
| ultrawide | 3440x1440 | 21:9 带鱼屏 |

示例：
```bash
python3 flux_generator.py --prompt "漂浮岛屿与云雾" --preset widescreen-hd
```

---

## 7️⃣ 常用命令合集

```bash
# 基础
python3 flux_generator.py -p "梦幻森林光束"

# 指定输出文件
python3 flux_generator.py -p "科幻太空港" -o output/spaceport.png

# 使用预设 & 自定义缩放算法
python3 flux_generator.py -p "电影级未来都市夜景" --preset landscape-4k --resize-mode cubic

# 竖屏概念插画
python3 flux_generator.py -p "赛博朋克风格少女插画" --width 1440 --height 2560
```

---

## 8️⃣ 常用参数

| 参数 | 作用 | 示例 |
|------|------|------|
| `--prompt` | 生成描述 | `"超现实水晶山谷"` |
| `--output` | 输出文件名 | `my_image.png` |
| `--width` / `--height` | 目标尺寸（用于构造比例 + 可选缩放） | `2048 2048` |
| `--preset` | 使用已定义预设 | `square-2048` |
| `--resize-mode` | 缩放算法 | `lanczos` |
| `--seed` | 预留（暂不发送） | `42` |
| `--guidance-scale` | 预留（暂不发送） | `7.5` |

---

## 9️⃣ 环境变量配置

`.env` 示例：
```
BFL_API_KEY=你的API密钥
# 可选:
# BFL_ENDPOINT=https://api.bfl.ai/v1/flux-kontext-pro
# POLL_INTERVAL=1.0
# TIMEOUT_SECONDS=300
```

---

## 🔟 提示词技巧

1. 描述风格 + 光线 + 细节（例如：写实 / 体积光 / 高动态范围）
2. 添加质量标记：高细节, cinematic, ultra realistic
3. 指定氛围：宁静 / 梦幻 / 史诗感 / 赛博
4. 控制主体：明确主体 + 背景 + 环境元素

---

## 1️⃣1️⃣ 批量示例

```bash
python3 examples.py
```

---

## 1️⃣2️⃣ 缩放算法说明

| 算法 | 质量 | 速度 | 场景 |
|------|------|------|------|
| lanczos | ⭐⭐⭐⭐⭐ | 慢 | 默认，最高质量放大 |
| cubic | ⭐⭐⭐⭐ | 中 | 平滑插值 |
| linear | ⭐⭐⭐ | 快 | 预览加速 |
| nearest | ⭐ | 最快 | 像素风格 |

---

## 1️⃣3️⃣ 故障排查

| 问题 | 现象 | 解决 |
|------|------|------|
| 401 | 认证失败 | 检查 BFL_API_KEY |
| 超时 | 长时间 Pending | 增加 TIMEOUT_SECONDS |
| Missing polling_url | API 结构变化 | 打印 create 响应调试 |
| Failed 状态 | 任务失败 | 复制 JSON 分析 prompt |

---

## 1️⃣4️⃣ 快速脚本片段（轮询逻辑概念）

```bash
POST prompt → 得到 polling_url → 循环 GET → status == Ready → 取 result.sample
```

---

现在开始你的第一次生成吧：
```bash
python3 flux_generator.py --prompt "A small furry elephant pet looks out from a cat house"
```

🎨 享受创作！