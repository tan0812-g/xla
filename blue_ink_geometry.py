"""Find rectangular symbol outlines in blue ballpoint flowcharts.

These proposals are geometric evidence, not a complete diagram recognizer.
They can be used to reject model boxes that miss visible ink.
"""
import cv2
import numpy as np


def blue_ink_mask(image, saturation=8):
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    return cv2.inRange(hsv, np.array([108, saturation, 0], np.uint8),
                       np.array([150, 255, 245], np.uint8))


def _horizontal_spans(mask):
    height, width = mask.shape
    scale = min(height, width)
    lines = cv2.HoughLinesP(mask, 1, np.pi / 180,
                            threshold=max(20, round(scale * .047)),
                            minLineLength=max(30, round(scale * .063)),
                            maxLineGap=max(10, round(scale * .022)))
    if lines is None:
        return []
    segments = []
    for x1, y1, x2, y2 in lines.reshape(-1, 4):
        if abs(x2-x1) < scale*.09 or abs(y2-y1) > max(5, abs(x2-x1)*.12):
            continue
        segments.append((int((y1+y2)/2), int(min(x1,x2)), int(max(x1,x2))))
    rows = []
    for y, x1, x2 in sorted(segments):
        if rows and y-rows[-1][0] <= max(6, round(scale*.013)):
            rows[-1][1].append((x1,x2))
        else:
            rows.append((y,[(x1,x2)]))
    result = []
    for y, intervals in rows:
        spans = []
        for x1,x2 in sorted(intervals):
            if spans and x1 <= spans[-1][1]+max(12,round(scale*.033)):
                spans[-1][1] = max(spans[-1][1],x2)
            else:
                spans.append([x1,x2])
        result.extend((y,x1,x2) for x1,x2 in spans if x2-x1>=scale*.09)
    return result


def _side_coverage(mask, x, top, bottom):
    height,width = mask.shape
    radius=max(4,round(min(height,width)*.008))
    x0=max(0,x-radius);x1=min(width,x+radius+1)
    y0=max(0,top+4);y1=min(height,bottom-4)
    if x0>=x1 or y0>=y1:
        return 0.0
    return float(np.count_nonzero(np.any(mask[y0:y1,x0:x1],axis=1))/(y1-y0))


def _detect_rectangles_in_region(image):
    mask=blue_ink_mask(image)
    spans=_horizontal_spans(mask)
    scale=min(mask.shape)
    proposals=[]
    for i,(top,left1,right1) in enumerate(spans):
        for bottom,left2,right2 in spans[i+1:]:
            gap=bottom-top
            if gap<scale*.06 or gap>scale*.24:
                continue
            overlap=max(0,min(right1,right2)-max(left1,left2))
            width=max(right1,right2)-min(left1,left2)
            if overlap<scale*.055 or overlap/max(1,min(right1-left1,right2-left2))<.85:
                continue
            # A long wire may supply one horizontal segment. A symbol needs
            # vertical ink near both sides, or one strong side for open boxes.
            left=min(left1,left2);right=max(right1,right2)
            sides=(_side_coverage(mask,left,top,bottom),
                   _side_coverage(mask,right,top,bottom))
            if max(sides)<.55 or min(sides)<.16:
                continue
            if width<scale*.12 or width>scale*.6:
                continue
            proposals.append({'bbox':[left,top,width,gap],
                              'confidence':round(sum(sides)/2,3)})
    selected=[]
    for proposal in sorted(proposals,key=lambda p:p['confidence'],reverse=True):
        x,y,w,h=proposal['bbox']
        center=(x+w/2,y+h/2)
        if any(abs(center[0]-(q['bbox'][0]+q['bbox'][2]/2))<min(w,q['bbox'][2])*.5
               and abs(center[1]-(q['bbox'][1]+q['bbox'][3]/2))<min(h,q['bbox'][3])*.5
               for q in selected):
            continue
        selected.append(proposal)
    return sorted(selected,key=lambda p:(p['bbox'][1],p['bbox'][0]))


def detect_blue_rectangles(image):
    """Return blue-ink rectangle proposals in coordinates of the input image."""
    mask=blue_ink_mask(image)
    ys,xs=np.where(mask>0)
    if len(xs)<500:
        return []
    height,width=mask.shape
    margin=max(30,round(min(height,width)*.047))
    x0=max(0,int(np.percentile(xs,1))-margin)
    x1=min(width,int(np.percentile(xs,99))+margin)
    y0=max(0,int(np.percentile(ys,1))-margin)
    y1=min(height,int(np.percentile(ys,99))+margin)
    if x1-x0<100 or y1-y0<100:
        return []
    proposals=_detect_rectangles_in_region(image[y0:y1,x0:x1])
    for proposal in proposals:
        proposal['bbox'][0]+=x0
        proposal['bbox'][1]+=y0
    return proposals


def _template_peaks(mask, shape, widths, heights):
    half=cv2.resize(mask,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA)
    peaks=[]
    for width in widths:
        for height in heights:
            w=max(20,round(width/2));h=max(16,round(height/2))
            if w>=half.shape[1] or h>=half.shape[0]:
                continue
            template=np.zeros((h,w),np.uint8)
            if shape=='oval':
                cv2.ellipse(template,(w//2,h//2),(w//2-3,h//2-3),
                            0,0,360,255,2)
            else:
                points=np.array([[w//2,2],[w-3,h//2],[w//2,h-3],[2,h//2]])
                cv2.polylines(template,[points],True,255,2)
            template=cv2.GaussianBlur(template,(5,5),1.5)
            scores=cv2.matchTemplate(half,template,cv2.TM_CCORR_NORMED)
            for _ in range(3):
                _,score,_,(x,y)=cv2.minMaxLoc(scores)
                if score<(.4 if shape=='oval' else .46):
                    break
                peaks.append((score,2*x+w,2*y+h,2*w,2*h))
                radius=max(12,round(w*.2))
                cv2.rectangle(scores,(x-radius,y-radius),(x+radius,y+radius),0,-1)
    return peaks


def _fit_oval(mask, peak):
    _,cx,cy,w,h=peak
    x0=max(0,round(cx-w*.9));x1=min(mask.shape[1],round(cx+w*.9))
    y0=max(0,round(cy-h*.7));y1=min(mask.shape[0],round(cy+h*.7))
    ys,xs=np.where(mask[y0:y1,x0:x1]>0)
    if len(xs)<60:
        return None
    points=np.stack([xs+x0,ys+y0],axis=1).astype(np.float32)
    (ex,ey),(a,b),angle=cv2.fitEllipse(points)
    if min(a,b)<25 or max(a,b)/min(a,b)<1.4:
        return None
    theta=np.deg2rad(angle)
    dx=points[:,0]-ex;dy=points[:,1]-ey
    u=(dx*np.cos(theta)+dy*np.sin(theta))/(a/2)
    v=(-dx*np.sin(theta)+dy*np.cos(theta))/(b/2)
    inlier=float(np.mean(np.abs(np.hypot(u,v)-1)<.1))
    if inlier<.65:
        return None
    return {'bbox':[round(ex-max(a,b)/2),round(ey-min(a,b)/2),
                    round(max(a,b)),round(min(a,b))],
            'shape':'oval','confidence':round(inlier,3)}


def detect_blue_curves(image):
    """Propose intact oval and diamond symbols from colored ink strokes."""
    mask=blue_ink_mask(image)
    ys,xs=np.where(mask>0)
    if len(xs)<500:
        return []
    height,width=mask.shape
    margin=max(30,round(min(height,width)*.047))
    x0=max(0,int(np.percentile(xs,1))-margin)
    x1=min(width,int(np.percentile(xs,99))+margin)
    y0=max(0,int(np.percentile(ys,1))-margin)
    y1=min(height,int(np.percentile(ys,99))+margin)
    region=mask[y0:y1,x0:x1]
    scale=min(region.shape)
    ovals=[]
    widths=[round(scale*f) for f in (.25,.29,.33,.37,.41)]
    heights=[round(scale*f) for f in (.12,.16,.20,.24)]
    for peak in sorted(_template_peaks(region,'oval',widths,heights),reverse=True):
        proposal=_fit_oval(region,peak)
        if proposal is None:
            continue
        x,y,w,h=proposal['bbox']
        if w>scale*.55 or h>scale*.32:
            continue
        center=(x+w/2,y+h/2)
        if any(abs(center[0]-(q['bbox'][0]+q['bbox'][2]/2))<w*.35
               and abs(center[1]-(q['bbox'][1]+q['bbox'][3]/2))<h*.5
               for q in ovals):
            continue
        ovals.append(proposal)
    diamond_peaks=_template_peaks(region,'diamond',
                                  [round(scale*f) for f in (.20,.24,.28,.32,.36)],
                                  [round(scale*f) for f in (.10,.14,.18,.22)])
    diamonds=[]
    for score,cx,cy,w,h in sorted(diamond_peaks,reverse=True):
        if any(abs(cx-q[0])<scale*.08 and abs(cy-q[1])<scale*.08
               for q in diamonds):
            continue
        # Average nearby matching templates to avoid locking onto one corner.
        nearby=[p for p in diamond_peaks
                if abs(p[1]-cx)<scale*.08 and abs(p[2]-cy)<scale*.08
                and p[0]>=score-.035]
        mx=round(np.mean([p[1] for p in nearby]));my=round(np.mean([p[2] for p in nearby]))
        mw=round(np.mean([p[3] for p in nearby]));mh=round(np.mean([p[4] for p in nearby]))
        diamonds.append((mx,my))
        ovals.append({'bbox':[mx-mw//2,my-mh//2,mw,mh],
                      'shape':'diamond','confidence':round(float(score),3)})
    ovals=[p for p in ovals if p['shape']!='diamond' or not any(
        q['shape']=='oval' and
        abs((p['bbox'][0]+p['bbox'][2]/2)-(q['bbox'][0]+q['bbox'][2]/2))<q['bbox'][2]*.45 and
        abs((p['bbox'][1]+p['bbox'][3]/2)-(q['bbox'][1]+q['bbox'][3]/2))<q['bbox'][3]*.65
        for q in ovals)]
    for proposal in ovals:
        proposal['bbox'][0]+=x0
        proposal['bbox'][1]+=y0
    return sorted(ovals,key=lambda p:(p['bbox'][1],p['bbox'][0]))


def detect_blue_dashed_rectangles(image, rectangles=None, curves=None):
    """Look for partial rectangle borders between an aligned box and diamond."""
    if rectangles is None:
        rectangles=detect_blue_rectangles(image)
    if curves is None:
        curves=detect_blue_curves(image)
    mask=blue_ink_mask(image)
    proposals=[]
    for upper in rectangles:
        ux,uy,uw,uh=upper['bbox']
        for lower in curves:
            if lower['shape']!='diamond':
                continue
            dx,dy,dw,dh=lower['bbox']
            gap=dy-(uy+uh)
            if gap<uw*.6 or gap>uw*2.5:
                continue
            if abs((ux+uw/2)-(dx+dw/2))>uw*.35:
                continue
            x0=max(0,ux-round(uw*.12));x1=min(mask.shape[1],ux+uw+round(uw*.12))
            y0=uy+uh+round(uw*.2);y1=dy-round(uw*.15)
            if y1-y0<uw*.3:
                continue
            peaks=[]
            for y in range(y0,y1):
                band=mask[max(0,y-4):min(mask.shape[0],y+5),x0:x1]
                count=int(np.count_nonzero(band))
                if count<uw*.32:
                    continue
                _,xx=np.where(band>0)
                if xx.max()-xx.min()<uw*.65:
                    continue
                peaks.append((count,y,x0+int(xx.min()),x0+int(xx.max())))
            # Keep strong, separated horizontal border bands.
            selected=[]
            for row in sorted(peaks,reverse=True):
                if all(abs(row[1]-other[1])>uw*.15 for other in selected):
                    selected.append(row)
            for a in selected:
                for b in selected:
                    if b[1]-a[1]<uw*.25 or b[1]-a[1]>uw*.9:
                        continue
                    left=max(a[2],b[2]);right=min(a[3],b[3])
                    if right-left<uw*.55:
                        continue
                    left=min(a[2],b[2]);right=max(a[3],b[3])
                    sides=(_side_coverage(mask,left,a[1],b[1]),
                           _side_coverage(mask,right,a[1],b[1]))
                    if max(sides)<.45 or min(sides)<.15:
                        continue
                    proposals.append({'bbox':[left,a[1],right-left,b[1]-a[1]],
                                      'shape':'rectangle',
                                      'confidence':round(sum(sides)/2,3),
                                      'partial_outline':True})
    return sorted(proposals,key=lambda p:p['confidence'],reverse=True)[:3]


def detect_blue_symbols(image):
    rectangles=detect_blue_rectangles(image)
    curves=detect_blue_curves(image)
    return sorted([*({'shape':'rectangle',**r} for r in rectangles),*curves,
                   *detect_blue_dashed_rectangles(image,rectangles,curves)],
                  key=lambda p:(p['bbox'][1],p['bbox'][0]))


def _line_coverage(distance, x1, y1, x2, y2):
    count=max(2,round(max(abs(x2-x1),abs(y2-y1))))
    xs=np.rint(np.linspace(x1,x2,count)).astype(int)
    ys=np.rint(np.linspace(y1,y2,count)).astype(int)
    return float(np.mean(distance[ys,xs]<=3))


def _two_elbow_coverage(distance, upper, lower):
    ux,uy,uw,uh=upper['bbox'];lx,ly,lw,lh=lower['bbox']
    if ly<=uy+uh+10 or abs((lx+lw/2)-(ux+uw/2))<uw*.5:
        return 0.0
    top=uy+uh;bottom=ly
    if bottom-top>min(distance.shape)*.2:
        return 0.0
    best=0.0
    for first_x in range(max(ux+5,round(ux+uw/2-uw*.2)),
                         min(ux+uw-5,round(ux+uw/2+uw*.2))+1,10):
        for second_x in range(max(lx+5,round(lx+lw/2-lw*.25)),
                              min(lx+lw-5,round(lx+lw/2+lw*.25))+1,10):
            if abs(first_x-second_x)<min(uw,lw)*.4:
                continue
            for row in range(top+8,bottom-8,4):
                score=min(_line_coverage(distance,first_x,top,first_x,row),
                          _line_coverage(distance,first_x,row,second_x,row),
                          _line_coverage(distance,second_x,row,second_x,bottom))
                best=max(best,score)
    return best


def recognize_blue_graph(image):
    """Build a directed graph from blue symbol proposals and visible wires."""
    import networkx as nx
    from open_strokes import trace_open_stroke_edges

    proposals=detect_blue_symbols(image)
    nodes=[]
    for index,p in enumerate(proposals):
        x,y,w,h=p['bbox']
        nodes.append({'id':index,'shape':p['shape'],'bbox':p['bbox'],
                      'center':[x+w//2,y+h//2],
                      'confidence':p['confidence']})
    if len(nodes)<2 or len(nodes)>20:
        return {'nodes':nodes,'edges':[],
                'node_count':len(nodes),'edge_count':0,
                'warnings':['Số ký hiệu quá ít hoặc quá nhiều để truy dây đáng tin cậy.']}
    mask=blue_ink_mask(image)
    traced=trace_open_stroke_edges(nodes,mask,nx.complete_graph(len(nodes)))
    distance=cv2.distanceTransform(255-mask,cv2.DIST_L2,3)
    for upper in nodes:
        if upper['shape']!='rectangle':
            continue
        for lower in nodes:
            if lower['shape']!='oval' or traced.has_edge(upper['id'],lower['id']):
                continue
            if _two_elbow_coverage(distance,upper,lower)>.62:
                traced.add_edge(upper['id'],lower['id'])
    edges=[]
    for a,b in sorted(traced.edges()):
        first,second=nodes[a],nodes[b]
        if first['center'][1]>second['center'][1]:
            first,second=second,first
        edges.append({'from':first['id'],'to':second['id'],'label':''})
    return {'nodes':nodes,'edges':edges,'node_count':len(nodes),
            'edge_count':len(edges),
            'warnings':['Kiểm tra ảnh đánh dấu: hướng mũi tên được suy từ vị trí trên xuống.']}
