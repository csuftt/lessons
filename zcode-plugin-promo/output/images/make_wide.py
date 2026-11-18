"""把竖版 IDE 面板截图处理成能在幻灯片里 1:1 清晰呈现的宽图。

动机：render.py 的 image 版式 max-height 只有 620/660px，竖图被压到 360px 宽不可读。
处理方式二选一（见 SPEC）：
  split = 上下两段横拼（左栏上半屏 / 右栏下半屏），适合内容均匀的面板截图；
  crop  = 只保留若干纵向片段、竖拼后按目标宽度缩放，适合大片空白的面板截图。
图例不走模板 caption/source（占页面行高且留白），直接叠在图片底部的半透明说明带里。

用法：python make_wide.py
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BG = (250, 246, 236)    # claude 主题底色，用于竖缝与图片底衬
SEAM = 10               # 两栏之间的竖缝宽度(px)
BAND_H = 46             # 底部说明带高度(px)
FONT_PATH = "C:/Windows/Fonts/msyh.ttc"
FONT_SIZE = 23
MAX_W = 1520            # 双栏总宽上限（模板 img max-width 1560，留余量）
MAX_H = 660             # 模板 max-height 上限（无 caption/source 时）

# name -> (模式, 参数, 图例文字)
SPEC = {
    "multi-workspace-tabs":    ("split", None,               "多标签并行会话 · 每个标签一个项目 · 目录色块一眼可辨"),
    "history-directory-chips": ("split", None,               "历史会话按目录分组 · 目录 chips 常驻可拖动排序"),
    "remote-pairing":          ("split", None,               "手机扫码配对 · 远程查看和操控桌面会话"),
    "computer-use":            ("split", None,               "截屏认屏 · 坐标点击 · 窗口管理 · 批量宏"),
    "chat-main":               ("split", None,               "完整会话实拍：工具组卡 / AI 总结 / 逐轮文件更改条一键撤销"),
    "plan-mode":               ("split", None,               "计划模式审批面板 · 停靠输入框上方，等待不限时"),
    "goal-done":               ("split", (630, 1030),        "目标校验通过 · 逐项核验清单 · 目标卡实时显示轮次与用时"),
    # 待命页大段空白：只留顶部标签栏 + 底部 Worktree 开关区，竖拼后放大
    "worktree-standby-toggle": ("crop",  {"keep": [(0, 120), (1225, 1590)], "width": 1300},
                                        "待命页一键开启 · 基于当前 HEAD 建独立副本，原目录不动"),
}

ROOT = Path(__file__).parent


def split_mode(im: Image.Image, skip):
    """上下两段横拼：内容上半进左栏、下半进右栏，源像素 1:1。"""
    w, h = im.size
    if skip:
        y1, y2 = skip
        top = im.crop((0, 0, w, y1))
        bottom = im.crop((0, y2, w, h))
        content = Image.new("RGB", (w, y1 + (h - y2)), BG)
        content.paste(top, (0, 0))
        content.paste(bottom, (0, y1))
        h = y1 + (h - y2)
    else:
        content = im
    seg = min(MAX_H, (h + 1) // 2)
    canvas = Image.new("RGB", (min(w * 2 + SEAM, MAX_W), seg), BG)
    canvas.paste(content.crop((0, 0, w, seg)), (0, 0))
    canvas.paste(content.crop((0, h - seg, w, h)), (w + SEAM, 0))
    return canvas


def crop_mode(im: Image.Image, cfg):
    """只保留 keep 区间（竖拼），再按目标宽度缩放。"""
    w, h = im.size
    keep = cfg["keep"]
    total = sum(b - a for a, b in keep)
    out = Image.new("RGB", (w, total), BG)
    y = 0
    for a, b in keep:
        out.paste(im.crop((0, a, w, b)), (0, y))
        y += b - a
    target = cfg.get("width", w)
    if target != w:
        out = out.resize((target, round(total * target / w)), Image.LANCZOS)
    return out


def draw_band(canvas: Image.Image, text: str):
    """底部半透明深色说明带 + 居中白字。"""
    w, h = canvas.size
    overlay = Image.new("RGBA", (w, BAND_H), (18, 20, 26, 215))
    canvas.paste(Image.alpha_composite(
        canvas.crop((0, h - BAND_H, w, h)).convert("RGBA"), overlay).convert("RGB"),
        (0, h - BAND_H))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype(FONT_PATH, FONT_SIZE)
    except OSError:
        font = ImageFont.load_default()
    bbox = draw.textbbox((0, 0), text, font=font)
    draw.text(((w - (bbox[2] - bbox[0])) / 2 - bbox[0],
               h - BAND_H + (BAND_H - (bbox[3] - bbox[1])) / 2 - bbox[1]),
              text, fill=(245, 242, 236), font=font)


def main():
    for name, (mode, arg, legend) in SPEC.items():
        src = ROOT / f"{name}.png"
        if not src.exists():
            print(f"skip {name}: 源图不存在")
            continue
        im = Image.open(src).convert("RGB")
        canvas = split_mode(im, arg) if mode == "split" else crop_mode(im, arg)
        if legend:
            draw_band(canvas, legend)
        dst = ROOT / f"{name}-wide.png"
        canvas.save(dst, "PNG")
        print(f"{name}: {im.size} --{mode}--> {canvas.size} -> {dst.name}")


if __name__ == "__main__":
    main()