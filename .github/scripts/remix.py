import subprocess as sp, sys, numpy as np, json
R=44100
def load(f,ch=1): return np.frombuffer(sp.run(['ffmpeg','-v','error','-i',f,'-ac',str(ch),'-ar',str(R),'-f','f32le','-'],capture_output=True,check=True).stdout,np.float32)
d=float(sp.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0','o/port.mp4'],capture_output=True,text=True).stdout)
voc='o/sep/htdemucs_ft/port/vocals.wav'
f=(f"[0:a]aresample=48000,highpass=f=70,agate=threshold=0.012:ratio=20:range=0.003:attack=5:release=250:detection=rms,asplit[vk][vm];"
   f"[1:a]aresample=48000,atrim=0:{d},asetpts=PTS-STARTPTS,volume=0.55,afade=t=in:st=0:d=0.5,afade=t=out:st={d-3}:d=3[mu];"
   f"[mu][vk]sidechaincompress=threshold=0.02:ratio=6:attack=30:release=500[md];[md][vm]amix=inputs=2:normalize=0,alimiter=limit=0.95[a]")
sp.run(['ffmpeg','-y','-v','error','-i',voc,'-stream_loop','-1','-i','video/music/video_tracks/2-Fair.mp3','-i','o/port.mp4','-filter_complex',f,
        '-map','2:v','-map','[a]','-c:v','copy','-c:a','aac','-b:a','128k','-t',str(d),'-movflags','+faststart','o/new.mp4'],check=True)
sp.run(['ffmpeg','-y','-v','error','-i',voc,'-af','highpass=f=70,agate=threshold=0.012:ratio=20:range=0.003:attack=5:release=250:detection=rms','o/gated.wav'],check=True)
# how much of the old tune is left: its best match (over its known start) in the old sound, the lifted voices and the new video
old=load('incoming/old_music.mp3')
def match(x):
    n=R*10; best=0
    for s in range(0,int(d)-12,12):
        a=x[s*R:s*R+n]; b=old[(s%100)*R:(s%100)*R+n]
        if len(b)<n or len(a)<n: continue
        m=2*n; c=np.fft.irfft(np.fft.rfft(a,m)*np.conj(np.fft.rfft(b,m)))
        best=max(best,float(np.abs(c).max()/(np.linalg.norm(a)*np.linalg.norm(b)+1e-9)))
    return round(best,3)
print('old tune left (0 none, 1 all): before',match(load('o/port.mp4')),'voices',match(load('o/gated.wav')),'new',match(load('o/new.mp4')))
from faster_whisper import WhisperModel
import difflib
w=WhisperModel('small.en',compute_type='int8')
t=lambda p:' '.join(s.text.strip() for s in w.transcribe(p)[0])
a,b=t('o/port.mp4'),t('o/new.mp4')
n=lambda x:''.join(c for c in x.lower() if c.isalnum() or c==' ').split()
print('words',len(n(a)),len(n(b)),'same',round(difflib.SequenceMatcher(None,n(a),n(b),autojunk=False).ratio(),3)); 
for op in difflib.SequenceMatcher(None,n(a),n(b),autojunk=False).get_opcodes():
    if op[0]!='equal': print(op[0],n(a)[op[1]:op[2]],'->',n(b)[op[3]:op[4]])
