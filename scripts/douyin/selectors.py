"""抖音创作者平台 CSS 选择器常量。

注意：抖音前端频繁更新，选择器可能失效。
优先用文本内容匹配（data-text、textContent），其次用语义化属性，最后才用 class。
"""

# ========== 登录状态检测 ==========
# 登录后右上角出现用户头像容器，id="header-avatar" 是最稳定的特征
# 结构：<div id="header-avatar" class="dropdown-wrapper-* avatar-wrapper-*" aria-haspopup="true">
#         <div class="avatar-*" style="background-image: url(...)">
#       </div>
# 三个选择器按稳定性排列，任一命中即视为已登录
LOGIN_STATUS = "#header-avatar, div[id='header-avatar'], div[aria-haspopup='true'][class*='avatar-wrapper']"

# 登录页二维码容器
# 结构：<div id="douyin_login_comp_scan_code"> → <div id="animate_qrcode_container"> → <img>
QRCODE_CONTAINER = "#douyin_login_comp_scan_code, #animate_qrcode_container"

# 二维码图片
# 优先用 aria-label，再用稳定 id 内的 img，最后用 class 模糊匹配
QRCODE_IMG = (
    "img[aria-label='二维码'], "
    "#animate_qrcode_container img, "
    "#douyin_login_comp_scan_code img, "
    "img[class*='qrcode_img']"
)

# 登录页特征（未登录时的标志元素）
# id="douyin_login_comp_scan_code" 只在未登录的扫码页存在
LOGIN_PAGE_MARK = "#douyin_login_comp_scan_code, div[class*='scan_qrcode_login']"

# ========== 图文/图集发布页 ==========
# 上次未发布提示条中的"放弃"按钮
DRAFT_GIVE_UP = "span[class*='give-up']"

# 上传区域外层容器（拖拽区）
# 结构：<div class="container-drag-VAfIfu" role="presentation" tabindex="0">
UPLOAD_AREA = "div[class*='container-drag'][role='presentation']"

# 上传按钮（"上传图文"，备用：input 不存在时点击触发）
# 结构：<button class="semi-button semi-button-primary container-drag-btn-k6XmB4">
UPLOAD_BUTTON = "button[class*='container-drag-btn']"

# 文件上传 input（已在 DOM 中，clip-path 隐藏，CDP 可直接操作）
# 结构：<input accept="image/png,image/jpeg,..." multiple type="file" tabindex="-1">
FILE_INPUT = "input[type='file'][accept*='image']"

# ========== 上传完成后跳转的发布详情页 ==========
# 上传成功后浏览器自动跳转到 /content/post/image?... 页面

# 图片预览项（上传后出现的可拖拽预览卡片）
# 结构：<div class="img-Sb1Kaq" draggable="true" style="background-image: url(...)">
IMAGE_PREVIEW = "div[class*='img-'][draggable='true']"

# "继续添加"按钮（出现表示上传已完成）
# 结构：<button class="semi-button ... continue-add-clE5aC">继续添加</button>
ADD_MORE_BUTTON = "button[class*='continue-add']"

# 标题输入框
# 结构：<input class="semi-input semi-input-default" type="text" placeholder="添加作品标题">
TITLE_INPUT = "input[placeholder='添加作品标题']"

# 描述/正文输入框（Slate.js contentEditable）
# 结构：<div contenteditable="true" data-placeholder="添加作品描述..." class="zone-container editor-comp-publish ...">
DESC_INPUT = "div[contenteditable='true'][data-placeholder='添加作品描述...']"

# 工具栏"#添加话题"按钮（点击后在描述框插入 # 并显示联想）
TAG_TOOLBAR_BUTTON = "div[class*='toolbar-button'][class*='spPS4r']:first-child"

# 话题联想列表容器（输入 # 后出现）
TAG_SUGGESTION = "div[class*='tag-list'], ul[class*='suggest'], div[class*='suggestion'], div[class*='mention']"

# 话题联想第一个选项
TAG_FIRST_ITEM = "div[class*='tag-list'] li:first-child, ul[class*='suggest'] li:first-child, div[class*='mention'] li:first-child"

# 发布按钮
# 结构：<button class="button-dhlUZE primary-cECiOJ fixed-J9O8Yw">发布</button>
PUBLISH_BUTTON = "button[class*='primary-'][class*='button-']"

# 封面选择区域
# 结构：<div class="cover-aR0IPJ clickable-tUALXZ" style="background-image: ...">
COVER_SELECT = "div[class*='cover-'][class*='clickable-']"

# 弹窗/遮罩（发布前可能出现确认弹窗）
MODAL = "div[class*='modal'], div[class*='dialog']"

# ========== 音乐选择 ==========

# "选择音乐"触发按钮（发布详情页右侧面板）
# 结构：<span class="action-Q1y01k">选择音乐</span>
MUSIC_SELECT_TRIGGER = "span[class*='action-']"

# 音乐选择侧边抽屉（Semi SideSheet）
MUSIC_SIDESHEET = "div.semi-sidesheet-inner"

# 收藏 tab（data-scrollkey="fav-1-bar"）
MUSIC_TAB_FAV = "div[role='tab'][data-scrollkey='fav-1-bar']"

# 推荐 tab（data-scrollkey="recommend-1-bar"）
MUSIC_TAB_RECOMMEND = "div[role='tab'][data-scrollkey='recommend-1-bar']"

# 音乐卡片容器（列表中每一项）
MUSIC_CARD = "div.card-container-tmocjc"

# 音乐卡片上的"使用"按钮
MUSIC_USE_BTN = "button.apply-btn-LUPP0D"

# ========== 发布设置 ==========

# 保存权限"不允许"的 input（在 container-JweCrL 容器内 value='0'）
SAVE_PERM_DISALLOW_INPUT = "div[class*='container-JweCrL'] input[value='0']"

# 发布时间"定时发布"的 input（在 schedule-part 容器内 value='1'）
SCHEDULE_TIMED_INPUT = "div[class*='schedule-part'] input[value='1']"

# 定时发布时间输入框（Semi DatePicker）
SCHEDULE_DATE_INPUT = "input[format='yyyy-MM-dd HH:mm']"

