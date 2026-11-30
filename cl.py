# =====================================================================
# LINUXA - Module 7: Interface & User Interaction (واجهة المستخدم)
# =====================================================================
# الملف ده هو الواجهة بس. مفيهوش صوت حقيقي ولا AI ولا تنفيذ أوامر.
# شغلته: يعرض الشاشات (مايك -> تسجيل -> انتظار -> نتيجة أو تأكيد أمني)
# ويستنى الباك يبعتله النتيجة.
#
# التصميم الجديد: بنفسجي منوّر متدرج (زي صفحة LINUXA Overview)، كروت زجاجية،
# سايدبار فيه Home وباقي القايمة، كلمة LINUXA فوق بتنوّر وبتتنطط وإنتي بتسجّلي،
# وأصوات صغيرة (تسجيل / نجاح / خطأ / تحذير) بتتولّد بالكود من غير أي ملفات صوت.
#
# ---------------------------------------------------------------------
# دليل الربط (للي هيربط الباك بالواجهة)  -- ده زي ما كان بالظبط
# ---------------------------------------------------------------------
# 1) اللي يتبدّل بس هو الـ 4 دوال اللي اسمهم mock_... في قسم "MOCK FUNCTIONS":
#       mock_start_recording  -> هنا نادي بداية التسجيل (Module 1)
#       mock_stop_recording   -> هنا نادي إيقاف التسجيل وابدأ المعالجة
#       mock_confirm_action   -> اليوزر وافق على أمر خطير (ابعت الموافقة لـ Module 5/6)
#       mock_cancel_action    -> اليوزر رفض (ابعت الإلغاء)
#    وامسح الدالتين _mock_backend_processing و _mock_finish_confirmed بعد ما
#    تربط، لأنهم بس بيمثلوا الباك.
#    (الأصوات والأنيميشن جوه دوال الواجهة نفسها، فمش هتتأثر لما تبدّل الـ mock.)
#
# 2) الباك يرجّع أي نتيجة عن طريق دالة واحدة بس:
#       app.show_backend_result(result_dict)
#    ومتنادوش على resultframe / confirmationframe مباشرة.
#
# 3) شكل الـ dict المقبول:
#    أ) نتيجة عادية:
#       {
#         "success": True أو False,          # لازم bool حقيقي، مش نص "true"/"false"
#         "transcription": "Open Chrome",    # اللي الباك سمعه
#         "command": "open_browser(...)",    # الأمر اللي اتفهم
#         "status": "Successfully completed",
#         "error": None أو "رسالة الخطأ",    # بتظهر بس لو success=False
#       }
#    ب) طلب تأكيد أمني (أمر خطير):
#       { "needs_confirmation": True, "message": "نص السؤال لليوزر" }
#
# 4) ملاحظات مهمة:
#    - لو مفتاح ناقص مش هيحصل كراش، هيتعرض نص افتراضي ("..." أو "Unknown").
#      بس لو "success" ناقص الواجهة هتعتبرها فشل وتعرض شاشة الخطأ.
#    - الـ success لازم True/False حقيقي. النص "false" بيتحسب True في بايثون
#      (يعني هتظهر "All Done" على أمر فاشل).
#    - النصوص بتتقص: transcription و command لـ 160 حرف، status لـ 100، error لـ 200.
#    - ممنوع تنادي أي دالة باك تقيلة (تسجيل/نموذج/تنفيذ) على الـ main thread،
#      الواجهة هتهنج وكل الأنيميشن هيقف. شغّلها في threading.Thread
#      زي ما عملت في الـ mock، وبعدين نادي show_backend_result من الثريد.
#    - لو الباك فيه Exception جوه الثريد، لازم يتمسك (try/except) ويتبعت
#      كنتيجة فشل. لو لأ الثريد هيموت بصمت والواجهة هتفضل على "wait a minute"
#      لحد ما يخلص الـ timeout (120 ثانية).
#    - لو النتيجة جت بعد ما الـ timeout يعرض شاشة الخطأ، هتظهر فوقها عادي.
#
# 5) (جديد، اختياري) مستوى الصوت الحقيقي:
#    أثناء التسجيل الدايرة والأعمدة وكلمة LINUXA بيتحركوا بشكل عشوائي ناعم.
#    لو Module 1 عنده مستوى الصوت اللحظي، ابعتيه كل شوية (من أي ثريد) بـ:
#       app.set_audio_level(0.0 .. 1.0)
#    وساعتها الحركة هتمشي مع صوت اليوزر الحقيقي. لو مبعتّيش حاجة بتفضل عشوائية.
# =====================================================================

import customtkinter as ctk
import tkinter as tk
import tkinter.font as tkfont
import threading
import itertools
import random
import time
import math
import os
import sys
import wave
import array
import atexit
import shutil
import tempfile
import subprocess

# Pillow بيجي مع customtkinter أصلاً. بنستخدمه هنا عشان نرسم الخلفية المتدرجة
# والتوهج والكروت الزجاجية والأيقونات (كل ده صور بتتحط على الـ Canvas).
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageTk

RESAMPLE = getattr(Image, "Resampling", Image).LANCZOS


# ---------- الثيمات (كل الألوان في مكان واحد) ----------
# فيه ثيمين: "dark" (بنفسجي منوّر، هو الأساسي) و "light" (لافندر فاتح).
# كل ثيم عبارة عن قاموس بنفس الأسماء. دالة apply_theme بتنسخ ألوان الثيم
# المختار على المتغيرات اللي تحت (BG_COLOR, CARD_COLOR, ...) فباقي الكود مبيتغيرش.
# لو عايزة تغيري لون: غيريه هنا بس.
#
# ملاحظة: القيم اللي على شكل (r, g, b, a) هي ألوان شفافة (a = الشفافية من 0 لـ 255)
# بنستخدمها للكروت الزجاجية.
THEMES = {
    "dark": {
        "BG_COLOR": "#1D1347",        # لون الخلفية الأساسي (بنفسجي غامق)
        "CARD_COLOR": "#2A1B66",      # لون الكروت لما نحتاج لون ثابت
        "CARD_BORDER": "#5A45A8",     # الحدود
        "CARD_HOVER": "#3A2790",
        "ACCENT_COLOR": "#B47BFF",    # لافندر منوّر
        "ACCENT_HOVER": "#9B5CF0",
        "RECORDING_COLOR": "#E07BFF", # ماجنتا منوّر (أثناء التسجيل)
        "SUCCESS_COLOR": "#3DDC84",
        "ERROR_COLOR": "#FF5C8A",
        "ERROR_HOVER": "#E8417A",
        "WARNING_COLOR": "#FFB547",
        "WARNING_PULSE_END": "#6B4A12",  # آخر لون في نبض شاشة التأكيد
        "TEXT_MAIN": "#F1EAFF",
        "TEXT_SUB": "#C9BBF2",
        "TITLE_A": "#E07BFF",         # بداية تدرج كلمة LINUXA
        "TITLE_B": "#8E7BFF",         # نهاية التدرج
        "GLOW_A": "#B47BFF",          # توهج الدايرة (جوه)
        "GLOW_B": "#7F52E8",          # توهج الدايرة (بره)
        "BTN_A": "#8E5BFF",           # تدرج الزراير الرئيسية
        "BTN_B": "#C58BFF",
        "WAVE_A": "#7F52E8",          # ألوان الموجات اللي ورا المايك
        "WAVE_B": "#E07BFF",
        "WAVE_C": "#C9A6FF",
        "PARTICLE": "#C9A6FF",
        "ORB_RING": "#DCCBFF",
        "GLASS_FILL": (255, 255, 255, 15),     # الكارت الزجاجي
        "GLASS_FILL2": (255, 255, 255, 24),    # كارت المعلومات (أوضح شوية)
        "GLASS_LINE": (190, 160, 255, 70),
        "GHOST_HOVER": (255, 255, 255, 26),
        "STAGE_MIX": 0.06,            # قد إيه الكارت بيفتّح لون الخلفية (للتقريب بس)
    },
    "light": {
        "BG_COLOR": "#F3EEFF",
        "CARD_COLOR": "#FFFFFF",
        "CARD_BORDER": "#D9CCFA",
        "CARD_HOVER": "#EDE4FF",
        "ACCENT_COLOR": "#8E5BFF",
        "ACCENT_HOVER": "#7440E8",
        "RECORDING_COLOR": "#C04BFF",
        "SUCCESS_COLOR": "#059669",
        "ERROR_COLOR": "#F43F5E",
        "ERROR_HOVER": "#E11D48",
        "WARNING_COLOR": "#F59E0B",
        "WARNING_PULSE_END": "#FCE3B5",
        "TEXT_MAIN": "#2A1B66",
        "TEXT_SUB": "#6B5C9E",
        "TITLE_A": "#C04BFF",
        "TITLE_B": "#6A5CF5",
        "GLOW_A": "#C58BFF",
        "GLOW_B": "#8E5BFF",
        "BTN_A": "#7F52E8",
        "BTN_B": "#B47BFF",
        "WAVE_A": "#8E5BFF",
        "WAVE_B": "#D46BFF",
        "WAVE_C": "#A98BFF",
        "PARTICLE": "#B47BFF",
        "ORB_RING": "#F3E9FF",
        "GLASS_FILL": (255, 255, 255, 150),
        "GLASS_FILL2": (255, 255, 255, 205),
        "GLASS_LINE": (150, 120, 230, 90),
        "GHOST_HOVER": (142, 91, 255, 30),
        "STAGE_MIX": 0.62,
    },
}

# ---------- بقع الألوان اللي بتعمل التدرج في الخلفية ----------
# كل بقعة = (مكان X, مكان Y, اتساع X, اتساع Y, اللون, القوة)
# الأماكن والاتساع كنسبة من عرض/طول النافذة (0 = الحافة الشمال/فوق، 1 = اليمين/تحت).
# اتساع أكبر = البقعة أوسع وأنعم. القوة من 0 لـ 1.
# البقع دي بتتحرك ببطء (انجراف) عشان الخلفية تبقى حيّة، والألوان بتتداخل في بعض.
BLOBS = {
    "dark": [
        (0.10, 0.04, 0.46, 0.50, "#2E1F6B", 0.95),   # بنفسجي فاتح شوية فوق شمال
        (0.98, 0.02, 0.34, 0.46, "#7F52E8", 0.60),   # بنفسجي منوّر فوق يمين
        (0.80, 1.00, 0.38, 0.42, "#C04BFF", 0.46),   # ماجنتا تحت يمين
        (0.00, 1.00, 0.34, 0.44, "#5B3BD6", 0.66),   # نيلي تحت شمال
        (0.34, 0.00, 0.26, 0.28, "#3A5BFF", 0.26),   # أزرق خفيف فوق
        (0.60, 0.52, 0.36, 0.32, "#4A2A9E", 0.30),   # توهج هادي في النص
    ],
    "light": [
        (0.98, 0.02, 0.34, 0.46, "#CDB8FC", 0.95),   # لافندر فوق يمين
        (0.80, 1.00, 0.38, 0.42, "#F6BDFF", 0.80),   # وردي تحت يمين
        (0.00, 1.00, 0.34, 0.44, "#B8C8FF", 0.95),   # أزرق فاتح تحت شمال
        (0.34, 0.00, 0.28, 0.30, "#A5EAFB", 0.75),   # سماوي فوق
        (0.60, 0.52, 0.36, 0.32, "#E6D9FF", 0.55),   # توهج هادي في النص
    ],
}

# الثيم اللي بيفتح بيه البرنامج: "dark" أو "light"
DEFAULT_THEME = "dark"

# المتغيرات دي بتتملى من apply_theme (تحت). معرّفينها هنا عشان الكود يفضل مقروء.
BG_COLOR = CARD_COLOR = CARD_BORDER = CARD_HOVER = ""
ACCENT_COLOR = ACCENT_HOVER = RECORDING_COLOR = ""
SUCCESS_COLOR = ERROR_COLOR = ERROR_HOVER = WARNING_COLOR = ""
WARNING_PULSE_END = TEXT_MAIN = TEXT_SUB = TITLE_A = TITLE_B = ""
GLOW_A = GLOW_B = BTN_A = BTN_B = WAVE_A = WAVE_B = WAVE_C = ""
PARTICLE = ORB_RING = ""
GLASS_FILL = GLASS_FILL2 = GLASS_LINE = GHOST_HOVER = (0, 0, 0, 0)
STAGE_MIX = 0.0


def apply_theme(name):
    """بينسخ ألوان الثيم المختار على المتغيرات العامة (BG_COLOR وباقيهم)."""
    globals().update(THEMES[name])


apply_theme(DEFAULT_THEME)

# أقصى وقت (بالثواني) نستنى فيه رد من الباك قبل ما نعرض شاشة خطأ
BACKEND_TIMEOUT_SECONDS = 120

# كلمة العنوان اللي بتنوّر وبتتنطط، والجملة اللي تحتها
TITLE_TEXT = "LINUXA"
TAGLINE_TEXT = "Your Smart Sound System"

# الخلفية بتتحرك ببطء (كل كام ملي ثانية نعيد رسمها). لو الجهاز بطيء ومحتاجة
# أداء أحسن خليها 0 والخلفية هتبقى ثابتة. الأنيميشن التانية مش بتتأثر.
BG_ANIMATION_MS = 400


# ---------- دوال مساعدة للألوان ----------
# دالة مساعدة للألوان بس: بتاخد لونين وبتطلع لون في النص بينهم (t=0 اللون الأول، t=1 التاني).
# بنستخدمها في كل الأنيميشن (النبض، الخفوت، التدرج).
def mix_colors(c1, c2, t):
    """بيمزج لونين hex بنسبة t (من 0 لـ 1)."""
    t = max(0.0, min(1.0, t))
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def hex_to_rgb(c):
    """بيحوّل لون hex (#RRGGBB) لـ (r, g, b)."""
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def _rgba(c, a=255):
    r, g, b = hex_to_rgb(c)
    return (r, g, b, int(a))


# ---------- رسم الخلفية المتدرجة ----------

# بتدوّر على خط Bold عريض وتحمله. بتجرب خطوط كتير (Poppins ثم خطوط ويندوز ولينكس)،
# ولو مفيش خالص بتستخدم الخط الافتراضي بتاع Pillow عشان البرنامج ميقعش.
def _load_title_font(size):
    for name in ("Poppins-Bold.ttf", "Poppins-SemiBold.ttf", "segoeuib.ttf", "arialbd.ttf",
                 "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf",
                 "FreeSansBold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    try:
        return ImageFont.load_default(size)
    except Exception:
        return ImageFont.load_default()


# بتعمل صورة الخلفية بحجم النافذة بالظبط: لون أساسي + بقع ألوان ناعمة متداخلة.
# t = الزمن (بالثواني)، بيحرّك البقع انجراف بسيط وبيخليها "تتنفس".
# الحيلة: بنحسب البقع على صورة صغيرة (80 بكسل عرض) وبعدين نكبّرها بنعومة،
# فالتدرج يطلع ناعم والحساب يفضل سريع.
def make_background(theme, w, h, t=0.0):
    colors = THEMES[theme]
    base = hex_to_rgb(colors["BG_COLOR"])
    blobs = []
    for k, (cx, cy, sx, sy, col, st) in enumerate(BLOBS[theme]):
        cxk = cx + 0.04 * math.sin(t * 0.55 + k * 1.9)
        cyk = cy + 0.04 * math.cos(t * 0.45 + k * 2.3)
        stk = st * (0.88 + 0.12 * math.sin(t * 0.7 + k * 1.3))
        blobs.append((cxk, cyk, sx, sy, hex_to_rgb(col), stk))

    sw = 80
    sh = max(2, int(sw * h / max(1, w)))
    small = Image.new("RGB", (sw, sh))
    pixels = []
    for j in range(sh):
        y = j / (sh - 1)
        for i in range(sw):
            x = i / (sw - 1)
            r, g, b = base
            for cx, cy, sx, sy, col, st in blobs:
                a = min(1.0, math.exp(-(((x - cx) / sx) ** 2 + ((y - cy) / sy) ** 2)) * st)
                r += (col[0] - r) * a
                g += (col[1] - g) * a
                b += (col[2] - b) * a
            pixels.append((int(r), int(g), int(b)))
    small.putdata(pixels)
    return small.resize((w, h), getattr(Image, "Resampling", Image).BICUBIC)


# ==========================================================
# الصور اللي بتتحط على الـ Canvas (كروت زجاجية، توهج، أيقونات، حروف)
# ==========================================================
# كل دالة هنا بترجّع صورة PIL شفافة (RGBA). الـ Canvas بيمزجها مع الخلفية لوحده،
# عشان كده التوهج والشفافية بيبانوا حقيقيين. الدوال دي مفيهاش tkinter خالص.

# كارت زجاجي بحواف مدوّرة (ممكن يكون ليه توهج حواليه).
# fill / border = ألوان (r,g,b,a)  |  glow = لون التوهج (r,g,b,a) أو None
def make_glass(w, h, r, fill, border, border_w=1, glow=None, glow_r=0):
    w, h = max(2, int(w)), max(2, int(h))
    pad = int(glow_r * 2.4) if glow else 0
    W, H = w + 2 * pad, h + 2 * pad
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if glow:
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).rounded_rectangle([pad, pad, pad + w - 1, pad + h - 1], radius=r, fill=glow)
        img = Image.alpha_composite(img, g.filter(ImageFilter.GaussianBlur(glow_r)))
    ss = 3 if w * h < 160000 else 2
    body = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    ImageDraw.Draw(body).rounded_rectangle(
        [0, 0, w * ss - 1, h * ss - 1], radius=int(r * ss), fill=fill,
        outline=border if border else None, width=max(1, border_w * ss))
    img.alpha_composite(body.resize((w, h), RESAMPLE), (pad, pad))
    return img


# زرار على شكل حبة (pill) بتدرج لونين + لمعة فوق + توهج حواليه.
def make_pill(w, h, c1, c2, glow_r=0, glow_a=0.0):
    w, h = max(4, int(w)), max(4, int(h))
    pad = int(glow_r * 2.4) if glow_r else 0
    W, H = w + 2 * pad, h + 2 * pad
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ss = 3
    mask = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], radius=h * ss // 2, fill=255)
    mask = mask.resize((w, h), RESAMPLE)
    if glow_r:
        gm = Image.new("L", (W, H), 0)
        gm.paste(mask, (pad, pad))
        gm = gm.filter(ImageFilter.GaussianBlur(glow_r)).point(lambda v: min(255, int(v * glow_a * 1.8)))
        glow = Image.new("RGBA", (W, H), _rgba(mix_colors(c1, c2, 0.5)))
        glow.putalpha(gm)
        out = Image.alpha_composite(out, glow)
    grad = Image.new("RGB", (w, 1))
    grad.putdata([hex_to_rgb(mix_colors(c1, c2, x / max(1, w - 1))) for x in range(w)])
    pill = grad.resize((w, h)).convert("RGBA")
    pill.putalpha(mask)
    # لمعة خفيفة في النص الفوقاني
    hl = Image.new("L", (w, h), 0)
    ImageDraw.Draw(hl).rectangle([0, 0, w, h // 2], fill=38)
    shine = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    shine.putalpha(_mul(hl, mask))
    pill = Image.alpha_composite(pill, shine)
    out.alpha_composite(pill, (pad, pad))
    return out


def _mul(a, b):
    """بيضرب قناعين (L) في بعض (علشان نقصّ اللمعة على شكل الزرار)."""
    from PIL import ImageChops
    return ImageChops.multiply(a, b)


# التوهج اللي حوالين الدايرة (المايك). rf = حجم التوهج، inten = قوته.
def make_glow(size, ca, cb, rf, inten):
    size = int(size)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = size / 2
    R = size * rf / 2
    d.ellipse([c - R, c - R, c + R, c + R], fill=_rgba(cb))
    R2 = R * 0.68
    d.ellipse([c - R2, c - R2, c + R2, c + R2], fill=_rgba(ca))
    img = img.filter(ImageFilter.GaussianBlur(size * 0.07))
    img.putalpha(img.getchannel("A").point(lambda v: int(v * min(1.0, inten))))
    return img


# جسم الدايرة (المايك): تدرج من جوه لبره + حلقة منوّرة + أيقونة في النص.
def make_orb(size, c_in, c_out, ring, icon=None, icon_color="#FFFFFF"):
    size = int(size)
    ss = 3
    S = size * ss
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    steps = 56
    for i in range(steps):
        t = i / (steps - 1)
        col = mix_colors(c_out, c_in, t)
        r = S / 2 * (1 - 0.78 * t)
        ox = -t * S * 0.07
        oy = -t * S * 0.07
        d.ellipse([S / 2 + ox - r, S / 2 + oy - r, S / 2 + ox + r, S / 2 + oy + r], fill=_rgba(col))
    d.ellipse([0, 0, S - 1, S - 1], outline=_rgba(ring), width=4 * ss)
    d.ellipse([7 * ss, 7 * ss, S - 7 * ss, S - 7 * ss], outline=_rgba(ring, 70), width=ss)
    img = img.resize((size, size), RESAMPLE)
    if icon:
        ic = make_icon(icon, icon_color, int(size * 0.44))
        img.alpha_composite(ic, ((size - ic.width) // 2, (size - ic.height) // 2))
    return img


# دايرة النجاح/الفشل (علامة صح أو X) بتوهج. glow_a = قوة التوهج (بنعمل كذا نسخة ونبدّل بينهم).
def make_badge(ok, size, c_a, c_b, glow_a):
    size = int(size)
    pad = int(size * 0.62)
    S = size + 2 * pad
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    g = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse([pad, pad, pad + size, pad + size], fill=_rgba(c_a))
    g = g.filter(ImageFilter.GaussianBlur(size * 0.30))
    g.putalpha(g.getchannel("A").point(lambda v: min(255, int(v * glow_a * 1.4))))
    out = Image.alpha_composite(out, g)
    ss = 3
    B = size * ss
    grad = Image.new("RGB", (1, B))
    grad.putdata([hex_to_rgb(mix_colors(c_a, c_b, y / max(1, B - 1))) for y in range(B)])
    body = grad.resize((B, B)).convert("RGBA")
    m = Image.new("L", (B, B), 0)
    ImageDraw.Draw(m).ellipse([0, 0, B - 1, B - 1], fill=255)
    body.putalpha(m)
    d = ImageDraw.Draw(body)
    lw = int(B * 0.085)
    if ok:
        pts = [(0.27 * B, 0.52 * B), (0.44 * B, 0.68 * B), (0.75 * B, 0.33 * B)]
        d.line(pts, fill=(255, 255, 255, 255), width=lw, joint="curve")
    else:
        d.line([(0.33 * B, 0.33 * B), (0.67 * B, 0.67 * B)], fill=(255, 255, 255, 255), width=lw)
        d.line([(0.67 * B, 0.33 * B), (0.33 * B, 0.67 * B)], fill=(255, 255, 255, 255), width=lw)
    for p in (pts if ok else [(0.33 * B, 0.33 * B), (0.67 * B, 0.67 * B), (0.67 * B, 0.33 * B), (0.33 * B, 0.67 * B)]):
        d.ellipse([p[0] - lw / 2, p[1] - lw / 2, p[0] + lw / 2, p[1] + lw / 2], fill=(255, 255, 255, 255))
    out.alpha_composite(body.resize((size, size), RESAMPLE), (pad, pad))
    return out


# علامة التحذير (مثلث + علامة تعجب) بتوهج.
def make_warn_icon(size, color, glow_a=0.8):
    size = int(size)
    pad = int(size * 0.5)
    S = size + 2 * pad
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ss = 4
    B = size * ss
    tri = Image.new("RGBA", (B, B), (0, 0, 0, 0))
    d = ImageDraw.Draw(tri)
    pts = [(B * 0.5, B * 0.08), (B * 0.95, B * 0.88), (B * 0.05, B * 0.88)]
    d.polygon(pts, fill=_rgba(color, 40))
    d.line(pts + [pts[0]], fill=_rgba(color), width=int(B * 0.07), joint="curve")
    d.line([(B * 0.5, B * 0.36), (B * 0.5, B * 0.60)], fill=_rgba(color), width=int(B * 0.08))
    r = B * 0.045
    d.ellipse([B * 0.5 - r, B * 0.74 - r, B * 0.5 + r, B * 0.74 + r], fill=_rgba(color))
    tri = tri.resize((size, size), RESAMPLE)
    g = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    g.paste(tri, (pad, pad))
    g = g.filter(ImageFilter.GaussianBlur(size * 0.14))
    g.putalpha(g.getchannel("A").point(lambda v: min(255, int(v * glow_a * 1.6))))
    out = Image.alpha_composite(out, g)
    out.alpha_composite(tri, (pad, pad))
    return out


# كل حرف من كلمة LINUXA بتدرج + توهج. level من 0 لـ 4 = قوة التوهج.
# بنعمل الحرف في 5 مستويات توهج ونبدّل بينهم في الأنيميشن.
LETTER_GLOW = [(4, 0.45), (7, 0.65), (10, 0.85), (13, 1.0), (17, 1.0)]


def make_letter(ch, font, wbb, col_top, col_bot, glow_col, level, pad):
    bb = font.getbbox(ch)
    lw = max(2, bb[2] - bb[0])
    wh = max(2, wbb[3] - wbb[1])
    W, H = lw + 2 * pad, wh + 2 * pad
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).text((pad - bb[0], pad - wbb[1]), ch, font=font, fill=255)
    grad = Image.new("RGB", (1, H))
    grad.putdata([hex_to_rgb(mix_colors(col_top, col_bot, y / max(1, H - 1))) for y in range(H)])
    letter = grad.resize((W, H)).convert("RGBA")
    letter.putalpha(mask)
    blur_r, ga = LETTER_GLOW[level]
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for rr, k in ((blur_r, ga), (max(2, blur_r * 0.45), ga * 0.8)):
        gm = mask.filter(ImageFilter.GaussianBlur(rr)).point(lambda v, k=k: min(255, int(v * k * 2.2)))
        glow = Image.new("RGBA", (W, H), _rgba(glow_col))
        glow.putalpha(gm)
        out = Image.alpha_composite(out, glow)
    return Image.alpha_composite(out, letter)


# أيقونات مرسومة بالكود (بدل الإيموجي): home, mic, wave, chart, gear, moon, sun, speaker, speaker_off, stop
def make_icon(name, color, size=24):
    ss = 4
    S = int(size) * ss
    k = S / 24.0
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    col = _rgba(color)
    lw = max(2, int(2.1 * k))

    def P(*pts):
        return [(x * k, y * k) for x, y in pts]

    def dot(x, y):
        r = lw / 2
        d.ellipse([x * k - r, y * k - r, x * k + r, y * k + r], fill=col)

    def line(*pts):
        d.line(P(*pts), fill=col, width=lw, joint="curve")
        dot(*pts[0])
        dot(*pts[-1])

    if name == "home":
        line((3, 11), (12, 3), (21, 11))
        line((5, 10), (5, 20), (10, 20), (10, 14), (14, 14), (14, 20), (19, 20), (19, 10))
    elif name == "mic":
        d.rounded_rectangle([9 * k, 3 * k, 15 * k, 14 * k], radius=3 * k, outline=col, width=lw)
        d.arc([5 * k, 4 * k, 19 * k, 18 * k], 0, 180, fill=col, width=lw)
        line((12, 18), (12, 21))
    elif name == "wave":
        for x, a, b in ((4, 10, 14), (8, 6, 18), (12, 3, 21), (16, 7, 17), (20, 10, 14)):
            line((x, a), (x, b))
    elif name == "chart":
        line((5, 20), (5, 12))
        line((12, 20), (12, 5))
        line((19, 20), (19, 11))
    elif name == "gear":
        d.ellipse([9 * k, 9 * k, 15 * k, 15 * k], outline=col, width=lw)
        for a in range(0, 360, 45):
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            line((12 + 6.3 * ca, 12 + 6.3 * sa), (12 + 9.6 * ca, 12 + 9.6 * sa))
    elif name == "moon":
        d.ellipse([4 * k, 4 * k, 20 * k, 20 * k], fill=col)
        cut = Image.new("L", (S, S), 0)
        ImageDraw.Draw(cut).ellipse([9 * k, 1.5 * k, 24 * k, 16.5 * k], fill=255)
        img.paste((0, 0, 0, 0), (0, 0), cut)
    elif name == "sun":
        d.ellipse([7.8 * k, 7.8 * k, 16.2 * k, 16.2 * k], outline=col, width=lw)
        for a in range(0, 360, 45):
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            line((12 + 7.4 * ca, 12 + 7.4 * sa), (12 + 10 * ca, 12 + 10 * sa))
    elif name in ("speaker", "speaker_off"):
        d.polygon(P((3.5, 9.5), (7.5, 9.5), (12.5, 5), (12.5, 19), (7.5, 14.5), (3.5, 14.5)), fill=col)
        if name == "speaker":
            d.arc([9 * k, 8 * k, 18 * k, 16 * k], -55, 55, fill=col, width=lw)
            d.arc([7 * k, 5 * k, 22 * k, 19 * k], -55, 55, fill=col, width=lw)
        else:
            line((16, 9), (21, 15))
            line((21, 9), (16, 15))
    elif name == "stop":
        d.rounded_rectangle([6 * k, 6 * k, 18 * k, 18 * k], radius=2.5 * k, fill=col)
    return img.resize((int(size), int(size)), RESAMPLE)


# ==========================================================
# المؤثرات الصوتية (بتتولّد بالكود، مفيش ملفات صوت)
# ==========================================================
# كل صوت عبارة عن نغمات (وقت البداية، التردد، المدة، القوة، النوع).
# بنكتبهم كملفات WAV صغيرة في فولدر مؤقت وبنشغلهم بأداة النظام:
#   ويندوز: winsound  |  لينكس: paplay / pw-play / aplay  |  ماك: afplay
# لو مفيش مشغّل صوت أو حصل أي خطأ، الواجهة بتكمل عادي من غير صوت.
SOUND_ENABLED = True
SOUND_VOLUME = 0.65
VOLUME_STEPS = (("Low", 0.35), ("Medium", 0.65), ("High", 1.0))

SOUND_DEFS = {
    "click":   [(0.00, 1400.0, 0.05, 0.6, "bell")],
    "toggle":  [(0.00, 900.0, 0.05, 0.6, "bell"), (0.05, 1250.0, 0.07, 0.6, "bell")],
    "start":   [(0.00, 523.25, 0.14, 0.7, "bell"), (0.09, 783.99, 0.30, 0.8, "bell"),
                (0.09, 1567.98, 0.20, 0.22, "bell")],
    "stop":    [(0.00, 783.99, 0.12, 0.7, "bell"), (0.09, 523.25, 0.32, 0.8, "bell")],
    "wait":    [(0.00, 659.25, 0.20, 0.5, "bell")],
    "success": [(0.00, 523.25, 0.30, 0.7, "bell"), (0.08, 659.25, 0.30, 0.7, "bell"),
                (0.16, 783.99, 0.30, 0.7, "bell"), (0.24, 1046.5, 0.45, 0.8, "bell")],
    "error":   [(0.00, 196.0, 0.28, 0.8, "buzz"), (0.13, 155.56, 0.38, 0.8, "buzz")],
    "warning": [(0.00, 880.0, 0.14, 0.7, "bell"), (0.17, 659.25, 0.14, 0.7, "bell"),
                (0.34, 880.0, 0.14, 0.7, "bell"), (0.51, 659.25, 0.24, 0.7, "bell")],
    "confirm": [(0.00, 659.25, 0.10, 0.7, "bell"), (0.08, 987.77, 0.32, 0.8, "bell")],
    "cancel":  [(0.00, 587.33, 0.10, 0.6, "bell"), (0.08, 392.0, 0.28, 0.6, "bell")],
}

_SOUND_DIR = None
_SOUND_FILES = {}
_SOUND_LOCK = threading.Lock()
_PLAYER_CMD = None
_PLAYER_CHECKED = False


def _synth_wav(path, notes, volume):
    """بيولّد ملف WAV من قايمة النغمات."""
    sr = 22050
    total = max(s + d for s, f, d, g, k in notes) + 0.10
    n = int(sr * total)
    buf = [0.0] * n
    for start, freq, dur, gain, kind in notes:
        i0 = int(start * sr)
        for i in range(int((dur + 0.06) * sr)):
            idx = i0 + i
            if idx >= n:
                break
            t = i / sr
            w = 2 * math.pi * freq * t
            if kind == "buzz":
                s = math.tanh(3.0 * math.sin(w)) * (0.75 + 0.25 * math.sin(2 * math.pi * 28 * t))
            else:
                s = math.sin(w) + 0.35 * math.sin(2 * w) + 0.15 * math.sin(3 * w)
            attack = min(1.0, t / 0.004)
            decay = math.exp(-t / max(0.02, dur * 0.45))
            tail = 1.0 if t < dur else max(0.0, 1.0 - (t - dur) / 0.06)
            buf[idx] += s * attack * decay * tail * gain
    peak = max(1e-9, max(abs(x) for x in buf))
    scale = 0.85 / peak
    data = array.array("h", (int(max(-1.0, min(1.0, x * scale)) * 32767 * volume) for x in buf))
    if sys.byteorder == "big":
        data.byteswap()
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(data.tobytes())


def build_sounds(volume=None):
    """بيعمل كل ملفات الصوت (بيتنادى في ثريد عشان البرنامج يفتح بسرعة)."""
    global _SOUND_DIR
    vol = SOUND_VOLUME if volume is None else volume
    try:
        with _SOUND_LOCK:
            if _SOUND_DIR is None:
                _SOUND_DIR = tempfile.mkdtemp(prefix="linuxa_sfx_")
                atexit.register(shutil.rmtree, _SOUND_DIR, True)
            for name, notes in SOUND_DEFS.items():
                path = os.path.join(_SOUND_DIR, name + ".wav")
                _synth_wav(path, notes, vol)
                _SOUND_FILES[name] = path
    except Exception:
        pass


def _find_player():
    global _PLAYER_CMD, _PLAYER_CHECKED
    if not _PLAYER_CHECKED:
        _PLAYER_CHECKED = True
        if sys.platform == "darwin":
            cands = [["afplay"]]
        else:
            cands = [["paplay"], ["pw-play"], ["aplay", "-q"], ["play", "-q"]]
        for cmd in cands:
            if shutil.which(cmd[0]):
                _PLAYER_CMD = cmd
                break
    return _PLAYER_CMD


def play_sound(name):
    """بيشغّل صوت بالاسم (click, start, stop, success, error, warning, ...). مبيرميش أي خطأ."""
    if not SOUND_ENABLED:
        return
    path = _SOUND_FILES.get(name)
    if not path:
        return
    try:
        if sys.platform.startswith("win"):
            import winsound
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
        else:
            cmd = _find_player()
            if cmd:
                subprocess.Popen(cmd + [path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass



# الكلاس الرئيسي: هو النافذة كلها. كل شاشة هي دالة جواه (micframe, recordingframe...)
# وبننتقل بينهم بإننا نمسح اللي على الشاشة ونرسم الشاشة الجديدة.
# التصميم كله مرسوم على Canvas واحد (عشان نقدر نعمل شفافية وتوهج حقيقيين):
#   - "bg"     = الخلفية المتدرجة
#   - "chrome" = الحاجات الثابتة: السايدبار، الهيدر وكلمة LINUXA، كبسولة الحالة
#   - "screen" = محتوى الشاشة الحالية (ده اللي clear_frame بتمسحه كل مرة)
class Linuxa(ctk.CTk):
    # بيتنادى مرة واحدة أول ما البرنامج يفتح: بيجهز النافذة والخلفية والمتغيرات
    # وبعدين بيفتح شاشة المايك.
    def __init__(self):
        super().__init__()

        self.title("LINUXA - Sound OS")
        self.geometry("1120x800")
        self.minsize(1000, 740)
        self.configure(fg_color=BG_COLOR)

        # حجم الشاشة (DPI): على الشاشات الكبيرة بنكبّر المقاسات بالنسبة دي
        try:
            self._ui = float(self._get_window_scaling())
        except Exception:
            self._ui = 1.0

        # متغيرات الحالة
        self.is_recording = False
        self._timeout_id = None   # مؤقت الـ timeout
        self._pulse_id = None     # مؤقت أنيميشن الشاشة الحالية
        self._chrome_after = None # مؤقت أنيميشن الحاجات الثابتة (الحروف، الأعمدة الصغيرة)
        self._bg_after = None     # مؤقت حركة الخلفية
        self.theme = DEFAULT_THEME      # الثيم الحالي
        self._current_screen = None     # (الدالة, الـ args) بتاعة الشاشة الظاهرة، عشان نعيد رسمها لما الثيم يتغير
        self._box = "screen"            # اسم "التاج" بتاع محتوى الشاشة الحالية
        self._img_cache = {}            # لازم نحتفظ بالصور عشان tkinter ميمسحهاش
        self._bg_photo = None
        self._bg_item = None
        self._bg_t = 0.0
        self._bg_size = None            # آخر حجم اترسمت بيه الواجهة
        self._resize_job = None         # مؤقت إعادة الرسم لما النافذة تتكبر/تتصغر
        self._btn_counter = itertools.count()
        self._redrawing = False         # True وإحنا بنعيد رسم نفس الشاشة (عشان الأصوات متتكررش)
        self._last_result = None        # آخر نتيجة اتعرضت (لزرار Results)
        self._rec_start = None          # وقت بداية التسجيل (للعداد)
        self._level = 0.0               # مستوى الصوت (0..1) اللي الحركة بتمشي عليه
        self._lvl_target = 0.0
        self._ext_level = None          # المستوى الحقيقي من الباك (اختياري)
        self._ext_level_t = 0.0
        self._word_mode = "idle"        # حالة كلمة LINUXA: idle / listen / think
        self._word_items = []
        self._word_imgs = []
        self._minis = []
        self._nav = {}
        self._nav_active = "home"
        self._status_color = SUCCESS_COLOR
        self._orb_hover = False
        self._fx = None
        self._tick_failed = False
        self._font = self._pick_font()

        self.canvas = tk.Canvas(self, bd=0, highlightthickness=0, bg=BG_COLOR)
        self.canvas.pack(fill="both", expand=True)

        # إعادة الرسم لما حجم النافذة يتغير (مع تأخير بسيط عشان متتعملش مليون مرة)
        self.canvas.bind("<Configure>", self._on_configure)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        # الأصوات بتتجهّز في ثريد عشان البرنامج يفتح بسرعة
        threading.Thread(target=build_sounds, daemon=True).start()

        self._rebuild_all()

    # ---------- أدوات صغيرة ----------

    # بتختار أحلى خط موجود على الجهاز (Poppins لو متسطّب، وإلا خطوط النظام).
    def _pick_font(self):
        try:
            fams = set(tkfont.families(self))
        except Exception:
            fams = set()
        for name in ("Poppins", "Segoe UI", "Inter", "Ubuntu", "Cantarell", "Helvetica Neue",
                     "Helvetica", "Arial", "DejaVu Sans"):
            if name in fams:
                return name
        return "Arial"

    # بتكبّر أي مقاس بنسبة الـ DPI بتاع الشاشة.
    def _u(self, v):
        return int(round(v * self._ui))

    # بتحوّل صورة PIL لصورة tkinter وبتحتفظ بيها (من غير ما نكررها).
    def _img(self, key, factory):
        ph = self._img_cache.get(key)
        if ph is None:
            ph = ImageTk.PhotoImage(factory())
            self._img_cache[key] = ph
        return ph

    # بتشغّل صوت (إلا لو إحنا بنعيد رسم نفس الشاشة بس).
    def _sfx(self, name):
        if not self._redrawing:
            play_sound(name)

    # لون الكارت الزجاجي بالتقريب (بنمزجه مع لون الخلفية) علشان الخطوط والأنيميشن تدوب فيه.
    def _stage_bg(self):
        return mix_colors(BG_COLOR, "#FFFFFF", STAGE_MIX)

    def _screen_name(self):
        if self._current_screen is None:
            return ""
        return getattr(self._current_screen[0], "__name__", "")

    # كارت زجاجي جاهز على الـ Canvas. style: glass / card / ghost0 / ghost1
    def _glass_item(self, x, y, w, h, r, style="glass", tags=("screen",), anchor="nw"):
        w, h, r = int(w), int(h), int(r)
        if style == "card":
            fill, border = GLASS_FILL2, GLASS_LINE
        elif style == "ghost0":
            fill, border = (255, 255, 255, 0), None
        elif style == "ghost1":
            fill, border = GHOST_HOVER, None
        else:
            fill, border = GLASS_FILL, GLASS_LINE
        img = self._img(("glass", self.theme, self._ui, style, w, h, r),
                        lambda: make_glass(w, h, r, fill, border))
        return self.canvas.create_image(x, y, image=img, anchor=anchor, tags=tags, state="disabled"
                                        if style in ("glass", "card") else "normal")

    # قياس ارتفاع نص متقسّم على أكتر من سطر (علشان نظبط الكروت على قد النص).
    def _measure(self, text, font, width):
        tid = self.canvas.create_text(-5000, -5000, text=text, font=font, width=width, anchor="nw")
        bb = self.canvas.bbox(tid)
        self.canvas.delete(tid)
        return (bb[3] - bb[1]) if bb else 24

    # ---------- بناء الواجهة كلها (بيتنادى أول مرة، ولما الحجم أو الثيم يتغير) ----------

    def _layout(self):
        c = self.canvas
        w, h = c.winfo_width(), c.winfo_height()
        if w < 200 or h < 200:  # النافذة لسه معملتش رسم، نستخدم الحجم الافتراضي
            w, h = self._u(1120), self._u(800)
        U = self._u
        self._W, self._H = w, h
        self._SB = U(232)
        pad = U(24)
        self._hx0, self._hx1 = self._SB + pad, w - pad
        self._hy0, self._hy1 = U(18), U(18) + U(150)
        self._sx0, self._sx1 = self._hx0, self._hx1
        self._sy0, self._sy1 = self._hy1 + U(16), h - pad
        self._cx = (self._sx0 + self._sx1) // 2
        self._orb_y = self._sy0 + int(0.36 * (self._sy1 - self._sy0))

    def _rebuild_all(self):
        self._resize_job = None
        self._stop_pulse()
        self._stop_chrome()
        self._stop_bg()
        self.canvas.delete("all")
        self._img_cache = {}
        self.canvas.configure(bg=BG_COLOR, cursor="")
        self._layout()
        self._bg_size = (self._W, self._H)
        self._render_background(force=True)
        self._build_chrome()
        self._redrawing = True
        try:
            if self._current_screen is not None:
                func, args = self._current_screen
                func(*args)
            else:
                self.micframe()
        finally:
            self._redrawing = False
        self._chrome_tick()
        if BG_ANIMATION_MS > 0:
            self._bg_after = self.after(BG_ANIMATION_MS, self._bg_tick)

    # بتتنادى مع كل تغيير في النافذة: بتتجاهل لو الحجم مغيرش، وبتأجل إعادة الرسم
    # 150 ملي ثانية لحد ما التكبير/التصغير يخلص.
    def _on_configure(self, event):
        if self._bg_size == (event.width, event.height):
            return
        if self._resize_job is not None:
            try:
                self.after_cancel(self._resize_job)
            except Exception:
                pass
        self._resize_job = self.after(150, self._rebuild_if_resized)

    def _rebuild_if_resized(self):
        self._resize_job = None
        c = self.canvas
        if (c.winfo_width(), c.winfo_height()) != self._bg_size:
            self._rebuild_all()

    # بترسم الخلفية بحجم النافذة الحالي وتحطها (أول عنصر على الـ Canvas، تحت كل حاجة).
    def _render_background(self, force=False):
        self._bg_photo = ImageTk.PhotoImage(make_background(self.theme, self._W, self._H, self._bg_t))
        if self._bg_item is None or force:
            self._bg_item = self.canvas.create_image(0, 0, image=self._bg_photo, anchor="nw", tags=("bg",))
            self.canvas.tag_lower("bg")
        else:
            self.canvas.itemconfigure(self._bg_item, image=self._bg_photo)

    # حركة الخلفية البطيئة (البقع بتتحرك وتتنفس).
    def _bg_tick(self):
        self._bg_after = None
        try:
            if self.state() != "iconic":
                self._bg_t += BG_ANIMATION_MS / 1000.0
                self._bg_photo = ImageTk.PhotoImage(make_background(self.theme, self._W, self._H, self._bg_t))
                self.canvas.itemconfigure(self._bg_item, image=self._bg_photo)
        except tk.TclError:
            return
        self._bg_after = self.after(BG_ANIMATION_MS, self._bg_tick)

    def _stop_bg(self):
        if self._bg_after is not None:
            try:
                self.after_cancel(self._bg_after)
            except Exception:
                pass
            self._bg_after = None

    def _stop_chrome(self):
        if self._chrome_after is not None:
            try:
                self.after_cancel(self._chrome_after)
            except Exception:
                pass
            self._chrome_after = None

    # لما اليوزر يقفل النافذة: بنوقف كل المؤقتات الأول عشان مفيش أخطاء بعد القفل.
    def _on_close(self):
        self._stop_pulse()
        self._stop_chrome()
        self._stop_bg()
        self._cancel_timeout()
        try:
            self.destroy()
        except Exception:
            pass

    # ---------- الحاجات الثابتة: السايدبار + الهيدر + كبسولة الحالة ----------

    NAV_ITEMS = (
        ("home", "Home", "home"),
        ("voice", "Voice Assistant", "mic"),
        ("listen", "Listening...", "wave"),
        ("results", "Results", "chart"),
        ("settings", "Settings", "gear"),
        ("appearance", "Appearance", "moon"),
    )

    def _build_chrome(self):
        self._minis = []
        self._nav = {}
        self._build_sidebar()
        self._build_header()

    # شريط أعمدة صغير بيتحرك (equalizer). بيتسجل في self._minis والـ chrome tick بيحرّكه.
    def _mini_bars(self, n, x0, yc, gap, width, maxh, speed, tags=("chrome",)):
        items, xs = [], []
        for i in range(n):
            x = x0 + i * gap
            col = mix_colors(ACCENT_COLOR, RECORDING_COLOR, i / max(1, n - 1))
            items.append(self.canvas.create_line(x, yc - 4, x, yc + 4, width=width, capstyle="round",
                                                 fill=col, tags=tags, state="disabled"))
            xs.append(x)
        self._minis.append({"items": items, "xs": xs, "yc": yc, "maxh": maxh, "speed": speed})

    def _build_sidebar(self):
        U, c = self._u, self.canvas
        SB, H = self._SB, self._H
        ch = ("chrome",)
        # خلفية السايدبار (زجاج) + خط على الحافة
        self._glass_item(0, 0, SB, H, 0, "glass", tags=ch)
        c.create_line(SB, 0, SB, H, fill=mix_colors(BG_COLOR, ACCENT_COLOR, 0.28), tags=ch, state="disabled")

        # اللوجو
        lg = U(46)
        logo = self._img(("logo", self.theme, self._ui),
                         lambda: make_pill(lg, lg, BTN_A, TITLE_A, glow_r=U(8), glow_a=0.6))
        c.create_image(U(40), U(52), image=logo, tags=ch, state="disabled")
        ic = self._img(("icon", "wave", "#FFFFFF", U(24)), lambda: make_icon("wave", "#FFFFFF", U(24)))
        c.create_image(U(40), U(52), image=ic, tags=ch, state="disabled")
        c.create_text(U(72), U(46), text="LINUXA", anchor="w", fill=TEXT_MAIN,
                      font=(self._font, 15, "bold"), tags=ch, state="disabled")
        c.create_text(U(72), U(66), text="Sound OS", anchor="w", fill=TEXT_SUB,
                      font=(self._font, 10), tags=ch, state="disabled")

        # قايمة التنقل
        x0, w, h, gap, y0 = U(16), SB - U(32), U(48), U(6), U(112)
        cx = x0 + w // 2
        ys = {}
        for i, (key, label, icon) in enumerate(self.NAV_ITEMS):
            ys[key] = y0 + i * (h + gap) + h // 2
        hit0 = self._img(("glass", self.theme, self._ui, "ghost0", w, h, h // 2),
                         lambda: make_glass(w, h, h // 2, (255, 255, 255, 0), None))
        hits = {}
        for key, label, icon in self.NAV_ITEMS:
            hits[key] = c.create_image(cx, ys[key], image=hit0, tags=ch + (f"nav_{key}",))
        # حبة التفعيل (بتتحرك للعنصر الشغال)
        hl = self._img(("navhl", self.theme, self._ui, w, h),
                       lambda: make_pill(w, h, BTN_A, BTN_B, glow_r=U(8), glow_a=0.55))
        self._nav_hl = c.create_image(cx, ys["home"], image=hl, tags=ch, state="disabled")
        for key, label, icon in self.NAV_ITEMS:
            if key == "appearance":
                icon = "moon" if self.theme == "light" else "sun"
            n_img = self._img(("icon", icon, TEXT_SUB, U(22)), lambda icon=icon: make_icon(icon, TEXT_SUB, U(22)))
            a_img = self._img(("icon", icon, "#FFFFFF", U(22)), lambda icon=icon: make_icon(icon, "#FFFFFF", U(22)))
            icon_item = c.create_image(x0 + U(30), ys[key], image=n_img, tags=ch + (f"nav_{key}",))
            text_item = c.create_text(x0 + U(58), ys[key], text=label, anchor="w", fill=TEXT_SUB,
                                      font=(self._font, 12, "bold"), tags=ch + (f"nav_{key}",))
            self._nav[key] = {"y": ys[key], "hit": hits[key], "icon": icon_item, "text": text_item,
                              "n_img": n_img, "a_img": a_img, "hit0": hit0, "w": w, "h": h}
            tag = f"nav_{key}"
            c.tag_bind(tag, "<Enter>", lambda e, k=key: self._nav_hover(k, True))
            c.tag_bind(tag, "<Leave>", lambda e, k=key: self._nav_hover(k, False))
            c.tag_bind(tag, "<ButtonRelease-1>", lambda e, k=key: self._nav_click(k))
        self._set_nav_active(self._nav_active)

        # زرار الصوت (تشغيل / كتم)
        sy = H - U(190)
        self._snd_y = sy
        self._snd_hit = c.create_image(cx, sy, image=hit0, tags=ch + ("nav_sound",))
        self._snd_icon = c.create_image(x0 + U(30), sy, tags=ch + ("nav_sound",))
        self._snd_text = c.create_text(x0 + U(58), sy, anchor="w", fill=TEXT_SUB,
                                       font=(self._font, 12, "bold"), tags=ch + ("nav_sound",))
        c.tag_bind("nav_sound", "<Enter>", lambda e: self._nav_hover("sound", True))
        c.tag_bind("nav_sound", "<Leave>", lambda e: self._nav_hover("sound", False))
        c.tag_bind("nav_sound", "<ButtonRelease-1>", lambda e: self._toggle_sound())
        self._update_sound_btn()

        # الكارت اللي تحت: "Just say it... LINUXA is here"
        cw, chh = SB - U(32), U(112)
        cy = H - U(24) - chh // 2
        self._glass_item(U(16), cy - chh // 2, cw, chh, U(22), "card", tags=ch)
        self._mini_bars(15, cx - 7 * U(9), cy - U(26), U(9), U(4), U(36), 3.2)
        c.create_text(cx, cy + U(10), text="Just say it...", fill=TEXT_SUB, font=(self._font, 11, "italic"),
                      tags=ch, state="disabled")
        c.create_text(cx, cy + U(32), text="LINUXA is here", fill=TEXT_MAIN, font=(self._font, 12, "bold"),
                      tags=ch, state="disabled")

    # بتحرّك حبة التفعيل للعنصر الشغال وبتغيّر ألوان الباقي.
    def _set_nav_active(self, key):
        self._nav_active = key
        c = self.canvas
        for k, n in self._nav.items():
            on = (k == key)
            c.itemconfigure(n["icon"], image=n["a_img"] if on else n["n_img"])
            c.itemconfigure(n["text"], fill="#FFFFFF" if on else TEXT_SUB)
        if key in self._nav:
            cx = self._u(16) + self._nav[key]["w"] // 2
            c.coords(self._nav_hl, cx, self._nav[key]["y"])
            c.itemconfigure(self._nav_hl, state="disabled")
        else:
            c.itemconfigure(self._nav_hl, state="hidden")

    def _nav_clickable(self, key):
        if key == "appearance" or key == "sound":
            return True
        if key == "listen":
            return False
        return self._screen_name() in ("micframe", "resultframe", "settingsframe")

    def _nav_hover(self, key, on):
        c = self.canvas
        ok = self._nav_clickable(key)
        c.configure(cursor="hand2" if (on and ok) else "")
        if key == "sound":
            hit, hit0 = self._snd_hit, self._nav["home"]["hit0"]
            w, h = self._nav["home"]["w"], self._nav["home"]["h"]
        else:
            n = self._nav[key]
            hit, hit0, w, h = n["hit"], n["hit0"], n["w"], n["h"]
        if on and ok and key != self._nav_active:
            hv = self._img(("glass", self.theme, self._ui, "ghost1", w, h, h // 2),
                           lambda: make_glass(w, h, h // 2, GHOST_HOVER, None))
            c.itemconfigure(hit, image=hv)
        else:
            c.itemconfigure(hit, image=hit0)

    def _nav_click(self, key):
        if not self._nav_clickable(key):
            return
        self._sfx("click")
        if key in ("home", "voice"):
            self.micframe()
        elif key == "results":
            if self._last_result:
                self._redrawing = True      # بنعرض آخر نتيجة بس، من غير صوت نجاح/خطأ
                try:
                    self.resultframe(*self._last_result)
                finally:
                    self._redrawing = False
        elif key == "settings":
            self.settingsframe()
        elif key == "appearance":
            self.toggle_theme()

    def _toggle_sound(self):
        global SOUND_ENABLED
        SOUND_ENABLED = not SOUND_ENABLED
        self._update_sound_btn()
        if SOUND_ENABLED:
            play_sound("toggle")

    def _update_sound_btn(self):
        U = self._u
        name = "speaker" if SOUND_ENABLED else "speaker_off"
        img = self._img(("icon", name, TEXT_SUB, U(22)), lambda: make_icon(name, TEXT_SUB, U(22)))
        self.canvas.itemconfigure(self._snd_icon, image=img)
        self.canvas.itemconfigure(self._snd_text, text="Sound: On" if SOUND_ENABLED else "Sound: Off")

    # الهيدر: كارت زجاجي فيه كلمة LINUXA (بتنوّر وبتتنطط) + الجملة اللي تحتها + كبسولة الحالة.
    def _build_header(self):
        U, c = self._u, self.canvas
        ch = ("chrome",)
        self._glass_item(self._hx0, self._hy0, self._hx1 - self._hx0, self._hy1 - self._hy0, U(28), "glass", tags=ch)

        font = _load_title_font(U(62))
        wbb = font.getbbox(TITLE_TEXT)
        pad = U(46)
        n = len(TITLE_TEXT)
        gap = U(7)
        widths = [max(2, font.getbbox(ch_)[2] - font.getbbox(ch_)[0]) for ch_ in TITLE_TEXT]
        x = self._hx0 + U(44)
        cy = self._hy0 + U(64)
        self._word_items, self._word_imgs = [], []
        for i, letter in enumerate(TITLE_TEXT):
            base = mix_colors(TITLE_A, TITLE_B, i / max(1, n - 1))
            top = mix_colors(base, "#FFFFFF", 0.38)
            imgs = []
            for lvl in range(5):
                imgs.append(self._img(("letter", self.theme, self._ui, i, lvl),
                                      lambda letter=letter, top=top, base=base, lvl=lvl:
                                      make_letter(letter, font, wbb, top, base, TITLE_A, lvl, pad)))
            lx = x + widths[i] / 2
            item = c.create_image(lx, cy, image=imgs[1], tags=ch, state="disabled")
            self._word_items.append([item, lx, cy, 1])
            self._word_imgs.append(imgs)
            x += widths[i] + gap
        c.create_text(self._hx0 + U(48), self._hy0 + U(116), text=TAGLINE_TEXT, anchor="w", fill=TEXT_SUB,
                      font=(self._font, 14, "italic"), tags=ch, state="disabled")

        # كبسولة الحالة (فوق يمين)
        pw, ph = U(236), U(44)
        pcx = self._hx1 - U(20) - pw // 2
        pcy = self._hy0 + U(20) + ph // 2
        self._glass_item(pcx - pw // 2, pcy - ph // 2, pw, ph, ph // 2, "card", tags=ch)
        dx = pcx - pw // 2 + U(26)
        self._pill_glow = c.create_oval(dx - U(10), pcy - U(10), dx + U(10), pcy + U(10), fill=SUCCESS_COLOR,
                                        outline="", tags=ch, state="disabled")
        self._pill_dot = c.create_oval(dx - U(5), pcy - U(5), dx + U(5), pcy + U(5), fill=SUCCESS_COLOR,
                                       outline="", tags=ch, state="disabled")
        self._pill_text = c.create_text(dx + U(20), pcy, text="System Ready", anchor="w", fill=TEXT_MAIN,
                                        font=(self._font, 11, "bold"), tags=ch, state="disabled")
        self._mini_bars(9, pcx + pw // 2 - U(18) - 8 * U(7), pcy, U(7), U(3), U(24), 4.0)

    # بتغيّر: العنصر الشغال في السايدبار + كلام ولون كبسولة الحالة + حالة كلمة LINUXA.
    # بتتنادى في أول كل شاشة.
    def _enter(self, nav_key, text, color, mode):
        self._set_nav_active(nav_key)
        self._status_color = color
        self._word_mode = mode
        try:
            self.canvas.itemconfigure(self._pill_text, text=text)
            self.canvas.itemconfigure(self._pill_dot, fill=color)
        except tk.TclError:
            pass

    # مستوى الصوت اللي بتتحرك عليه كل الأنيميشن (عشوائي ناعم، أو الحقيقي لو الباك بعته).
    def _update_level(self, t):
        if self._word_mode == "listen":
            if self._ext_level is not None and t - self._ext_level_t < 0.6:
                target = max(0.0, min(1.0, float(self._ext_level)))
            else:
                if random.random() < 0.22:
                    self._lvl_target = random.uniform(0.15, 1.0)
                else:
                    self._lvl_target *= 0.96
                target = self._lvl_target
        else:
            target = 0.0
        self._level += (target - self._level) * 0.28

    # ⭐ (اختياري) الباك ينادي عليها من أي ثريد عشان الحركة تمشي مع الصوت الحقيقي.
    def set_audio_level(self, level):
        try:
            self._ext_level = float(level)
            self._ext_level_t = time.time()
        except Exception:
            pass

    # أنيميشن الحاجات الثابتة (كل 33 ملي ثانية): حروف LINUXA، الأعمدة الصغيرة، نقطة الحالة.
    def _chrome_tick(self):
        self._chrome_after = None
        try:
            t = time.time()
            self._update_level(t)
            mode, lvl, U = self._word_mode, self._level, self._u
            for i, it in enumerate(self._word_items):
                item, bx, by, cur = it
                if mode == "listen":
                    # بتتنطط وبتنوّر مع الصوت: كل حرف بيتأخر شوية عن اللي قبله (موجة)
                    amp = U(8) + U(26) * lvl
                    dy = -abs(math.sin(t * 6.5 - i * 0.75)) * amp
                    g = 2 + int(round(2 * min(1.0, lvl * 1.2 + 0.35 * abs(math.sin(t * 5 - i * 0.8)))))
                elif mode == "think":
                    dy = -U(3) * math.sin(t * 3 - i * 0.6)
                    g = 1 + int(round(2 * (0.5 + 0.5 * math.sin(t * 4 - i * 0.9))))
                else:
                    dy = -U(2) * math.sin(t * 1.5 - i * 0.5)
                    g = 1 + int(round(1.2 * (0.5 + 0.5 * math.sin(t * 1.7 - i * 0.55))))
                g = max(0, min(4, g))
                if g != cur:
                    self.canvas.itemconfigure(item, image=self._word_imgs[i][g])
                    it[3] = g
                self.canvas.coords(item, bx, by + dy)

            amp = (0.35 + 0.65 * lvl) if mode == "listen" else (0.7 if mode == "think" else 0.42)
            for m in self._minis:
                for i, item in enumerate(m["items"]):
                    f = abs(math.sin(t * m["speed"] + i * 0.65 + (i % 3) * 0.4))
                    hh = max(3.0, m["maxh"] * (0.18 + 0.82 * f) * amp)
                    x = m["xs"][i]
                    self.canvas.coords(item, x, m["yc"] - hh / 2, x, m["yc"] + hh / 2)

            k = (1 + math.sin(t * 3.5)) / 2
            self.canvas.itemconfigure(self._pill_glow, fill=mix_colors(self._status_color, self._stage_bg(), 0.5 + 0.4 * (1 - k)))
        except tk.TclError:
            return
        except Exception:
            if not self._tick_failed:
                self._tick_failed = True
                import traceback
                traceback.print_exc()
            return
        self._chrome_after = self.after(33, self._chrome_tick)

    # ---------- تبديل الثيم ----------

    # بتتنادى لما اليوزر يدوس على Appearance: بتقلب بين dark و light.
    def toggle_theme(self):
        self._sfx("toggle")
        self.theme = "dark" if self.theme == "light" else "light"
        self._refresh_theme()

    # بتطبق الثيم الحالي: بتحدّث الألوان الثابتة وبعدين بتعيد رسم كل حاجة
    # (الخلفية والسايدبار والشاشة الظاهرة) بالألوان الجديدة.
    # (كل شاشة بتترسم من الصفر كل مرة أصلاً، فإعادة الرسم بسيطة ومبتبوظش حاجة،
    # والـ timeout والباك مبيتأثروش.)
    def _refresh_theme(self):
        apply_theme(self.theme)
        self.configure(fg_color=BG_COLOR)
        self._rebuild_all()

    # بتتنادى في أول كل شاشة: بتوقف الأنيميشن القديم وتمسح محتوى الشاشة القديمة.
    # لازم توقف الأنيميشن قبل المسح عشان ميحصلش إن مؤقت يحاول يعدّل على عنصر اتمسح.
    def clear_frame(self):
        """تنظيف محتويات الشاشة الحالية بسلاسة"""
        self._stop_pulse()
        self._fx = None
        self._orb_hover = False
        try:
            self.canvas.delete(self._box)
            self.canvas.configure(cursor="")
        except Exception:
            pass

    # بتعمل "الكارت الزجاجي الكبير" اللي بيتحط فيه محتوى الشاشة، وكل شاشة بترسم جواه.
    def new_box(self):
        """بيعمل كارت زجاجي كبير تحت الهيدر، والشاشة بترسم محتواها فوقه."""
        U = self._u
        self._glass_item(self._sx0, self._sy0, self._sx1 - self._sx0, self._sy1 - self._sy0,
                         U(28), "glass", tags=(self._box,))
        return self._box

    # ---------- أنيميشن الشاشات ----------

    # بتشغّل دالة tick كل ms ملي ثانية لحد ما حد يوقفها (بنفس مؤقت _pulse_id).
    def _start_anim(self, tick, ms=33):
        self._stop_pulse()

        def run():
            self._pulse_id = None
            try:
                tick()
            except tk.TclError:
                # لو العنصر اتمسح (الشاشة اتغيرت) نوقف بهدوء من غير خطأ
                return
            self._pulse_id = self.after(ms, run)

        run()

    # بتوقف أي أنيميشن شغال. آمنة تتنادى حتى لو مفيش حاجة شغالة.
    def _stop_pulse(self):
        if self._pulse_id is not None:
            try:
                self.after_cancel(self._pulse_id)
            except Exception:
                pass
            self._pulse_id = None

    # موجات بتتحرك ورا المايك + ذرات صغيرة بتطلع لفوق (زي التصميم).
    def _stage_fx(self, y):
        U, c = self._u, self.canvas
        sb = self._stage_bg()
        x0, x1 = self._sx0 + U(36), self._sx1 - U(36)
        waves = []
        for col, wd, speed, freq, ph, amp in ((WAVE_A, 3, 1.3, 0.016, 0.0, 1.0),
                                              (WAVE_B, 3, -0.9, 0.021, 1.7, 0.8),
                                              (WAVE_C, 4, 1.8, 0.013, 3.1, 0.6)):
            item = c.create_line(x0, y, x1, y, fill=mix_colors(col, sb, 0.25), width=wd, smooth=True,
                                 tags=(self._box,), state="disabled")
            waves.append((item, speed, freq, ph, amp))
        parts = []
        for _ in range(10):
            x = random.uniform(x0, x1)
            py = random.uniform(self._sy0 + U(60), self._sy1 - U(20))
            r = U(2.6)
            it = c.create_oval(x - r, py - r, x + r, py + r, fill=PARTICLE, outline="", tags=(self._box,), state="disabled")
            parts.append([x, py, random.uniform(0.35, 1.0), it, r])
        self._fx = {"waves": waves, "parts": parts, "y": y, "x0": x0, "x1": x1, "sb": sb}

    def _fx_update(self, t, amp):
        fx = self._fx
        if not fx:
            return
        c, U = self.canvas, self._u
        x0, x1, y = fx["x0"], fx["x1"], fx["y"]
        span = float(x1 - x0)
        for item, speed, freq, ph, a in fx["waves"]:
            pts = []
            x = x0
            while x <= x1:
                env = math.sin(math.pi * (x - x0) / span) ** 0.9
                pts.extend((x, y + U(46) * amp * a * env * math.sin(x * freq * 1.0 / max(0.6, self._ui) + t * speed + ph)))
                x += U(14)
            c.coords(item, *pts)
        top, bot = self._sy0 + U(50), self._sy1 - U(14)
        for p in fx["parts"]:
            p[1] -= p[2] * (0.6 + 1.2 * amp) * self._ui
            if p[1] < top:
                p[0] = random.uniform(x0, x1)
                p[1] = bot
            prog = (bot - p[1]) / float(bot - top)
            c.coords(p[3], p[0] - p[4], p[1] - p[4], p[0] + p[4], p[1] + p[4])
            c.itemconfigure(p[3], fill=mix_colors(PARTICLE, fx["sb"], min(1.0, prog * 1.15)))

    # الدايرة (المايك) بتوهجها وحلقاتها. kind: idle / rec / think
    def _orb_scene(self, kind):
        U, c = self._u, self.canvas
        cx, cy = self._cx, self._orb_y
        size = U(150)
        gca, gcb = {"idle": (GLOW_A, GLOW_B), "rec": ("#F2A6FF", "#C04BFF"), "think": ("#9B7BFF", GLOW_B)}[kind]
        frames = [self._img(("glow", self.theme, self._ui, kind, i),
                            lambda i=i: make_glow(U(380), gca, gcb, 0.42 + 0.06 * i, 0.42 + 0.08 * i))
                  for i in range(8)]
        glow = c.create_image(cx, cy, image=frames[2], tags=(self._box,), state="disabled")
        ring_col = RECORDING_COLOR if kind == "rec" else ACCENT_COLOR
        rings = [c.create_oval(cx - 1, cy - 1, cx + 1, cy + 1, outline=ring_col, width=2,
                               tags=(self._box,), state="disabled") for _ in range(3)]
        halo = None
        if kind == "rec":
            halo = c.create_oval(cx - 1, cy - 1, cx + 1, cy + 1, outline=ACCENT_COLOR, width=3,
                                 tags=(self._box,), state="disabled")
        cin, cout, ring, icon = {
            "idle": ("#5B3BD6", "#2C1B6E", ORB_RING, "mic"),
            "rec": ("#C04BFF", "#5B2AA8", "#FFD6FF", "mic"),
            "think": ("#7F52E8", "#2C1B6E", ORB_RING, "wave"),
        }[kind]
        body = self._img(("orb", self.theme, self._ui, kind), lambda: make_orb(size, cin, cout, ring, icon, "#F3EAFF"))
        orb = c.create_image(cx, cy, image=body, tags=(self._box,))
        return {"glow": glow, "frames": frames, "rings": rings, "halo": halo, "orb": orb,
                "R": size // 2, "ring_col": ring_col}

    # حلقات (ripple) بتتوسّع وتخفت حوالين الدايرة. spread = أقصى توسّع، speed = سرعتها.
    def _update_rings(self, sc, t, spread, speed):
        c, R, sb = self.canvas, sc["R"], self._stage_bg()
        cx, cy = self._cx, self._orb_y
        for j, ring in enumerate(sc["rings"]):
            ph = ((t * speed) + j / 3.0) % 1.0
            r = R + 4 + spread * ph
            c.coords(ring, cx - r, cy - r, cx + r, cy + r)
            c.itemconfigure(ring, outline=mix_colors(sc["ring_col"], sb, min(1.0, ph ** 0.7)), width=max(1, int(3 * (1 - ph)) + 1))

    # ==========================================
    # الشاشات (بنفس هيكل كودك الأصلي بالظبط)
    # ==========================================
    # كل دالة هنا بترسم شاشة واحدة بس. مفيهاش منطق باك، بس عرض.
    # ترتيب الشاشات: micframe -> recordingframe -> processingframe -> resultframe
    # وفي حالة أمر خطير: processingframe -> confirmationframe -> processingframe -> resultframe
    # (السطر اللي فيه _current_screen في أول كل شاشة بيحفظ الشاشة الحالية عشان تتعاد لما الثيم يتغير.)

    # الشاشة 1: شاشة البداية. فيها المايك المنوّر. لما اليوزر يدوس بتنادي start_recording_ui.
    def micframe(self):
        self.clear_frame()
        self._current_screen = (self.micframe, ())
        self._enter("home", "System Ready", SUCCESS_COLOR, "idle")
        box = self.new_box()
        U, c = self._u, self.canvas
        cx, oy = self._cx, self._orb_y

        self._stage_fx(oy)
        sc = self._orb_scene("idle")
        c.create_text(cx, oy + U(128), text="Tap to Start Listening", fill=TEXT_MAIN,
                      font=(self._font, 22, "bold"), tags=(box,), state="disabled")
        c.create_text(cx, oy + U(166), text="What can I do for you today?", fill=TEXT_SUB,
                      font=(self._font, 13), tags=(box,), state="disabled")

        def enter(_e):
            self._orb_hover = True
            c.configure(cursor="hand2")

        def leave(_e):
            self._orb_hover = False
            c.configure(cursor="")

        def release(e):
            if math.hypot(e.x - cx, e.y - oy) <= sc["R"] + U(6):
                self.start_recording_ui()

        c.tag_bind(sc["orb"], "<Enter>", enter)
        c.tag_bind(sc["orb"], "<Leave>", leave)
        c.tag_bind(sc["orb"], "<ButtonRelease-1>", release)

        t0 = time.time()

        def tick():
            t = time.time() - t0
            k = (1 + math.sin(t * 2 * math.pi / 3.0)) / 2
            idx = int(round(1 + 3 * k + (2 if self._orb_hover else 0)))
            c.itemconfigure(sc["glow"], image=sc["frames"][max(0, min(7, idx))])
            self._update_rings(sc, t, U(70) + (U(20) if self._orb_hover else 0), 1 / 3.0)
            self._fx_update(t, 0.30 + 0.12 * k)

        self._start_anim(tick)

    # الشاشة 2: شاشة "بسمعك". الدايرة بتتنفّس وبتنوّر، أعمدة صوت، عداد وزرار Stop.
    # كلمة LINUXA فوق بتتنطط وبتنوّر (ده بيحصل في _chrome_tick لما الحالة تبقى "listen").
    # لما اليوزر يدوس Stop بتنادي stoprecordingui.
    def recordingframe(self):
        self.clear_frame()
        self._current_screen = (self.recordingframe, ())
        self._enter("listen", "Listening", RECORDING_COLOR, "listen")
        box = self.new_box()
        U, c = self._u, self.canvas
        cx, oy = self._cx, self._orb_y
        if self._rec_start is None:
            self._rec_start = time.time()

        self._stage_fx(oy)
        sc = self._orb_scene("rec")
        timer = c.create_text(cx, oy + U(122), text="00:00", fill=RECORDING_COLOR,
                              font=(self._font, 17, "bold"), tags=(box,), state="disabled")

        # أعمدة الصوت
        n, gap = 31, U(15)
        by = oy + U(196)
        x0 = cx - (n - 1) * gap / 2
        bars = []
        for i in range(n):
            col = mix_colors(ACCENT_COLOR, RECORDING_COLOR, i / (n - 1))
            bars.append(c.create_line(x0 + i * gap, by - 4, x0 + i * gap, by + 4, width=U(6), capstyle="round",
                                      fill=col, tags=(box,), state="disabled"))

        self._btn(cx, self._sy1 - U(56), U(220), U(52), "Stop Recording", self.stoprecordingui,
                  kind="danger", click_sfx=None, icon="stop")

        st = {"w": 150.0, "h": 150.0, "tw": 150.0, "th": 150.0}
        t0 = time.time()

        def tick():
            t = time.time() - t0
            lvl = self._level
            idx = int(round(2 + lvl * 5.5))
            c.itemconfigure(sc["glow"], image=sc["frames"][max(0, min(7, idx))])
            self._update_rings(sc, t, U(40) + U(90) * lvl, 0.9 + 0.8 * lvl)
            # الهالو بيكبر ويصغر عشوائي وبينوّر كأنه بيتفاعل مع الصوت
            base, wobble = U(168), U(16) + U(22) * lvl
            if random.random() < 0.3:
                st["tw"] = base + random.randint(-int(wobble), int(wobble))
                st["th"] = base + random.randint(-int(wobble), int(wobble))
            st["w"] += (st["tw"] - st["w"]) * 0.35
            st["h"] += (st["th"] - st["h"]) * 0.35
            hw, hh = st["w"] / 2, st["h"] / 2
            c.coords(sc["halo"], cx - hw, oy - hh, cx + hw, oy + hh)
            c.itemconfigure(sc["halo"], outline=mix_colors(ACCENT_COLOR, RECORDING_COLOR, min(1.0, 0.3 + lvl)))
            # الأعمدة
            for i, b in enumerate(bars):
                env = 0.35 + 0.65 * math.sin(math.pi * i / (n - 1)) ** 1.2
                f = 0.55 + 0.45 * math.sin(t * 6 + i * 0.7) ** 2
                hgt = U(8) + U(62) * env * (0.12 + lvl) * f
                x = x0 + i * gap
                c.coords(b, x, by - hgt / 2, x, by + hgt / 2)
            # العداد
            el = int(time.time() - self._rec_start)
            c.itemconfigure(timer, text="%02d:%02d" % (el // 60, el % 60))
            self._fx_update(t, 0.5 + 1.3 * lvl)

        self._start_anim(tick)

    # الشاشة 3: شاشة الانتظار "wait a minute". بتفضل ظاهرة لحد ما الباك يرد
    # (بنستدعي show_backend_result) أو يخلص الـ timeout.
    def processingframe(self):
        self.clear_frame()
        self._current_screen = (self.processingframe, ())
        self._enter("voice", "Thinking", ACCENT_COLOR, "think")
        box = self.new_box()
        U, c = self._u, self.canvas
        cx, oy = self._cx, self._orb_y

        self._stage_fx(oy)
        sc = self._orb_scene("think")
        arcs = []
        for rad, wd, ext, col in ((U(100), 4, 90, ACCENT_COLOR), (U(114), 3, 70, RECORDING_COLOR),
                                  (U(128), 2, 50, TITLE_B)):
            arcs.append((c.create_arc(cx - rad, oy - rad, cx + rad, oy + rad, start=0, extent=ext,
                                      style="arc", outline=col, width=wd, tags=(box,), state="disabled"), rad))
        c.create_text(cx, oy + U(152), text="wait a minute....", fill=TEXT_SUB,
                      font=(self._font, 24, "bold"), tags=(box,), state="disabled")

        # شريط تحميل بيروح ويجي
        bw = U(400)
        by = oy + U(205)
        c.create_line(cx - bw / 2, by, cx + bw / 2, by, width=U(12), capstyle="round",
                      fill=mix_colors(BG_COLOR, ACCENT_COLOR, 0.25), tags=(box,), state="disabled")
        seg = c.create_line(cx - bw / 2, by, cx - bw / 2 + U(110), by, width=U(12), capstyle="round",
                            fill=ACCENT_COLOR, tags=(box,), state="disabled")
        t0 = time.time()

        def tick():
            t = time.time() - t0
            c.itemconfigure(sc["glow"], image=sc["frames"][int(round(2 + 2 * (0.5 + 0.5 * math.sin(t * 3))))])
            self._update_rings(sc, t, U(50), 0.6)
            for i, (a, rad) in enumerate(arcs):
                sp = (220, -160, 110)[i]
                c.itemconfigure(a, start=(t * sp) % 360)
            p = (math.sin(t * 2.2) + 1) / 2
            sx0 = cx - bw / 2 + p * (bw - U(110))
            c.coords(seg, sx0, by, sx0 + U(110), by)
            self._fx_update(t, 0.45)

        self._start_anim(tick)

    # الشاشة 4: شاشة النتيجة. بتعرض: اللي اتسمع (transcription) والأمر (command) والحالة (status).
    # لو error مش فاضي بتعرض عنوان الخطأ الأحمر، لو فاضي بتعرض "All Done".
    # الزرار Start Over بيرجّع لشاشة المايك.
    def resultframe(self, transcription, command, status, error=None):
        self.clear_frame()
        self._current_screen = (self.resultframe, (transcription, command, status, error))
        self._last_result = (transcription, command, status, error)
        ok = not error
        self._enter("results", "Done" if ok else "Error", SUCCESS_COLOR if ok else ERROR_COLOR, "idle")
        self._sfx("success" if ok else "error")
        box = self.new_box()
        U, c, F = self._u, self.canvas, self._font
        cx = self._cx
        sw = self._sx1 - self._sx0
        cw = min(U(640), sw - U(80))
        wrap = cw - U(56)

        fv = (F, 15)
        rows = [("I heard :", f'"{transcription}"', TEXT_MAIN),
                ("command:", command, TEXT_MAIN),
                ("status:", status, ERROR_COLOR if (error or status == "Failed") else SUCCESS_COLOR)]
        heights = [self._measure(v, fv if col != SUCCESS_COLOR and col != ERROR_COLOR else (F, 15, "bold"), wrap)
                   for _l, v, col in rows]
        row_h = [U(22) + h + U(12) for h in heights]
        card_h = U(16) + sum(row_h) + U(6)

        badge = U(76)
        sub_h = self._measure(error, (F, 13, "bold"), wrap) if error else 0
        total = badge + U(14) + U(38) + ((sub_h + U(8)) if error else 0) + U(14) + card_h + U(30) + U(52)
        y = self._sy0 + max(U(20), (self._sy1 - self._sy0 - total) // 2)

        # علامة صح / X بتنبض
        c1, c2 = (SUCCESS_COLOR, "#1FA862") if ok else (ERROR_COLOR, "#C04BFF")
        bimgs = [self._img(("badge", self.theme, self._ui, ok, i),
                           lambda a=a: make_badge(ok, badge, c1, c2, a)) for i, a in enumerate((0.35, 0.55, 0.8, 1.0))]
        bitem = c.create_image(cx, y + badge // 2, image=bimgs[1], tags=(box,), state="disabled")
        y += badge + U(14)
        c.create_text(cx, y + U(19), text="All Done" if ok else "something went wrong !", fill=SUCCESS_COLOR if ok else ERROR_COLOR,
                      font=(F, 28 if ok else 24, "bold"), tags=(box,), state="disabled")
        y += U(38)
        if error:
            c.create_text(cx, y + sub_h // 2, text=error, fill=TEXT_SUB, font=(F, 13, "bold"), width=wrap,
                          justify="center", tags=(box,), state="disabled")
            y += sub_h + U(8)
        y += U(14)

        # الكارت اللي بيجمع المعلومات
        self._glass_item(cx - cw // 2, y, cw, card_h, U(20), "card", tags=(box,))
        ty = y + U(16)
        for (label, value, col), h in zip(rows, heights):
            c.create_text(cx - cw // 2 + U(28), ty + U(10), text=label, anchor="w", fill=ACCENT_COLOR,
                          font=(F, 12, "bold"), tags=(box,), state="disabled")
            fnt = (F, 15, "bold") if col in (SUCCESS_COLOR, ERROR_COLOR) else (F, 15)
            c.create_text(cx - cw // 2 + U(28), ty + U(22), text=value, anchor="nw", fill=col, font=fnt,
                          width=wrap, justify="left", tags=(box,), state="disabled")
            ty += U(22) + h + U(12)
        y += card_h + U(30)
        self._btn(cx, y + U(26), U(220), U(52), "Start Over", self.reset_to_recording, kind="primary", icon="mic")

        t0 = time.time()

        def tick():
            k = (1 + math.sin((time.time() - t0) * 2 * math.pi / 2.2)) / 2
            c.itemconfigure(bitem, image=bimgs[int(round(k * 3))])

        self._start_anim(tick, 60)

    # شاشة التأكيد الأمني: بتظهر لما الباك يقول إن الأمر خطير (needs_confirmation).
    # message = السؤال اللي هيتعرض لليوزر.
    # Nevermind -> mock_cancel_action | Yes, do it -> mock_confirm_action
    # ملاحظة: الشاشة دي مفيهاش timeout عن قصد، لأننا بنستنى اليوزر مش الباك.
    def confirmationframe(self, message):
        self.clear_frame()
        self._current_screen = (self.confirmationframe, (message,))
        self._enter("results", "Needs approval", WARNING_COLOR, "idle")
        self._sfx("warning")
        box = self.new_box()
        U, c, F = self._u, self.canvas, self._font
        cx = self._cx
        sw = self._sx1 - self._sx0
        cw = min(U(580), sw - U(80))
        wrap = cw - U(80)
        mh = self._measure(message, (F, 15), wrap)
        icon = U(66)
        card_h = U(26) + icon + U(8) + U(36) + U(10) + mh + U(26) + U(50) + U(30)
        top = self._sy0 + max(U(20), (self._sy1 - self._sy0 - card_h) // 2)

        # كارت التحذير بإطار أصفر بينبض (٦ نسخ بتتبدّل)
        pad_img = int(U(12) * 2.4)
        frames = []
        for i in range(6):
            k = i / 5.0
            frames.append(self._img(("warn", self.theme, self._ui, cw, card_h, i),
                                    lambda k=k: make_glass(cw, card_h, U(24), GLASS_FILL2,
                                                           _rgba(mix_colors(WARNING_COLOR, WARNING_PULSE_END, 1 - k)),
                                                           border_w=2, glow=_rgba(WARNING_COLOR, 70 * k + 8), glow_r=U(12))))
        card = c.create_image(cx, top + card_h // 2, image=frames[0], tags=(box,), state="disabled")

        wi = self._img(("warnicon", self.theme, self._ui), lambda: make_warn_icon(icon, WARNING_COLOR))
        c.create_image(cx, top + U(26) + icon // 2, image=wi, tags=(box,), state="disabled")
        y = top + U(26) + icon + U(8)
        c.create_text(cx, y + U(18), text="Security Confirmation Needed", fill=WARNING_COLOR,
                      font=(F, 22, "bold"), tags=(box,), state="disabled")
        y += U(36) + U(10)
        c.create_text(cx, y + mh // 2, text=message, fill=TEXT_MAIN, font=(F, 15), width=wrap,
                      justify="center", tags=(box,), state="disabled")
        y += mh + U(26)
        self._btn(cx - U(95), y + U(25), U(160), U(50), "Nevermind", self.cancel_clicked, kind="ghost", click_sfx=None)
        self._btn(cx + U(95), y + U(25), U(160), U(50), "Yes, do it", self.confirm_clicked, kind="danger", click_sfx=None)

        t0 = time.time()

        def tick():
            k = (1 + math.sin((time.time() - t0) * 2 * math.pi / 2.0)) / 2
            c.itemconfigure(card, image=frames[int(round(k * 5))])

        self._start_anim(tick, 50)

    # شاشة الإعدادات: الصوت، مستوى الصوت، المظهر. (بتتفتح من Settings في السايدبار)
    def settingsframe(self):
        global SOUND_ENABLED
        self.clear_frame()
        self._current_screen = (self.settingsframe, ())
        self._enter("settings", "Settings", ACCENT_COLOR, "idle")
        box = self.new_box()
        U, c, F = self._u, self.canvas, self._font
        cx = self._cx
        sw = self._sx1 - self._sx0
        cw = min(U(660), sw - U(80))
        left = cx - cw // 2
        right = cx + cw // 2
        card_h = U(300)
        total = U(46) + U(18) + card_h + U(28) + U(50)
        y = self._sy0 + max(U(20), (self._sy1 - self._sy0 - total) // 2)
        c.create_text(cx, y + U(23), text="Settings", fill=TEXT_MAIN, font=(F, 26, "bold"), tags=(box,), state="disabled")
        y += U(46) + U(18)
        self._glass_item(left, y, cw, card_h, U(22), "card", tags=(box,))

        cur_vol = min(range(len(VOLUME_STEPS)), key=lambda i: abs(VOLUME_STEPS[i][1] - SOUND_VOLUME))

        def seg(ry, label, options, selected, on_pick):
            c.create_text(left + U(28), ry, text=label, anchor="w", fill=TEXT_MAIN, font=(F, 14, "bold"),
                          tags=(box,), state="disabled")
            pw, ph, g = U(104), U(38), U(10)
            for j in range(len(options) - 1, -1, -1):
                px = right - U(28) - pw // 2 - (len(options) - 1 - j) * (pw + g)
                self._btn(px, ry, pw, ph, options[j], lambda j=j: on_pick(j),
                          kind="primary" if j == selected else "ghost", font_size=11, click_sfx="click")

        seg(y + U(52), "Sound effects", ["On", "Off"], 0 if SOUND_ENABLED else 1, self._pick_sound)
        seg(y + U(130), "Volume", [n for n, _v in VOLUME_STEPS], cur_vol, self._pick_volume)
        seg(y + U(208), "Appearance", ["Night glow", "Day glow"], 0 if self.theme == "dark" else 1, self._pick_theme)
        self._btn(cx - U(110), y + card_h + U(28) + U(25), U(200), U(50), "Test sound", lambda: play_sound("success"),
                  kind="ghost", click_sfx=None, icon="speaker")
        self._btn(cx + U(110), y + card_h + U(28) + U(25), U(200), U(50), "Back", self.micframe,
                  kind="primary", icon="home")

    def _pick_sound(self, j):
        global SOUND_ENABLED
        SOUND_ENABLED = (j == 0)
        self._update_sound_btn()
        self.settingsframe()

    def _pick_volume(self, j):
        global SOUND_VOLUME
        SOUND_VOLUME = VOLUME_STEPS[j][1]
        threading.Thread(target=build_sounds, args=(SOUND_VOLUME,), daemon=True).start()
        self.after(600, lambda: play_sound("confirm"))
        self.settingsframe()

    def _pick_theme(self, j):
        want = "dark" if j == 0 else "light"
        if want != self.theme:
            self.theme = want
            self._refresh_theme()

    # ---------- زراير مرسومة على الـ Canvas ----------
    # kind: primary (بنفسجي منوّر) / danger (وردي) / ghost (زجاجي)
    # click_sfx: اسم الصوت اللي يشتغل عند الضغط (None = من غير صوت، لأن الزرار له صوته الخاص)
    def _btn(self, cx, cy, w, h, text, command, kind="primary", font_size=13, icon=None, click_sfx="click"):
        c, U = self.canvas, self._u
        tag = f"btn{next(self._btn_counter)}"
        box = self._box
        w, h = int(w), int(h)
        if kind == "danger":
            c1, c2 = ERROR_HOVER, RECORDING_COLOR
        else:
            c1, c2 = BTN_A, BTN_B
        if kind == "ghost":
            n_img = self._img(("btn", self.theme, self._ui, "ghost", w, h, 0),
                              lambda: make_glass(w, h, h // 2, GLASS_FILL2, GLASS_LINE))
            h_img = self._img(("btn", self.theme, self._ui, "ghost", w, h, 1),
                              lambda: make_glass(w, h, h // 2, GHOST_HOVER, GLASS_LINE, glow=_rgba(ACCENT_COLOR, 60), glow_r=U(8)))
            fg = TEXT_MAIN
        else:
            n_img = self._img(("btn", self.theme, self._ui, kind, w, h, 0),
                              lambda: make_pill(w, h, c1, c2, glow_r=U(8), glow_a=0.45))
            h_img = self._img(("btn", self.theme, self._ui, kind, w, h, 1),
                              lambda: make_pill(w, h, c1, c2, glow_r=U(13), glow_a=0.9))
            fg = "#FFFFFF"
        spr = c.create_image(cx, cy, image=n_img, tags=(box, tag))
        tx = cx
        if icon:
            ic = self._img(("icon", icon, fg, U(20)), lambda: make_icon(icon, fg, U(20)))
            fnt = tkfont.Font(family=self._font, size=font_size, weight="bold")
            textw = fnt.measure(text)
            total = U(20) + U(10) + textw
            c.create_image(cx - total / 2 + U(10), cy, image=ic, tags=(box, tag))
            c.create_text(cx - total / 2 + U(30), cy, text=text, anchor="w", fill=fg,
                          font=(self._font, font_size, "bold"), tags=(box, tag))
        else:
            c.create_text(tx, cy, text=text, fill=fg, font=(self._font, font_size, "bold"), tags=(box, tag))

        def enter(_e):
            c.itemconfigure(spr, image=h_img)
            c.configure(cursor="hand2")

        def leave(_e):
            c.itemconfigure(spr, image=n_img)
            c.configure(cursor="")

        def release(_e):
            if tag in c.gettags("current"):
                if click_sfx:
                    self._sfx(click_sfx)
                command()

        c.tag_bind(tag, "<Enter>", enter)
        c.tag_bind(tag, "<Leave>", leave)
        c.tag_bind(tag, "<ButtonRelease-1>", release)
        return tag

    # ==========================================
    # استقبال النتيجة من الباك
    # ==========================================

    # ⭐ دي النقطة الوحيدة اللي الباك ينادي عليها (من أي Thread) عشان يعرض أي نتيجة.
    # بتبعت النتيجة للـ main thread عن طريق self.after عشان tkinter ميتلخبطش.
    # لو النافذة اتقفلت قبل ما النتيجة توصل، الخطأ بيتمسك وبيتجاهل من غير كراش.
    def show_backend_result(self, result):
        """النقطة الوحيدة اللي الباك ينادي عليها لعرض أي نتيجة."""
        try:
            self.after(0, self._handle_result, result)
        except Exception:
            pass

    # بتشتغل على الـ main thread. بتوقف الـ timeout، وتتأكد إن النتيجة dict سليم،
    # وبعدين تقرر: تعرض شاشة تأكيد (needs_confirmation) ولا شاشة نتيجة عادية.
    # أي حاجة غريبة في الداتا بتتمسك وبتتعرض كشاشة خطأ بدل ما البرنامج يقع.
    def _handle_result(self, result):
        self._cancel_timeout()
        try:
            if not isinstance(result, dict):
                raise ValueError("Invalid response from backend")

            if result.get("needs_confirmation"):
                self.confirmationframe(str(result.get("message") or "Are you sure you want to continue?"))
                return

            success = bool(result.get("success", False))
            # [:160] معناها "خدي أول 160 حرف بس" عشان النص الطويل ميبوّظش شكل الشاشة
            transcription = str(result.get("transcription") or "...")[:160]
            command = str(result.get("command") or "Unknown")[:160]
            status = str(result.get("status") or ("Completed" if success else "Failed"))[:100]
            error = None if success else str(result.get("error") or "Something went wrong.")[:200]

            self.resultframe(transcription, command, status, error)
        except Exception as e:
            self.resultframe("...", "Unknown", "Failed", f"Unexpected error: {e}")

    # ---------- Timeout ----------
    # فكرته: لو الباك سكت أكتر من BACKEND_TIMEOUT_SECONDS، منفضلش على شاشة الانتظار للأبد
    # ونعرض شاشة خطأ.

    # بتشغّل عداد الـ timeout (وبتلغي أي عداد قديم الأول).
    def _start_timeout(self):
        self._cancel_timeout()
        self._timeout_id = self.after(BACKEND_TIMEOUT_SECONDS * 1000, self._on_timeout)

    # بتلغي العداد. بتتنادى أول ما النتيجة توصل.
    def _cancel_timeout(self):
        if self._timeout_id is not None:
            try:
                self.after_cancel(self._timeout_id)
            except Exception:
                pass
            self._timeout_id = None

    # بتشتغل لو الوقت خلص من غير رد: بتعرض شاشة خطأ.
    def _on_timeout(self):
        self._timeout_id = None
        self.resultframe("...", "Unknown", "Failed", "This is taking too long. Please try again.")

    # ==========================================
    # دوال الأزرار
    # ==========================================
    # دي اللي بتتنادى لما اليوزر يدوس على زرار. هي الجسر بين الواجهة والباك.

    # اليوزر داس على المايك: بنبلّغ الباك إن التسجيل يبدأ، ولو نجح نفتح شاشة التسجيل.
    # لو الباك رمى Exception نعرض شاشة خطأ ومنفتحش شاشة التسجيل.
    # (بتتنفذ على الـ main thread: لو بداية التسجيل بطيئة شغّلها في thread.)
    def start_recording_ui(self):
        try:
            self.mock_start_recording()
        except Exception as e:
            self.resultframe("...", "Unknown", "Failed", f"Couldn't start recording: {e}")
            return
        self.is_recording = True
        self._rec_start = time.time()
        self._sfx("start")
        self.recordingframe()

    # اليوزر داس Stop: نفتح شاشة الانتظار ونشغل الـ timeout وبعدين نبلّغ الباك إن التسجيل وقف.
    # لو الباك رمى Exception نلغي الـ timeout ونعرض شاشة خطأ بدل ما نفضل مستنيين.
    def stoprecordingui(self):
        self.is_recording = False
        self._rec_start = None
        self._sfx("stop")
        self.processingframe()
        self._start_timeout()
        # لو دالة الباك وقعت، نعرض شاشة خطأ بدل ما الشاشة تفضل مستنية للأبد
        try:
            self.mock_stop_recording()
        except Exception as e:
            self._cancel_timeout()
            self.resultframe("...", "Unknown", "Failed", f"Couldn't process recording: {e}")

    # زرار Start Over: بيرجّع لشاشة المايك.
    def reset_to_recording(self):
        self.micframe()

    # زراري شاشة التأكيد: بيشغّلوا صوتهم وبعدين بينادوا دالة الباك (mock_...).
    # (فصلناهم عن mock_ عشان الصوت يفضل شغال حتى بعد ما تبدّلي الـ mock بالباك الحقيقي.)
    def confirm_clicked(self):
        self._sfx("confirm")
        self.mock_confirm_action()

    def cancel_clicked(self):
        self._sfx("cancel")
        self.mock_cancel_action()

    # ==========================================
    # MOCK FUNCTIONS
    # ==========================================
    # ⚠️ كل اللي تحت ده تمثيل بس عشان أجرب الواجهة لوحدي.
    # اللي هيربط: بدّل جوه الدوال دي بالكود الحقيقي، وامسح الباقي.

    # [Module 1] امسح الـ print وحط مكانه نداء بداية التسجيل.
    def mock_start_recording(self):
        print("[Backend Mock] Recording started...")

    # [Module 1 ثم 2 ثم 3 ثم 4 ثم 5 ثم 6] امسح الـ print، وغيّر target=self._mock_backend_processing
    # بدالة الباك الحقيقية. سيب الـ Thread زي ما هو.
    def mock_stop_recording(self):
        print("[Backend Mock] Recording stopped. Processing...")
        threading.Thread(target=self._mock_backend_processing, daemon=True).start()

    # امسحها كلها. الباك الحقيقي يبعت النتيجة بنفس الشكل بـ show_backend_result.
    def _mock_backend_processing(self):
        time.sleep(2.5)
        scenario = random.choice(["success", "error", "confirmation"])

        if scenario == "success":
            self.show_backend_result({
                "success": True,
                "transcription": "Open Google Chrome",
                "command": "open_browser(target='Chrome')",
                "status": "Successfully completed",
                "error": None,
                "needs_confirmation": False,
            })
        elif scenario == "error":
            self.show_backend_result({
                "success": False,
                "transcription": "...",
                "command": "Unknown",
                "status": "Failed",
                "error": "I couldn't understand your voice clearly. Please try again.",
                "needs_confirmation": False,
            })
        else:
            self.show_backend_result({
                "needs_confirmation": True,
                "message": "This action might affect your system files. Are you sure you want to continue?",
            })

    # [Module 5 / 6] سيب processingframe والـ timeout، وغيّر target=self._mock_finish_confirmed
    # بدالة الباك اللي بتنفذ الأمر. النتيجة ترجع بـ show_backend_result.
    def mock_confirm_action(self):
        """اليوزر داس "Yes, do it": بنفتح شاشة الانتظار الأول (لأن التنفيذ بياخد وقت)،
        وبعدين النتيجة بتيجي من الباك وتظهر شاشة النتيجة."""
        print("[Backend Mock] Action Confirmed by user.")
        self.processingframe()
        self._start_timeout()
        try:
            threading.Thread(target=self._mock_finish_confirmed, daemon=True).start()
        except Exception as e:
            self._cancel_timeout()
            self.resultframe("...", "Unknown", "Failed", f"Couldn't send the confirmation: {e}")

    # امسحها بعد الربط.
    def _mock_finish_confirmed(self):
        # بيمثل وقت تنفيذ الأمر عند Module 6 (رزق)
        time.sleep(1.5)
        self.show_backend_result({
            "success": True,
            "transcription": "Delete system file",
            "command": "delete_file()",
            "status": "Executed successfully",
        })

    # [Module 5 / 8] ابلّغ الباك إن الأمر اتلغى (عشان ميتنفذش ويتسجل في الـ log).
    # سيب عرض شاشة النتيجة زي ما هو.
    def mock_cancel_action(self):
        """اليوزر داس "Nevermind": مفيش حاجة هتتنفذ، فبنروح للنتيجة على طول من غير شاشة انتظار."""
        print("[Backend Mock] Action Canceled by user.")
        self.show_backend_result({
            "success": True,
            "transcription": "Delete system file",
            "command": "delete_file()",
            "status": "Cancelled by you",
        })


# نقطة البداية: بيفتح النافذة ويفضل شغال لحد ما اليوزر يقفلها.
if __name__ == "__main__":
    app = Linuxa()
    app.mainloop()