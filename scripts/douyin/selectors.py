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
# 图集 TAB 切换按钮（发布页顶部的"图集"选项卡）
ALBUM_TAB = "li[class*='upload-tab']"

# 文件上传输入框（图片上传区域的 file input）
FILE_INPUT = "input[type='file']"

# 图片预览区域（判断上传完成）
IMAGE_PREVIEW = "div[class*='image-item'], div[class*='img-item'], div[class*='upload-item']"

# 上传进度条（等待其消失）
UPLOAD_PROGRESS = "div[class*='progress']"

# 标题输入框
TITLE_INPUT = "input[placeholder*='标题'], div[class*='title-input'] input"

# 描述/正文输入框（支持 textarea 和 contentEditable div）
DESC_INPUT = (
    "div[class*='desc-input'], div[class*='caption'], textarea[placeholder*='描述'],"
    " div[class*='editor'][contenteditable='true']"
)

# 话题/标签输入框（输入 # 后出现的建议框触发器）
TAG_INPUT = "div[class*='tag-input'] input, input[placeholder*='话题'], input[placeholder*='标签']"

# 话题联想列表容器
TAG_SUGGESTION = "div[class*='tag-list'], ul[class*='suggest'], div[class*='suggestion']"

# 话题联想第一个选项
TAG_FIRST_ITEM = "div[class*='tag-list'] li:first-child, ul[class*='suggest'] li:first-child"

# 发布按钮
PUBLISH_BUTTON = "button[class*='publish'], div[class*='publish-btn'] button"

# 封面选择区域
COVER_SELECT = "div[class*='cover-select'], div[class*='cover-item']"

# 弹窗/遮罩（发布前可能出现确认弹窗）
MODAL = "div[class*='modal'], div[class*='dialog']"
