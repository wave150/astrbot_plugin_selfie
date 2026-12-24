"""Compatibility image-service adapter: one OpenAI-compatible primary + optional backup.

Transport concerns are isolated from message routing and world policies.
PhotoUseCase accepts any async generator with the same keyword contract.
This mixin uses host configuration/reference selectors; it does not send chat messages.
"""
import asyncio
import base64
import os
import re
import time
import aiohttp
from astrbot.api import logger
from .defaults import *
from .photo_trace import current_test
from .network import download_public_image, decode_image_base64
from .station_config import proxy_options, split_fallbacks

class ImageTransportMixin:
    def _api(self) -> tuple[str, str]:
        api_base = str(self._cfg("api_base", "") or "").strip().rstrip("/")
        api_key = str(self._cfg("api_key", "") or "").strip()
        if api_base and api_key:
            return api_base, api_key
        # 只使用在插件里显式配置的生图主站/副站，不再借用其他模型服务的凭据。
        return "", ""


    @staticmethod
    def _is_rate_limit_error(err) -> bool:
        """是不是「站点在限流」：这种错误重试只会更糟，应该直接跳过这一家。"""
        s = str(err or "").lower()
        for kw in ("temporarily unavailable", "rate limit", "rate_limit",
                   "too many requests", "429"):
            if kw in s:
                return True
        return False


    def _allow_text_only(self) -> bool:
        """是否允许「没有参考图也硬出图」（纯文生图）。默认 False —— 纯文生图根本不像她。"""
        return bool(self._cfg("allow_text_only", False))


    def _site_max_refs(self) -> int:
        """当前所有站点里能给到的最多参考图张数（单图站点=1）。"""
        try:
            trace = current_test.get()
            if trace and trace.model:
                return self._image_plan(trace.model)[0][2]
            sites = self._image_sites()
            return max((int(s[2]) for s in sites), default=2) if sites else 2
        except Exception:
            return 2


    def _image_sites(self) -> list:
        """生图站点列表：[(api_base, api_key, max_refs), ...]，主站在前、备用站在后。

        max_refs 用于常规参考图。线稿另附，具体人物和服装图由工作台槽位决定。
        """
        sites = []
        base, key = self._api()
        if base and key:
            try:
                mr = int(self._cfg("image_max_refs", 2) or 2)
            except Exception:
                mr = 2
            sites.append((base, key, max(0, mr)))
        b2 = str(self._cfg("api_base_backup", "") or "").strip().rstrip("/")
        k2 = str(self._cfg("api_key_backup", "") or "").strip()
        if b2 and k2:
            try:
                mr2 = int(self._cfg("image_max_refs_backup", 1) or 1)
            except Exception:
                mr2 = 1
            sites.append((b2, k2, max(0, mr2)))
        return sites


    def _image_plan(self, model: str) -> list:
        """Use each station's ordered choices; an empty backup model inherits the request."""
        sites = self._image_sites()
        plan = []
        trace = current_test.get()
        primary = bool(self._api()[0])
        for idx, (base, key, limit) in enumerate(sites):
            if idx == 0 and primary:
                choices = [model, *self._image_fallback_models()]
                kind = "primary"
            else:
                first = str(self._cfg("model_backup", "") or "").strip() or model
                raw = str(self._cfg("image_model_fallback_backup", "") or "").strip()
                choices = [first, *split_fallbacks(raw)]
                kind = "backup"
            if trace and trace.site != "auto":
                if kind != trace.site:
                    continue
                choices = [trace.model]
            plan.extend((base, key, limit, name, kind) for name in dict.fromkeys(choices)
                        if name and name != "-")
        return plan

    def _image_targets(self, model: str) -> list:
        return [row[:4] for row in self._image_plan(model)]

    def _image_fallback_models(self) -> list:
        """主模型抽风时依次降级的备用模型（配置 image_model_fallback，逗号分隔）。"""
        raw = str(self._cfg("image_model_fallback", "") or "").strip()
        if raw == "-":
            return []
        if raw:
            return split_fallbacks(raw)
        return list(DEFAULT_IMAGE_FALLBACK_MODELS)


    @staticmethod
    def _is_quota_error(err) -> bool:
        """这次失败是不是「没额度/没余额」——是的话回「手机没电了」而不是让她道歉。

        中转平台的写法比较杂：402 是明确的余额不足；额度耗光时也可能回 403，
        正文里带 Insufficient user quota / BALANCE_INSUFFICIENT 之类。
        """
        s = str(err or "").lower()
        # 注意：不要把裸 "403" 当成额度信号 —— 中转平台抽风时也用 403
        # （upstream_request_rejected），那属于「换条通道还能救」，不是没额度。
        for kw in ("balance_insufficient", "insufficient", "quota", "余额",
                   "402", "no credit", "credit_grants"):
            if kw in s:
                return True
        return False








    async def _generate_impl(self, prompt: str, model: str,
                        style: str | None = None,
                        negative_extra: list[str] | None = None,
                        extra_images: list[str] | None = None,
                        ref: str | None = None,
                        face_ref: str | None = None,
                        single_ref: str | None = None,
                        head_only: bool = False,
                        main_refs: tuple | list | None = None,
                        backup_refs: tuple | list | None = None,
                        pose_image: str = "") -> bytes:
        plan = self._image_plan(model)
        if not plan:
            if pose_image:
                raise ValueError("线稿参考特写需要配置可用的生图主站或副站")
            raise RuntimeError("没有配置生图站地址或密钥")
        last_err = None
        # 两次尝试之间拉开间隔（章鱼是因为请求过频被封的，别再猛打）
        try:
            gap = float(self._cfg("image_min_gap_seconds", 12))
        except Exception:
            gap = 12.0
        # Explicit requests such as cosplay can bypass the ordinary outfit planner.
        library_getter = getattr(self, "_ref_library", None)
        if (main_refs and main_refs != backup_refs and callable(library_getter)
                and any(kind == "backup" and limit > 1 for _, _, limit, _, kind in plan)
                and library_getter().follows_main()):
            backup_refs = main_refs
        dead_sites = set()
        for (base, key, max_refs, mdl, kind) in plan:
            if base in dead_sites:
                continue
            wait = gap - (self.clock.time() - float(getattr(self, "_last_img_at", 0) or 0))
            if wait > 0:
                await asyncio.sleep(min(wait, gap))
            self._last_img_at = self.clock.time()
            host = re.sub(r"^https?://", "", base).split("/")[0]
            try:
                started = time.monotonic()
                # 工作台「参考图」页显式配了站点参考图：按站点直接给，不再自动挑
                site_refs = tuple(main_refs or ()) if kind == "primary" \
                    else tuple(backup_refs or ())
                suffix = "_backup" if kind == "backup" else ""
                image = await self._generate_openai(
                    prompt, mdl, base, key, extra_images, style, 1, max_refs,
                    ref=ref, face_ref=face_ref, single_ref=single_ref,
                    head_only=head_only, refs=site_refs or None,
                    proxy_mode=self._cfg("image_proxy_mode" + suffix, "直连"),
                    proxy_url=self._cfg("image_proxy_url" + suffix, ""),
                    **({"test_site": kind, "test_negative": negative_extra}
                       if current_test.get() is not None else {}),
                    **({"pose_image": pose_image} if pose_image else {}),
                )
                logger.info(
                    f"[selfie] 生图成功 {host} / {mdl}，用时 {time.monotonic() - started:.1f}s"
                )
                return image
            except Exception as e:
                # 额度不足 / key 失效：换站换模型都没用，直接上抛
                if self._is_quota_error(e) or "HTTP 401" in str(e):
                    raise
                last_err = e
                logger.warning(f"[selfie] {host} / {mdl} 失败（{str(e)[:70]}）")
                if self._is_rate_limit_error(e):
                    dead_sites.add(base)
                    logger.warning(f"[selfie] {host} 在限流，跳过这家剩下的尝试")
        raise last_err or RuntimeError("生图失败")




    def _openai_refs(self, style, extra_images=None, max_refs=2,
                     ref: str | None = None, face_ref: str | None = None,
                     single_ref: str | None = None,
                     head_only: bool = False,
                     refs: tuple | list | None = None):
        """这次 /images/edits 要贴的（主参考图, 附加脸部参考图）。

        - refs 有值（工作台「参考图」页按站点配好的图片）：直接按顺序贴，
          按站点张数上限截断，不再自动补图。
        - 换装（head_only）：衣服由提示词决定，参考图只贴头部——多图站点贴
          「正脸 + 侧头」，单图站点只贴正脸；不再自动补全身照或脸部特写。
        - 多图站点：主参考图 + 脸部参考图；cos 双图时脸让位给角色图。
        - 单图站点：
          · 睡觉房间优先贴素颜三视图（face_ref），夜里卸妆的脸最重要；
          · 其它时候贴 single_ref，没有再用 ref。
        """
        extra = [x for x in (extra_images or []) if x]
        explicit = [str(x) for x in (refs or ()) if x]
        if explicit:
            chosen = explicit[:max(1, int(max_refs))]
            return chosen[0], (chosen[1] if len(chosen) > 1 else "")
        if head_only:
            primary = ref or face_ref or ""
            if max_refs < 2:
                return primary, ""
            return primary, (face_ref if (ref and face_ref) else "")
        if max_refs < 2:
            if face_ref:
                return face_ref, ""
            return (single_ref or ref or ""), ""
        primary = ref or ""
        face = ""
        if not (extra and primary):
            face = face_ref or ""
        return primary, face

    async def _generate_openai(self, prompt: str, model: str,
                               api_base: str, api_key: str,
                               extra_images: list[str] | None = None,
                               style: str | None = None,
                               max_attempts: int = 6,
                               max_refs: int = 2,
                               ref: str | None = None,
                               face_ref: str | None = None,
                               single_ref: str | None = None,
                               head_only: bool = False,
                               refs: tuple | list | None = None,
                               pose_image: str = "",
                               proxy_mode: str = "直连", proxy_url: str = "",
                               test_site: str = "", test_negative=None) -> bytes:
        """标准 OpenAI 图片接口：有参考图走 /images/edits，否则 /images/generations。

        参考图按风格选：二次元版贴二次元三视图，真人版贴真人三视图（真人版再多贴一张脸部特写）。
        ref / face_ref 有值时优先用它们（低温日冬装参考图、睡觉房间素颜脸部参考图），
        不再按风格自动挑；调用方保证路径存在。单图站点只贴一张时，睡觉房间优先
        贴素颜三视图（见 ``_openai_refs``）。
        中转平台/上游会随机返回 400 upstream_request_rejected 或 5xx（同一请求 400 之后重发就能 200），
        所以这里带重试 + 换站；**有参考图时不再退回纯文生图**（纯文生图不像她），
        只有一张参考图都找不到、或显式打开 allow_text_only 时才走 /images/generations。
        """
        size = str(self._cfg("image_size", DEFAULT_OPENAI_SIZE) or DEFAULT_OPENAI_SIZE)
        headers = {"Authorization": "Bearer " + api_key, "User-Agent": BROWSER_UA}
        # 单次请求最多等 3 分钟：实测健康时一张图约 40 秒，超过 3 分钟基本是上游
        # 排队/卡住。超时就换下一个模型/副站，别让一张图把 10 分钟全耗在同一条链路上。
        timeout = aiohttp.ClientTimeout(total=180)
        pose_uploads = None
        if pose_image:
            # The request already resolved the site's combined or separate
            # character references. A pose is always an additional upload.
            characters = tuple(dict.fromkeys(str(x) for x in refs or () if x))
            if not characters:
                if max_refs == 1 and single_ref:
                    characters = (single_ref,)
                else:
                    characters = tuple(dict.fromkeys(x for x in (face_ref, ref) if x))
                    if not characters and single_ref:
                        characters = (single_ref,)
            if not characters:
                raise RuntimeError("线稿参考特写缺少本人身份参考图，禁止纯文生图")
            if len(characters) > 2 or pose_image in characters:
                raise ValueError("线稿需要一张合成参考图或两张独立参考图，另加一张动作线稿")
            identity = characters[0]
            upload_paths = [(identity, "本人身份参考图"), (pose_image, "线稿参考图")]
            if len(characters) == 2:
                upload_paths.append((characters[1], "服装参考图"))
            pose_uploads = []
            for path, label in upload_paths:
                try:
                    with open(path, "rb") as fh:
                        content = fh.read()
                    if not content:
                        raise ValueError("empty image")
                except Exception as e:
                    raise RuntimeError(f"线稿参考特写{label}读取失败，禁止降级生成") from e
                pose_uploads.append((path, content))
            ref, face_ref = identity, pose_image
        else:
            ref, face_ref = self._openai_refs(style, extra_images, max_refs,
                                              ref=ref, face_ref=face_ref,
                                              single_ref=single_ref, head_only=head_only,
                                              refs=refs)
        # 0 = 连接异常；400/403 = 中转平台随机的 upstream_request_rejected（同一提示词重试可过）
        # 实测同一个请求 400 之后立刻重发就能 200，所以多给几次机会、退避时间也拉长
        retryable = {0, 400, 403, 408, 425, 429, 500, 502, 503, 504}
        max_attempts = max(1, int(max_attempts))
        backoff = (4, 8, 16, 24, 36)
        options = proxy_options(proxy_mode, proxy_url)
        async with aiohttp.ClientSession(timeout=timeout, headers=headers, **options) as session:

            trace = current_test.get()

            async def send(endpoint, uploads, **kwargs):
                row = None
                if trace is not None:
                    row = trace.record(site=test_site, model=model, prompt=prompt, size=size,
                                       endpoint=endpoint, uploads=uploads, style=style,
                                       negative=test_negative)
                try:
                    async with session.post(api_base + endpoint, **kwargs) as resp:
                        if row is not None:
                            row["http"] = resp.status
                        return resp.status, await resp.json(content_type=None)
                except (Exception, asyncio.CancelledError) as exc:
                    if row is not None:
                        row["error"] = type(exc).__name__
                    raise

            async def post_generations():
                return await send("/images/generations", (),
                                  json={"model": model, "prompt": prompt, "size": size, "n": 1})

            async def post_edits():
                form = aiohttp.FormData()
                form.add_field("model", model)
                form.add_field("prompt", prompt)
                form.add_field("size", size)
                form.add_field("n", "1")
                imgs = ([path for path, _ in pose_uploads] if pose_uploads is not None
                        else [ref] + ([face_ref] if face_ref else []))
                if not pose_image:
                    imgs += [x for x in (extra_images or []) if x and os.path.exists(x)]
                if not pose_image and len(imgs) > max_refs:
                    raise RuntimeError(f"当前服务最多支持 {max_refs} 张参考图，本次需要 {len(imgs)} 张")
                uploaded = []
                inputs = []
                for idx, img_path in enumerate(imgs):
                    try:
                        if pose_uploads is not None:
                            img_bytes = pose_uploads[idx][1]
                        else:
                            with open(img_path, "rb") as fh:
                                img_bytes = fh.read()
                    except Exception as e:
                        if idx == 0:
                            raise RuntimeError("当前角色身份参考图读取失败，禁止只使用服装参考图生成") from e
                        logger.warning("[selfie] 可选参考图读取失败，跳过该附加图片")
                        continue
                    uploaded.append(img_path)
                    filename = f"ref{idx}_{os.path.basename(img_path)}"
                    if trace is not None:
                        inputs.append((filename, img_bytes))
                    form.add_field(
                        "image[]" if pose_image else "image",
                        img_bytes,
                        filename=filename,
                        content_type="image/png",
                    )
                logger.info(
                    "[selfie] Image references in upload order: "
                    + ", ".join(os.path.basename(path) for path in uploaded)
                )
                return await send("/images/edits", inputs, data=form)

            status, data, mode = 0, {}, "generations"
            for attempt in range(1, max_attempts + 1):
                if ref:
                    try:
                        status, data = await post_edits()
                        mode = "edits"
                    except Exception as e:
                        logger.warning(f"[selfie] 参考图接口异常（第{attempt}次）: {e!r}")
                        status = 0
                    if status in (404, 405, 422):
                        if not pose_image and self._allow_text_only():
                            logger.warning(
                                f"[selfie] 参考图接口不可用（HTTP {status}），"
                                "allow_text_only 已开启，退回纯文生图"
                            )
                            status, data = await post_generations()
                            mode = "generations"
                        else:
                            logger.warning(
                                f"[selfie] 参考图接口不可用（HTTP {status}），"
                                "不退回纯文生图（那玩意不像她），按失败处理"
                            )
                else:
                    if not self._allow_text_only():
                        raise RuntimeError("还没有可用的参考图：请打开插件页「自拍工作台 → 参考图」，上传并填好主站 / 副站参考图，再回来拍照")
                    status, data = await post_generations()
                    mode = "generations"
                if status == 200:
                    break
                if status not in retryable:
                    break
                logger.warning(
                    f"[selfie] 生图失败（第{attempt}/{max_attempts}次, HTTP {status}），"
                    f"重试: {str(data)[:120]}"
                )
                if (ref and mode == "edits" and attempt == max_attempts
                        and not pose_image and self._allow_text_only()):
                    logger.warning(
                        "[selfie] 参考图路线连续失败，allow_text_only 已开启，退回纯文生图再试一次"
                    )
                    status, data = await post_generations()
                    mode = "generations"
                    if status == 200:
                        break
                # 逐渐拉长间隔，尽量别在同一个「上游抽风窗口」里连撞
                await asyncio.sleep(backoff[min(attempt - 1, len(backoff) - 1)])

            if status == 401:
                raise RuntimeError("API Key 无效或已失效（HTTP 401）")
            if status == 402:
                raise RuntimeError("BALANCE_INSUFFICIENT: 生图账户余额不足（HTTP 402）")
            if status == 429:
                raise RuntimeError("生图接口限流（HTTP 429），稍后再试")
            if status != 200:
                raise RuntimeError(f"生图失败 HTTP {status}: {str(data)[:300]}")

            item = ((data.get("data") or [{}])[0] or {})
            logger.info(
                f"[selfie] 生图完成 provider=openai model={model} size={size} mode={mode}"
            )
            if item.get("b64_json"):
                return decode_image_base64(item["b64_json"])
            url = item.get("url")
            if not url:
                raise RuntimeError(f"生图失败，没有返回图片: {str(data)[:300]}")
            # Download on an independent, unauthenticated session; never send the API key to a CDN.
            return await download_public_image(url)



