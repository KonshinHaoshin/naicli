# NAI API
from hashlib import blake2b
import base64
import io
import json
import os
import random
import zipfile

try:
    import argon2
except ImportError:
    argon2 = None  # 仅使用 NAI_ACCESS_TOKEN 时可不需要
import dotenv
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# ---------------------------------------------------------------------------
# 认证
# ---------------------------------------------------------------------------

def argon_hash(email: str, password: str, size: int, domain: str) -> str:
    if argon2 is None:
        raise RuntimeError("使用 NAI_USERNAME+NAI_PASSWORD 登录需安装: pip install argon2-cffi")
    pre_salt = f"{password[:6]}{email}{domain}"
    blake = blake2b(digest_size=16)
    blake.update(pre_salt.encode())
    salt = blake.digest()
    raw = argon2.low_level.hash_secret_raw(
        password.encode(), salt, 2, int(2000000 / 1024), 1, size, argon2.low_level.Type.ID
    )
    return base64.urlsafe_b64encode(raw).decode()


def get_access_key(email: str, password: str) -> str:
    return argon_hash(email, password, 64, "novelai_data_access_key")[:64]


def login(key: str) -> str:
    r = requests.post("https://api.novelai.net/user/login", json={"key": key}, timeout=30)
    r.raise_for_status()
    return r.json()["accessToken"]


def get_access_token() -> str:
    dotenv.load_dotenv()
    env = os.environ
    access_token = env.get("NAI_ACCESS_TOKEN", "").strip()
    if access_token:
        return access_token
    if "NAI_ACCESS_KEY" in env:
        return login(env["NAI_ACCESS_KEY"])
    if "NAI_USERNAME" in env and "NAI_PASSWORD" in env:
        key = get_access_key(env["NAI_USERNAME"], env["NAI_PASSWORD"])
        return login(key)
    raise RuntimeError("请在 .env 中设置 NAI_ACCESS_TOKEN，或 NAI_ACCESS_KEY / NAI_USERNAME+NAI_PASSWORD")


# ---------------------------------------------------------------------------
# 分辨率与参数（与插件对齐）
# ---------------------------------------------------------------------------

BASE_URL = "https://image.novelai.net"


def calculate_resolution(pixel_count: int, aspect_ratio: tuple[int, int]) -> tuple[int, int]:
    """按 NAI 的 64 对齐与 4096 倍数计算宽高。"""
    import math
    pixel_count = pixel_count / 4096
    w, h = aspect_ratio
    k = (pixel_count * w / h) ** 0.5
    width = int(math.floor(k)) * 64
    height = int(math.floor(k * h / w)) * 64
    return max(64, width), max(64, height)


def calculate_skip_cfg_above_sigma(w: int, h: int) -> float:
    return (w * h / 1011712) ** 0.5 * 19


def build_txt2img_params(
    *,
    positive: str,
    negative: str = "lowres",
    width: int = 832,
    height: int = 1216,
    steps: int = 28,
    cfg: float = 5.0,
    seed: int = 0,
    sampler: str = "k_euler",
    scheduler: str = "native",
    smea: str = "none",
    decrisper: bool = False,
    variety: bool = False,
    uncond_scale: float = 1.0,
    cfg_rescale: float = 0.0,
    limit_opus_free: bool = True,
    model: str = "nai-diffusion-4-5-curated",
) -> dict:
    """构建 NAI /ai/generate-image 的 parameters（txt2img）。seed=-1 表示本地生成一个随机数。"""
    if seed == -1:
        seed = random.randint(0, 2**32 - 1)
    width, height = calculate_resolution(width * height, (width, height))
    params = {
        "params_version": 1,
        "width": width,
        "height": height,
        "scale": cfg,
        "sampler": sampler,
        "steps": steps,
        "seed": seed,
        "n_samples": 1,
        "ucPreset": 3,
        "qualityToggle": False,
        "sm": (smea in ("SMEA", "SMEA+DYN")) and sampler != "ddim",
        "sm_dyn": (smea == "SMEA+DYN") and sampler != "ddim",
        "dynamic_thresholding": decrisper,
        "controlnet_strength": 1.0,
        "legacy": False,
        "add_original_image": False,
        "cfg_rescale": cfg_rescale,
        "noise_schedule": scheduler,
        "legacy_v3_extend": False,
        "uncond_scale": uncond_scale,
        "negative_prompt": negative,
        "prompt": positive,
        "reference_image_multiple": [],
        "reference_information_extracted_multiple": [],
        "reference_strength_multiple": [],
        "extra_noise_seed": seed,
        "v4_prompt": {
            "use_coords": False,
            "use_order": False,
            "caption": {"base_caption": positive, "char_captions": []},
        },
        "v4_negative_prompt": {
            "use_coords": False,
            "use_order": False,
            "caption": {"base_caption": negative, "char_captions": []},
        },
    }
    if sampler == "k_euler_ancestral" and scheduler != "native":
        params["deliberate_euler_ancestral_bug"] = False
        params["prefer_brownian"] = True
    if limit_opus_free:
        pixel_limit = 1024 * 1024
        if width * height > pixel_limit:
            params["width"], params["height"] = calculate_resolution(pixel_limit, (width, height))
        if steps > 28:
            params["steps"] = 28
    if variety:
        params["skip_cfg_above_sigma"] = calculate_skip_cfg_above_sigma(params["width"], params["height"])
    if sampler == "ddim" and "nai-diffusion-2" not in model:
        params["sampler"] = "ddim_v3"
    return params


def _parse_sse_image_stream(response) -> bytes | None:
    """解析 SSE 流，从 data 行中提取最终 PNG（base64 或 JSON 内 image/data 字段）。"""
    png_magic = b"\x89PNG"
    last_png = None
    buf = b""
    for line in response.iter_lines(decode_unicode=True):
        if line is None:
            continue
        if line.startswith("data:"):
            payload = line[5:].strip()
            if not payload:
                continue
            try:
                raw = base64.b64decode(payload, validate=True)
                if raw[:4] == png_magic:
                    last_png = raw
                continue
            except Exception:
                pass
            try:
                obj = json.loads(payload)
                b64 = obj.get("image") or obj.get("data") or obj.get("content")
                if isinstance(b64, str):
                    raw = base64.b64decode(b64, validate=True)
                    if raw[:4] == png_magic:
                        last_png = raw
            except Exception:
                pass
    return last_png


def post_generate_image(
    access_token: str,
    prompt: str,
    model: str,
    action: str,
    parameters: dict,
    timeout: int = 120,
    retry: int = 3,
    *,
    use_stream: bool = True,
) -> bytes:
    """调用 NAI 生成接口。use_stream=True 时用 /ai/generate-image-stream（SSE），否则用 /ai/generate-image（ZIP）。"""
    data = {"input": prompt, "model": model, "action": action, "parameters": parameters}
    req = requests
    if retry > 1:
        retries = Retry(
            total=retry,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["POST"],
        )
        session = requests.Session()
        session.mount("https://", HTTPAdapter(max_retries=retries))
        req = session
    url = f"{BASE_URL}/ai/generate-image-stream" if use_stream else f"{BASE_URL}/ai/generate-image"
    r = req.post(
        url,
        json=data,
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=timeout,
        stream=use_stream,
    )
    r.raise_for_status()
    if use_stream:
        png_bytes = _parse_sse_image_stream(r)
        if png_bytes is None:
            raise ValueError("流式响应中未解析到 PNG，请改用非流式接口或检查 API 返回格式")
        return png_bytes
    return r.content


def generate_txt2img(
    access_token: str,
    positive: str,
    negative: str = "lowres",
    width: int = 832,
    height: int = 1216,
    steps: int = 28,
    cfg: float = 5.0,
    seed: int = 0,
    sampler: str = "k_euler",
    scheduler: str = "native",
    smea: str = "none",
    decrisper: bool = False,
    variety: bool = False,
    uncond_scale: float = 1.0,
    cfg_rescale: float = 0.0,
    limit_opus_free: bool = True,
    model: str = "nai-diffusion-4-5-curated",
    timeout: int = 120,
    retry: int = 3,
    use_stream: bool = True,
) -> tuple[bytes, int]:
    """文生图：返回 (PNG 图片二进制, 实际使用的 seed)。use_stream=True 使用 /ai/generate-image-stream（SSE）。"""
    params = build_txt2img_params(
        positive=positive,
        negative=negative,
        width=width,
        height=height,
        steps=steps,
        cfg=cfg,
        seed=seed,
        sampler=sampler,
        scheduler=scheduler,
        smea=smea,
        decrisper=decrisper,
        variety=variety,
        uncond_scale=uncond_scale,
        cfg_rescale=cfg_rescale,
        limit_opus_free=limit_opus_free,
        model=model,
    )
    body = post_generate_image(
        access_token, positive, model, "generate", params, timeout, retry, use_stream=use_stream
    )
    if body[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(body)) as zf:
            name = zf.infolist()[0].filename
            png_bytes = zf.read(name)
    else:
        png_bytes = body
    return png_bytes, params["seed"]
