# naicli

本地 NAI（NovelAI）图像生成 CLI

## 环境

- Python 3.10+
- 在项目根目录创建 `.env`，设置 `NAI_ACCESS_TOKEN`（从 NovelAI 官网 **User Settings > Account > Get Persistent API Token** 获取）

## 安装依赖

```bash
pip install -r requirements.txt
```

## 使用 CLI

```bash
# 交互模式：先输入正向提示词，再输入负面提示词；正向为空或输入 q 退出
python nai_cli.py -i

# 文生图，提示词作为参数
python nai_cli.py "1girl, best quality, aesthetic"

# 指定尺寸、步数、种子、输出文件
python nai_cli.py "1girl, smile" -W 832 -H 1216 -s 28 --seed 42 -o out.png

# 从 stdin 读提示词
echo "1boy, solo" | python nai_cli.py

# 查看全部参数
python nai_cli.py --help
```

不指定 `-o` 时，图片会保存到 `output/nai_00001.png`、`nai_00002.png` ……  
默认模型为 **nai-diffusion-4-5-curated**，可用 `-m` 切换。

## 预设（正向 / 负面）

预设保存在项目根目录的 `nai_presets.json`，**只在用户输入前自动加一段前缀**，不会替换输入。

例如：设置正向预设为 `cute`，在 CLI 里输入 `1girl, smile`，实际发送的正向提示词为 `cute, 1girl, smile`。

```bash
# 列出已有预设
python nai_cli.py --list-presets

# 添加正向预设（名称 + 前缀内容）
python nai_cli.py --add-preset-positive cute "cute"

# 添加负面预设
python nai_cli.py --add-preset-negative safe "lowres, bad anatomy"

# 单次生成：提示词前会自动加预设
python nai_cli.py "1girl, smile" --preset-positive cute --preset-negative safe -o out.png
# 实际正向: cute, 1girl, smile  实际负面: safe 预设内容 + -n 指定内容（如 lowres）

# 交互模式：每轮输入的内容前都会自动加预设
python nai_cli.py -i --preset-positive cute --preset-negative safe
```

## 常用参数

| 参数 | 默认 | 说明 |
|------|------|------|
| `-n` / `--negative` | lowres | 负面提示词 |
| `-W` / `--width` | 832 | 宽度 |
| `-H` / `--height` | 1216 | 高度 |
| `-s` / `--steps` | 28 | 步数 |
| `-c` / `--cfg` | 5.0 | CFG |
| `--seed` | -1 | 种子；-1为本地生成一个随机数 |
| `-i` / `--interactive` | - | 交互模式，循环输入提示词 |
| `-m` / `--model` | nai-diffusion-4-5-curated | 模型 |
| `-o` / `--output` | output/nai_*.png | 输出路径 |
| `--no-limit-opus` | - | 不限制免费额度（更耗 Anlas） |
| `--preset-positive` / `--preset-negative` | - | 使用已保存的正向/负面预设 |
| `--list-presets` | - | 列出所有预设 |
| `--add-preset-positive` / `--add-preset-negative` | - | 添加正向/负面预设 |

生成逻辑参考自 [ComfyUI_NAIDGenerator](https://github.com/bedovyy/ComfyUI_NAIDGenerator)，仅调用 NovelAI 在线 API，不包含本地模型。

## 为什么复制到网站上跑出来不一样？

NAI 图片里自带的「生成信息」通常主要是**提示词**（正/负），网站粘贴时往往只用到这段文字，**不会**自动带上：

- **Seed（种子）**：网站默认会重新随机一个 seed，所以同一段提示词会得到不同图。
- **Steps / CFG / Sampler / Scheduler** 等：网站有各自的默认值，和 CLI 可能不同。

所以「复制粘贴到网站上」≠「同一套参数再跑一遍」，结果不一样是正常的。

**想在网站上复现 CLI 出的图：**

1. 生成后看终端里打印的 **本次 seed: xxxxx**，记下这个数。
2. 在网站上填**同样的**正向/负向提示词。
3. 在网站里把 **Seed** 设成上面那个数，并把 **Steps、CFG、Sampler** 等尽量改成和 CLI 一致（默认是 steps=28, cfg=5, sampler=k_euler 等）。

这样同一 prompt + 同一 seed + 同一参数，两边才会出同一张图。

## 许可证

[MIT License](LICENSE)
