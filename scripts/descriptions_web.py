#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""web 来源简介覆盖层（source=web-article）。

内容整理自公开文章（微信公众号文章等），人工核对后录入；
仅在公开资料确实可查时收录，不做猜测。osNote 为支持系统的补充说明
（用于 IPA 元数据最低版本与漏洞/环境实际可用范围不一致的情况）。

构建时优先级：descriptions_web > descriptions_ai > uncollected。
"""

# 依据文件名标注与社区常识整理（非直接来自单篇文章）的条目 → source=manual
MANUAL = {"管替", "61", "57", "仅支持", "a", "DS", "Wi", "Tips"}

WEB = {
    "3105": {
        "category": "文件",
        "summary": (
            "3105 是开发者 YangJiiii（EnsWilde 作者）基于 iOS 沙盒逃逸漏洞 bad query "
            "打造的文件管理工具，定位类似 Filza，可浏览与管理 App 容器文件，且不会被"
            "检测为越狱；附带补丁、壁纸与缓存清理功能，支持中文（首页右上角设置切换）。"
        ),
        "features": [
            "文件管理：复制/移动/重命名/删除/新建/分享，多个文件可压缩为 ZIP（目前仅能识别 App 数据目录）",
            "补丁：支持补丁的创建、导入与分享，长按容器文件可一键创建补丁",
            "壁纸：支持 .tendies 壁纸文件，与 Nugget / Pocket 互通",
            "一键清理：按容量排序清理 Library/Caches 与 tmp，Documents、偏好设置与钥匙串保持不变",
            "安装注意：需证书签名，不支持 SideStore / AltStore / 爱思 / LiveContainer；签名时不可更改标识符 ID，与 FilzaSlop 不能共存",
            "风险提示：研究向开源项目，无 root 权限，仅可操作 App 容器数据；修改文件有闪退/数据丢失风险，操作前请备份",
        ],
        "suitable": "巨魔用户（需证书签名安装）",
        "osNote": "实际可用范围受漏洞覆盖限制，公开资料为 iOS 17.0–18.7.x / 26.0–27.x（随工具更新变化）；IPA 元数据标注的最低安装版本不代表漏洞可用范围",
    },
    "3106": {
        "category": "文件",
        "summary": (
            "3106 为 3105 的系列后续版本（同一开发者 YangJiiii，基于沙盒逃逸漏洞的文件"
            "管理工具），公开资料暂少，具体差异以应用内为准。"
        ),
        "features": [],
        "suitable": "—",
        "osNote": "系列工具实际可用范围受漏洞覆盖限制，IPA 元数据标注的最低安装版本不代表漏洞可用范围",
    },
    "Picasso": {
        "category": "工具",
        "summary": (
            "Picasso 是利用 MDC / KFD 漏洞的巨魔安装辅助管理器（定位类似 Misaka），"
            "支持 iOS 15.0–16.5 及 16.6 Beta，可用于在受支持设备上安装 TrollStore 巨魔商店。"
        ),
        "features": [
            "利用 MDC / KFD 漏洞注入并安装 TrollStore",
            "内置 Explore 源浏览与安装入口",
            "若打开或注入时设备重启，多为 KFD 偏移值与设备不匹配，可多次尝试或换用其他同类工具",
            "需自签安装（爱思助手 / 证书签名工具均可）",
        ],
        "suitable": "iOS 15.0–16.6 Beta 设备安装巨魔用",
        "osNote": "公开资料标注支持 iOS 15.0–16.5 及 16.6 Beta；IPA 元数据最低版本仅代表可安装，不代表漏洞可用",
    },
    "TulingX": {
        "category": "工具",
        "summary": "TulingX 是一款网络工具，经 TestFlight 渠道分发测试；具体功能以应用内为准。",
        "features": [],
        "suitable": "—",
    },
    # ===== 2026-12-23 批量补录 =====
    "iPadn": {
        "category": "工具",
        "summary": (
            "iPadn 是开发者 Meng Ang 开源的第三方 App Store 下载管理工具，主打应用降级："
            "登录 Apple 账号后可下载应用任意历史版本与已下架应用（需账号此前获取过），"
            "并支持一键安装、原生安装、本机证书安装、隔空投送等多种安装方式；免费、中文界面。"
        ),
        "features": [
            "多地区商店搜索：支持应用名称、App ID 或链接搜索，可切换商店地区（国区/美区等）与平台（iPhone/iPad/Apple TV/Mac）",
            "历史版本与已下架应用：进入详情下拉查看版本历史下载旧版；已购但下架的应用可按 App ID 找回下载",
            "多种安装方式：一键安装（免设置）、原生安装（需配对，App Store 可识别、可保资料覆盖安装）、本机证书安装、隔空投送安装",
            "附加功能：多地区价格比价、新版本/降价/限免/下架提醒、桌面小组件、快捷指令、WiFi 传输导出 IPA",
            "版本说明：标准版含实时活动与小组件（需 2 个 App ID）；精简版不含扩展（1 个 App ID，适合签名受限场景）",
            "注意：下载的 IPA 来自 App Store 且带官方签名，安装后永不过期；需登录 Apple 账号，介意者请勿使用；部分功能需 App Groups 权限与开发者模式",
        ],
        "suitable": "iOS 16.0+；巨魔、证书自签、ID 自签均可安装",
    },
    "foxok": {
        "category": "工具",
        "summary": (
            "Foxok 是一款注重脚本扩展的 iOS 浏览器，支持 JavaScript 脚本（油猴类脚本）的"
            "安装与运行，可自定义增强网页功能；脚本能力较强，具体以应用内为准。"
        ),
        "features": [],
        "suitable": "—",
    },
    "Shu": {
        "category": "工具",
        "summary": (
            "Shu 是一款文件预览工具，支持常见文档、图片等格式的快速预览与解压管理；"
            "已从 App Store 下架（社区降级工具的已下架应用清单中收录），此前购买过的账号可找回。"
        ),
        "features": [],
        "suitable": "—",
    },
    "管替": {
        "category": "社交",
        "summary": (
            "巨魔圈「官替」类安装包：基于微信官方版本（文件名标注 8.0.62）的多合一替换"
            "版本，利用 TrollStore 免签名校验特性安装，常用于多开或功能增强。修改版存在"
            "被官方检测、封号的风险，使用前务必备份聊天数据。"
        ),
        "features": [],
        "suitable": "巨魔用户",
    },
    "61": {
        "category": "社交",
        "summary": (
            "巨魔圈「官替」安装包（编号 61，社区惯例多对应微信 8.0.61 时期的官方替换版），"
            "利用 TrollStore 免签名校验特性安装，常用于多开或替换保留旧版；具体以应用内为准，"
            "修改版存在封号风险。"
        ),
        "features": [],
        "suitable": "巨魔用户",
    },
    "57": {
        "category": "社交",
        "summary": (
            "巨魔圈「官替」安装包（编号 57，社区惯例多对应微信 8.0.57 时期的官方替换版），"
            "利用 TrollStore 免签名校验特性安装，常用于多开或替换保留旧版；具体以应用内为准，"
            "修改版存在封号风险。"
        ),
        "features": [],
        "suitable": "巨魔用户",
    },
    "仅支持": {
        "category": "个性化",
        "summary": (
            "Blossom 动态壁纸（目录文件名含「仅支持17.0」标注）：为锁屏/桌面提供动态壁纸"
            "资源的应用；系统兼容范围以应用内与实际运行为准。"
        ),
        "features": [],
        "suitable": "—",
    },
    "a": {
        "category": "工具",
        "summary": (
            "a-Shell mini：开源终端模拟器，支持常用 Unix 命令与 Python，可在本地执行脚本、"
            "管理文件；mini 为轻量版本（完整版另含 Lua/TeX 等能力）。"
        ),
        "features": [],
        "suitable": "—",
    },
    "DS": {
        "category": "工具",
        "summary": (
            "DS Cloud：群晖（Synology）官方云同步客户端，用于在移动端与 DiskStation（NAS）"
            "之间同步指定文件夹（文件名标注自签专用）。"
        ),
        "features": [],
        "suitable": "—",
    },
    "Wi": {
        "category": "工具",
        "summary": "Wi-Fi 开关：巨魔环境的 Wi-Fi 快捷开关小工具（文件名标注巨魔玩家），具体功能以应用内为准。",
        "features": [],
        "suitable": "巨魔用户",
    },
    "Tips": {
        "category": "娱乐",
        "summary": "伪装成系统「提示」App 的娱乐应用（文件名标注仅供娱乐），无实际系统功能。",
        "features": [],
        "suitable": "—",
    },
}
