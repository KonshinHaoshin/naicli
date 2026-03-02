#!/usr/bin/env python3
"""
NAI 文生图 CLI
使用方式：在项目根目录配置 .env 中的 NAI_ACCESS_TOKEN，然后运行本脚本。
"""
import argparse
import json
import sys
from pathlib import Path

from nai_api import (
    get_access_token,
    generate_txt2img,
)

PRESETS_FILE = Path("nai_presets.json")


def load_presets():
    """加载预设，返回 {"positive": {"name": "text"}, "negative": {"name": "text"}}。"""
    if not PRESETS_FILE.exists():
        return {"positive": {}, "negative": {}}
    try:
        with open(PRESETS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {
            "positive": data.get("positive", {}),
            "negative": data.get("negative", {}),
        }
    except (json.JSONDecodeError, OSError):
        return {"positive": {}, "negative": {}}


def save_presets(presets):
    """保存预设到 nai_presets.json。"""
    with open(PRESETS_FILE, "w", encoding="utf-8") as f:
        json.dump(presets, f, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(
        description="NovelAI 文生图 CLI（NAI4/NAI4.5）",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "prompt",
        type=str,
        nargs="?",
        default="",
        help="正面提示词；若不写则从 stdin 读取一行",
    )
    parser.add_argument(
        "-n", "--negative",
        type=str,
        default="lowres",
        help="负面提示词",
    )
    parser.add_argument(
        "-W", "--width",
        type=int,
        default=832,
        metavar="INT",
        help="宽度（会按 64 对齐）",
    )
    parser.add_argument(
        "-H", "--height",
        type=int,
        default=1216,
        metavar="INT",
        help="高度（会按 64 对齐）",
    )
    parser.add_argument(
        "-s", "--steps",
        type=int,
        default=28,
        metavar="INT",
        help="采样步数",
    )
    parser.add_argument(
        "-c", "--cfg",
        type=float,
        default=5.0,
        metavar="FLOAT",
        help="CFG scale",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=-1,
        metavar="INT",
        help="随机种子；-1 表示真随机（每次随机），0 及其他为固定种子",
    )
    parser.add_argument(
        "--sampler",
        type=str,
        default="k_euler",
        choices=[
            "k_euler", "k_euler_ancestral", "k_dpmpp_2s_ancestral", "k_dpmpp_2m_sde",
            "k_dpmpp_2m", "k_dpmpp_sde", "ddim",
        ],
        help="采样器",
    )
    parser.add_argument(
        "--scheduler",
        type=str,
        default="native",
        choices=["native", "karras", "exponential", "polyexponential"],
        help="噪声调度",
    )
    parser.add_argument(
        "--smea",
        type=str,
        default="none",
        choices=["none", "SMEA", "SMEA+DYN"],
        help="SMEA 选项",
    )
    parser.add_argument(
        "--decrisper",
        action="store_true",
        help="开启 dynamic_thresholding",
    )
    parser.add_argument(
        "--variety",
        action="store_true",
        help="开启 skip_cfg_above_sigma 以增加多样性",
    )
    parser.add_argument(
        "--uncond-scale",
        type=float,
        default=1.0,
        metavar="FLOAT",
        help="uncond_scale",
    )
    parser.add_argument(
        "--cfg-rescale",
        type=float,
        default=0.0,
        metavar="FLOAT",
        help="cfg_rescale",
    )
    parser.add_argument(
        "--no-limit-opus",
        action="store_true",
        help="不限制免费额度（分辨率/步数），会消耗更多 Anlas",
    )
    parser.add_argument(
        "-m", "--model",
        type=str,
        default="nai-diffusion-4-5-curated",
        choices=[
            "nai-diffusion-2",
            "nai-diffusion-furry-3",
            "nai-diffusion-3",
            "nai-diffusion-4-curated-preview",
            "nai-diffusion-4-full",
            "nai-diffusion-4-5-curated",
            "nai-diffusion-4-5-full",
        ],
        help="模型",
    )
    parser.add_argument(
        "-o", "--output",
        type=Path,
        default=None,
        metavar="FILE",
        help="输出 PNG 路径；不指定则自动生成 output/nai_001.png 等",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=120,
        metavar="SEC",
        help="请求超时秒数",
    )
    parser.add_argument(
        "--retry",
        type=int,
        default=3,
        metavar="N",
        help="失败重试次数",
    )
    parser.add_argument(
        "--no-stream",
        action="store_true",
        help="使用非流式接口 /ai/generate-image（ZIP）；默认使用 /ai/generate-image-stream（SSE）",
    )
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="少输出日志",
    )
    parser.add_argument(
        "-i", "--interactive",
        action="store_true",
        help="交互模式：循环输入提示词生成，空行或输入 q 退出",
    )
    # 预设：选择预设
    parser.add_argument(
        "--preset-positive",
        type=str,
        default=None,
        metavar="NAME",
        help="使用已保存的正向预设（按名称）",
    )
    parser.add_argument(
        "--preset-negative",
        type=str,
        default=None,
        metavar="NAME",
        help="使用已保存的负面预设（按名称）",
    )
    # 预设：添加 / 列表（与生成互斥，执行后退出）
    parser.add_argument(
        "--list-presets",
        action="store_true",
        help="列出所有正向/负面预设后退出",
    )
    parser.add_argument(
        "--add-preset-positive",
        nargs=2,
        metavar=("NAME", "TEXT"),
        help="添加或覆盖正向预设，例: --add-preset-positive anime \"1girl, best quality\"",
    )
    parser.add_argument(
        "--add-preset-negative",
        nargs=2,
        metavar=("NAME", "TEXT"),
        help="添加或覆盖负面预设，例: --add-preset-negative default \"lowres, bad anatomy\"",
    )

    args = parser.parse_args()

    # ---------- 预设：列表 / 添加（执行后退出）----------
    if args.list_presets:
        presets = load_presets()
        print("正向预设:", list(presets["positive"].keys()) or "(无)")
        print("负面预设:", list(presets["negative"].keys()) or "(无)")
        return
    if args.add_preset_positive:
        name, text = args.add_preset_positive
        presets = load_presets()
        presets["positive"][name] = text
        save_presets(presets)
        print(f"[NAI CLI] 已添加正向预设: {name}")
        return
    if args.add_preset_negative:
        name, text = args.add_preset_negative
        presets = load_presets()
        presets["negative"][name] = text
        save_presets(presets)
        print(f"[NAI CLI] 已添加负面预设: {name}")
        return

    # ---------- 解析预设内容（用于生成时）----------
    presets = load_presets()
    effective_positive_preset = None
    effective_negative_preset = None
    if args.preset_positive:
        if args.preset_positive not in presets["positive"]:
            print(f"[NAI CLI] 未找到正向预设: {args.preset_positive}", file=sys.stderr)
            sys.exit(1)
        effective_positive_preset = presets["positive"][args.preset_positive]
    if args.preset_negative:
        if args.preset_negative not in presets["negative"]:
            print(f"[NAI CLI] 未找到负面预设: {args.preset_negative}", file=sys.stderr)
            sys.exit(1)
        effective_negative_preset = presets["negative"][args.preset_negative]

    def with_preset_prefix(preset_text, user_text, default_when_empty=""):
        """预设仅作为前缀拼接：实际发送 = preset + ',' + 用户输入；用户为空时用 default_when_empty（负面默认 lowres）。"""
        if not preset_text:
            return (user_text or default_when_empty).strip() if user_text is not None else default_when_empty
        parts = [preset_text]
        if user_text and user_text.strip():
            parts.append(user_text.strip())
        elif default_when_empty:
            parts.append(default_when_empty)
        return ", ".join(parts)

    def next_output_path():
        out_dir = Path("output")
        out_dir.mkdir(exist_ok=True)
        existing = list(out_dir.glob("nai_*.png"))
        max_n = 0
        for p in existing:
            try:
                n = int(p.stem.replace("nai_", "").split("_")[0])
                max_n = max(max_n, n)
            except ValueError:
                pass
        return out_dir / f"nai_{max_n + 1:05d}.png"

    def run_one(token, positive, output_path=None, negative=None):
        if output_path is None:
            output_path = next_output_path()
        else:
            output_path.parent.mkdir(parents=True, exist_ok=True)
        neg = (negative if negative is not None else args.negative)
        png_bytes, seed_used = generate_txt2img(
            access_token=token,
            positive=positive,
            negative=neg,
            width=args.width,
            height=args.height,
            steps=args.steps,
            cfg=args.cfg,
            seed=args.seed,
            sampler=args.sampler,
            scheduler=args.scheduler,
            smea=args.smea,
            decrisper=args.decrisper,
            variety=args.variety,
            uncond_scale=args.uncond_scale,
            cfg_rescale=args.cfg_rescale,
            limit_opus_free=not args.no_limit_opus,
            model=args.model,
            timeout=args.timeout,
            retry=args.retry,
            use_stream=not args.no_stream,
        )
        output_path.write_bytes(png_bytes)
        return output_path, seed_used

    # 交互模式
    if args.interactive:
        if not args.quiet:
            print("[NAI CLI] 正在获取 Token...")
        try:
            token = get_access_token()
        except RuntimeError as e:
            print(f"[NAI CLI] 认证失败: {e}", file=sys.stderr)
            sys.exit(1)
        if not args.quiet:
            print(f"[NAI CLI] 交互模式 | 模型: {args.model} | 尺寸: {args.width}x{args.height} | 步数: {args.steps}")
            if effective_positive_preset or effective_negative_preset:
                print("预设（将自动加在输入前）: 正向=" + (args.preset_positive or "无") + ", 负面=" + (args.preset_negative or "无"))
            print("先输入正向提示词，再输入负面提示词；正向为空或输入 q/quit/exit 退出。")
        while True:
            prompt_positive = "正向提示词"
            if effective_positive_preset:
                prompt_positive += f" (前加: {effective_positive_preset[:40]}{'...' if len(effective_positive_preset) > 40 else ''})"
            try:
                positive_input = input(f"{prompt_positive}> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if positive_input.lower() in ("q", "quit", "exit"):
                break
            if not positive_input and not effective_positive_preset:
                break
            positive = with_preset_prefix(effective_positive_preset, positive_input, "")
            prompt_negative = "负面提示词"
            if effective_negative_preset:
                prompt_negative += f" (前加: {effective_negative_preset[:40]}{'...' if len(effective_negative_preset) > 40 else ''})"
            try:
                negative_input = input(f"{prompt_negative}> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            negative = with_preset_prefix(effective_negative_preset, negative_input, "lowres")
            if not args.quiet:
                print(f"[NAI CLI] 生成中...")
            try:
                out, seed_used = run_one(token, positive, negative=negative)
                if not args.quiet:
                    print(f"[NAI CLI] 已保存: {out.absolute()}")
                    print(f"[NAI CLI] 本次 seed: {seed_used} | 接口: {'非流式 (ZIP)' if args.no_stream else '流式 (stream)'}")
            except Exception as e:
                print(f"[NAI CLI] 生成失败: {e}", file=sys.stderr)
        if not args.quiet:
            print("[NAI CLI] 已退出交互。")
        return

    # 单次生成：预设仅作为前缀，与用户输入拼接
    prompt = args.prompt.strip()
    if not prompt:
        if sys.stdin.isatty():
            parser.error("请提供 prompt、使用 -i 进入交互模式，或通过管道传入")
        prompt = sys.stdin.read().strip()
    if not prompt and not effective_positive_preset:
        parser.error("prompt 为空且未设置正向预设")
    positive = with_preset_prefix(effective_positive_preset, prompt or None, "")
    negative_for_run = with_preset_prefix(effective_negative_preset, args.negative, "lowres")

    if not args.quiet:
        print("[NAI CLI] 正在获取 Token...")
    try:
        token = get_access_token()
    except RuntimeError as e:
        print(f"[NAI CLI] 认证失败: {e}", file=sys.stderr)
        sys.exit(1)

    if not args.quiet:
        print(f"[NAI CLI] 生成中: {args.model} {args.width}x{args.height} steps={args.steps} ...")
    try:
        out, seed_used = run_one(token, positive, args.output, negative=negative_for_run)
    except Exception as e:
        print(f"[NAI CLI] 生成失败: {e}", file=sys.stderr)
        sys.exit(1)
    if not args.quiet:
        print(f"[NAI CLI] 已保存: {out.absolute()}")
        print(f"[NAI CLI] 本次 seed: {seed_used} | 接口: {'非流式 (ZIP)' if args.no_stream else '流式 (stream)'}")


if __name__ == "__main__":
    main()
