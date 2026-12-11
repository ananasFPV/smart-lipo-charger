"""Generate render textures: touchscreen UI mock-up and QR battery labels."""
import os

import qrcode
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out", "tex")
os.makedirs(OUT, exist_ok=True)
FB = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
FM = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"
FR = "/usr/share/fonts/opentype/inter/Inter-Regular.otf"


def f(path, size):
    return ImageFont.truetype(path, size)


def label(code, spec, fn):
    S = 600
    im = Image.new("RGB", (S, S), "white")
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, S, 70], fill="#f26b1d")
    d.text((24, 12), "LiPo ID", font=f(FB, 40), fill="white")
    d.text((S - 24, 18), code, font=f(FB, 34), fill="white", anchor="ra")
    qr = qrcode.QRCode(version=2, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=1)
    qr.add_data("LIPOID:%s;%s" % (code, spec.replace(" ", ";")))
    qr.make(fit=True)
    q = qr.make_image(fill_color="black", back_color="white").convert("RGB").resize((420, 420), Image.NEAREST)
    im.paste(q, ((S - 420) // 2, 82))
    d.text((S // 2, 548), spec, font=f(FB, 40), fill="black", anchor="mm")
    im.save(os.path.join(OUT, fn))


def ui():
    Wp, Hp = 960, 640
    im = Image.new("RGB", (Wp, Hp), "#0d1015")
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, Wp, 56], fill="#151a21")
    d.text((22, 12), "LiPo ID", font=f(FB, 30), fill="#f26b1d")
    d.text((Wp - 22, 16), "24.1 В   286 Вт   Wi-Fi", font=f(FM, 24), fill="#b8c2cc", anchor="ra")
    cards = [
        ("1", "B-007", "4S 1500 LiPo", "ЗАРЯД 76%", "#2fb5ff", 0.76,
         ["16.21 В   1.50 А   3.97 В/яч", "IR 4.1 мОм   цикл 87   SOH 92%"]),
        ("2", "B-012", "6S 1100 LiHV", "ЗБЕРІГАННЯ", "#38d27a", 1.0,
         ["3.85 В/яч   готово до складу", "IR 3.6 мОм   цикл 41   SOH 97%"]),
        ("3", "вільний", "", "СКАНУЙТЕ QR", "#7b8694", 0.0,
         ["Піднесіть мітку до сканера", "профіль підбереться сам"]),
        ("4", "B-031", "4S 1300 LiPo", "УВАГА: IR 14 мОм", "#ffb000", 0.35,
         ["Розбаланс 62 мВ, SOH 61%", "Рекомендовано списати"]),
    ]
    cw, ch = (Wp - 3 * 18) // 2, (Hp - 56 - 3 * 18) // 2
    for i, (n, code, spec, state, col, prog, lines) in enumerate(cards):
        x = 18 + (i % 2) * (cw + 18)
        y = 56 + 18 + (i // 2) * (ch + 18)
        d.rounded_rectangle([x, y, x + cw, y + ch], 18, fill="#171c24", outline=col, width=3)
        d.rounded_rectangle([x + 16, y + 16, x + 62, y + 62], 10, fill=col)
        d.text((x + 39, y + 39), n, font=f(FB, 30), fill="#0d1015", anchor="mm")
        d.text((x + 78, y + 12), code, font=f(FB, 32), fill="white")
        d.text((x + 78, y + 50), spec, font=f(FM, 20), fill="#9aa6b2")
        d.text((x + 18, y + 86), state, font=f(FB, 30), fill=col)
        d.rounded_rectangle([x + 18, y + 128, x + cw - 18, y + 142], 7, fill="#262d38")
        if prog > 0:
            d.rounded_rectangle([x + 18, y + 128, x + 18 + int((cw - 36) * prog), y + 142], 7, fill=col)
        for k, ln in enumerate(lines):
            d.text((x + 18, y + 158 + k * 30), ln, font=f(FR, 22), fill="#d5dbe1")
    im.save(os.path.join(OUT, "ui_screen.png"))


if __name__ == "__main__":
    label("B-007", "4S 1500 LiPo", "label_B007.png")
    label("B-015", "4S 1500 LiPo", "label_B015.png")
    ui()
    print("ok")
