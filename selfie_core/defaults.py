"""Legacy-compatible default preset and prompt templates. No runtime state.

Kept separate so reusable services do not embed a specific character.
"""
import re

PLUGIN_NAME = "astrbot_plugin_selfie"
QZONE_PLUGIN = "astrbot_plugin_qzone"

# 所有照片都要贴三视图人设，所以默认用带参考图能力的编辑模型
DEFAULT_SELFIE_MODEL = "gpt-image-2.5-flare"
DEFAULT_QZONE_MODEL = "gpt-image-2.5-flare"
DEFAULT_IMAGE_SIZE = "1080x1920"       # 硅基流动
DEFAULT_OPENAI_SIZE = "1024x1792"      # OpenAI 风格接口（≈9:16）
KOLORS_IMAGE_SIZE = "720x1280"
# 中转平台会拦 python 默认 UA，带浏览器 UA 才稳定
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
DAILY_LIMIT = 15             # 普通成员每人每天上限（按账号单独计数）
QZONE_DAILY_MAX = 2          # 空间说说每天最多发几张图（和成员额度无关）
DEFAULT_PROB = 0.7
QZONE_MIN_DAYS = 2
QZONE_MAX_DAYS = 4
# 自动发说说只落在白天时段：以前是「上次发完 + N 天」，时间点会一直卡在
# 第一次触发的那一刻（插件半夜启动就永远是半夜发），这里改成时段内随机。
QZONE_HOUR_START = 9
QZONE_HOUR_END = 22
SCENE_LOCK_SECONDS = 3600
WEATHER_CACHE_SECONDS = 1800
# 市内跨区移动时，有多大概率需要坐地铁/公交中转
MOVE_TRANSIT_PROB = 0.4
# 在旅行城市待够这么多秒才回常驻地（60 小时）
TRIP_STAY_SECONDS = 60 * 3600
# 高铁发车窗口：08~17 点整点发车。要 17 点发车，就得 16 点在车站（车站小时 = 发车 - 1）。
# 赶不上当天末班就改明早：07 点到车站、08 点发车。
BOARD_FROM_HOUR = 8
BOARD_TO_HOUR = 17
# 交通中转的场景描述（不是地点，不写进场景数据）
TRANSIT_DESC = {
    "train": (
        "高铁车厢内部，蓝灰色布面座椅、靠窗的小桌板、头顶的行李架，"
        "车窗外是飞速后退的田野和电线杆，车厢里有人小声说话、有人拉下遮光帘"
    ),
    "metro": (
        "地铁车厢内部，银色立杆上垂着一排吊环，车门上方电子报站屏亮着，"
        "车厢里人不算多，窗外是隧道里一节节的灯带"
    ),
    "bus": (
        "公交车车厢内部，蓝色塑料座椅、前后两根扶手杆、投币箱和刷卡机，"
        "车窗外的街景一格格往后退，报站屏在闪"
    ),
}
# 开车前必须在车站待满一小时。车站名和候车地点都来自这座城市生成的地点，
# 不再内置任何城市/车站名称。
DISTRICT_FILENAME = "districts.txt"
# 名字里带这些词的地点算「火车站/站前广场」：只有下一次行动确实是跨城时，
# 才允许被当成普通景点挑到（否则不该无缘无故去火车站）。
STATION_PLACE_HINTS = ("火车站", "站南广场", "站前广场", "候车", "进站口", "高铁站")
# 夜店穿搭（22 点后穿，和换装一起决定这张照片的样子）
CLUB_OUTFITS = (
    {"name": "哥特装", "desc": "黑色哥特风连衣裙，蕾丝荷叶边、束腰、黑色长筒袜和厚底马丁靴，"
                              "颈间一条银十字链，指甲涂黑"},
    {"name": "地雷妹", "desc": "地雷系装扮：黑色百褶短裙、白色荷叶边衬衫、粉色蝴蝶结领结、"
                              "黑色过膝袜配粉色玛丽珍鞋"},
    {"name": "y2k", "desc": "Y2K 千禧风：低腰不对称亮片吊带、宽松工装裤、细墨镜、"
                           "金属链条包和大耳环"},
    {"name": "视觉系", "desc": "视觉系造型：黑色皮衣配铆钉、渔网内搭、黑色皮裤和长靴，"
                              "妆容浓重、眼线拖到太阳穴"},
)
# 自拍记忆：保存最近多少张、给模型看几条、图片指纹匹配阈值（汉明距离，越小越严）
SELFIE_LOG_LIMIT = 80
SELFIE_MEMORY_ITEMS = 6
SELFIE_HASH_MATCH = 10
SELFIE_SCENE_FRESH_SECONDS = 7200
# 发图自述：每张照片发出去后让视觉模型看一眼，把「照片里有什么」记下来
SELFIE_NOTE_MAX_ITEMS = 4            # 跨会话最近照片最多补几条
SELFIE_NOTE_RECENT_SECONDS = 86400   # 只提最近 24 小时的照片
SELFIE_NOTE_TIMEOUT = 45             # 单张自述最长等多久（秒）
SELFIE_NOTE_PROMPT = (
    "这是你刚刚作为本人发出去的一张{kind}照片。请只客观描述照片里能看到的事实，"
    "供你之后回答别人关于这张照片的问题：\n"
    "1) 照片里有几个人、各自在什么位置（不用判断长得像不像谁——照片里的人就是你本人）；\n"
    "2) 你的姿势和手部动作（手在做什么、有没有比手势、两只手是不是都出镜）；\n"
    "3) 表情；4) 穿着（颜色、款式）；5) 背景/地点线索；\n"
    "6) 照片上的文字、时间戳、水印（有就原样读出来）；\n"
    "7) 明显不自然或容易被别人挑刺的地方（多余手指、两只手都在照片里、日期显示旧年份等）。\n"
    "用 80~160 字中文直接陈述，只写你确实看到的，不要猜、不要用“可能/似乎”。"
)

# 可核实的问题：只有被问到时才现查「现在在哪 / 在做什么 / 天气 / 今天做了什么」，
# 再往这一轮上下文里注入一段事实；平时不常驻，避免每轮都塞一长段背景拖慢回答。
LIFE_QUERY_PAT = re.compile(
    r"(?:在干嘛|干嘛呢|在干什么|干什么呢|干啥|干啥呢|在做什么|做什么呢|"
    r"忙什么|在忙什么|忙吗|忙不忙|忙啥|"
    r"在哪|在哪儿|在哪里|在哪呢|到哪里了|到哪了|什么地方|哪个城市|哪座城市|"
    r"天气|天气如何|什么天气|下雨|下雪|冷不冷|热不热|几度|气温|"
    r"几点|什么时间|今天几号|星期几|周几|"
    r"今天去哪|今天做了|今天(?:都|去|做|干|干吗|干嘛|吃|逛|玩)|"
    r"你的?(?:行程|日程|安排|计划)|今天.{0,8}(?:安排|计划)|行程|日程|"
    r"穿什么|穿的什么|什么衣服|"
    r"吃了吗|吃饭了吗|吃饭没|吃了什么|吃什么了|"
    r"住哪|睡哪)"
)

# 负面词（模型对「不要 XX」这种否定句理解很差，必须放在 negative_prompt 里）
DEFAULT_NEGATIVE_PROMPT = (
    "手机, 手持手机, 手机屏幕, 相机, 自拍杆, 第三人称视角, 路人视角, 别人在拍她, "
    "全身照, 远景, 白色背景, 纯色背景, 黑色背景, 影棚背景, 绿幕, 文字, 水印, logo, "
    "多余的手, 多出来的手臂, 扭曲的手指, 模糊, 低清晰度"
)

# 没有内置形象：长相、发型、默认衣服都来自工作台「参考图」页上传的图片。
# 没换装时整套衣服交给参考图，提示词里只写这一句。
DEFAULT_REF_OUTFIT_TEXT = "参考图里的这一身衣服（整套衣服、鞋袜和配饰都以参考图为准）"
DEFAULT_REF_OUTFIT_NAME = "参考图服装"
DEFAULT_REF_OUTFIT_CAPTION = "参考图里的这一身"

# ---------------- 服装库 ----------------
# 晚上/睡觉穿的睡衣：同一晚固定一套，不同晚上重新随机。
# 这几套的 desc 会直接进生图提示词，写法目标是「够色气但上游不拒」：
#   要 —— 细吊带、贴身裹住腰胯、领口松开、衣摆滑上去、露出一小截腰、裙子侧边开衩、
#         发丝落在肩上、缎面贴着皮肤的那道亮边（都是款式和材质，不是泳装词）
#   别要 —— 透肤 / 很短的裙摆 / 大片露肩 / 下摆盖到腿根 / 内衣内裤 / 比基尼
#         这几个词一出现上游就 upstream_request_rejected；同样的款换个说法就过。
# 只写衣服本身：姿势、动作、神态和光线来自动作库和场景库，不要写进睡衣描述。
SLEEPWEAR_SETS = [
    {
        "name": "黑色丝质吊带长睡裙",
        "desc": "黑色丝质长睡裙，两根细吊带挂在肩上，领口低开、松松地垮着，"
                "缎面从胸口一路贴着腰胯滑下去，裙摆落到脚踝，侧边开一道高衩",
    },
    {
        "name": "酒红色缎面睡衣",
        "desc": "酒红色缎面两件套睡衣，长袖衬衫式上衣，上面两颗扣子松开、衣领敞着，"
                "袖口宽宽地垂着，缎面贴着后背和腰，配同色长裤、裤腰松松垮垮",
    },
    {
        "name": "燕麦色宽松睡衣",
        "desc": "燕麦色纯棉睡衣衬衫，只扣住中间两颗扣子，宽大的衣摆滑到胯上，"
                "露出一小截腰，配同色宽松长裤、腰绳松着",
    },
    {
        "name": "淡黄色吊带背心短裤",
        "desc": "淡黄色吊带小背心配同色短裤，背心是短款、贴着上身、下沿在肚脐上面，"
                "露出一截腰和肚脐，肩带细",
    },
    {
        "name": "淡蓝格纹睡裙外搭衬衫",
        "desc": "淡蓝色细格纹吊带睡裙，细肩带、布料薄软地贴着身子，"
                "外面套一件敞开的淡黄色衬衫，衬衫从两肩滑下去、只挂在手臂上",
    },
    {
        "name": "淡蓝色比基尼外搭薄衬衫",
        "desc": "淡蓝色两件式泳衣，细肩带三角式上衣配高腰短裤、衣料带细闪和一道白色包边，"
                "外面套一件敞开的淡黄色薄衬衫，衬衫袖子挽到手肘",
    },
    {
        # 上游反复拒图时换这一套兜底（见 _night_sleepwear）；
        # 它同时也在默认列表里，用户可以在世界设置里改或删。
        "name": "浅灰纯棉睡衣",
        "desc": "浅灰色纯棉长袖睡衣套装，上衣配同色长裤，布料柔软，颜色干净",
    },
]
SAFE_NIGHT_WEAR_NAME = "浅灰纯棉睡衣"
# 学校不再强制换 JK：学校场景默认按参考图里的衣服拍。
# 「降温换冬装」改成参考图页的「当日平均气温低于 x℃」条件；节日衣服同理用日期条件。

# 主人说「摘掉帽子 / 脱掉外套」：只对管理员生效，这一张自拍里不出现对应物件
_OFF_VERB = (
    r"(摘掉|摘下来|摘下|摘了|脱掉|脱下来|脱下|脱了|去掉|拿掉|拿下来|"
    r"不戴|别戴|不要戴|不穿|别穿|不要穿)"
)
_HAT_NOUN = r"((汉堡(造型的|造型|形的)?)?帽子)"
_COAT_NOUN = r"(外套|外衣|夹克|风衣|棉袄|羽绒服|西装外套|校服外套|黄色外套|黄外套)"
HAT_OFF_PAT = re.compile(
    _OFF_VERB + r"[^。！？!?\n]{0,8}?" + _HAT_NOUN
    + r"|" + _HAT_NOUN
    + r"[^。！？!?\n]{0,8}?(摘掉|摘下来|摘下|摘了|脱掉|脱下来|脱下|脱了|取下|取下来|去掉|拿掉|拿下来|不要了)"
)
COAT_OFF_PAT = re.compile(
    _OFF_VERB + r"[^。！？!?\n]{0,8}?" + _COAT_NOUN
    + r"|" + _COAT_NOUN
    + r"[^。！？!?\n]{0,8}?(脱掉|脱下来|脱下|脱了|摘掉|摘下来|取下|取下来|去掉|拿掉|拿下来|不要了|不穿了)"
)

# 自拍提示词统一的开头语：睡觉 / 吃饭 / 事件只替换后面的构图与动作，不重复写这句。
SELFIE_SHOT_INTRO = "手机前置摄像头自拍的第一人称视角照片，9:16竖屏构图，"
DOLL_SELFIE_INTRO = "从自拍杆末端看向毛绒玩偶的自拍视角，9:16竖屏构图，"
DOLL_SELFIE_FRAMING = "近距离自拍，脸、上半身、握杆短手和手柄一起入镜，杆身斜着延伸出画面边缘："
DOLL_SELFIE_GRIP = "玩偶一只短手弯肘靠近身体握住自拍杆手柄，由杆身拉开镜头距离"
DOLL_SELFIE_RULE = (
    "\n自拍硬约束：短手自然握住手柄，手肘靠近躯干，保持原有二头身比例和短小四肢，"
    "不要把手臂伸向镜头，不拉长手臂或手指。拍摄设备只允许露出自拍杆手柄和一小段杆身，"
    "杆头与夹具在画外；整个画面（包括倒影）禁止出现手机、屏幕、手机壳或可见的相机。"
    "如果动作、场景或参考图与上述自拍要求冲突，以这条约束为准"
)

# 风格互斥：二次元动漫 / 写实真人 / 毛绒玩偶实物摄影（不要 2.5D 混合风格）
STYLE_ANIME = "anime"
STYLE_REALISTIC = "realistic"
STYLE_DOLL = "doll"
STYLE_ALIASES = {
    "anime": STYLE_ANIME, "二次元": STYLE_ANIME, "动漫": STYLE_ANIME,
    "日漫": STYLE_ANIME, "animation": STYLE_ANIME, "2d": STYLE_ANIME,
    "realistic": STYLE_REALISTIC, "real": STYLE_REALISTIC, "photo": STYLE_REALISTIC,
    "写实": STYLE_REALISTIC, "真人": STYLE_REALISTIC, "写实真人": STYLE_REALISTIC,
    "玩偶": STYLE_DOLL, "毛绒玩具": STYLE_DOLL, "公仔": STYLE_DOLL,
    "fumo": STYLE_DOLL, "二头身": STYLE_DOLL, "doll": STYLE_DOLL, "布偶": STYLE_DOLL,
}
# 显式提及玩偶风格；英文别名不区分大小写。
_DOLL_STYLE_ALIASES_RE = "|".join(
    re.escape(alias) for alias, style in STYLE_ALIASES.items() if style == STYLE_DOLL
)
DOLL_STYLE_PAT = re.compile(r"(?:" + _DOLL_STYLE_ALIASES_RE + r")", re.IGNORECASE)
STYLE_BLOCK = {
    STYLE_ANIME: (
        "整张照片的风格只能是纯二次元动漫：日系动画质感、清晰线稿、赛璐璐上色和动漫高光；"
        "人物是成年女性（二十岁上下，不是小女孩），身形比例按成年女性呈现；"
        "不要写实照片质感，不要真人，不要3D渲染，不要2.5D半写实。"
    ),
    STYLE_REALISTIC: (
        "整张照片的风格只能是写实真人照片：真人五官比例、真人皮肤质感和皮肤纹理、真实摄影光影、"
        "真实相机镜头的成像效果；"
        # 年龄锚点：不写「少女」时，泳装/死库水这类衣服会被模型拍成初中生，容易撞年龄审核
        "人物是成年女性（二十岁上下的大学生年纪，身材已经长开、不是小女孩，五官更成熟），"
        "不是少女也不是儿童；不要动漫大眼睛，不要动漫线条，不要插画平涂，"
        "不要3D渲染，不要2.5D半写实。"
    ),
    STYLE_DOLL: (
        "整张照片只能是毛绒玩偶实物摄影：主体是 fumo 风格的布偶公仔，不是真人；"
        "必须是短小二头身比例，大头、短躯干、短小布制四肢，五官由绣线刺绣呈现，"
        "毛绒布料纹理、填充棉体积和布料缝线清晰可见；"
        "服装与动作也按毛绒玩偶结构呈现，不是真人皮肤，不是真实人体或成人身形比例；"
        "背景与光影采用真实相机拍摄的实物照片质感，不是普通动漫插画，"
        "不要动漫线稿、赛璐璐平涂、3D渲染或2.5D半写实。"
    ),
}
STYLE_QUALITY = {
    STYLE_ANIME: "成像：精致的二次元插画质感，线条干净，照片清晰，高分辨率。",
    STYLE_REALISTIC: "成像：真实照片质感，皮肤真实，照片清晰锐利，高分辨率。",
    STYLE_DOLL: (
        "成像：毛绒玩偶实物摄影，短小二头身比例、绣线五官、毛绒布料与布料缝线清晰，"
        "真实摄影光影，高分辨率；不是真人皮肤或人体，不是普通动漫插画。"
    ),
}
STYLE_NEGATIVE_EXTRA = {
    STYLE_ANIME: "写实照片, 真人照片, 3D渲染, 2.5D, 半写实, 塑料质感",
    STYLE_REALISTIC: "动漫线条, 插画, 2D, 赛璐璐, 3D渲染, 2.5D, 半写实, 塑料质感",
    STYLE_DOLL: (
        "真人, 真人皮肤, 皮肤纹理, 毛孔, 真实人体, 成人身形比例, 修长四肢, "
        "普通动漫插画, 动漫线条, 2D, 赛璐璐, 平涂, 3D渲染, 2.5D, 半写实, "
        "塑料质感, 硬质手办"
    ),
}

SELFIE_PAT = re.compile(
    r"(自拍|自拍照|拍张照|拍张照片|拍一张照|拍一张|来一张|再拍一张|拍个照|来张照片|"
    r"发张照片|发张自拍|来张自拍|看看你|你长什么样|现在的样子)"
)

# ---------------- 「点菜」式换装衣柜 ----------------
# 只要求自拍 -> 默认穿参考图里的这一身；要求穿某套衣服（甚至没收录的）-> 就换那套
COSTUME_OUTFITS = {
    "女仆": "黑白女仆装：黑色连衣裙配白色荷叶边围裙、白色女仆头饰和过膝黑色丝袜",
    "护士": "白色护士服：白色短袖护士连衣裙、白色护士帽和白色及膝袜",
    "空姐": "空姐制服：深蓝色修身空姐外套配同色及膝裙、白色衬衫、红色丝巾和空姐小帽",
    "水手": "水手服：白色水手服上衣、蓝色领子和蓝色百褶裙",
    "女警": "女警制服：深蓝色女警制服外套、白色衬衫、深蓝色短裙和女警帽",
    "警察": "警察制服：深蓝色警察制服外套、白色衬衫和警帽",
    "教师": "教师职业装：米色针织开衫、白色衬衫、深色半身裙和细框眼镜",
    "秘书": "秘书 OL 装：白色衬衫、黑色西装外套、黑色包臀裙和黑色高跟鞋",
    "ol": "OL 职业装：白色衬衫、黑色西装外套、黑色包臀裙和黑色高跟鞋",
    "旗袍": "红色旗袍：立领盘扣修身旗袍，侧面开叉",
    "和服": "浅粉色浴衣和服：樱花图案的浴衣、红色腰带和木屐",
    "巫女": "巫女服：白色小袖上衣配红色袴裙，红色发带",
    "兔女郎": "兔女郎装：黑色紧身连体衣、白色领结、黑色兔耳发箍和连体马油黑色丝袜（油亮反光、薄款微透）",
    "猫娘": "猫娘装：黑色猫耳发箍、白色领圈和小铃铛、黑色连衣短裙",
    "洛丽塔": "洛丽塔裙：粉白配色蓬蓬洛丽塔连衣裙、白色蕾丝边和蝴蝶结发饰",
    "lolita": "洛丽塔裙：粉白配色蓬蓬洛丽塔连衣裙、白色蕾丝边和蝴蝶结发饰",
    "jk": "JK 校服：淡黄色 JK 校服西装外套、白色贴身衬衫和棕色百褶裙",
    "校服": "JK 校服：淡黄色 JK 校服西装外套、白色贴身衬衫和棕色百褶裙",
    # —— 点菜常见但以前没收录的 ——
    "泳衣": "动漫风泳衣：贴身的连体或分体泳装，露出肩膀和腿，布料带光泽",
    "泳装": "动漫风泳装：贴身的连体或分体泳装，露出肩膀和腿",
    "死库水": "日式学校泳装：深蓝色连体泳衣，胸前白色名牌",
    "比基尼": "淡蓝色比基尼泳装，简约款式",
    "婚纱": "白色婚纱：抹胸款白色婚纱，蓬蓬纱裙、蕾丝和头纱",
    "汉服": "浅色汉服：交领襦裙、大袖和飘带",
    "浴衣": "浅粉色浴衣：樱花图案、红色腰带和木屐",
    "礼服": "小礼服裙：修身剪裁的及膝礼服裙",
    "运动服": "运动服：宽松运动外套、运动短裤和运动鞋",
    "睡衣": "宽松睡衣套装：柔软的家居睡衣，长袖上衣和长裤",
    "女高中生": "JK 校服：淡黄色 JK 西装外套、白色贴身衬衫和棕色百褶裙",
    "魔法少女": "魔法少女装：粉色系蓬蓬短裙、白色蕾丝边、魔法棒和蝴蝶结",
    # —— 常见点菜但以前只有泛化描述的 ——
    "拉拉队": (
        "美式拉拉队服：彩色短款露脐运动上衣（胸前印队徽和字母）、同色百褶短裙、"
        "白色运动鞋和白袜，手里拿两把彩色绒球花"
    ),
    "芭蕾": (
        "芭蕾舞服：粉色吊带连体练功服配薄纱 tutu 短裙、粉色芭蕾舞鞋、"
        "长袜或绑带，头发盘成干净的丸子头"
    ),
    "体操": "体操服：紧身高叉连体体操服，带亮片和拼色，配白色体操袜",
    "韩服": "韩服：短上衣配高腰长裙，缎面材质、系带和刺绣花纹",
    "修女": "修女服：黑色长袍配白色领口和头巾，胸前挂十字架",
    "赛车": "赛车女郎服：紧身连体赛车服，拉链半开、贴布标和号码，配长手套",
    "军装": "军装：橄榄绿军装外套配同色短裙、腰带、肩章和军帽",
    "舞娘": "肚皮舞娘装：镶亮片的胸衣配流苏长裙，腰链和臂环",
    "公主裙": "公主裙：大摆蓬蓬礼服裙，缎面材质、蕾丝和蝴蝶结",
    "敬酒服": "敬酒服：红色修身旗袍式礼服，刺绣和开叉",
    "女巫": "女巫装：黑色小女巫短裙配尖顶帽、蕾丝和斗篷",
    # —— 第二批点菜 ——
    "瑜伽": (
        "瑜伽服：紧身运动内衣配高腰紧身瑜伽长裤（哑光弹力面料），"
        "露出腰腹，脚上瑜伽袜或赤脚，手里可拿瑜伽垫"
    ),
    "好利来": (
        "好利来蛋糕店员工制服：浅粉色短袖连衣裙配白色围裙、粉色贝雷帽、"
        "白色短袜和粉色工牌，干净整洁的店员工装"
    ),
    "哥特金属": (
        "哥特金属风：黑色皮质束腰马甲配黑色纱裙、银链和铆钉颈圈、"
        "黑色长手套、厚底马丁靴，暗黑金属质感的配饰"
    ),
    "燕尾服": (
        "燕尾服：黑色修身燕尾外套（身后有长长的燕尾）、白色衬衫、"
        "黑色领结或领巾、黑色西裤和皮鞋"
    ),
    "法国皇室": (
        "18 世纪法国宫廷礼服：洛可可风格，巨大的裙撑（panniers）撑开宽裙摆，"
        "缎面面料配繁复蕾丝、金线刺绣和蝴蝶结，低领口配蕾丝饰边，"
        "手持折扇，头发高盘并插羽毛发饰"
    ),
    "狱警": (
        "狱警制服：深蓝色短袖制服衬衫配肩章和胸章、深蓝色长裤、"
        "黑色腰带挂着对讲机和钥匙串、深蓝色警帽"
    ),
    "地雷系": (
        "地雷系少女装：黑色荷叶边上衣配黑色百褶短裙、黑色过膝袜或网袜、"
        "厚底黑色靴子、黑色蝴蝶结发饰，随身小挎包，暗黑可爱风"
    ),
    "秀禾服": (
        "秀禾服：红色中式婚纱，立领盘扣上衣配刺绣长裙，"
        "金线绣龙凤纹样，头戴凤冠或红色盖头"
    ),
    "精灵": "精灵装：浅绿色森林精灵短裙配藤蔓花环、尖耳（可选）、半透明薄纱披肩和花朵配饰",
    "恶魔": "恶魔装：黑色小恶魔短裙、红色尖角发饰、蝙蝠翅膀（可选）、尾巴装饰和黑色长袜",
    "天使": "天使装：白色短款天使裙配白色羽毛翅膀、光环发饰、金色饰品和白色长袜",
    "吸血鬼": "吸血鬼装：黑色哥特长裙配红色内衬、高领斗篷、深红唇色和尖牙（可选），银质十字架项饰",
    "机车皮衣": "机车皮衣：黑色皮夹克配白色 T 恤、黑色紧身裤、机车靴和铆钉腰带",
    "Y2K": "Y2K 千禧辣妹装：亮色短款吊带或露脐上衣、低腰阔腿裤或百褶迷你裙，配彩色发夹、大墨镜和粗链条饰品",
    "学院风": "学院风：米色针织背心配白色衬衫、格纹百褶裙、及膝袜和小皮鞋，配领结",
}
COSTUME_ALIASES = {
    "女仆装": "女仆", "女仆": "女仆",
    "护士服": "护士", "护士装": "护士", "护士": "护士",
    "空姐服": "空姐", "空姐装": "空姐", "空姐": "空姐",
    "水手服": "水手", "水手装": "水手",
    "女警服": "女警", "女警": "女警", "警服": "警察",
    "教师装": "教师", "老师装": "教师", "教师": "教师",
    "秘书装": "秘书", "秘书": "秘书", "ol装": "ol", "OL装": "ol",
    "旗袍": "旗袍", "和服": "和服", "浴衣": "浴衣",
    "巫女服": "巫女", "巫女": "巫女",
    "兔女郎装": "兔女郎", "兔女郎": "兔女郎",
    "猫娘装": "猫娘", "猫娘": "猫娘",
    "洛丽塔": "洛丽塔", "lolita": "lolita",
    "jk制服": "jk", "JK制服": "jk", "校服": "校服",
    "泳衣": "泳衣", "泳装": "泳装", "死库水": "死库水", "比基尼": "比基尼",
    "婚纱": "婚纱", "婚纱裙": "婚纱", "汉服": "汉服", "礼服": "礼服",
    "运动服": "运动服", "睡衣": "睡衣", "魔法少女": "魔法少女",
    "拉拉队服": "拉拉队", "拉拉队": "拉拉队", "啦啦队": "拉拉队", "啦啦队服": "拉拉队",
    "拉拉队装": "拉拉队", "拉拉队长": "拉拉队", "cheerleader": "拉拉队",
    "芭蕾舞服": "芭蕾", "芭蕾舞裙": "芭蕾", "芭蕾裙": "芭蕾", "芭蕾": "芭蕾",
    "芭蕾舞": "芭蕾", "ballet": "芭蕾", "tutu": "芭蕾",
    "体操服": "体操", "体操": "体操", "体操服裙": "体操",
    "韩服": "韩服", "朝鲜服": "韩服",
    "修女服": "修女", "修女": "修女",
    "赛车服": "赛车", "赛车女郎": "赛车",
    "军装": "军装", "军服": "军装", "军装裙": "军装",
    "舞娘装": "舞娘", "舞娘": "舞娘", "肚皮舞": "舞娘",
    "公主裙": "公主裙", "公主装": "公主裙",
    "敬酒服": "敬酒服", "敬酒礼服": "敬酒服",
    "女巫装": "女巫", "女巫": "女巫",
    "瑜伽服": "瑜伽", "瑜伽": "瑜伽", "yoga": "瑜伽", "运动内衣": "瑜伽",
    "好利来": "好利来", "好利来员工服": "好利来", "好利来制服": "好利来",
    "好利来工服": "好利来", "蛋糕店制服": "好利来",
    "哥特金属服": "哥特金属", "哥特金属": "哥特金属", "哥特服": "哥特金属",
    "哥特": "哥特金属", "gothic": "哥特金属",
    "燕尾服": "燕尾服", "燕尾": "燕尾服", "tuxedo": "燕尾服",
    "法国皇室服": "法国皇室", "皇室服": "法国皇室", "法国皇室": "法国皇室",
    "洛可可": "法国皇室", "宫廷服": "法国皇室", "宫廷礼服": "法国皇室",
    "18世纪": "法国皇室", "十八世纪": "法国皇室",
    "狱警服": "狱警", "狱警": "狱警", "狱警制服": "狱警",
    "地雷妹套装": "地雷系", "地雷妹": "地雷系", "地雷系": "地雷系",
    "地雷女": "地雷系", "地雷装": "地雷系",
    "秀禾服": "秀禾服", "秀禾": "秀禾服", "中式婚纱": "秀禾服",
    "精灵装": "精灵", "精灵": "精灵", "elf": "精灵",
    "恶魔装": "恶魔", "恶魔": "恶魔", "魅魔": "恶魔",
    "天使装": "天使", "天使": "天使",
    "吸血鬼装": "吸血鬼", "吸血鬼": "吸血鬼",
    "机车皮衣": "机车皮衣", "皮衣": "机车皮衣", "机车夹克": "机车皮衣",
    "y2k": "Y2K", "千禧辣妹": "Y2K", "辣妹装": "Y2K", "千禧装": "Y2K",
    "学院风": "学院风", "JK学院风": "学院风", "学院装": "学院风",
}
# 「换上 / 换成 / 穿 / 来一套」+ 名字 +（服 / 装 / 衣 / 裙 / 婚纱 …）
_COSTUME_RE = re.compile(
    r"(换装成|换装|换上|换成|穿成|穿上|穿|套上|来一套|来一身|来一件|来件|"
    r"来套|来条|来身|要穿|想穿|给我穿|要|想|扮成|cos成)"
    r"[^。！？!?\n]{0,8}?"
    r"([\u4e00-\u9fa5A-Za-z0-9·]{1,8}?"
    r"(?:制服|套装|服装|cos服|婚纱|汉服|比基尼|死库水|礼服|服|装|裙|衣|袍|裤|袜|甲))"
)
# 这些不是「换装」：只是默认装扮的组成部分 / 摘除指令用的词
_COSTUME_EXCLUDE = ("外套", "外衣")
# 预筛：句子里出现这些字眼才可能是在点衣服（"来张特写"这种不沾边的不必问模型）
_COSTUME_HINT_PAT = re.compile(
    r"(穿|换|套上|一身|一件|一条|一套|打扮|造型|look|"
    r"服|衣|裙|袍|裤|袜|甲|妆)"
)
# 外部衣柜文件：名字 | 别名,别名 | 衣服描述（改完保存即生效，按 mtime 自动重读）
COSTUME_FILENAME = "costumes.txt"
# 某些地点的「硬性要求」：模型对这些景点有强先验（比如大明宫默认拍成故宫红墙），
# 光在场景描述里写不够，必须放在提示词最后再压一遍。key 命中 desc/activity 就追加。
SCENE_HARD_NOTES = (
    ("大明宫", (
        "【硬性要求·墙面颜色】背景里出现的宫殿墙壁只能是金黄色／土黄色（夯土墙），"
        "屋顶是深灰色瓦。绝对不允许出现朱红色、暗红色、砖红色的墙壁，"
        "也不允许出现故宫那种红墙黄瓦的样式；墙一旦拍成红色这张就作废。"
    )),
)

COSTUME_ACK_FALLBACK = [
    "好，我去衣柜找那套衣服穿～",
    "等我翻一下衣柜，马上换给你看～",
    "我去找找那套，稍等一下～",
]
# 点菜换装的确认语：匹配到哪套就报哪套，让对方确认
COSTUME_CONFIRM = "我去找一件{name}，你要的是这个对吧"
# 名字本身已经以这些字结尾时，不再追加「衣服」
COSTUME_TAIL_CHARS = "服装衣裙袍裤袜甲帽"
# 让大模型做模糊匹配时的判断规则（只发这一段 + 衣柜 + 用户那句话）
COSTUME_MATCH_RULES = (
    "0. 先判断用户这句话是不是在要求换衣服。只是要自拍/特写、没说穿什么，"
    "就返回 {\"dress\": false}，不要硬凑一套。\n"
    "1. 先看衣柜里的名字和别名，有没有和用户说法直接对应或近义的"
    "（同义词、简称、俗称、外语、错别字都算匹配）。\n"
    "2. 用户没报名字、只描述款式/场景/职业/季节时（如「做饭时穿的那种」"
    "「医院里的」「冬天穿的衣服」），挑语义上最接近的一套。\n"
    "3. 只能从衣柜里已有的名字里选，\"match\" 必须原样照抄衣柜里的名字，不许编造。\n"
    "4. 只有确实对不上任何一套时，才判为无匹配，并为这套新衣服写生图提示词。\n"
    "5. 生图提示词要写成能直接拍出来的一整套服装：颜色、版型、材质、图案、"
    "上装、下装、鞋袜、头饰配饰都要写清，40~120 字中文，不要出现人名。"
)
# ---------------- cosplay 模块 ----------------
BANGUMI_UA = "xbs-selfie-plugin/1.0 (AstrBot plugin; self-use)"
BANGUMI_CHAR_API = "https://api.bgm.tv/v0/search/characters"
MOEGIRL_API = "https://zh.moegirl.org.cn/api.php"
COS_IMAGE_MAX = 800
COS_PENDING_TTL = 600
# 用户引用之前发过的候选图回「是」时，能回溯多久（一天）
COS_REF_TTL = 86400
COS_MAX_CANDIDATES = 4
COS_PAT = re.compile(
    r"(?:cosplay|cos|扮成|扮演|角色扮演|cos成|出cos)\s*"
    r"(?:成|一下|一个|个|下|一下儿)?\s*"
    r"([\u4e00-\u9fa5A-Za-z0-9·:：_\- ]{1,20})",
    re.IGNORECASE,
)
# 只放 2 个字以上的尾巴短语（单字会把「初音未来」的「来」这类名字吃掉）
COS_STOPWORDS = (
    "自拍", "拍照", "照片", "拍张照", "拍个照", "拍一张照", "来张照片", "拍一张", "来一张",
    "特写", "近景",
    "一张", "一下", "一个", "这个角色", "那个角色", "角色", "给我", "小汉堡", "看看",
    "好不好", "可以", "谢谢", "please", "好么",
)
# cos 触发：同时出现「cos」和自拍请求才算 cosplay
COS_KEYWORD_PAT = re.compile(r"cos", re.I)
# 「随机 cos」小游戏：随机挑一个热门角色直接出 cos 自拍，对方有 5 次机会猜是谁
RANDOM_COS_PAT = re.compile(r"(?i)(?:随机|随便|任意|random)\s*(?:cos|cosplay)")
COS_GUESS_LIMIT = 5
COS_GUESS_TTL = 1800
# 搜索一个角色图可能失败（图源抽风 / 角色名没收录），最多再换几个角色试
RANDOM_COS_TRIES = 3
COS_REVEAL_PAT = re.compile(
    r"(揭晓|公布|答案是什么|直接说答案|告诉我答案|说答案|不猜了)")
# 「自拍指令帮助」：列出所有非 admin 指令及解释
SELFIE_HELP_PAT = re.compile(
    r"(自拍指令帮助|拍照指令帮助|自拍帮助|指令帮助|功能帮助|自拍指令说明)")
# 热门二次元角色池：随机 cos 只从这里抽，名字用于搜索和答案，aliases 用于猜中判定。
# 只收「光看衣服 / 发型就能认出是谁」的角色：普通 JK 校服、普通西装、普通女仆装、
# 日常便服这类（御坂美琴、中野姐妹、辉夜、加藤惠、玛奇玛、帕瓦等）一律不收，
# 否则照片里只有一套校服或一身便服，根本猜不出是谁。
POPULAR_COS_CHARACTERS = [
    {"name": "初音未来", "work": "VOCALOID", "aliases": ["miku", "初音"]},
    {"name": "雷姆", "work": "Re:从零开始的异世界生活", "aliases": ["蕾姆", "rem"]},
    {"name": "拉姆", "work": "Re:从零开始的异世界生活", "aliases": ["ram"]},
    {"name": "爱蜜莉雅", "work": "Re:从零开始的异世界生活", "aliases": ["艾米莉娅", "emilia"]},
    {"name": "明日香", "work": "新世纪福音战士", "aliases": ["asuka", "惣流明日香"]},
    {"name": "绫波丽", "work": "新世纪福音战士", "aliases": ["绫波零", "rei"]},
    {"name": "亚丝娜", "work": "刀剑神域", "aliases": ["结城明日奈", "asuna"]},
    {"name": "御坂美琴", "work": "魔法禁书目录", "aliases": ["炮姐", "misaka"]},
    {"name": "白井黑子", "work": "魔法禁书目录", "aliases": ["黑子", "kuroko"]},
    {"name": "时崎狂三", "work": "约会大作战", "aliases": ["狂三", "kurumi"]},
    {"name": "夜刀神十香", "work": "约会大作战", "aliases": ["十香", "tohka"]},
    {"name": "四糸乃", "work": "约会大作战", "aliases": ["yoshino"]},
    {"name": "阿尔托莉雅·潘德拉贡", "work": "Fate/stay night",
     "aliases": ["saber", "阿尔托莉雅", "呆毛王"]},
    {"name": "伊莉雅斯菲尔·冯·爱因兹贝伦", "work": "Fate/stay night",
     "aliases": ["伊莉雅", "illya"]},
    {"name": "玛修·基列莱特", "work": "Fate/Grand Order", "aliases": ["玛修", "mash"]},
    {"name": "尼禄·克劳狄乌斯", "work": "Fate/EXTRA", "aliases": ["尼禄", "nero"]},
    {"name": "博丽灵梦", "work": "东方Project", "aliases": ["灵梦", "reimu"]},
    {"name": "雾雨魔理沙", "work": "东方Project", "aliases": ["魔理沙", "marisa"]},
    {"name": "十六夜咲夜", "work": "东方Project", "aliases": ["咲夜", "sakuya"]},
    {"name": "芙兰朵露·斯卡蕾特", "work": "东方Project", "aliases": ["芙兰", "flandre"]},
    {"name": "琪露诺", "work": "东方Project", "aliases": ["cirno"]},
    {"name": "鹿目圆", "work": "魔法少女小圆", "aliases": ["小圆", "madoka"]},
    {"name": "晓美焰", "work": "魔法少女小圆", "aliases": ["焰", "homura"]},
    {"name": "巴麻美", "work": "魔法少女小圆", "aliases": ["麻美", "mami"]},
    {"name": "佐仓杏子", "work": "魔法少女小圆", "aliases": ["杏子", "kyoko"]},
    {"name": "后藤一里", "work": "孤独摇滚", "aliases": ["波奇", "波奇酱", "bocchi"]},
    {"name": "芙莉莲", "work": "葬送的芙莉莲", "aliases": ["frieren"]},
    {"name": "菲伦", "work": "葬送的芙莉莲", "aliases": ["fern"]},
    {"name": "约尔·福杰", "work": "间谍过家家", "aliases": ["约尔", "yor"]},
    {"name": "零二", "work": "Darling in the Franxx", "aliases": ["02", "zero two"]},
    {"name": "2B", "work": "NieR:Automata", "aliases": ["2b", "寄叶二号B型"]},
    {"name": "雷电将军", "work": "原神", "aliases": ["雷神", "raiden shogun"]},
    {"name": "八重神子", "work": "原神", "aliases": ["神子", "yae miko"]},
    {"name": "胡桃", "work": "原神", "aliases": ["hutao"]},
    {"name": "甘雨", "work": "原神", "aliases": ["ganyu"]},
    {"name": "可莉", "work": "原神", "aliases": ["klee"]},
    {"name": "刻晴", "work": "原神", "aliases": ["keqing"]},
    {"name": "神里绫华", "work": "原神", "aliases": ["绫华", "ayaka"]},
    {"name": "绊爱", "work": "VTuber", "aliases": ["kizuna ai", "爱酱"]},
    {"name": "噶呜·古拉", "work": "hololive", "aliases": ["gura", "古拉"]},
    {"name": "星街彗星", "work": "hololive", "aliases": ["suisei"]},
    {"name": "夏娜", "work": "灼眼的夏娜", "aliases": ["shana"]},
    {"name": "薇尔莉特·伊芙加登", "work": "紫罗兰永恒花园",
     "aliases": ["薇尔莉特", "violet"]},
    {"name": "猫猫", "work": "药屋少女的呢喃", "aliases": ["maomao"]},
    {"name": "玛奇玛", "work": "电锯人", "aliases": ["makima"]},
    {"name": "帕瓦", "work": "电锯人", "aliases": ["power"]},
]
# 「随机东方cos」：只从东方热门角色里抽，衣服、帽子、颜色都更有辨识度
RANDOM_TOUHOU_COS_PAT = re.compile(
    r"(?i)(?:随机|随便|任意|random)\s*(?:东方|touhou)"
    r"|(?:东方|touhou)\s*(?:随机|随便|任意|random)")
TOUHOU_COS_CHARACTERS = [
    {"name": "博丽灵梦", "work": "东方Project", "aliases": ["灵梦", "reimu"]},
    {"name": "雾雨魔理沙", "work": "东方Project", "aliases": ["魔理沙", "marisa"]},
    {"name": "十六夜咲夜", "work": "东方Project", "aliases": ["咲夜", "sakuya"]},
    {"name": "芙兰朵露·斯卡蕾特", "work": "东方Project", "aliases": ["芙兰", "flandre"]},
    {"name": "蕾米莉亚·斯卡蕾特", "work": "东方Project", "aliases": ["蕾米莉亚", "remilia"]},
    {"name": "琪露诺", "work": "东方Project", "aliases": ["cirno"]},
    {"name": "魂魄妖梦", "work": "东方Project", "aliases": ["妖梦", "youmu"]},
    {"name": "西行寺幽幽子", "work": "东方Project", "aliases": ["幽幽子", "yuyuko"]},
    {"name": "八云紫", "work": "东方Project", "aliases": ["八云紫", "yukari"]},
    {"name": "爱丽丝·玛格特罗伊德", "work": "东方Project", "aliases": ["爱丽丝", "alice"]},
    {"name": "帕秋莉·诺蕾姬", "work": "东方Project", "aliases": ["帕秋莉", "patchouli"]},
    {"name": "东风谷早苗", "work": "东方Project", "aliases": ["早苗", "sanae"]},
    {"name": "射命丸文", "work": "东方Project", "aliases": ["射命丸文", "aya"]},
    {"name": "古明地恋", "work": "东方Project", "aliases": ["恋", "koishi"]},
    {"name": "古明地觉", "work": "东方Project", "aliases": ["觉", "satori"]},
    {"name": "藤原妹红", "work": "东方Project", "aliases": ["妹红", "mokou"]},
    {"name": "蓬莱山辉夜", "work": "东方Project", "aliases": ["辉夜", "kaguya"]},
    {"name": "铃仙·优昙华院·因幡", "work": "东方Project", "aliases": ["铃仙", "reisen"]},
    {"name": "比那名居天子", "work": "东方Project", "aliases": ["天子", "tenshi"]},
    {"name": "八云蓝", "work": "东方Project", "aliases": ["八云蓝", "ran"]},
    {"name": "红美铃", "work": "东方Project", "aliases": ["美铃", "meirin"]},
    {"name": "四季映姬·亚玛萨那度", "work": "东方Project",
     "aliases": ["四季映姬", "shiki"]},
    {"name": "小野塚小町", "work": "东方Project", "aliases": ["小町", "komachi"]},
    {"name": "风见幽香", "work": "东方Project", "aliases": ["幽香", "yuuka"]},
    {"name": "八坂神奈子", "work": "东方Project", "aliases": ["神奈子", "kanako"]},
    {"name": "洩矢诹访子", "work": "东方Project", "aliases": ["诹访子", "suwako"]},
    {"name": "星熊勇仪", "work": "东方Project", "aliases": ["勇仪", "yuugi"]},
    {"name": "伊吹萃香", "work": "东方Project", "aliases": ["萃香", "suika"]},
    {"name": "火焰猫燐", "work": "东方Project", "aliases": ["阿燐", "orin"]},
    {"name": "灵乌路空", "work": "东方Project", "aliases": ["阿空", "utsuho"]},
    {"name": "圣白莲", "work": "东方Project", "aliases": ["白莲", "byakuren"]},
    {"name": "丰聪耳神子", "work": "东方Project", "aliases": ["神子", "miko"]},
    {"name": "秦心", "work": "东方Project", "aliases": ["kokoro"]},
    {"name": "鬼人正邪", "work": "东方Project", "aliases": ["正邪", "seija"]},
    {"name": "少名针妙丸", "work": "东方Project", "aliases": ["针妙丸", "sukuna"]},
    {"name": "纯狐", "work": "东方Project", "aliases": ["junko"]},
    {"name": "摩多罗隐岐奈", "work": "东方Project", "aliases": ["隐岐奈", "okina"]},
    {"name": "上白泽慧音", "work": "东方Project", "aliases": ["慧音", "keine"]},
    {"name": "因幡帝", "work": "东方Project", "aliases": ["tewi"]},
    {"name": "八意永琳", "work": "东方Project", "aliases": ["永琳", "eirin"]},
    {"name": "河城荷取", "work": "东方Project", "aliases": ["荷取", "nitori"]},
    {"name": "犬走椛", "work": "东方Project", "aliases": ["momiji"]},
    {"name": "米斯蒂娅·萝蕾拉", "work": "东方Project", "aliases": ["米斯蒂娅", "mystia"]},
    {"name": "露米娅", "work": "东方Project", "aliases": ["rumia"]},
    {"name": "大妖精", "work": "东方Project", "aliases": ["daiyousei"]},
    {"name": "水桥帕露西", "work": "东方Project", "aliases": ["帕露西", "parsee"]},
    {"name": "莉格露·奈特巴格", "work": "东方Project", "aliases": ["莉格露", "wriggle"]},
    {"name": "蕾蒂·霍瓦特洛克", "work": "东方Project", "aliases": ["蕾蒂", "letty"]},
    {"name": "哆来咪·苏伊特", "work": "东方Project", "aliases": ["哆来咪", "doremy"]},
    {"name": "克劳恩皮丝", "work": "东方Project", "aliases": ["皮丝", "clownpiece"]},
]
# 「随机原神cos」：整个女性角色池（含主角、联动角色），按地区分组方便以后补人。
# 猜角色允许单字名（琴 / 荧），见 SelfiePlugin._guess_matches。
RANDOM_GENSHIN_COS_PAT = re.compile(
    r"(?i)(?:随机|随便|任意|random)\s*(?:原神|genshin)"
    r"|(?:原神|genshin)\s*(?:随机|随便|任意|random)")
GENSHIN_COS_CHARACTERS = [
    # 蒙德
    {"name": "琴", "work": "原神", "aliases": ["琴团长", "jean"]},
    {"name": "丽莎", "work": "原神", "aliases": ["lisa"]},
    {"name": "安柏", "work": "原神", "aliases": ["amber"]},
    {"name": "芭芭拉", "work": "原神", "aliases": ["barbara"]},
    {"name": "罗莎莉亚", "work": "原神", "aliases": ["rosaria"]},
    {"name": "莫娜", "work": "原神", "aliases": ["mona"]},
    {"name": "优菈", "work": "原神", "aliases": ["eula"]},
    {"name": "菲谢尔", "work": "原神", "aliases": ["皇女", "fischl"]},
    {"name": "砂糖", "work": "原神", "aliases": ["sucrose"]},
    {"name": "诺艾尔", "work": "原神", "aliases": ["noelle"]},
    {"name": "迪奥娜", "work": "原神", "aliases": ["diona"]},
    {"name": "可莉", "work": "原神", "aliases": ["klee"]},
    # 璃月
    {"name": "甘雨", "work": "原神", "aliases": ["ganyu"]},
    {"name": "刻晴", "work": "原神", "aliases": ["keqing"]},
    {"name": "凝光", "work": "原神", "aliases": ["ningguang"]},
    {"name": "北斗", "work": "原神", "aliases": ["beidou"]},
    {"name": "香菱", "work": "原神", "aliases": ["xiangling"]},
    {"name": "七七", "work": "原神", "aliases": ["qiqi"]},
    {"name": "辛焱", "work": "原神", "aliases": ["xinyan"]},
    {"name": "烟绯", "work": "原神", "aliases": ["yanfei"]},
    {"name": "胡桃", "work": "原神", "aliases": ["hutao", "hu tao"]},
    {"name": "云堇", "work": "原神", "aliases": ["yun jin"]},
    {"name": "申鹤", "work": "原神", "aliases": ["shenhe"]},
    {"name": "夜兰", "work": "原神", "aliases": ["yelan"]},
    {"name": "瑶瑶", "work": "原神", "aliases": ["yaoyao"]},
    {"name": "闲云", "work": "原神", "aliases": ["xianyun"]},
    {"name": "蓝砚", "work": "原神", "aliases": ["lanyan"]},
    # 稻妻
    {"name": "雷电将军", "work": "原神", "aliases": ["雷神", "raiden shogun"]},
    {"name": "八重神子", "work": "原神", "aliases": ["神子", "yae miko"]},
    {"name": "神里绫华", "work": "原神", "aliases": ["绫华", "ayaka"]},
    {"name": "宵宫", "work": "原神", "aliases": ["yoimiya"]},
    {"name": "珊瑚宫心海", "work": "原神", "aliases": ["心海", "kokomi"]},
    {"name": "九条裟罗", "work": "原神", "aliases": ["裟罗", "kujou sara"]},
    {"name": "早柚", "work": "原神", "aliases": ["sayu"]},
    {"name": "久岐忍", "work": "原神", "aliases": ["kuki shinobu"]},
    {"name": "绮良良", "work": "原神", "aliases": ["kirara"]},
    {"name": "千织", "work": "原神", "aliases": ["chiori"]},
    {"name": "梦见月瑞希", "work": "原神", "aliases": ["瑞希", "mizuki"]},
    # 须弥
    {"name": "纳西妲", "work": "原神", "aliases": ["草神", "nahida"]},
    {"name": "妮露", "work": "原神", "aliases": ["nilou"]},
    {"name": "迪希雅", "work": "原神", "aliases": ["dehya"]},
    {"name": "柯莱", "work": "原神", "aliases": ["collei"]},
    {"name": "多莉", "work": "原神", "aliases": ["dori"]},
    {"name": "珐露珊", "work": "原神", "aliases": ["faruzan"]},
    {"name": "莱依拉", "work": "原神", "aliases": ["layla"]},
    {"name": "坎蒂丝", "work": "原神", "aliases": ["candace"]},
    # 枫丹
    {"name": "芙宁娜", "work": "原神", "aliases": ["水神", "furina"]},
    {"name": "琳妮特", "work": "原神", "aliases": ["lynette"]},
    {"name": "娜维娅", "work": "原神", "aliases": ["navia"]},
    {"name": "克洛琳德", "work": "原神", "aliases": ["clorinde"]},
    {"name": "夏沃蕾", "work": "原神", "aliases": ["chevreuse"]},
    {"name": "希格雯", "work": "原神", "aliases": ["sigewinne"]},
    {"name": "阿蕾奇诺", "work": "原神", "aliases": ["仆人", "arlecchino"]},
    {"name": "艾梅莉埃", "work": "原神", "aliases": ["emilie"]},
    {"name": "夏洛蒂", "work": "原神", "aliases": ["charlotte"]},
    {"name": "爱可菲", "work": "原神", "aliases": ["escoffier"]},
    # 纳塔
    {"name": "玛拉妮", "work": "原神", "aliases": ["mualani"]},
    {"name": "卡齐娜", "work": "原神", "aliases": ["kachina"]},
    {"name": "希诺宁", "work": "原神", "aliases": ["xilonen"]},
    {"name": "茜特菈莉", "work": "原神", "aliases": ["citlali"]},
    {"name": "玛薇卡", "work": "原神", "aliases": ["火神", "mavuika"]},
    {"name": "恰斯卡", "work": "原神", "aliases": ["chasca"]},
    {"name": "伊安珊", "work": "原神", "aliases": ["iansan"]},
    {"name": "瓦雷莎", "work": "原神", "aliases": ["varesa"]},
    {"name": "伊涅芙", "work": "原神", "aliases": ["ineffa"]},
    # 主角与其他
    {"name": "荧", "work": "原神", "aliases": ["女主", "lumine"]},
    {"name": "派蒙", "work": "原神", "aliases": ["paimon"]},
    {"name": "埃洛伊", "work": "原神", "aliases": ["aloy"]},
    {"name": "丝柯克", "work": "原神", "aliases": ["skirk"]},
]
# 「随机鸣潮cos」：整个女性角色池（含女漂泊者），按实装顺序排
RANDOM_WUTHERING_COS_PAT = re.compile(
    r"(?i)(?:随机|随便|任意|random)\s*(?:鸣潮|wuthering)"
    r"|(?:鸣潮|wuthering)\s*(?:随机|随便|任意|random)")
WUTHERING_COS_CHARACTERS = [
    {"name": "漂泊者", "work": "鸣潮", "aliases": ["女漂泊者", "rover"]},
    {"name": "秧秧", "work": "鸣潮", "aliases": ["yangyang"]},
    {"name": "白芷", "work": "鸣潮", "aliases": ["baizhi"]},
    {"name": "炽霞", "work": "鸣潮", "aliases": ["chixia"]},
    {"name": "散华", "work": "鸣潮", "aliases": ["sanhua"]},
    {"name": "丹瑾", "work": "鸣潮", "aliases": ["danjin"]},
    {"name": "桃祈", "work": "鸣潮", "aliases": ["taoqi"]},
    {"name": "吟霖", "work": "鸣潮", "aliases": ["yinlin"]},
    {"name": "鉴心", "work": "鸣潮", "aliases": ["jianxin"]},
    {"name": "维里奈", "work": "鸣潮", "aliases": ["verina"]},
    {"name": "安可", "work": "鸣潮", "aliases": ["encore"]},
    {"name": "今汐", "work": "鸣潮", "aliases": ["jinhsi"]},
    {"name": "长离", "work": "鸣潮", "aliases": ["changli"]},
    {"name": "折枝", "work": "鸣潮", "aliases": ["zhezhi"]},
    {"name": "守岸人", "work": "鸣潮", "aliases": ["shorekeeper"]},
    {"name": "椿", "work": "鸣潮", "aliases": ["camellya"]},
    {"name": "珂莱塔", "work": "鸣潮", "aliases": ["carlotta"]},
    {"name": "洛可可", "work": "鸣潮", "aliases": ["roccia"]},
    {"name": "菲比", "work": "鸣潮", "aliases": ["phoebe"]},
    {"name": "赞妮", "work": "鸣潮", "aliases": ["zani"]},
    {"name": "夏空", "work": "鸣潮", "aliases": ["ciaccona"]},
    {"name": "卡提希娅", "work": "鸣潮", "aliases": ["cartethyia"]},
    {"name": "露帕", "work": "鸣潮", "aliases": ["lupa"]},
    {"name": "弗洛洛", "work": "鸣潮", "aliases": ["phrolova"]},
    {"name": "坎特蕾拉", "work": "鸣潮", "aliases": ["cantarella"]},
    {"name": "奥古斯塔", "work": "鸣潮", "aliases": ["augusta"]},
    {"name": "尤诺", "work": "鸣潮", "aliases": ["iuno"]},
    {"name": "千咲", "work": "鸣潮", "aliases": ["chisa"]},
    {"name": "卜灵", "work": "鸣潮", "aliases": ["buling"]},
    {"name": "嘉贝莉娜", "work": "鸣潮", "aliases": ["galbrena"]},
    {"name": "釉瑚", "work": "鸣潮", "aliases": ["youhu"]},
]
# 「随机皮套人cos」：热门 VTuber 池（B 站为主，掺几个 hololive / 彩虹社）
RANDOM_VTUBER_COS_PAT = re.compile(
    r"(?i)(?:随机|随便|任意|random)\s*(?:皮套人|vtuber|vtb)"
    r"|(?:皮套人|vtuber|vtb)\s*(?:随机|随便|任意|random)")
VTUBER_COS_CHARACTERS = [
    # B 站 / 国V
    {"name": "永雏塔菲", "work": "VTuber", "aliases": ["塔菲", "taffy"]},
    {"name": "东雪莲", "work": "VTuber", "aliases": ["dongxuelian"]},
    {"name": "阿梓", "work": "VirtuaReal", "aliases": ["azusa", "阿梓从小就很可爱"]},
    {"name": "七海Nana7mi", "work": "VirtuaReal", "aliases": ["七海", "nanami", "nana7mi"]},
    {"name": "嘉然", "work": "A-SOUL", "aliases": ["diana", "嘉然今天吃什么"]},
    {"name": "向晚", "work": "A-SOUL", "aliases": ["ava"]},
    {"name": "贝拉", "work": "A-SOUL", "aliases": ["bella"]},
    {"name": "珈乐", "work": "A-SOUL", "aliases": ["carol"]},
    {"name": "乃琳", "work": "A-SOUL", "aliases": ["eileen"]},
    {"name": "星瞳", "work": "VTuber", "aliases": ["xingtong"]},
    {"name": "泠鸢yousa", "work": "VTuber", "aliases": ["泠鸢", "yousa"]},
    {"name": "祖娅纳惜", "work": "VTuber", "aliases": ["祖娅"]},
    {"name": "洛天依", "work": "Vsinger", "aliases": ["luo tianyi", "天依"]},
    {"name": "神乐Mea", "work": "VTuber", "aliases": ["kagura mea", "mea"]},
    {"name": "猫雷NyaRu", "work": "VTuber", "aliases": ["猫雷", "nyaru"]},
    # 日本 / 海外
    {"name": "绊爱", "work": "VTuber", "aliases": ["kizuna ai", "爱酱"]},
    {"name": "时乃空", "work": "hololive", "aliases": ["tokino sora", "sora"]},
    {"name": "白上吹雪", "work": "hololive", "aliases": ["吹雪", "fubuki"]},
    {"name": "湊阿库娅", "work": "hololive", "aliases": ["阿库娅", "aqua"]},
    {"name": "兔田佩克拉", "work": "hololive", "aliases": ["佩克拉", "pekora"]},
    {"name": "樱巫女", "work": "hololive", "aliases": ["miko"]},
    {"name": "宝钟玛琳", "work": "hololive", "aliases": ["玛琳", "marine"]},
    {"name": "白银诺艾尔", "work": "hololive", "aliases": ["白诺", "noel"]},
    {"name": "戌神沁音", "work": "hololive", "aliases": ["沁音", "korone"]},
    {"name": "猫又小粥", "work": "hololive", "aliases": ["小粥", "okayu"]},
    {"name": "大空昴", "work": "hololive", "aliases": ["昴", "subaru"]},
    {"name": "星街彗星", "work": "hololive", "aliases": ["彗星", "suisei"]},
    {"name": "噶呜·古拉", "work": "hololive", "aliases": ["古拉", "gura"]},
    {"name": "森美声", "work": "hololive", "aliases": ["calliope", "calli"]},
    {"name": "月之美兔", "work": "彩虹社", "aliases": ["美兔", "tsukino mito"]},
    {"name": "静凛", "work": "彩虹社", "aliases": ["shizuka rin", "rin"]},
    {"name": "樋口枫", "work": "彩虹社", "aliases": ["枫", "kaede"]},
    {"name": "莉泽·赫露艾斯塔", "work": "彩虹社", "aliases": ["莉泽", "lize"]},
    {"name": "安洁·卡特莉娜", "work": "彩虹社", "aliases": ["安洁", "ange"]},
    {"name": "星川莎拉", "work": "彩虹社", "aliases": ["莎拉", "sara"]},
    {"name": "椎名唯华", "work": "彩虹社", "aliases": ["唯华", "yuika"]},
]
# 「自拍风格改为二次元 / 以后都用写实 / 我喜欢fumo」这类长期风格偏好。
# 最长别名优先，且只捕获别名本身，不能把后续「自拍」等请求一起吃掉。
_STYLE_PREF_ALIAS_RE = "|".join(
    re.escape(alias) for alias in sorted(STYLE_ALIASES, key=len, reverse=True)
)
_STYLE_PREF_SUFFIX_RE = r"\s*(?:画风|风格)"
_STYLE_PREF_TARGET_RE = r"(" + _STYLE_PREF_ALIAS_RE + r")(?:" + _STYLE_PREF_SUFFIX_RE + r")?"
_STYLE_SWITCH_VERB_RE = r"(?:改成|改为|换成|变成|切换到|切换成|切换为|设置为|设为|调成)"
STYLE_PREF_PAT = re.compile(
    r"(?:自拍|拍照|照片)?(?:的)?(?:(?:风格|画风)(?:偏好)?|偏好)\s*"
    + _STYLE_SWITCH_VERB_RE + r"\s*" + _STYLE_PREF_TARGET_RE,
    re.IGNORECASE,
)
STYLE_PREF_PAT2 = re.compile(
    r"(?:以后(?:都)?(?:用|要|给我拍|拍)|(?:我)?喜欢|^(?:请|帮我)?\s*" + _STYLE_SWITCH_VERB_RE + r")\s*"
    + _STYLE_PREF_TARGET_RE,
    re.IGNORECASE,
)
# 「去 xx 拍一张」「换个场景 / 换背景」——她不被要求改地点
SCENE_REQ_PAT = re.compile(r"(换个?场景|换场景|换背景|背景换成|背景改成|去.{1,10}?(?:拍|自拍|来一张))")
COS_YES_PAT = re.compile(
    r"^(嗯|是|对|好|行|可以|ok|okay|yes|y|👌|没错|就是|这个|嗯嗯|对的|对呀|好哒|好的|好呀|是呀|是的)",
    re.I,
)
COS_NO_PAT = re.compile(r"(不是|不对|错了|不是这个|换一个|换一个角色|重新找|找错了|no|nope)", re.I)

# ---------------- 特写模块 ----------------
# 触发词：这句话里出现「特写」就走特写流程（不是自拍视角，镜头贴近、局部/半身大胆裁切）
CLOSEUP_PAT = re.compile(r"(特写)")
# 「随机衣服特写」：先探测衣柜条目数，再随机 roll 一套衣服 + 一条特写
RANDOM_WORD_PAT = re.compile(r"(随机|随便|任意|roll|抽)")
COSTUME_WORD_PAT = re.compile(r"(衣服|服装|服饰|衣柜|穿搭|套装|衣装|换装)")
# 「特写pm」= 特殊触发词：只有它能抽到 closeup_pm_ids 里那几条（默认第 2、6 条）
CLOSEUP_PM_PAT = re.compile(r"(?:特写[\s，,、:：]*pm|pm[\s，,、:：]*特写)", re.I)
# 默认不需要 pm（留空 = 全部提示词都走普通「特写」）。
# 想要「特写pm」才能抽某几条时，把 closeup_pm_ids 配成 "2,6" 这种编号即可
DEFAULT_CLOSEUP_PM_IDS = ""
# 特写提示词放 txt 里：每行一条，行首「1：」这种编号自动去掉，每次随机挑一条。
# 文件放在插件自己的目录里（不再读桌面）：<插件目录>/closeup_prompts.txt
CLOSEUP_PROMPT_FILE_CANDIDATES = ()
# 找不到 txt 时的内置兜底（这里只写构图，衣服/场景/风格另按当时情况拼）
CLOSEUP_PROMPTS_FALLBACK = [
    "面部特写：镜头贴近到只拍脸和一点肩膀，脸占照片大部分，浅景深、背景柔和虚化，自然光，3:4 竖幅",
    "侧脸特写：从侧前方 45 度拍，只拍到头部到胸口，光从侧后方打在头发上，背景虚化，3:4 竖幅",
    "眼部特写：极近距离只拍眼睛和睫毛，眼神直视镜头，皮肤纹理清晰，背景完全虚化",
    "手部特写：只拍一只手和半截小臂，手指自然放松，柔和光线，背景虚化，3:4 竖幅",
    "坐姿半身特写：坐着，只拍上半身，双手自然放在膝上，平视角度，背景虚化，3:4 竖幅",
    "躺姿近景特写：侧躺，只拍上半身，头微微偏向镜头，浅景深，温馨柔和的光，3:4 竖幅",
    "肩背特写：从背后拍肩膀到后颈，长发披在肩上，逆光勾出轮廓，背景虚化，3:4 竖幅",
    "前倾特写：微微前倾凑近镜头，只拍上半身，平视、中心构图，背景柔和虚化，3:4 竖幅",
]
# txt 里这些说法会和插件自己的场景/风格打架，抽到后按小句剔除：
# - 背景 / 卧室 / 床单 / 房间环境：她可能白天在外面，不能硬写「傍晚的室内少女卧室」
# - 原风格 / 风格不变：风格由配置 style（二次元 / 写实真人）决定
# - 比例 / 3:4：画幅由配置 image_size 决定
CLOSEUP_CUE_DROP_PAT = re.compile(
    r"(背景|卧室|床单|房间布置|房间环境|环境为|无背景|原画风|画风不变|比例|"
    r"3:4|3：4|4:3|9:16|16:9)"
)
# 风格词：这些必须删掉（否则和配置里的「二次元 / 写实真人」打架），
# 但只删这个词组本身，同一小句里的动作/构图要留着。
# 例：「…和人物身体采用动漫处理厚涂风插画特写方式」-> 「…和人物身体」
CLOSEUP_CUE_STYLE_PAT = re.compile(
    r"(?:采用)?(?:纯)?(?:动漫|二次元|手绘|厚涂|插画|赛璐璐|原画)[^，。；、,;]*"
)
# txt 里的错字 / 常见写法顺手修正
# txt 里的错字 / 常见写法顺手修正
CLOSEUP_CUE_FIXUPS = (
    ("进大远小", "近大远小"),
)
# 每条特写提示词的底线字数（不足就是在 pool 里写得太粗，动作会抓不准）
CLOSEUP_CUE_MIN_LEN = 500
# 过审：抽到 / 学到 / 手写的提示词里出现这些词，加载时换成过审说法（长的写前面）
CLOSEUP_CUE_SOFTEN = (
    ("大腿根", "腿根上方"),
    ("大腿", "腿"),
    ("渔网袜", "网格长袜"),
    ("丝袜", "长袜"),
    ("竖中指", "竖起一根手指"),
    ("乳沟", "锁骨下方"),
    ("事业线", "锁骨下方"),
    ("胸口", "锁骨高度"),
    ("胸前", "身前"),
    ("胸部", "上身"),
    ("臀部", "腰侧"),
    ("屁股", "腰侧"),
    ("胯部", "髋部"),
    ("胯", "髋"),
    ("内衣裤", "贴身衣料"),
    ("内衣", "贴身衣料"),
    ("内裤", "贴身衣料"),
    ("情趣", "松弛"),
    ("吐舌", "舌尖从唇间探出一点点"),
    ("舌头", "舌尖"),
    ("挑逗", "若有若无的试探"),
    ("撩拨", "轻轻带过"),
    ("勾引", "招你过来"),
    ("性感", "松弛"),
    ("诱惑", "氛围感"),
    ("魅惑", "氛围感"),
    ("湿身", "带着一点水汽"),
    ("咬唇", "下唇被轻轻碰到"),
    ("舔", "轻碰"),
    ("偷拍", "抓拍"),
    ("偷窥", "随手拍"),
)
# 人体结构：出现脚就要 5 个脚趾（用户点名要求），出现手就要 5 根手指
CLOSEUP_TOE_PAT = re.compile(r"(脚|足|趾|踝|腿)")
CLOSEUP_HAND_PAT = re.compile(r"(手|指|掌)")
# 机位角度：要求里点名了角度就必须落实（否则默认的特写话术会把它稀释成平视）
CLOSEUP_ANGLE_UP_PAT = re.compile(
    r"(仰拍|仰视|自下而上|从下往上|由下往上|低机位|地面机位|贴地|镜头放[在地]|膝盖以下)"
)
CLOSEUP_ANGLE_DOWN_PAT = re.compile(
    r"(俯拍|俯视|高位俯拍|正上方|顶部俯拍|自上而下|正上方倒置)"
)
CLOSEUP_ANGLE_UP_LINE = (
    "机位硬性要求：这一张必须是自下而上的仰拍 —— 相机在她膝盖以下、接近地面，"
    "镜头朝上对着她；她的脸在照片上方、能看到下颌和脖子，人物是低头俯视镜头的姿态。"
    "绝对不允许拍成平视、俯视或正面半身肖像；照片里不出现相机，也不出现拍摄者本人。"
)
CLOSEUP_ANGLE_DOWN_LINE = (
    "机位硬性要求：这一张必须是自上而下的俯拍 —— 相机在她头顶上方，镜头朝下对着她；"
    "能看到头顶和额头，人物是抬头迎向镜头的姿态。"
    "绝对不允许拍成平视、仰拍或正面半身肖像；照片里不出现相机，也不出现拍摄者本人。"
)

# 管理员模式：消息里带 admin（仅 admins_id 里的人生效）
# - 任意时间都能换装 / cos（背景仍是当时的场景与天气）
# - 「admin特写12」= 指定第 12 条提示词
ADMIN_MODE_PAT = re.compile(r"(?i)admin")
ADMIN_CLOSEUP_ID_PAT = re.compile(r"(?i)特写\s*[\-:：]?\s*(\d{1,3})")

# 主模型抽风时依次降级用的备用模型（走不同上游通道：实测 flare 挂的时候 gpt-image-2 还能出图）
DEFAULT_IMAGE_FALLBACK_MODELS = ("gpt-image-2.5-sunburst", "gpt-image-2")

CLOSEUP_STRUCTURE_TOE = (
    "每只脚正好 5 个脚趾（脚趾的根数、长短、排列和脚底形状都要符合真实人体），"
    "脚趾要修长、长度和粗细比例真实——大脚趾最粗最长，其余四根依次递减、排列整齐，"
    "脚尖到脚掌的长度比例正常，脚趾数量不能多也不能少、不要把几个脚趾粘连成一个，"
    "也不要把脚趾呈现得又短又圆、挤成一团或缩成一截；"
    "脚趾之间要有清楚的趾缝，五根依次排开、互不重叠，"
    "长度从大脚趾到小脚趾逐步变短（小脚趾也有正常长度，约是大脚趾的三分之二），"
    "不能忽长忽短、不能并成一片、不能缺趾缝"
)
# 脚掌/脚底直接对着镜头时，脚趾最容易糊成一团（尤其穿丝袜/袜子时）
CLOSEUP_FOOT_FRONT_PAT = re.compile(r"(脚掌|脚底|脚尖|脚趾|鞋底|光脚|赤脚)")
# 吐舌头时模型老爱在舌面中间多一条深缝，看着像分舌；只要提到舌头就压一遍
TONGUE_PAT = re.compile(r"(舌)")
# 吐舌头的约束写法：每次出图随机 roll 一个。
# 现在只留三条——变体3（唇间探出、上翘约 1/4）、变体4（舌尖点下唇、只露尖）、
# 以及最早那版原版（整块平整、不许有中缝，不限制露出多少）。
TONGUE_STRUCTURE_VARIANTS = [
    (
        "舌头硬性要求：舌头是完整的一整块，表面平整连续、颜色均匀，舌尖圆润饱满；"
        "这是正常的人舌，舌面只有一层极浅的自然纹理，"
        "不能有中缝、裂口、分叉或两瓣，不能拍成蛇一样的分舌，"
        "也不能让牙齿在舌面上压出一道把舌头分成两半的深沟"
    ),
    (
        "舌头硬性要求：舌尖从上下唇之间轻轻探出、朝上翘起，"
        "只露出舌尖最前面的一点（不到舌头的四分之一），其余部分都藏在口腔里；"
        "露出的舌尖圆润饱满、颜色连续，中间不能有任何纵向的线、浅沟或分界，"
        "不能有裂口、分叉或两瓣，不能拍成蛇信子"
    ),
    (
        "舌头硬性要求：只把舌尖最前端轻轻点在下唇上、朝上微微翘起，"
        "露出的面积非常小（只有一点点舌尖），舌头其余部分都被嘴唇挡住、不露出来；"
        "露出的舌尖是一整片，中间不能有纵向的线或浅沟，"
        "不能有裂口、分叉或两瓣，不能拍成蛇信子或分舌"
    ),
]


CLOSEUP_STRUCTURE_TONGUE = TONGUE_STRUCTURE_VARIANTS[0]
# 舌钉模式（配置 tongue_stud，默认关）：伸舌头的画面统一在舌面正中加一颗小舌钉。
# 一是给舌头一个明确的、单点的结构锚点，二是让「分舌 / 裂舌」这种诡异画面没有空间。
TONGUE_STUD_LINE = (
    "舌钉硬性要求：她的舌头正面正中戴着一颗小巧的金属舌钉（银色小圆珠，直杆钉），"
    "钉珠在舌尖后方约一指宽的位置、正对镜头，金属表面有干净的镜面反光；"
    "舌面上只有这一颗钉珠，居中、不歪斜；"
    "舌面必须平整连续：舌钉前后（钉珠到舌尖、钉珠到舌根方向）都是一整片平整的舌面，"
    "不能出现纵向的中缝、浅沟、分界线或把舌头分成两半的深沟，"
    "钉珠是嵌在平整舌面上的单颗圆珠，不能把舌面顶出一道裂口，"
    "舌头也不能画成两瓣、分叉或蛇信子"
)
# 只在舌钉模式开启时追加的负面词（舌头本身的负面词见 CLOSEUP_NEG_TONGUE）
TONGUE_STUD_EXTRA_NEG = ["歪斜的舌钉", "多个舌钉", "变形的舌钉", "两颗舌钉",
                         "舌面中缝", "舌面纵向深沟", "不平整的舌面"]
CLOSEUP_STRUCTURE_FOOT_FRONT = (
    "脚掌正对镜头的硬性要求：脚趾必须根根分开、能清楚数出五根，"
    "每根脚趾都要有完整的长度（不能只露出短短一截、不能缩进脚掌里），"
    "穿丝袜或袜子时，脚尖是半透明加固的，必须能透过布料看出每根脚趾的轮廓、"
    "趾缝的阴影和长短（不能把脚尖糊成一个圆头），"
    "绝对不能把脚趾糊成又短又圆的一撮。"
)
# 头身比：特写/广角最容易把头拍得过大或过小，和身体对不上
# 松弛感：特写最容易出一张「证件照」——腰没拧、头没侧、重心平均分在两脚、眼睛瞪大。
# 用户点名要求：好的效果一定是松弛自然的，腰和头都要有旋转。
CLOSEUP_FRONTAL_PAT = re.compile(
    r"(正面朝镜头|正面朝照片|正脸|正对镜头|对称|比心|框脸|贴脸|正面平视|"
    r"正对人物|正面构图|正脸特写|正对机位)"
)
CLOSEUP_RELAX_LINE = (
    "姿态硬性要求（松弛感）：不要摆成正面对称的证件照——如果上面的描述里出现"
    "「正面站直」「重心平均落在两脚」「平视看镜头」这类板正写法，一律按这一条改："
    "腰向一侧拧 10~30 度、肩线一高一低、重心压在一条腿上、另一条腿虚着；"
    "头略侧转、下巴微收或微抬，颈部顺着转身带一点旋转；视线不要直怼镜头，"
    "落在镜头偏左或偏下一点；眼睛微眨或半睁，不要瞪大；整个人松弛自然，像被随手拍到的一瞬。"
)
CLOSEUP_RELAX_SOFT_LINE = (
    "姿态硬性要求（松弛感）：这一条是正面构图，但也不要摆成完全对称的证件照——"
    "肩线一高一低、腰轻轻拧一点、重心偏向一条腿、头略侧几分、眼睛半垂不要瞪大，"
    "在保持正面构图的同时让整个人松弛自然。"
)

# 场景整合：动作/服装/机位都不动，只把「这个动作在当前场景里怎么自然发生」写清楚。
# 特写最容易出的问题：人物站/坐/靠在虚空里，床、桌、椅子和人的透视关系打架，背景畸形。
SCENE_ADAPT_PROMPT = (
    "你是生图提示词的「场景整合编辑」。下面是一段已经拼好的生图提示词"
    "（包含角色、服装、动作、机位、光线、场景与氛围）。\n"
    "你的任务只有一件：在【完全不改动服装描述、完全不改动动作本体】的前提下，"
    "把动作补充成「在你当前这个场景里如何自然完成」——身体是靠/坐/躺/倚在场景里的哪件家具或哪块支撑面上，"
    "和它的接触点、受力重心、遮挡关系，以及她与相机的高度、距离、家具在照片里和人的前后透视关系。\n"
    "硬性要求：\n"
    "1) 服装、发型、脸、表情，以及动作本体（手的姿势与落点、腿的摆放、身体的朝向和扭转、机位角度）"
    "一个字都不许改，只允许补充/替换「和环境的接触方式」相关的句子；\n"
    "2) 不许写成人悬在空中、不许家具穿模、不许背景和人物透视冲突："
    "床/桌/椅/墙/地面要处在同一个合理的空间里，该遮挡的地方要遮挡，不许出现多余的家具或错位的墙角；\n"
    "3) 如果原动作在当前场景里没有现成的支撑物，就把动作「落到」场景里最接近的那件家具上"
    "（比如：半坐在床沿或凳子上、一只手撑在桌沿、肩膀靠着墙面），但手的姿势、腿的摆放、"
    "身体朝向和表情必须保留；\n"
    "4) 输出必须是完整提示词全文：不要省略、不要总结、不要解释、不要 Markdown 代码块、"
    "不要写「整合后：」之类的前缀；保持原有的段落顺序，"
    "「这次特写的具体要求」「场景与氛围」这些结构原样保留；\n"
    "5) 不要新增任何人物设定、服装描述、风格描述；不要写像素尺寸。\n\n"
    "【要整合的提示词】\n{prompt}\n\n"
    "【当前场景】\n{scene}\n\n"
    "只输出整合后的完整提示词："
)


CLOSEUP_ANATOMY_LINE = (
    "人体比例硬性要求：头部大小与身体、四肢严格符合真实成年人比例"
    "（约 7~7.5 头身，头宽约为肩宽的三分之一，手掌约与脸同高），"
    "不允许头过大、头过小、脖子过长或过短、四肢长短失调；"
    "广角近摄的透视必须计算正确——近大远小只改变前后距离感，"
    "不能把头和身体的真实比例带歪。"
)

# ---------------- 学习：从参考图学衣服 / 学造型 ----------------
# 触发：唤醒 +「学习」+「衣服/服装/服饰」-> 学衣服；唤醒 +「学习」+「造型/姿势/特写」-> 学造型
LEARN_VERB_PAT = re.compile(r"(学习|学会|学一下|学一学|学个|记一下|记住|收录)")
LEARN_COSTUME_PAT = re.compile(r"(衣服|服装|服饰|穿搭|衣装|套装)")
LEARN_POSE_PAT = re.compile(r"(造型|姿势|姿态|构图|特写|镜头|滤镜)")
LEARN_CANCEL_PAT = re.compile(r"(算了|不用了|取消|不要了|先不|改天)")
LEARN_PENDING_TTL = 1800
# 学习看图默认只走 AstrBot 里配的看图模型（DeepSeek 官方直连 deepseek-flash 就能读图）。
# 只有配置里手动填了 learn_vision_model，才会拿生图那套中转站的模型兜底（默认关，省钱）。
DEFAULT_LEARN_VISION_MODEL = ""
LEARN_ASK_COSTUME = "可以呀，把要学的衣服发我一张参考图（我只学衣服本身，不学人）～"
LEARN_ASK_POSE = "好呀，把想要的造型发我一张参考图（我只学姿势动作、神态、机位和滤镜）～"
# 学衣服：只要服装本身，别把脸/发型/背景带进衣柜
LEARN_COSTUME_PROMPT = (
    "这是一张服装参考图。只提取「衣服本身」，输出 JSON，不要解释、不要代码块：\n"
    '{"name": "衣服名字，4~8 个汉字，例如 白衬衫背带裙", '
    '"aliases": "2~4 个别名，逗号分隔", '
    '"desc": "生图提示词，40~160 字：款式、颜色、材质、长短袖、裙还是裤、鞋袜、配饰，从领口写到脚"}\n'
    "硬性要求：不要写发色、发型、脸、身材、妆容、人物身份；不要写背景、场景、地点、风格、画幅；"
    "如果图里有多个人或多套衣服，只写照片正中那个人身上的一套。"
)
# 学造型：只要可复用的拍摄骨架（动作/神态/机位/滤镜），格式和 closeup_prompts.txt 一致
LEARN_POSE_PROMPT = (
    "这是一张拍摄参考图。只提取可复用到任何角色、任何场景的拍摄元素，"
    "严格按下面这一行格式输出（不要 JSON、不要解释、不要换行）：\n"
    "【4~10 字标题】；动作：…；神态：…；机位：…；滤镜：…；照片要求：…\n"
    "整行必须写到 500~650 字，少于 500 字不合格（生图模型靠这些字才抓得准动作）。\n"
    "动作（至少 240 字）写：重心落在哪里、躯干朝向与扭转角、头颈的俯仰与偏转、"
    "每条手臂的肩/肘/腕/手各自的高度与朝向、每只手五根手指的状态与落点、"
    "每条腿的髋/膝/踝朝向、和支撑面或镜头的接触点与距离、身体的力量线；\n"
    "神态（至少 60 字）写：视线落点、眼睑开合、眉、嘴唇开合与嘴角、情绪；\n"
    "机位（至少 100 字）写：竖构图、机位高度、俯仰、等效焦段、相机距离、景别、"
    "人物占照片比例、构图轴线与焦点；\n"
    "滤镜（至少 80 字）写：主光方向与软硬、辅光、色温、对比、颗粒/柔焦/锐化、暗部；\n"
    "照片要求（至少 40 字）写：照片里只有一个人、手指或脚趾根数正确、"
    "不出现相机手机自拍杆、不出现文字水印。\n"
    "用词必须过审（平台会自动审图），不要出现这些词：胸部、胸口、乳沟、事业线、"
    "大腿、大腿根、臀部、屁股、胯、内衣、内裤、情趣、丝袜、渔网袜、吐舌、舌头、"
    "竖中指、挑逗、撩拨、勾引、性感、诱惑、魅惑、湿身、半裸、舔、咬唇、偷拍、偷窥；"
    "对应的动作换成过审说法但不能失真，例如：胸口→锁骨高度，大腿→腿，"
    "臀部→腰侧或髋，内衣→不提，吐舌→舌尖从唇间探出一点点，"
    "竖中指→单手抬起只竖起一根手指朝镜头比「1」、其余手指收拢，"
    "挑逗→若有若无的试探。\n"
    "松弛感硬性要求（用户最在意的点）：绝对不要写成「重心平均落在两脚」「正面站直」「平视看镜头」"
    "这种板正对称的摆拍。必须写出：重心偏向一条腿、另一条腿虚着；肩线一高一低；腰有自然扭转、"
    "上身不是笔直正对镜头；脸稍侧一点、视线不直怼镜头（可看镜头偏左/偏下/垂眼/半垂眼）；"
    "眼睛微眨或半睁，不要瞪大；机位写清俯视或仰视的角度与高度，不要只写「平视」带过。\n"
    "绝对不要写：人物长相、五官、身材、发型、服装、鞋子、饰品、背景地点、文字水印；"
    "也不要出现「背景」「比例」「3:4」「9:16」这类词，不要写像素尺寸。"
)
# 第一次只写到不足 500 字时，拿同一张图再要一次（学造型专用）
LEARN_POSE_EXPAND_PROMPT = (
    "同一张参考图，你上一次写得不够细（不足 500 字），生图模型抓不准动作。"
    "请重新看图，按【4~10 字标题】；动作：…；神态：…；机位：…；滤镜：…；照片要求：… "
    "的格式重写一整行，整行 500~650 字：动作必须写到关节级——重心落点、"
    "每条手臂肩肘腕手各自的高度与朝向、每只手五根手指的状态与落点、"
    "每条腿髋膝踝的朝向、和支撑面或镜头的接触点与距离；"
    "机位、滤镜、照片要求照旧写足；用词遵守过审要求（不写敏感词）。只输出这一行。"
)
# 注意：不要写「不要出现多余的手臂」——新的摆拍提示词里有「另一人的手从镜头外入镜」
# 的构图，这句会和它打架，只约束手指根数就够了
CLOSEUP_STRUCTURE_HAND = (
    "每只手正好 5 根手指（手指根数、长短和关节都要符合真实人体），"
    "手指数量不能多也不能少"
)
CLOSEUP_NEG_TOE = ["多余的脚趾", "缺少脚趾", "粘连的脚趾", "畸形的脚", "多余的脚",
                   "过短的脚趾", "缩成一团的脚趾", "模糊的脚趾"]
CLOSEUP_NEG_HAND = ["多余的手指", "缺少手指", "畸形的手"]
CLOSEUP_NEG_TONGUE = ["分叉的舌头", "裂开的舌头", "两瓣的舌头", "蛇信子", "舌头中缝"]
# 生成失败时她羞涩的道歉（用户指定的固定台词）
CLOSEUP_FAIL_TEXT = "还是不太好意思啦，对不起~"
# 生图额度不足时她的说法（用户指定）
BALANCE_FAIL_TEXT = "手机没电了。。。我去充充电吧"
# 接单话术（随机一句）
CLOSEUP_ACK_FALLBACK = [
    "好呀，我给你拍张特写～",
    "特写啊，那我凑近一点咯，等我～",
    "等我找个角度，给你拍张特写～",
    "收到，我这就拍一张特写～",
]
COSTUME_CLOSEUP_ACK_FALLBACK = [
    "好，我先去换衣服，换好给你拍张特写～",
    "等我翻一下衣柜换好，再拍特写给你～",
    "我去换那套，换完拍张特写给你看～",
]

# ---------------- 互动模块（摸摸 / 捏捏 / 戳戳 / 揉揉 / 拍拍） ----------------
# 提示词单放在 interaction.txt：随机「特写」永远摇不到它们，只有互动触发词才会用到。
# 每行固定以「动作词：【机位短语】；正文」开头，行首动作词决定这条归哪个触发词。
# 语句里出现任意一个触发词就去库里按开头词匹配；库里新加的动作词（例如亲亲：）
# 也会自动成为可识别的触发词，不需要改代码。
INTERACT_PROMPT_FILENAME = "interaction.txt"
INTERACT_TRIGGERS = ("摸摸", "捏捏", "戳戳", "揉揉", "拍拍")
INTERACT_ACTIONS = INTERACT_TRIGGERS  # 兼容旧常量名
# 触发词本身不带角色名：群聊里是否接单仍由 _can_trigger 把关（私聊 / @ / 叫名字）
INTERACT_PAT = re.compile(r"(摸摸|捏捏|戳戳|揉揉|拍拍)(?:\s*(?:一下|下))?")
# 管理员（主人）可以省掉名字：「admin摸摸」「admin捏捏2」指定第 2 条
INTERACT_ADMIN_PAT = INTERACT_PAT
# 「随机衣服互动」：句子里的「互动」或任意互动动作词都算选择了互动模式
INTERACT_WORD_PAT = re.compile(r"(互动|摸摸|捏捏|戳戳|揉揉|拍拍)")
# 触发词在互动库里没有对应条目时，她害羞不接单（随机回一句，不出现图片流程）
INTERACT_SHY_FALLBACK = ["有点害羞", "过一会嘛", "现在先不要嘛", "等会儿再给你"]
# 每条互动提示词的开头格式（AI 草稿和素材校验共用这一句）
INTERACT_PROMPT_FORMAT = "动作词：【机位短语】；正文"
# 互动照里「镜头外那只手」的动作（动作词 → 提示词里的动词短语）
INTERACT_VERB = {
    "摸摸": "轻轻摸着她的脸颊和下巴",
    "捏捏": "用两根手指轻轻捏着她的脸颊",
    "戳戳": "用指尖轻轻戳着她的脸颊",
    "揉揉": "掌心轻轻揉着她的脸颊",
    "拍拍": "轻轻拍着她的头顶和肩膀",
}
# 互动提示词本来就要「镜头外伸进来一只手」，这些负面词会把那只手掐掉，生成前剔掉
INTERACT_NEG_DROP = ("多余的手", "多出来的手臂", "别人在拍她", "路人视角", "第三人称视角")
# 互动提示词是「一张照片里定格的那一刻」，不是视频分镜：生成时再锁一次静态
INTERACT_STILL_LINE = (
    "这是一张静止照片：只拍按下快门这一刻定格的画面；"
    "不要把要求理解成一段连续动作，也不要出现「先…再…随后…」这类先后过程，"
    "所有动作都写成此刻正在发生并保持住的状态。"
)
# 工作台「参考图」页的条件参考图替换了全身参考图：整套衣服以参考图为准
CONDITION_REF_OUTFIT_TEXT = "参考图里的这一身衣服（整套服装和配饰都以参考图为准）"
CONDITION_REF_NAME = "条件参考图服装"
CONDITION_REF_CAPTION = "参考图那套"
INTERACT_ACK_FALLBACK = {
    "摸摸": ["好呀，我这就让你摸摸", "来嘛，我的脸给你摸", "嘻嘻，给你摸摸"],
    "捏捏": ["好呀，我这就让你捏捏", "来捏嘛，轻一点哦", "嘻嘻，捏一下就好"],
}
INTERACT_NO_FILE_TEXT = "互动的提示词还没放好呢，等我弄一下～"

# 00:30 之后裹被子发困的表情
SLEEPY_EXPRESSIONS = [
    "眼睛半睁着、困得睁不开，轻轻打了个哈欠",
    "睡眼惺忪地眯着眼睛，头发有点乱",
    "迷迷糊糊地揉着眼睛，一副没睡醒的样子",
    "困得眼睛发红，把脸往被子里埋",
]

EXPRESSIONS = [
    "嘟着嘴卖萌", "鼓着腮帮子装生气", "调皮地吐舌头", "歪着头坏笑",
    "眨了单眼卖萌", "抿嘴憋笑", "皱着鼻子做鬼脸", "甜甜地笑着",
]
# 都是「另一只手」能做的动作，避免和伸向镜头的自拍手冲突
GESTURES = [
    "比耶", "竖大拇指", "戳着脸颊", "手掌托腮",
    "把剪刀手放在脸颊旁边", "比了个小心心", "比了个调皮的枪手势", "抓着帽子帽檐",
]

# ---------------- 自拍动作（表情 + 手势）----------------
# 日常自拍从这里随机抽一条：每条把「表情」和「另一只手的手势」配对写在一起，
# 比原来 EXPRESSIONS × GESTURES 的独立随机更像真人随手拍的一张，也不会总是那几张脸。
# 「添加素材 → 自拍动作」和生图测试的「自拍」来源也读同一份素材（selfie_actions.txt）。
SELFIE_ACTIONS = [
    {"name": "歪头比耶", "expression": "眼睛弯起来笑、头往一边轻轻歪",
     "gesture": "比一个耶的手势举在脸颊旁边"},
    {"name": "脸颊比心", "expression": "抿着嘴笑、眼睛看着镜头",
     "gesture": "拇指和食指在脸颊旁比一个小爱心"},
    {"name": "戳脸颊", "expression": "嘟着嘴卖萌、腮帮子微微鼓起来",
     "gesture": "食指戳着自己的脸颊"},
    {"name": "手背托腮", "expression": "下巴抵着手背、眼睛半睁着看镜头",
     "gesture": "手背托住下巴"},
    {"name": "挥手打招呼", "expression": "灿烂地笑、露出牙齿",
     "gesture": "五指张开朝镜头挥手"},
    {"name": "撩头发", "expression": "头微微侧着、眼神软下来",
     "gesture": "手指插进发丝里把头发往耳后撩"},
    {"name": "捂嘴偷笑", "expression": "眼睛弯成月牙、憋着笑",
     "gesture": "一只手轻轻捂住嘴"},
    {"name": "食指抵唇", "expression": "眨一只眼、坏笑着",
     "gesture": "食指竖在嘴唇前比「嘘」"},
    {"name": "双手捧脸", "expression": "脸颊有点红、甜甜地笑",
     "gesture": "两只手掌捧住自己的脸颊"},
    {"name": "竖大拇指", "expression": "咧嘴笑、一边眉毛挑起来",
     "gesture": "朝镜头竖起大拇指"},
    {"name": "手放脑后", "expression": "歪着头笑、眼睛睁得圆圆的",
     "gesture": "手背贴在脑后、手肘抬起来"},
    {"name": "比半个心", "expression": "温柔地笑、眼睛看着镜头",
     "gesture": "拇指和食指在胸前比出半个心"},
    {"name": "戳镜头", "expression": "笑嘻嘻的、身体往前倾",
     "gesture": "食指朝镜头方向戳过来"},
    {"name": "抬手挡太阳", "expression": "眯着眼睛笑",
     "gesture": "一只手抬到额头前挡着光"},
    {"name": "剪刀手贴脸", "expression": "眨一只眼、吐了下舌头",
     "gesture": "剪刀手贴在脸颊边"},
]
# 家里自拍时按房间随机（22 点后锁卧室）；这些是房间名，具体环境描述取工作台里的 home_rooms
HOME_ROOM_ORDER = ("客厅", "卧室", "书房", "厨房", "餐厅", "阳台")


WMO_DESC = {
    0: "晴", 1: "大部晴朗", 2: "多云", 3: "阴", 45: "雾", 48: "雾凇",
    51: "毛毛雨", 53: "毛毛雨", 55: "毛毛雨", 56: "冻毛毛雨", 57: "冻毛毛雨",
    61: "小雨", 63: "中雨", 65: "大雨", 66: "冻雨", 67: "冻雨",
    71: "小雪", 73: "中雪", 75: "大雪", 77: "雪粒", 80: "阵雨", 81: "阵雨",
    82: "强阵雨", 85: "阵雪", 86: "强阵雪", 95: "雷阵雨", 96: "雷阵雨",
    99: "强雷阵雨",
}
SNOW_CODES = {71, 73, 75, 77, 85, 86}
CLEAR_CODES = {0, 1}
RAIN_CODES = {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99}

# 早晚在家的场景（不算在 30 个外出地点里）
HOME_SCENES = [
    {"name": "在家吃早饭", "desc": "家里的小餐桌旁，桌上有牛奶、面包和煎蛋，早晨的阳光从窗户照进来", "slot": "morning", "outfit": "宽松家居服"},
    {"name": "在阳台伸懒腰", "desc": "家里的阳台，晾着的衣服、绿植和清晨安静的城市街景", "slot": "morning", "outfit": "宽松家居服"},
    {"name": "在厨房煮面", "desc": "家里的厨房，锅里冒着热气，暖色灯光照着操作台", "slot": "morning", "outfit": "宽松家居服"},
    {"name": "窝在客厅追番", "desc": "家里的客厅，沙发、抱枕、电视屏幕和暖色落地灯", "slot": "evening", "outfit": "宽松家居服"},
    {"name": "趴在床上看手机", "desc": "家里的卧室，床铺、毛绒玩偶和暖色台灯", "slot": "evening", "outfit": "宽松家居服"},
    {"name": "在书桌前写手账", "desc": "家里的书桌，摊开的手账本、彩笔、台灯和窗外的夜景", "slot": "evening", "outfit": "宽松家居服"},
]

# 场景文案模板：外置 scenes.txt 里「文案」行会覆盖这里的同名项
SCENE_TEMPLATES = {
    "outdoor": "{place}，今天的天气是{weather}，{season}，自然光",
    "indoor": "{place}，室内有暖色灯光，窗外是{weather}，{season}",
    "school": "{place}，今天的天气是{weather}，{season}，自然光",
    "rain_indoor": "下雨天的{place}，窗外是雨幕，室内有暖色灯光，今天{weather}",
    "snow": "{place}，下雪天，地上积着雪，旁边有刚堆好的雪人，天空飘着雪花，{season}",
    "home_evening": "{place}，晚上的暖色灯光，{season}",
    "bed": (
        "夜晚的卧室，暖色床头灯亮着，床边有毛绒玩偶，"
        "背景是温馨的床铺、被子和床头柜，{season}"
    ),
    "bed_sleepy": (
        "深夜的卧室，屋里的灯已经关了，只剩屏幕的一点冷光，"
        "被子盖到下巴，窗外是深夜的城市，{season}"
    ),
    "pool": "夏天晴朗的室外泳池边，阳光照在水面上，旁边有躺椅、遮阳伞和蓝色泳池",
}
# 外部场景数据文件：地点 | 类型 | 活动名 | 描述；文案 | 类型 | 模板
SCENE_FILENAME = "scenes.txt"

# 按天气/季节在场景描述后面补一句环境氛围
SEASON_HINT = {
    12: "冬天，空气很冷", 1: "冬天，空气很冷", 2: "冬天，空气很冷",
    3: "春天，路边有花开了", 4: "春天，天气暖和", 5: "春末，天气暖和",
    6: "夏天，阳光很足", 7: "夏天，天气很热", 8: "夏天，天气很热",
    9: "秋天，风凉凉的", 10: "秋天，树叶变黄了", 11: "初冬，风有点冷",
}

# 风格关键词：用户一句话里点名了风格就按用户说的来
REAL_STYLE_PAT = re.compile(r"(真人|写实|真实照片|照片风格|摄影|photoreal|realistic|写实风)")
ANIME_STYLE_PAT = re.compile(r"(二次元|动漫|卡通|动画风|插画风|立绘|2d|2D|2次元)")


