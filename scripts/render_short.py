# YouTubeショート動画生成スクリプト（10秒・1080x1920・BGM付き）
# 使い方: python3 render_short.py data.json out.mp4
# data.json の例:
# {"date":"10/16","headline":"日経 大反発！","headline_value":"+898円","headline_up":true,
#  "indices":[["日経平均","65,324円","+898 (+1.39%)",true], ...4件],
#  "stocks":[["大末建設","1814","上方修正・増配・自社株買い"], ...5件]}
import json, sys, os, subprocess, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

data = json.load(open(sys.argv[1], encoding="utf-8")); out = sys.argv[2]
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
def f(s): return ImageFont.truetype(FONT, s, index=0)
W, H, FPS = 1080, 1920, 30
BG = (12, 16, 28); UP = (255, 80, 90); DOWN = (80, 170, 255); GOLD = (255, 200, 60); WH = (240, 240, 245); GR = (150, 155, 170)

import re as _re
# 週間まとめ版かどうか（見出しに「今週」「先週」「週間」を含む、または "period":"week"）
# 投稿の種類 "mode"：
#   daily   … 平日の通常版（既定）
#   week    … 平日で新しい取引日がない日の週間まとめ（見出しに「今週」「先週」「週間」でも自動判定）
#   result  … 土曜：今週の注目株の成績発表（stocks の3番目に "+12.3%" などの騰落率）
#   preview … 日曜：来週（月曜から）の注目株。indices の代わりに "events":[["1/5(月)","大発会"],…] を使える
MODE = data.get("mode") or ("week" if data.get("period") == "week" or any(k in data["headline"] for k in ("今週", "先週", "週間")) else "daily")
WEEKLY = MODE in ("week", "result", "preview")
PICK = {"daily": "今日の注目株 5選", "week": "今週の注目株 5選", "result": "注目株 成績TOP5", "preview": "来週の注目株 5選"}[MODE]
CTA = {"daily": ("明日の日経は上がる？下がる？", "コメントで予想してね！"),
       "week": ("来週の日経は上がる？下がる？", "コメントで予想してね！"),
       "result": ("来週はどの銘柄が上がる？", "コメントで教えてね！"),
       "preview": ("来週いちばん気になる銘柄は？", "コメントで教えてね！")}[MODE]
TOPBAR = {"result": "今週の成績発表", "preview": "来週の注目株"}.get(MODE, "マーケット速報")
TOTAL = 300  # 10秒

def ease(x): x = max(0.0, min(1.0, x)); return 1-(1-x)**3

def base(d, fr):
    d.rectangle([0, 0, W, 180], fill=(20, 26, 44))
    d.text((W//2, 95), f"{data['date']} {TOPBAR}", font=f(56), fill=GOLD, anchor="mm")
    # 上部の進行バー（短い動画だと一目で分かり、最後まで見られやすい）
    d.rectangle([0, 180, int(W*min(1, (fr+1)/TOTAL)), 192], fill=GOLD)
    d.text((W//2, H-90), "※情報提供のみ・投資助言ではありません", font=f(34), fill=GR, anchor="mm")

def scene_title(t, fr):
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im); base(d, fr)
    c = UP if data.get("headline_up", True) else DOWN
    # 1フレーム目から全部見える（フィードで止めてもらうため）。数字だけ数え上げ
    d.rounded_rectangle([70, 600, W-70, 1090], 40, fill=(26, 34, 56), outline=c, width=8)
    hs = 104
    while hs > 64 and f(hs).getlength(data["headline"]) > W-240: hs -= 4
    d.text((W//2, 720), data["headline"], font=f(hs), fill=c, anchor="mm")
    # 数字は1フレーム目から最終値を表示（サムネイル・フィードでも伝わる）し、軽くポップさせる
    size = 170
    while size > 90 and f(size).getlength(data["headline_value"]) > W-200: size -= 6
    pop = 1 + 0.12*max(0, 1 - t/0.35)*np.sin(min(t, 0.35)/0.35*np.pi)
    d.text((W//2, 940), data["headline_value"], font=f(int(size*pop)), fill=WH, anchor="mm")
    pulse = 1 + 0.06*np.sin(t*9)
    d.text((W//2, 1270), PICK, font=f(int(92*pulse)), fill=GOLD, anchor="mm")
    d.text((W//2, 1400), "▼ 最後まで見てね", font=f(54), fill=WH, anchor="mm")
    return im

def scene_idx(t, fr):
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im); base(d, fr)
    d.text((W//2, 330), "週間の主要指数" if WEEKLY else "主要指数", font=f(80), fill=GOLD, anchor="mm")
    for i, (n, v, c, up) in enumerate(data["indices"][:4]):
        p = ease((t - i*0.15)/0.3)
        if p <= 0: continue
        y = 520 + i*290; dx = int((1-p)*W)
        d.rounded_rectangle([60+dx, y-110, W-60+dx, y+110], 30, fill=(26, 34, 56))
        d.text((110+dx, y-45), n, font=f(56), fill=WH, anchor="lm")
        d.text((W-110+dx, y-45), v, font=f(64), fill=WH, anchor="rm")
        d.text((W-110+dx, y+50), ("▲ " if up else "▼ ")+c, font=f(52), fill=UP if up else DOWN, anchor="rm")
    return im

def scene_events(t, fr):
    # 日曜（来週の注目株）用：来週の主な予定
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im); base(d, fr)
    d.text((W//2, 330), "来週の主な予定", font=f(80), fill=GOLD, anchor="mm")
    for i, (day, ev) in enumerate(data["events"][:4]):
        p = ease((t - i*0.15)/0.3)
        if p <= 0: continue
        y = 520 + i*290; dx = int((1-p)*W)
        d.rounded_rectangle([60+dx, y-110, W-60+dx, y+110], 30, fill=(26, 34, 56))
        d.text((110+dx, y), day, font=f(56), fill=GOLD, anchor="lm")
        size = 56
        while size > 36 and f(size).getlength(ev) > W-470: size -= 2
        d.text((W-110+dx, y), ev, font=f(size), fill=WH, anchor="rm")
    return im

def scene_stock(k, t, fr, cta=0.0):
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im); base(d, fr)
    d.text((W//2, 330), PICK, font=f(80), fill=GOLD, anchor="mm")
    for i, (n, c, r) in enumerate(data["stocks"][:5]):
        y = 520 + i*250; on = i <= k
        dx = int((1-ease(t/0.25))*W*0.6) if i == k else 0
        d.rounded_rectangle([50+dx, y-100, W-50+dx, y+100], 28, fill=(26, 34, 56) if on else (18, 22, 36),
                            outline=GOLD if i == k else None, width=6)
        if not on:
            d.text((W//2, y), "？？？", font=f(60), fill=(70, 75, 90), anchor="mm"); continue
        d.text((95+dx, y), str(i+1), font=f(90), fill=GOLD, anchor="lm")
        name = f"{n}（{c}）"; size = 54
        while size > 36 and f(size).getlength(name) > W-260: size -= 2
        d.text((200+dx, y-38), name, font=f(size), fill=WH, anchor="lm")
        col = UP if r.startswith("+") else (DOWN if r.startswith("-") else GR)
        d.text((200+dx, y+45), r, font=f(42), fill=col, anchor="lm")
    if cta > 0:
        # 最後に「コメントで予想」を出してコメント・再生ループを促す
        # 見出し部分（「注目株5選」の位置）に重ねる：5銘柄は隠さない
        y0 = int(205 - (1-ease(cta))*260)
        d.rounded_rectangle([40, y0, W-40, y0+200], 34, fill=GOLD)
        d.text((W//2, y0+62), CTA[0], font=f(56), fill=BG, anchor="mm")
        d.text((W//2, y0+140), CTA[1], font=f(58), fill=BG, anchor="mm")
    return im

def bgm(path, dur=10.0, sr=44100):
    # 明るいオルゴール調（オリジナル旋律・テンポ132）
    t = np.arange(int(sr*dur))/sr; mix = np.zeros_like(t); beat = 60/132
    def note(st, freq, amp, decay=1.6):
        m = t >= st; x = t[m]-st
        # オルゴールの櫛歯：基音＋非整数倍音（金属的な響き）、速いアタックと長い減衰
        tone = (np.sin(2*np.pi*freq*x)
                + 0.35*np.sin(2*np.pi*freq*2.0*x)*np.exp(-x*4)
                + 0.18*np.sin(2*np.pi*freq*5.4*x)*np.exp(-x*12)
                + 0.08*np.sin(2*np.pi*freq*8.9*x)*np.exp(-x*25))
        mix[m] += amp*tone*np.clip(x/0.002, 0, 1)*np.exp(-x/decay)
    N = {"C5":523.3,"D5":587.3,"E5":659.3,"F5":698.5,"G5":784.0,"A5":880.0,"B5":987.8,"C6":1046.5,"D6":1174.7,"E6":1318.5,"G6":1568.0,
         "C4":261.6,"E4":329.6,"F4":349.2,"G4":392.0,"A3":220.0,"B3":246.9,"D4":293.7}
    # 明るいオルゴール：テンポ132・C-F-G-C の長調進行・高音域で跳ねる旋律
    N.update({"F6":1396.9,"A6":1760.0,"C7":2093.0,"A4":440.0,"B4":493.9})
    melody = [(0,"C6"),(0.5,"E6"),(1,"G6"),(1.5,"E6"),(2,"C7"),(3,"G6"),
              (4,"A6"),(4.5,"F6"),(5,"C6"),(5.5,"F6"),(6,"A6"),(7,"F6"),
              (8,"G6"),(8.5,"D6"),(9,"B5"),(9.5,"D6"),(10,"G6"),(10.5,"A6"),(11,"G6"),
              (12,"E6"),(12.5,"G6"),(13,"C7"),(14,"G6"),(14.5,"E6"),(15,"C6"),
              (16,"D6"),(16.5,"E6"),(17,"F6"),(17.5,"G6"),(18,"A6"),(18.5,"B5"),(19,"C7")]
    for b, nm in melody:
        if b*beat < dur-0.3: note(b*beat, N[nm], 0.30, 1.2)
    # 伴奏：16分の分散和音で軽快に
    arps = [["C5","E5","G5","C6"],["F4","A4","C5","F5"],["G4","B4","D5","G5"],["C5","E5","G5","C6"]]
    for i in range(int(dur/(beat/2))+1):
        bar = int(i*0.5//4) % 4; nm = arps[bar][i % 4]
        note(i*beat/2, N[nm], 0.12, 0.6)
    # きらめき（高音のトリル）を小節頭に
    for b in range(0, 24, 4): note(b*beat+beat*0.75, N["C7"], 0.07, 0.3)
    for nm in ["C5","E5","G5","C6","E6"]: note(19*beat, N[nm], 0.10, 1.3)
    mix *= np.minimum(1, np.minimum(t/0.05, (dur-t)/0.6)); mix = mix/np.max(np.abs(mix))*0.75
    # ほんのり残響
    d1 = int(sr*0.09); d2 = int(sr*0.17); rev = mix.copy()
    rev[d1:] += 0.25*mix[:-d1]; rev[d2:] += 0.15*mix[:-d2]; rev = rev/np.max(np.abs(rev))*0.75
    l = rev; r = np.concatenate([np.zeros(int(sr*0.012)), rev[:-int(sr*0.012)]])
    w = wave.open(path, "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes(np.stack([(l*32767).astype(np.int16), (r*32767).astype(np.int16)], 1).tobytes()); w.close()

tmp = tempfile.mkdtemp(); n = 0
def emit(im):
    global n; im.save(f"{tmp}/{n:04d}.png"); n += 1
# 構成(30fps・計300フレーム): 見出し1.8秒 → 指数2.0秒 → 注目株5銘柄 各1.03秒 → コメント誘導1.0秒
for i in range(54): emit(scene_title(i/FPS, n))
for i in range(60): emit((scene_events if data.get("events") else scene_idx)(i/FPS, n))
for k in range(5):
    for i in range(31): emit(scene_stock(k, i/FPS, n))
while n < TOTAL: emit(scene_stock(4, 1.0, n, cta=(n-269)/8))
# BGM：オリジナル曲 6(サニー・デイ)・7(ハッピー・ジャンプ)・8(頑張れおっさん)・9(今日は勝てる)を日付で順番に使用
# 第3引数で bgm/xxx.wav を直接指定も可。指定がなければ日付の通し番号を4で割った余りで 0→6、1→7、2→8、3→9
# 9(今日は勝てる)は bgm/9_kyou_wa_kateru.wav(サビ 2:25.5〜)・_2(Aメロ 0:08.6〜)・_3(中盤 1:03〜)・_4(ラストサビ 3:29.1〜) を順番に使う
# （以前のR&B曲 3_sunset_groove / 5_city_night も bgm/ に残してあり、第3引数で指定可能）
import re, datetime, shutil
here = os.path.dirname(os.path.abspath(__file__)); bdir = os.path.join(here, "..", "bgm")
if len(sys.argv) > 3:
    bgm_file = sys.argv[3]
else:
    mt = re.search(r"(\d{4})-(\d{2})-(\d{2})", os.path.basename(out))
    day = datetime.date(*map(int, mt.groups())) if mt else datetime.datetime.now(datetime.timezone.utc).date()
    n = day.toordinal()
    # 「今日は勝てる」は登場するたびに使う部分を変える（サビ→Aメロ→中盤→ラストサビ の順）
    kateru = ["9_kyou_wa_kateru.wav", "9_kyou_wa_kateru_2.wav", "9_kyou_wa_kateru_3.wav", "9_kyou_wa_kateru_4.wav"]
    songs = ["6_sunny_day.wav", "7_happy_jump.wav", "8_ganbare_ossan.wav", kateru[(n // 4) % 4]]
    bgm_file = os.path.join(bdir, songs[n % 4])
if os.path.exists(bgm_file):
    shutil.copy(bgm_file, f"{tmp}/bgm.wav"); print("BGM:", os.path.basename(bgm_file))
else:
    bgm(f"{tmp}/bgm.wav"); print("BGM: 合成オルゴール（R&B音源が見つからないため）")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", f"{tmp}/%04d.png",
                "-i", f"{tmp}/bgm.wav", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "160k", out], check=True)
print("OK", out)
