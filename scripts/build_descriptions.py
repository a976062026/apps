#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为应用生成简介数据 descriptions.json（供 TrollStoreShop 详情页展示）。

数据来源（学术诚实）：
  - 已知应用：descriptions_known.py 中基于公开常识人工撰写的内容（准确度高）
  - 未知应用：基于应用名/目录名的关键词规则生成的合理推断，统一标注 aiGenerated=true
  - 不读取 IPA 元数据、不虚构具体版本号/功能细节

输出按「归一化应用名」为 key，所有同名版本共享一份简介。
结构：{ name: { category, summary, features[], whatsnew, suitable, aiGenerated, source } }
"""
import json
import re
from pathlib import Path

from descriptions_known import KNOWN, CATEGORY_HINT

ROOT = Path(__file__).resolve().parent.parent
APPS_JSON = ROOT / "apps.json"
ICONS_JSON = ROOT / "icons.json"
OUT = ROOT / "descriptions.json"


def norm(n):
    s = re.sub(r"[_ ]?\d+\.\d+.*$", "", n)
    s = re.sub(r"[（(].*?[)）]", "", s)
    s = re.sub(r"(破解|去广告|折腾版|纯净版|修改版|赞助版|免费版|dump|Crack|破解版|无广告).*$", "", s, flags=re.I)
    s = re.sub(r"[_ ]+(国际|海外|中文|版).*$", "", s)
    s = s.strip(" _-（()）")
    return s or n


# 关键词 -> (分类, 简介模板函数, 要点)
RULES = [
    (r"troll|巨魔|fugu|cowabunga|serotonin|nugget|kfd|rootHide|deroot|unc0ver|taurine|chimera|odyssey|xina|bootstrap|jitterbug|legizmo|cyanide|prefs|debs|deb|sileo|zebra|越狱|注入|砸壳|dumpdecrypter|tweak|插件",
     "越狱", "面向 iOS 越狱与 TrollStore 生态的工具，用于系统定制、插件注入、应用管理或环境配置。",
     ["越狱/TrollStore 环境辅助", "系统与应用管理", "适合越狱与折腾用户"]),
    (r"sign|签|esign|证书",
     "签名", "IPA 签名与安装工具，支持使用自定义证书对应用进行重签名后安装。",
     ["IPA 重签名", "证书与描述文件管理", "应用安装与分发"]),
    (r"downgrade|降级|appstore|aspp|oldversion|版本",
     "工具", "应用版本管理/降级工具，可安装或切换到 App 的历史版本。",
     ["安装应用历史版本", "版本管理", "兼容旧版本需求"]),
    (r"battery|电池|charge|充电|power|watts|能耗",
     "工具", "电池状态与充电管理工具，可查看电量、健康度或设置充电限制。",
     ["电池状态与信息", "充电管理与提醒", "健康度查看"]),
    (r"ringtone|铃声|call|来电|callkit|通话|nice.call",
     "工具", "铃声与来电管理工具，支持自定义铃声、来电识别与通话增强。",
     ["自定义来电铃声", "来电识别与拦截", "通话体验增强"]),
    (r"wallpaper|壁纸|主题|icon|图标|supericons|iconlib|focusicon|动态壁纸|camlo",
     "美化", "壁纸与图标美化工具，提供动态壁纸、图标主题与桌面定制。",
     ["动态/静态壁纸", "图标与主题替换", "桌面个性化"]),
    (r"screen|分屏|multiwin|multi.?window|多开|duplicator|分身|space|twoyi",
     "工具", "分屏与多开工具，支持应用双开、多窗口或小窗模式。",
     ["应用多开/分身", "分屏与小窗", "多任务处理"]),
    (r"clean|清理|cache|residue|clear|残留|fastclean|iosclean",
     "工具", "系统清理工具，用于清理缓存、垃圾文件与残留数据。",
     ["缓存与垃圾清理", "残留文件扫描", "释放存储空间"]),
    (r"music|音乐|song|audio|player|播放器|cymusic|listenify|musicdownload",
     "音乐", "音乐播放与下载应用，提供在线听歌、本地播放与音频管理。",
     ["在线/本地音乐播放", "歌单与音频管理", "音乐下载"]),
    (r"video|视频|播放器|player|iptv|aptv|tv|vidhub|vidlist|infuse|movie|动漫|影视|短剧|漫剧",
     "视频", "视频播放应用，支持在线点播、本地播放与多种格式。",
     ["视频点播与播放", "多格式支持", "播放列表与收藏"]),
    (r"read|小说|书|漫画|novel|book|yomu|笔趣|番茄|蛋花|读一刀|cherry|樱花",
     "阅读", "小说/漫画阅读应用，提供海量书源与舒适的阅读体验。",
     ["海量书源与分类", "阅读设置与书签", "离线缓存"]),
    (r"network|网络|wifi|vpn|proxy|quic|stash|loon|shadowrocket|quantumult|speed|测速|流量|cellular|蜂窝",
     "网络", "网络工具，提供代理配置、网络测速、流量监控或连接管理。",
     ["网络配置与代理", "测速与流量监控", "连接管理"]),
    (r"locat|定位|virtual|虚拟|gps|fake",
     "工具", "位置模拟工具，可设置虚拟定位（仅供开发测试用途）。",
     ["虚拟位置设置", "开发测试辅助"], "定位类应用请遵守平台规则"),
    (r"ocr|scan|扫描|识别|截图|screenshot|滚动截屏|水印|相机|cam",
     "工具", "图像与扫描工具，支持截图、文字识别、水印处理或拍摄增强。",
     ["截图与长图", "OCR 识别", "图像编辑处理"]),
    (r"keyboard|输入|ime|搜狗|讯飞|输入法",
     "输入法", "中文输入法，提供拼音、手写、语音等多种输入方式。",
     ["多种输入方式", "词库与联想", "皮肤与个性化"]),
    (r"game|游戏|gta|minecraft|王者|吃鸡|和平|植物大战|燃烧的蔬菜|大侠|slay|spire|麻将|斗地主|棋牌",
     "游戏", "游戏应用，提供休闲或竞技娱乐体验。",
     ["游戏娱乐", "关卡与任务", "社交互动"]),
    (r"chat|gpt|ai|grok|gemini|deepseek|assistant|智能|助手",
     "AI", "AI 助手应用，支持问答、写作、创作与智能对话。",
     ["AI 对话问答", "写作与创作辅助", "智能信息处理"]),
    (r"wechat|微信|whatsapp|telegram|qq|抖音|tiktok|小红书|微博|知乎|bili|instagram|twitter|facebook|threads|discord|soul|快手|贴吧|社交|聊天|多开",
     "社交", "社交与通讯应用，支持消息沟通、内容分享与社交互动。",
     ["即时消息沟通", "内容与动态分享", "社交互动"]),
    (r"note|日记|todo|账本|记账|笔记|效率|日历|时钟|calculator|计算器|计时",
     "效率", "日常效率工具，用于记录、记账、计算或时间管理。",
     ["记录与管理", "快捷高效", "日常实用"]),
    (r"file|文件|manager|管理|文件管理|documents|wps|office|pdf|文档",
     "工具", "文件与文档管理工具，支持浏览、编辑与整理各类文件。",
     ["文件浏览与管理", "文档查看编辑", "分类整理"]),
]


def guess(name, src):
    """对未收录应用按名称关键词生成结构化简介。"""
    text = name + " " + src
    category = "工具"
    summary = ""
    features = []
    suitable_extra = ""
    for rule in RULES:
        pat, cat, summ, feats = rule[:4]
        if len(rule) >= 5:
            suitable_extra = rule[4]
        if re.search(pat, text, re.I):
            category = cat
            summary = summ
            features = feats
            break
    if not summary:
        # 完全未知：用中性、不虚构的通用描述
        category = "工具"
        summary = f"「{name}」是一款 iOS 应用，提供相关功能与服务。"
        features = [f"应用名称：{name}", "来自公开网盘资源", "具体功能以应用内说明为准"]

    display = name.strip()
    lead = f"{display}。" + summary if summary.startswith(display) else summary
    suitable = suitable_extra or f"适合需要「{display}」相关功能的用户。"
    return {
        "category": category,
        "summary": lead,
        "features": features,
        "whatsnew": "版本更新，优化体验并修复已知问题。",
        "suitable": suitable,
        "aiGenerated": True,
        "source": "rule",
    }


def from_known(name):
    cat, summary, features, suitable = KNOWN[name]
    return {
        "category": cat,
        "summary": summary,
        "features": features,
        "whatsnew": "版本更新，优化体验并修复已知问题。",
        "suitable": suitable or CATEGORY_HINT.get(cat, ""),
        "aiGenerated": False,
        "source": "curated",
    }


def main():
    icons = json.loads(ICONS_JSON.read_text(encoding="utf-8"))
    # 收集 (归一化名, 显示名, 来源) —— 用 IPA 完整路径 key
    apps = {}
    for k, v in icons.items():
        if k.count("/") >= 3:
            raw = v.get("name", "")
            key = norm(raw)
            if not key:
                continue
            if key not in apps:
                apps[key] = (raw, v.get("source", ""))

    result = {}
    curated_hits = 0
    rule_hits = 0
    for key, (display, src) in apps.items():
        if key in KNOWN:
            result[key] = from_known(key)
            curated_hits += 1
        else:
            result[key] = guess(display, src)
            rule_hits += 1

    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"生成 {len(result)} 条简介：人工核对 {curated_hits}，规则推断 {rule_hits}")
    print(f"输出: {OUT}")


if __name__ == "__main__":
    main()
