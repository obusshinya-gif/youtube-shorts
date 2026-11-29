# 重厚版POP BGM：pop_bgm.py の曲に厚みのあるレイヤーを重ねる
# （スーパーソウ・パッド＋サイドチェイン、ノコギリ波ベース、メロディのオクターブ重ね、低域キック強化）
# 使い方: python3 pop_rich.py 出力フォルダ
import os, sys, wave, tempfile, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rnb_bgm import build, SR, N, DUR, hz, lpf, hpf
from pop_bgm import P

def saw(f, n, ph0=0.0):
    t = np.arange(n)/SR; return 2*((f*t+ph0) % 1)-1

def layers(p):
    beat = 60/p["bpm"]; cl = p["chord_beats"]*beat
    pad = np.zeros(N); bass = np.zeros(N); lead = np.zeros(N); kick = np.zeros(N)
    rng = np.random.default_rng(7)
    for c in range(int(DUR/cl)+1):
        root, notes = p["chords"][c % len(p["chords"])]; i0 = int(c*cl*SR)
        if i0 >= N: break
        n = min(int(cl*SR), N-i0)
        s = np.zeros(n)
        for m in list(notes)+[notes[0]+12, notes[-1]+12]:
            for d in (-0.012, -0.006, 0, 0.006, 0.012):
                s += saw(hz(m)*(1+d), n, rng.random())
        env = np.minimum(1, np.arange(n)/(0.02*SR))*np.clip((n-np.arange(n))/(0.03*SR), 0, 1)
        pad[i0:i0+n] += s*env
        for k in range(int(p["chord_beats"]*2)):  # 8分のノコギリ波ベース
            j0 = i0+int(k*beat/2*SR); ln = int(beat/2*0.85*SR)
            if j0 >= N: break
            ln = min(ln, N-j0); tt = np.arange(ln)
            bass[j0:j0+ln] += saw(hz(root), ln)*np.exp(-tt/SR*4)*np.minimum(1, tt/(0.004*SR))
    for b, m, ln in p["melody"]:
        j0 = int(b*beat*SR)
        if j0 >= N: continue
        n = min(int((ln*beat+0.1)*SR), N-j0); tt = np.arange(n)
        s = sum(saw(hz(m-12)*(1+d), n) for d in (-0.004, 0, 0.004))
        lead[j0:j0+n] += s*np.minimum(1, tt/(0.01*SR))*np.clip((n-tt)/(0.08*SR), 0, 1)
    for b in range(int(DUR/beat)+1):  # 低域キック
        j0 = int(b*beat*SR); n = min(int(0.35*SR), N-j0)
        if n <= 0: break
        x = np.arange(n)/SR; kick[j0:j0+n] += np.sin(2*np.pi*(50*x+4*(1-np.exp(-x*30))))*np.exp(-x*8)
    # 4つ打ちに合わせたサイドチェイン（ポンピング）
    t = np.arange(N)/SR; ph = (t % beat)/beat; duck = 0.35+0.65*np.minimum(1, ph/0.45)
    pad = hpf(lpf(pad, 3200), 180)*duck; bass = lpf(bass, 700)*duck; lead = lpf(lead, 2600)
    return pad/np.abs(pad).max()*0.32, bass/np.abs(bass).max()*0.38, lead/max(1e-9, np.abs(lead).max())*0.16, kick*0.45

def rich(p, out):
    tmp = tempfile.mktemp(suffix=".wav"); build(p, tmp)
    w = wave.open(tmp); d = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, 2)/32767.0; w.close(); os.remove(tmp)
    pad, bass, lead, kick = layers(p)
    L = d[:, 0]*0.8 + pad*0.9 + bass + lead*0.9 + kick
    R = d[:, 1]*0.8 + np.roll(pad, 220)*0.9 + bass + np.roll(lead, 300)*0.9 + kick
    t = np.arange(N)/SR; fade = np.minimum(1, np.minimum(t/0.05, (DUR-t)/0.9)); L *= fade; R *= fade
    pk = max(np.abs(L).max(), np.abs(R).max())
    L = np.tanh(L/pk*1.8)/np.tanh(1.8)*0.9; R = np.tanh(R/pk*1.8)/np.tanh(1.8)*0.9
    o = np.stack([(L*32767).astype(np.int16), (R*32767).astype(np.int16)], 1)
    w = wave.open(out, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(o.tobytes()); w.close()

if __name__ == "__main__":
    od = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(od, exist_ok=True)
    for k, p in P.items():
        rich(p, f"{od}/{k}_rich.wav"); print("OK", k+"_rich")
