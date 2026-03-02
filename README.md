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

预设保存在项目根目录的 `nai_presets.json`，可为正向或负面提示词命名，生成时按名称选用。

```bash
# 列出已有预设
python nai_cli.py --list-presets

# 添加正向预设（名称 + 内容）
python nai_cli.py --add-preset-positive anime "1girl, best quality, very aesthetic"

# 添加负面预设
python nai_cli.py --add-preset-negative default "lowres, bad anatomy, blurry"

# 单次生成时使用预设（替代命令行提示词）
python nai_cli.py --preset-positive anime --preset-negative default -o out.png

# 交互模式下使用预设：每轮默认使用该预设，可直接回车采用或输入新内容
python nai_cli.py -i --preset-positive anime --preset-negative default
```

## 常用参数

| 参数 | 默认 | 说明 |
|------|------|------|
| `-n` / `--negative` | lowres | 负面提示词 |
| `-W` / `--width` | 832 | 宽度 |
| `-H` / `--height` | 1216 | 高度 |
| `-s` / `--steps` | 28 | 步数 |
| `-c` / `--cfg` | 5.0 | CFG |
| `--seed` | 0 | 种子（0 为随机） |
| `-i` / `--interactive` | - | 交互模式，循环输入提示词 |
| `-m` / `--model` | nai-diffusion-4-5-curated | 模型 |
| `-o` / `--output` | output/nai_*.png | 输出路径 |
| `--no-limit-opus` | - | 不限制免费额度（更耗 Anlas） |
| `--preset-positive` / `--preset-negative` | - | 使用已保存的正向/负面预设 |
| `--list-presets` | - | 列出所有预设 |
| `--add-preset-positive` / `--add-preset-negative` | - | 添加正向/负面预设 |

生成逻辑参考自 [ComfyUI_NAIDGenerator](https://github.com/bedovyy/ComfyUI_NAIDGenerator)，仅调用 NovelAI 在线 API，不包含本地模型。

## 许可证

[MIT License](LICENSE)
