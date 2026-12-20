"""Request-local photo tool. Never register it in AstrBot's global tool list."""
from __future__ import annotations

import re
from collections import OrderedDict
from copy import copy
from dataclasses import dataclass
from time import monotonic

NAME = "ta_photo"
PRIVATE = "仅私聊"
ALL = "私聊和群聊"
_PENDING = "astrbot_plugin_selfie.pending"
_OFFERED = "astrbot_plugin_selfie.offered"
_ACK = "astrbot_plugin_selfie.reply"

# Exact commands keep their old fast path. A substring like "看看你" is
# ambiguous, and even "再来一张" might refer to a card or a previous meme.
_DIRECT = re.compile(
    r"(?:(?:真人|写实|二次元|动漫|玩偶|毛绒玩具|公仔|fumo|二头身)(?:风格)?\s*)?"
    r"(?:(?:来|拍|发)?(?:一?张|个)?(?:自拍照?|特写)(?:一张)?|拍(?:一?张|个)照片?|"
    r"(?:来|发)张照片|特写\s*pm|pm\s*特写|摸摸|捏捏|戳戳|揉揉|拍拍|"
    r"随机(?:衣服|换装)(?:自拍|特写|互动)|"
    r"(?:随机(?:东方|原神|鸣潮|皮套人|vtuber|vtb)?|(?:东方|原神|鸣潮|皮套人)随机)\s*cos(?:play)?)"
    r"[吧呀嘛啊啦哦～~！!。 ]*", re.I
)
# These turns may still get an ordinary chat reply, but no paid tool.
_VETO = re.compile(
    r"(?<![能想要可])(?:别|不要|不想|不用|不许|不准|不必|无需|禁止|停止|取消|不能|不再|先不|没让你|没叫你|不)"
    r"(?:再|给我|让你|帮我|叫你|看|要|去|继续|给|新|发|来|一张|张|\s){0,5}"
    r"(?:自拍|拍|特写|照相|照片|生图|出图|生成|发图|换装|互动|cos|摸摸|捏捏|戳戳|揉揉|拍拍)|"
    r"(?:自拍|特写|拍照|生图|出图|互动照).{0,6}(?:算了|取消|免了|不要了)|"
    r"(?:重发|再发一遍|再发一次|发原图|发旧图|原图发|发回原图|转发)|"
    r"(?:刚才|上次|之前|刚刚|原来|昨天)(?:发的|的)?那张.{0,6}再发|"
    r"(?:这|那|刚才那|你这|你那)张(?:自拍照?|特写|照片|图)?(?:也|拍得|真|的|好|可|太|很|是|挺){0,6}"
    r"(?:好看|漂亮|好可爱|可爱|棒|不错|有意思|好美|帅|美)(?:了|啊|呀|吧|耶|呢|啦|[。！!～~ ])*$|"
    r"^(?:算了|不用了?|别了|停下|取消|不要了?|不必了)[呀吧啊。!！~～ ]*$", re.I
)
_SLOT = re.compile(r"[\w·・\- ]{1,24}")
_RESERVED = re.compile(r"admin|发空间|说说|学习衣服|学习造型|指令帮助|揭晓答案|特写pm", re.I)

STYLES = {"真人": "realistic", "二次元": "anime", "玩偶": "doll"}
KINDS = {"自拍": "selfie", "特写": "closeup", "互动": "interact"}
RANDOM_COS = ("随机", "随机东方", "随机原神", "随机鸣潮", "随机皮套人")


@dataclass(frozen=True)
class PhotoChoice:
    kind: str
    action: str = ""
    style: str = ""
    outfit: str = ""
    cos: str = ""
    reply: str = ""


def parse_choice(args: dict) -> PhotoChoice | None:
    if args.keys() - {"kind", "style", "action", "outfit", "cos", "reply"}:
        return None
    if any(not isinstance(v, str) for v in args.values()):
        return None
    args = {k: v.strip() for k, v in args.items()}
    kind = KINDS.get(args.get("kind"))
    style = args.get("style", "")
    if not kind or (style and style not in STYLES):
        return None
    action, outfit, cos = (args.get(k, "") for k in ("action", "outfit", "cos"))
    for field in (action, outfit, cos):
        if field and (not _SLOT.fullmatch(field) or _RESERVED.search(field)):
            return None
    if outfit and cos:
        return None
    if cos.startswith("随机") and (cos not in RANDOM_COS or kind != "selfie"):
        return None
    if kind == "interact":
        if not action and outfit != "随机":
            return None
    elif action:
        return None
    reply = args.get("reply", "")
    if len(reply) > 80 or any(x in reply for x in ("[CQ:", "://", "\n", "<", ">")):
        reply = ""
    return PhotoChoice(kind, action, STYLES.get(style, ""), outfit, cos, reply)


def make_tool(handler):
    from astrbot.core.agent.tool import FunctionTool

    return FunctionTool(
        name=NAME, handler=handler, handler_module_path=handler.__module__,
        description=(
            "仅当当前发言人要你现在拍新照片时调用一次，结合前文理解省略。拉近镜头用特写。"
            "闲聊、夸图、转述、拒拍、要旧图不调用。不确定先问。调用时只在reply里自然接话。"
        ),
        parameters={
            "type": "object", "required": ["kind"],
            "properties": {
                "kind": {"type": "string", "enum": list(KINDS)},
                "action": {"type": "string", "description": "互动动作，如摸摸、捏捏、戳戳、揉揉、拍拍"},
                "style": {"type": "string", "enum": list(STYLES)},
                "outfit": {"type": "string", "description": "仅要求换装时填衣名或随机"},
                "cos": {"type": "string", "description": "扮演填角色名，猜角色填随机，可接东方/原神/鸣潮/皮套人"},
                "reply": {"type": "string", "description": "拍前用你的口吻回一句，不加咔嚓"},
            },
        },
    )


def _identity(event):
    msg_id = getattr(getattr(event, "message_obj", None), "message_id", None)
    return (event.unified_msg_origin, str(event.get_sender_id()), str(msg_id or ""))


class PhotoContext:
    def __init__(self, mode, tool):
        self.mode = mode
        self.tool = tool
        self.seen = OrderedDict()

    def in_scope(self, event):
        return self.mode == ALL or (self.mode == PRIVATE and event.is_private_chat())

    @staticmethod
    def addressed(event, text, name):
        if str(event.get_self_id()) == str(event.get_sender_id()):
            return False
        if event.is_private_chat() or (name and name in text):
            return True
        # AstrBot strips configured wake prefixes from event.message_str.
        # Check the original plain segments, not text inside a quoted reply.
        for part in event.get_messages():
            if type(part).__name__ == "At" and str(part.qq) == str(event.get_self_id()):
                return True
            if name and type(part).__name__ == "Plain" and name in part.text:
                return True
        return False

    def defer(self, event, text, name, preference):
        """Called only after the normal platform, addressing and state checks."""
        body = text.removeprefix(name).strip(" ，,：:") if name else text
        if not body or _VETO.search(body) or body.startswith(("/", "!", "！")):
            return True
        if _DIRECT.fullmatch(body):
            return False
        style, rest = preference
        if style and (not rest or body.startswith(("以后", "偏好", "画风", "风格", "自拍风格", "拍照风格"))):
            return False
        event.set_extra(_PENDING, (_identity(event), text))
        return True

    def attach(self, event, req, persona_manager):
        pending = event.get_extra(_PENDING)
        if not pending or event.is_stopped():
            return
        persona_id = event.get_extra("_trace_persona_id")
        if persona_id:
            persona = persona_manager.get_persona_v3_by_id(persona_id)
            if persona and persona.get("tools") is not None and NAME not in persona["tools"]:
                return
        if req.func_tool is None:
            from astrbot.core.agent.tool import ToolSet

            req.func_tool = ToolSet()
            req.func_tool.add_tool(self.tool)
        else:
            if req.func_tool.get_tool(NAME) is not None:
                return
            # Copy only the list. Existing tools and their schema validation are reused.
            local = copy(req.func_tool)
            local.tools = [*req.func_tool.tools, self.tool]
            req.func_tool = local
        event.set_extra(_OFFERED, True)

    def claim(self, event):
        """Consume once before the first await. Also cover duplicate adapter deliveries."""
        pending = event.get_extra(_PENDING)
        if not pending or not event.get_extra(_OFFERED) or event.is_stopped():
            return None
        event.set_extra(_PENDING, None)
        key, text = pending
        if key != _identity(event) or not self.in_scope(event):
            return None
        if key[-1] and key[-1] != "0":
            now = monotonic()
            while self.seen and next(iter(self.seen.values())) < now - 300:
                self.seen.popitem(last=False)
            if key in self.seen:
                return None
            self.seen[key] = now
            if len(self.seen) > 512:
                self.seen.popitem(last=False)
        return text

    @staticmethod
    def save_reply(event, reply):
        event.set_extra(_ACK, reply)

    @staticmethod
    def take_reply(event):
        reply = event.get_extra(_ACK)
        if reply:
            event.set_extra(_ACK, None)
        return reply
