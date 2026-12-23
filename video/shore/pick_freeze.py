# Pick the calmest face to freeze on either side of the speech: eyes like the median speaking frame (open), mouth like
# the clip's first frame (closed), and little motion around it.
import subprocess, numpy as np, json, os
W, H = 120, 105
def frames(f):
    raw = subprocess.run(["ffmpeg","-v","error","-i",f,"-vf",f"crop=iw*0.5:ih*0.42:iw*0.25:ih*0.04,scale={W}:{H},format=gray","-f","rawvideo","-"],capture_output=True).stdout
    return np.frombuffer(raw,np.uint8).reshape(-1,H,W).astype(float)
d=json.load(open("lib/check.json")); out={}
for f,D,s,e,_,_ in d:
    fr=frames("lib/"+f); n=len(fr); fps=n/D
    i=lambda t: max(0,min(n-1,int(round(t*fps))))
    eye=slice(int(H*0.35),int(H*0.62)); mouth=slice(int(H*0.66),int(H*0.95))
    eref=np.median(fr[i(s):i(e)],axis=0)[eye]; mref=fr[1][mouth]
    mot=np.r_[0,np.abs(np.diff(fr,axis=0)).mean(axis=(1,2))]
    def score(k): return np.abs(fr[k][eye]-eref).mean()+np.abs(fr[k][mouth]-mref).mean()+2*(mot[k]+mot[min(k+1,n-1)])
    s=0.6; e=D-1.5   # the voice file starts after the 0.6 s lead and ends 1.5 s before the clip ends: never cut into it
    a=min(range(i(0.15),i(s-0.08)+1),key=score)
    b=min(range(i(e+0.15),i(min(D,e+0.55))+1),key=score)   # a little slack after the voice (Angus)
    out[f]={"a":a/fps,"b":b/fps,"fps":fps,"s":s,"e":e,"D":D}
json.dump(out,open("freeze.json","w"),indent=0); print(len(out))
