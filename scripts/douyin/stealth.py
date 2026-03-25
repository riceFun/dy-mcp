"""反检测配置：UA / Client Hints / JS 注入 / Chrome 启动参数。"""

from __future__ import annotations

import platform as _platform

_CHROME_VER = "136"
_CHROME_FULL_VER = "136.0.0.0"


def _build_platform_config() -> dict:
    """根据实际操作系统生成一致的 UA / Client Hints / WebGL 配置。"""
    system = _platform.system()

    brands = [
        {"brand": "Chromium", "version": _CHROME_VER},
        {"brand": "Google Chrome", "version": _CHROME_VER},
        {"brand": "Not-A.Brand", "version": "24"},
    ]
    full_version_list = [
        {"brand": "Chromium", "version": _CHROME_FULL_VER},
        {"brand": "Google Chrome", "version": _CHROME_FULL_VER},
        {"brand": "Not-A.Brand", "version": "24.0.0.0"},
    ]

    if system == "Darwin":
        arch = "arm" if _platform.machine() == "arm64" else "x86"
        return {
            "ua": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                f"Chrome/{_CHROME_FULL_VER} Safari/537.36"
            ),
            "nav_platform": "MacIntel",
            "ua_metadata": {
                "brands": brands,
                "fullVersionList": full_version_list,
                "platform": "macOS",
                "platformVersion": "14.5.0",
                "architecture": arch,
                "model": "",
                "mobile": False,
                "bitness": "64",
                "wow64": False,
            },
            "webgl_vendor": "Apple Inc.",
            "webgl_renderer": (
                "ANGLE (Apple, ANGLE Metal Renderer: Apple M1, Unspecified Version)"
            ),
        }

    if system == "Windows":
        return {
            "ua": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                f"Chrome/{_CHROME_FULL_VER} Safari/537.36"
            ),
            "nav_platform": "Win32",
            "ua_metadata": {
                "brands": brands,
                "fullVersionList": full_version_list,
                "platform": "Windows",
                "platformVersion": "15.0.0",
                "architecture": "x86",
                "model": "",
                "mobile": False,
                "bitness": "64",
                "wow64": False,
            },
            "webgl_vendor": "Google Inc. (Intel)",
            "webgl_renderer": (
                "ANGLE (Intel, Intel(R) UHD Graphics 630 (CML GT2), Direct3D11)"
            ),
        }

    # Linux
    return {
        "ua": (
            "Mozilla/5.0 (X11; Linux x86_64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            f"Chrome/{_CHROME_FULL_VER} Safari/537.36"
        ),
        "nav_platform": "Linux x86_64",
        "ua_metadata": {
            "brands": brands,
            "fullVersionList": full_version_list,
            "platform": "Linux",
            "platformVersion": "6.5.0",
            "architecture": "x86",
            "model": "",
            "mobile": False,
            "bitness": "64",
            "wow64": False,
        },
        "webgl_vendor": "Google Inc. (Mesa)",
        "webgl_renderer": (
            "ANGLE (Mesa, Mesa Intel(R) UHD Graphics 630 (CML GT2), OpenGL 4.6)"
        ),
    }


PLATFORM_CONFIG = _build_platform_config()
REALISTIC_UA = PLATFORM_CONFIG["ua"]


def build_ua_override(chrome_full_ver: str | None = None) -> dict:
    """构建 Emulation.setUserAgentOverride 参数。"""
    ver = chrome_full_ver or _CHROME_FULL_VER
    major = ver.split(".")[0]
    system = _platform.system()

    brands = [
        {"brand": "Chromium", "version": major},
        {"brand": "Google Chrome", "version": major},
        {"brand": "Not-A.Brand", "version": "24"},
    ]
    full_version_list = [
        {"brand": "Chromium", "version": ver},
        {"brand": "Google Chrome", "version": ver},
        {"brand": "Not-A.Brand", "version": "24.0.0.0"},
    ]

    if system == "Darwin":
        arch = "arm" if _platform.machine() == "arm64" else "x86"
        ua = (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            f"Chrome/{ver} Safari/537.36"
        )
        nav_platform = "MacIntel"
        ua_platform = "macOS"
        platform_ver = "14.5.0"
    elif system == "Windows":
        arch = "x86"
        ua = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            f"Chrome/{ver} Safari/537.36"
        )
        nav_platform = "Win32"
        ua_platform = "Windows"
        platform_ver = "15.0.0"
    else:
        arch = "x86"
        ua = (
            "Mozilla/5.0 (X11; Linux x86_64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            f"Chrome/{ver} Safari/537.36"
        )
        nav_platform = "Linux x86_64"
        ua_platform = "Linux"
        platform_ver = "6.5.0"

    return {
        "userAgent": ua,
        "platform": nav_platform,
        "userAgentMetadata": {
            "brands": brands,
            "fullVersionList": full_version_list,
            "platform": ua_platform,
            "platformVersion": platform_ver,
            "architecture": arch,
            "model": "",
            "mobile": False,
            "bitness": "64",
            "wow64": False,
        },
    }


_STEALTH_JS_TEMPLATE = """
(() => {
    // 1. navigator.webdriver
    const wd = Object.getOwnPropertyDescriptor(Navigator.prototype, 'webdriver');
    if (wd && wd.get) {
        Object.defineProperty(Navigator.prototype, 'webdriver', {
            get: new Proxy(wd.get, { apply: () => false }),
            configurable: true,
        });
    }

    // 2. chrome.runtime
    if (!window.chrome) window.chrome = {};
    if (!window.chrome.runtime) {
        window.chrome.runtime = { connect: () => {}, sendMessage: () => {} };
    }

    // 3. chrome.app
    if (!window.chrome.app) {
        window.chrome.app = {
            isInstalled: false,
            InstallState: {
                DISABLED: 'disabled',
                INSTALLED: 'installed',
                NOT_INSTALLED: 'not_installed',
            },
            RunningState: {
                CANNOT_RUN: 'cannot_run',
                READY_TO_RUN: 'ready_to_run',
                RUNNING: 'running',
            },
            getDetails: function() {},
            getIsInstalled: function() {},
            installState: function() { return 'not_installed'; },
            runningState: function() { return 'cannot_run'; },
        };
    }

    // 4. navigator.vendor
    Object.defineProperty(navigator, 'vendor', {
        get: () => 'Google Inc.',
        configurable: true,
    });

    // 5. languages
    Object.defineProperty(navigator, 'languages', {
        get: () => ['zh-CN', 'zh', 'en-US', 'en'],
        configurable: true,
    });

    // 6. permissions
    const originalQuery = window.navigator.permissions?.query;
    if (originalQuery) {
        window.navigator.permissions.query = (parameters) =>
            parameters.name === 'notifications'
                ? Promise.resolve({ state: Notification.permission })
                : originalQuery(parameters);
    }

    // 7. WebGL
    const overrideWebGL = (proto) => {
        const original = proto.getParameter;
        proto.getParameter = function(p) {
            if (p === 37445) return '$$WEBGL_VENDOR$$';
            if (p === 37446) return '$$WEBGL_RENDERER$$';
            return original.call(this, p);
        };
    };
    overrideWebGL(WebGLRenderingContext.prototype);
    if (typeof WebGL2RenderingContext !== 'undefined') {
        overrideWebGL(WebGL2RenderingContext.prototype);
    }

    // 8. hardwareConcurrency
    Object.defineProperty(navigator, 'hardwareConcurrency', {
        get: () => [4, 8][Math.floor(Math.random() * 2)],
        configurable: true,
    });

    // 9. deviceMemory
    Object.defineProperty(navigator, 'deviceMemory', {
        get: () => [4, 8][Math.floor(Math.random() * 2)],
        configurable: true,
    });

    // 10. navigator.connection
    Object.defineProperty(navigator, 'connection', {
        get: () => ({
            effectiveType: '4g',
            downlink: 10,
            rtt: 50,
            saveData: false,
        }),
        configurable: true,
    });

    // 11. chrome.csi / chrome.loadTimes
    if (window.chrome) {
        window.chrome.csi = function() { return {}; };
        window.chrome.loadTimes = function() { return {}; };
    }
})();
"""

STEALTH_JS = (
    _STEALTH_JS_TEMPLATE
    .replace("$$WEBGL_VENDOR$$", PLATFORM_CONFIG["webgl_vendor"])
    .replace("$$WEBGL_RENDERER$$", PLATFORM_CONFIG["webgl_renderer"])
)

STEALTH_ARGS = [
    "--disable-blink-features=AutomationControlled",
    "--disable-infobars",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-background-timer-throttling",
    "--disable-backgrounding-occluded-windows",
    "--disable-renderer-backgrounding",
    "--disable-component-update",
    "--disable-extensions",
    "--disable-sync",
    "--window-size=1440,900",
]
