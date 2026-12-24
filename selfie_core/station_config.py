"""Station-specific OpenAI model discovery and settings for the authenticated workspace."""
import asyncio
import json
import re

import aiohttp

from .defaults import DEFAULT_IMAGE_FALLBACK_MODELS, DEFAULT_SELFIE_MODEL, DEFAULT_QZONE_MODEL
from .network import _PublicResolver, _validated_url
from yarl import URL

SUFFIX = {"primary": "", "backup": "_backup"}


class StationError(ValueError):
    """Public messages only. Never forward upstream response bodies or credentials."""


def _base(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 1024:
        raise StationError("请填写 API 根地址，例如 https://example.com/v1")
    base = value.strip().rstrip("/")
    try:
        url = _validated_url(base)
    except ValueError:
        raise StationError("请填写有效的生图站地址，密钥请放在单独的输入框") from None
    if url.scheme != "https" or url.query_string or "#" in base or "?" in base or "\\" in base:
        raise StationError("请使用不含查询参数和片段的 HTTPS 根地址")
    if url.path.endswith(("/models", "/images/edits", "/images/generations")):
        raise StationError("请填写 API 根地址，去掉末尾的模型或生图接口路径")
    return base


def proxy_options(mode, address):
    """Build one station's HTTP options without touching process-wide settings."""
    if mode == "直连":
        return {"trust_env": False}
    if mode == "系统代理":
        return {"trust_env": True}
    if mode != "自定义代理":
        raise StationError("请选择有效的代理方式")
    try:
        url = URL(address)
        if (url.scheme not in ("http", "https") or not url.host or not url.port
                or url.user is not None or url.password is not None
                or url.path != "/" or url.query_string or url.fragment):
            raise ValueError
    except (TypeError, ValueError):
        raise StationError("请填写 HTTP 或 HTTPS 代理地址及端口，不含账号、密码或路径") from None
    return {"trust_env": False, "proxy": str(url)}


def split_fallbacks(raw):
    """Older configs use delimited IDs. Preserve spaces within catalog IDs."""
    if raw.startswith("["):
        try:
            items = json.loads(raw)
            if isinstance(items, list) and all(_model(x) for x in items):
                return items
        except ValueError:
            pass
    return [x for x in re.split(r"[,，、\s]+", raw) if x and x != "-"]


def _model(value):
    return (isinstance(value, str) and 0 < len(value) <= 256 and value.isprintable()
            and value == value.strip() and value != "-")


def _settings(conf, site):
    suffix = SUFFIX[site]
    base = str(conf.get("api_base" + suffix) or "").strip().rstrip("/")
    if base:
        try:
            base = _base(base)
        except StationError:
            base = ""
    raw = str(conf.get("image_model_fallback" + suffix) or "").strip()
    fallbacks = split_fallbacks(raw)
    if not raw and not suffix:
        fallbacks = list(DEFAULT_IMAGE_FALLBACK_MODELS)
    model = str(conf.get("model" + suffix) or ("" if suffix else DEFAULT_SELFIE_MODEL))
    proxy = str(conf.get("image_proxy_url" + suffix) or "").strip()
    if proxy:
        try:
            proxy_options("自定义代理", proxy)
        except StationError:
            proxy = ""
    return {"proxy_mode": conf.get("image_proxy_mode" + suffix) or "直连", "proxy_url": proxy,
            "base": base, "has_key": bool(conf.get("api_key" + suffix)), "model": model,
            "fallbacks": list(dict.fromkeys(x for x in fallbacks if x != model)),
            "qzone": str(conf.get("qzone_model") or DEFAULT_QZONE_MODEL) if not suffix else ""}


async def discover(base, key, *, proxy_mode="直连", proxy_url=""):
    """Fetch the catalog without following redirects or making an image request."""
    options = proxy_options(proxy_mode, proxy_url)
    resolver = _PublicResolver() if proxy_mode == "直连" else None
    try:
        connector = aiohttp.TCPConnector(resolver=resolver, use_dns_cache=False) if resolver else None
        async with aiohttp.ClientSession(connector=connector, **options,
                                         timeout=aiohttp.ClientTimeout(total=15, connect=8)) as client:
            async with client.get(base + "/models", allow_redirects=False,
                                  headers={"Authorization": "Bearer " + key}) as response:
                if response.status in (401, 403):
                    raise StationError(f"HTTP {response.status}，请检查密钥、分组和模型列表权限")
                if response.status == 404:
                    raise StationError("HTTP 404，请核对地址是否需要 /v1，或手动填写模型")
                if response.status != 200:
                    raise StationError(f"获取模型失败（HTTP {response.status}），未改动配置")
                data = bytearray()
                async for part in response.content.iter_chunked(65536):
                    data.extend(part)
                    if len(data) > 4 * 1024 * 1024:
                        raise StationError("模型列表过大，请手动填写")
                obj = json.loads(data)
    except StationError:
        raise
    except asyncio.TimeoutError:
        raise StationError("连接或读取超时，请检查站点网络，原配置未变") from None
    except (aiohttp.ClientError, OSError):
        raise StationError("无法连接生图站，请检查域名、证书和网络") from None
    except (ValueError, RecursionError):
        raise StationError("返回内容不是有效模型列表，请检查 API 根地址") from None
    finally:
        if resolver:
            await resolver.close()
    rows = obj.get("data") if isinstance(obj, dict) else obj
    if not isinstance(rows, list):
        raise StationError("接口未返回模型列表，请检查站点兼容性")
    ids = [row.get("id") if isinstance(row, dict) else row for row in rows]
    models = list(dict.fromkeys(x for x in ids if _model(x) and key not in x))
    if not models:
        raise StationError("该密钥未列出可用模型，可手动填写模型 ID")
    return models


COMMON = {"image_size": "1024x1792", "image_min_gap_seconds": 12,
          "image_max_refs": 2, "image_max_refs_backup": 1, "allow_text_only": False}


def _common(conf):
    return {key: conf.get(key, value) for key, value in COMMON.items()}


def _save(conf, update):
    old = dict(conf)
    try:
        conf.save_config(update)
    except Exception:
        for field in update:
            if field in old:
                conf[field] = old[field]
            else:
                conf.pop(field, None)
        raise StationError("保存失败，请检查插件配置文件写入权限") from None


async def handle(host, action, payload):
    conf = host.conf
    if action == "station_settings":
        return {**{site: _settings(conf, site) for site in SUFFIX}, "common": _common(conf)}
    if action == "station_common":
        if payload.get("previous") != _common(conf):
            raise StationError("通用设置已变化，请刷新工作台后重试")
        values = payload.get("values")
        if not isinstance(values, dict) or set(values) != set(COMMON):
            raise StationError("通用设置不完整")
        size = values["image_size"]
        if not isinstance(size, str) or not re.fullmatch(r"auto|[1-9][0-9]{0,4}x[1-9][0-9]{0,4}", size):
            raise StationError("尺寸请填宽x高，例如 1024x1792，或填 auto")
        for field in ("image_max_refs", "image_max_refs_backup"):
            if type(values[field]) is not int or values[field] < 1:
                raise StationError("参考图上限应为大于零的整数")
        gap = values["image_min_gap_seconds"]
        if type(gap) is not int or gap < 0 or type(values["allow_text_only"]) is not bool:
            raise StationError("间隔须为非负整数，无图生成须为开关值")
        _save(conf, values)
        return _common(conf)
    site = payload.get("site")
    if not isinstance(site, str) or site not in SUFFIX:
        raise StationError("请选择主站或副站")
    suffix = SUFFIX[site]
    current = _settings(conf, site)
    if action == "station_clear":
        if payload.get("previous") != current or payload.get("confirm") is not True:
            raise StationError("请核对站点后确认清除")
        _save(conf, {"api_base" + suffix: "", "api_key" + suffix: ""})
        return _settings(conf, site)
    base = _base(payload.get("base"))
    key = payload.get("key", "")
    if not isinstance(key, str):
        raise StationError("无效的密钥")
    key = key.strip()
    if not key and base == current["base"]:
        key = str(conf.get("api_key" + suffix) or "").strip()
    if not key or not key.isascii() or not key.isprintable() or len(key) > 4096:
        raise StationError("请填写本站密钥。更换地址后需重新输入密钥")
    mode = payload.get("proxy_mode", current["proxy_mode"])
    address = payload.get("proxy_url", current["proxy_url"])
    if not isinstance(address, str) or len(address) > 1024:
        raise StationError("代理地址无效")
    address = address.strip() if mode == "自定义代理" else current["proxy_url"]
    proxy_options(mode, address)
    if action == "station_models":
        return {"models": await discover(base, key, proxy_mode=mode, proxy_url=address)}
    if action != "station_save" or payload.get("previous") != current:
        raise StationError("配置已变化，请刷新本页后再保存")
    model = payload.get("model")
    fallback = payload.get("fallbacks")
    if not _model(model) and not (suffix and model == ""):
        raise StationError("请填写有效的主力模型 ID")
    if not isinstance(fallback, list) or len(fallback) > 20 or not all(map(_model, fallback)):
        raise StationError("请检查备用模型 ID，最多可设 20 个")
    if model in fallback or len(set(fallback)) != len(fallback):
        raise StationError("主力和备用模型不能重复")
    encoded = ", ".join(fallback)
    if split_fallbacks(encoded) != fallback:
        encoded = json.dumps(fallback, ensure_ascii=False)
    update = {"image_proxy_mode" + suffix: mode, "image_proxy_url" + suffix: address,
              "api_base" + suffix: base, "api_key" + suffix: key, "model" + suffix: model,
              "image_model_fallback" + suffix: encoded or ("" if suffix else "-")}
    if not suffix:
        if not _model(payload.get("qzone")):
            raise StationError("请填写空间配图模型")
        update["qzone_model"] = payload["qzone"]
    _save(conf, update)
    return _settings(conf, site)
