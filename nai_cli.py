#!/usr/bin/env python3
"""
NAI 文生图 CLI
使用方式：在项目根目录配置 .env 中的 NAI_ACCESS_TOKEN，然后运行本脚本。
"""
import argparse
import sys
from pathlib import Path

from nai_api import (
    get_access_token,
    generate_txt2img,
)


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
        default=0,
        metavar="INT",
        help="随机种子（0 表示由服务端随机）",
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
        "-q", "--quiet",
        action="store_true",
        help="少输出日志",
    )
    parser.add_argument(
        "-i", "--interactive",
        action="store_true",
        help="交互模式：循环输入提示词生成，空行或输入 q 退出",
    )

    args = parser.parse_args()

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
        png_bytes = generate_txt2img(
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
        )
        output_path.write_bytes(png_bytes)
        return output_path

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
            print("先输入正向提示词，再输入负面提示词；正向为空或输入 q/quit/exit 退出。")
        while True:
            try:
                positive = input("正向提示词> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not positive or positive.lower() in ("q", "quit", "exit"):
                break
            try:
                negative = input("负面提示词> ").strip() or "lowres"
            except (EOFError, KeyboardInterrupt):
                break
            if not args.quiet:
                print(f"[NAI CLI] 生成中...")
            try:
                out = run_one(token, positive, negative=negative)
                if not args.quiet:
                    print(f"[NAI CLI] 已保存: {out.absolute()}")
            except Exception as e:
                print(f"[NAI CLI] 生成失败: {e}", file=sys.stderr)
        if not args.quiet:
            print("[NAI CLI] 已退出交互。")
        return

    # 单次生成
    prompt = args.prompt.strip()
    if not prompt:
        if sys.stdin.isatty():
            parser.error("请提供 prompt、使用 -i 进入交互模式，或通过管道传入：echo 'prompt' | python nai_cli.py")
        prompt = sys.stdin.read().strip()
    if not prompt:
        parser.error("prompt 为空")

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
        out = run_one(token, prompt, args.output)
    except Exception as e:
        print(f"[NAI CLI] 生成失败: {e}", file=sys.stderr)
        sys.exit(1)
    if not args.quiet:
        print(f"[NAI CLI] 已保存: {out.absolute()}")


if __name__ == "__main__":
    main()
