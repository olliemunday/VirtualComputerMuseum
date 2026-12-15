import struct,sys
class Im:
    def __init__(s,p):
        d=open(p,"rb").read();s.d=d;s.off=struct.unpack_from("<I",d,10)[0];s.w,h,_,b=struct.unpack_from("<iiHH",d,18);s.bpp=b//8;s.bu=h>0;s.h=abs(h);s.rs=(s.w*s.bpp+3)//4*4
    def l(s,x,y):
        r=(s.h-1-y) if s.bu else y;i=s.off+r*s.rs+x*s.bpp;d=s.d;return (d[i]+d[i+1]+d[i+2])/3
def contours(mask,w,h):
    # marching squares segments
    segs={}
    def v(x,y): return mask[y][x] if 0<=x<w and 0<=y<h else 0
    from collections import defaultdict
    nxt=defaultdict(list)
    # use edge-based boundary: unit edges between inside/outside pixels, directed so inside on left
    for y in range(-1,h):
        for x in range(-1,w):
            a=v(x,y)
            # right neighbour
            b=v(x+1,y)
            if a!=b:
                # vertical edge at x+1 between rows y..y+1
                if a: nxt[(x+1,y+1)].append((x+1,y))  # inside on left going up?
                else: nxt[(x+1,y)].append((x+1,y+1))
            c=v(x,y+1)
            if a!=c:
                if a: nxt[(x,y+1)].append((x+1,y+1))
                else: nxt[(x+1,y+1)].append((x,y+1))
    loops=[]
    used=set()
    for start in list(nxt):
        for first in nxt[start]:
            if (start,first) in used: continue
            loop=[start];cur=start;nx=first
            while (cur,nx) not in used:
                used.add((cur,nx));loop.append(nx);cur=nx
                opts=nxt.get(cur,[])
                nx=None
                for o in opts:
                    if (cur,o) not in used: nx=o;break
                if nx is None: break
            loops.append(loop)
    return loops
def rdp(pts,eps):
    if len(pts)<3: return pts
    (x1,y1),(x2,y2)=pts[0],pts[-1];dx,dy=x2-x1,y2-y1;n=(dx*dx+dy*dy)**.5 or 1
    best=-1;bi=0
    for i in range(1,len(pts)-1):
        d=abs(dy*(pts[i][0]-x1)-dx*(pts[i][1]-y1))/n
        if d>best:best=d;bi=i
    if best>eps: return rdp(pts[:bi+1],eps)[:-1]+rdp(pts[bi:],eps)
    return [pts[0],pts[-1]]
def run(p,roi,thr,out,eps=1.0,minarea=30):
    im=Im(p);x0,y0,x1,y1=roi;w=x1-x0;h=y1-y0
    mask=[[1 if im.l(x0+x,y0+y)<thr else 0 for x in range(w)] for y in range(h)]
    loops=contours(mask,w,h);paths=[];bb=[1e9,1e9,-1e9,-1e9]
    for lp in loops:
        if len(lp)<20: continue
        a=abs(sum(lp[i][0]*lp[(i+1)%len(lp)][1]-lp[(i+1)%len(lp)][0]*lp[i][1] for i in range(len(lp)))/2)
        if a<minarea: continue
        k=max(range(len(lp)),key=lambda i:(lp[i][0]-lp[0][0])**2+(lp[i][1]-lp[0][1])**2)
        s=rdp(lp[:k+1],eps)[:-1]+rdp(lp[k:],eps)[:-1]
        for x,y in s: bb=[min(bb[0],x),min(bb[1],y),max(bb[2],x),max(bb[3],y)]
        paths.append("M"+" L".join(f"{x},{y}" for x,y in s)+"Z")
    W=bb[2]-bb[0];H=bb[3]-bb[1]
    # shift to bbox origin
    sh=[]
    for pth in paths:
        import re
        pts=[tuple(map(int,q.split(','))) for q in re.findall(r'(-?\d+,-?\d+)',pth)]
        sh.append("M"+" L".join(f"{x-bb[0]},{y-bb[1]}" for x,y in pts)+"Z")
    open(out,"w").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><path fill="#000" fill-rule="evenodd" d="{" ".join(sh)}"/></svg>\n')
    print(out,"bbox px",bb,"W,H",W,H,"loops",len(paths))
if __name__=="__main__":
    S=sys.argv[1];R=sys.argv[2]
    run(S+"b3854L.bmp",(740,700,1080,1100),70,R+"ipad1_back_apple_logo_traced.svg",1.0,200)
    run(S+"t3855.bmp",(700,40,1350,320),110,R+"ipad1_back_ipad_wordmark_traced.svg",1.0,100)
