"""Viền kín và liên thông đường nối; hỗ trợ sơ đồ từ trên xuống."""
import cv2
import networkx as nx
import numpy as np


def detect_nodes(binary, min_area_fraction=0.003, include_filled=False):
    contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    nodes = []
    if hierarchy is None:
        return nodes
    for i, contour in enumerate(contours):
        # Contour lỗ bên trong ký hiệu không chứa nhánh mũi tên bên ngoài.
        depth, parent = 0, int(hierarchy[0][i][3])
        while parent >= 0:
            depth += 1
            parent = int(hierarchy[0][parent][3])
        area = cv2.contourArea(contour)
        filled_component = include_filled and depth == 0 and area >= binary.size * min_area_fraction
        if (depth != 1 and not filled_component) or area < binary.size * min_area_fraction:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        fill = area / (w * h)
        if filled_component and not 0.35 <= fill <= 0.98:
            continue
        polygon = cv2.approxPolyDP(contour, 0.02 * cv2.arcLength(contour, True), True)
        if len(polygon) == 4:
            points = polygon[:,0,:].astype(float)
            sides = np.roll(points,-1,axis=0)-points
            lengths = np.linalg.norm(sides,axis=1)
            # Góc trong gần 90 độ vẫn giữ nguyên khi hình chữ nhật bị xoay.
            cosines = np.abs(np.sum(sides*np.roll(sides,-1,axis=0),axis=1) /
                             np.maximum(lengths*np.roll(lengths,-1),1))
            angles = np.degrees(np.arctan2(sides[:,1],sides[:,0])) % 90
            axis_deviation = np.median(np.minimum(angles,90-angles))
            shape = 'rectangle' if max(cosines)<0.25 and axis_deviation<25 else 'diamond'
        elif len(polygon) >= 7 and (0.5 < fill < 0.95):
            shape = 'oval'
        else:
            shape = 'unknown'
        nodes.append(dict(id=0, shape=shape, bbox=[x,y,w,h], center=[x+w//2,y+h//2], area=float(area)))
    nodes.sort(key=lambda n:(n['center'][1],n['center'][0]))
    for i,n in enumerate(nodes):
        n['id']=i
    return nodes


def detect_er_nodes(binary):
    """Detect ER symbol outlines; keep small attribute bubbles and nested outlines once."""
    nodes = detect_nodes(binary, min_area_fraction=0.0007)
    # Hand-drawn ER entity boxes often have doubled borders, creating two
    # nested contours with nearly identical centers. Retain the outer box.
    kept = []
    for node in sorted(nodes, key=lambda n: n['area'], reverse=True):
        x, y, w, h = node['bbox']
        cx, cy = node['center']
        duplicate = False
        for other in kept:
            ox, oy, ow, oh = other['bbox']
            ocx, ocy = other['center']
            overlap = max(0, min(x+w, ox+ow)-max(x, ox)) * max(0, min(y+h, oy+oh)-max(y, oy))
            smaller = min(w*h, ow*oh)
            if (smaller and overlap/smaller > .68 and
                    max(node['area'],other['area'])/max(1,min(node['area'],other['area'])) <= 3 and
                    np.hypot(cx-ocx, cy-ocy) < .35*max(w,h,ow,oh)):
                duplicate = True
                break
        if not duplicate:
            kept.append(node)
    # A connected wire can enclose several real ER symbols and be mistaken
    # for one giant node. Keep the smaller enclosed symbols instead.
    distinct=[]
    for node in kept:
        x,y,w,h=node['bbox']
        if node['shape']=='unknown' and w>binary.shape[1]*.25:
            enclosed=0
            for other in kept:
                if other is node or other['area']>=node['area']*.7:
                    continue
                ox,oy,ow,oh=other['bbox']
                intersection=max(0,min(x+w,ox+ow)-max(x,ox))*max(0,min(y+h,oy+oh)-max(y,oy))
                if intersection/max(1,ow*oh)>.3:
                    enclosed+=1
            if enclosed>=2:
                continue
        distinct.append(node)
    kept=distinct
    for node in kept:
        if node['shape'] not in ('oval','unknown'):
            continue
        _,_,w,h=node['bbox']
        fill=node['area']/max(1,w*h)
        aspect=w/max(1,h)
        # Large hand-drawn diamonds have four corners but their irregular
        # strokes often make approxPolyDP report more than four vertices.
        if (.46<=fill<=.58 and .75<=aspect<=1.25 and
                min(w,h)>=binary.shape[0]*.1):
            node['shape']='diamond'
        elif (.80<=fill<=.90 and 1.2<=aspect<=2.2 and
              w>=binary.shape[1]*.08 and h>=binary.shape[0]*.1):
            node['shape']='rectangle'
        elif node['shape']=='oval' and w>=binary.shape[1]*.06 and h>=binary.shape[0]*.09:
            x,y,_,_=node['bbox']
            patch=binary[y:y+h,x:x+w]
            lines=cv2.HoughLinesP(patch,1,np.pi/180,threshold=15,
                                  minLineLength=max(15,round(min(w,h)*.3)),maxLineGap=5)
            if lines is not None:
                top=bottom=left=right=0.0
                for x1,y1,x2,y2 in lines.reshape(-1,4):
                    if abs(y2-y1)<=max(3,h*.1):
                        extent=abs(x2-x1)/w
                        position=(y1+y2)/(2*h)
                        if position<.15: top=max(top,extent)
                        if position>.82: bottom=max(bottom,extent)
                    if abs(x2-x1)<=max(3,w*.1):
                        extent=abs(y2-y1)/h
                        position=(x1+x2)/(2*w)
                        if position<.25: left=max(left,extent)
                        if position>.8: right=max(right,extent)
                if ((left>.6 and right>.6) or
                    (top>.65 and bottom>.35 and max(left,right)>.3)):
                    node['shape']='rectangle'
    kept.sort(key=lambda n:(n['center'][1],n['center'][0]))
    for i, node in enumerate(kept):
        node['id'] = i
    return kept


def detect_palette_diagram(image):
    """Proposal path for diagrams with green-filled nodes and red connectors."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    node_mask = cv2.inRange(hsv, np.array([25,65,45],np.uint8), np.array([100,255,255],np.uint8))
    edge_mask = cv2.bitwise_or(
        cv2.inRange(hsv,np.array([0,65,35],np.uint8),np.array([12,255,255],np.uint8)),
        cv2.inRange(hsv,np.array([168,65,35],np.uint8),np.array([179,255,255],np.uint8)))
    node_fraction=float(np.count_nonzero(node_mask))/node_mask.size
    edge_fraction=float(np.count_nonzero(edge_mask))/edge_mask.size
    if node_fraction < .01 or edge_fraction < .0005:
        return None
    count, labels, stats, _ = cv2.connectedComponentsWithStats(node_mask,8)
    nodes=[]
    for label in range(1,count):
        x,y,w,h,area=map(int,stats[label])
        if area<image.shape[0]*image.shape[1]*.002 or min(w,h)<12:
            continue
        contour_image=np.uint8(labels[y:y+h,x:x+w]==label)*255
        contour_image=cv2.morphologyEx(contour_image,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))
        contours,_=cv2.findContours(contour_image,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        if not contours: continue
        contour=max(contours,key=cv2.contourArea)
        bx,by,bw,bh=cv2.boundingRect(contour)
        perimeter=cv2.arcLength(contour,True)
        polygon=cv2.approxPolyDP(contour,.025*perimeter,True)
        if len(polygon)==4:
            shape='diamond' if .78 < bw/max(1,bh) < 1.28 else 'rectangle'
        elif len(polygon)>=6:
            shape='oval'
        else:
            shape='unknown'
        nodes.append(dict(id=0,shape=shape,bbox=[x+bx,y+by,bw,bh],
                          center=[x+bx+bw//2,y+by+bh//2],area=float(cv2.contourArea(contour))))
    nodes.sort(key=lambda n:(n['center'][1],n['center'][0]))
    for i,node in enumerate(nodes): node['id']=i
    edge_mask=cv2.morphologyEx(edge_mask,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(3,3)))
    return nodes,edge_mask


def detect_blue_filled_rectangles(image):
    """Find filled blue process boxes when thin blue wires share their color."""
    hsv=cv2.cvtColor(image,cv2.COLOR_BGR2HSV)
    mask=cv2.inRange(hsv,np.array([90,65,45],np.uint8),
                     np.array([135,255,255],np.uint8))
    if np.count_nonzero(mask)<mask.size*.025:
        return []
    opened=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((5,5),np.uint8))
    count,_,stats,_=cv2.connectedComponentsWithStats(opened,8)
    nodes=[]
    for x,y,w,h,area in stats[1:]:
        aspect=w/max(1,h)
        if (area<mask.size*.005 or
                (w<image.shape[1]*.08 and h<image.shape[0]*.08) or
                not (1.8<aspect<6 or 1.8<1/aspect<6) or
                area/max(1,w*h)<.5):
            continue
        nodes.append(dict(id=0,shape='rectangle',bbox=[int(x),int(y),int(w),int(h)],
                          center=[int(x+w//2),int(y+h//2)],area=float(area),
                          source='blue_filled_box'))
    if not 3<=len(nodes)<=12:
        return []
    nodes.sort(key=lambda n:(n['center'][1],n['center'][0]))
    for i,node in enumerate(nodes):node['id']=i
    return nodes


def detect_uml_nodes(binary, gray=None):
    """Ký hiệu UML nhỏ trên trang tài liệu; lọc khung lớn bằng kích thước."""
    height,width=binary.shape
    nodes=[node for node in detect_nodes(binary,min_area_fraction=.0008)
           if node['bbox'][2]<width*.6 and node['bbox'][3]<height*.3]
    contours,hierarchy=cv2.findContours(binary,cv2.RETR_TREE,cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None:
        return nodes
    for i,contour in enumerate(contours):
        area=cv2.contourArea(contour)
        perimeter=cv2.arcLength(contour,True)
        x,y,w,h=cv2.boundingRect(contour)
        if not (binary.size*.00005<=area<=binary.size*.001 and .85<w/h<1.15):
            continue
        if perimeter==0 or 4*np.pi*area/perimeter**2<.85 or y<height*.07:
            continue
        cx,cy=x+w//2,y+h//2
        if any(nx<=cx<=nx+nw and ny<=cy<=ny+nh for nx,ny,nw,nh in (n['bbox'] for n in nodes)):
            continue
        child=int(hierarchy[0][i][2])
        parent=int(hierarchy[0][i][3])
        shape=None
        if child>=0:
            inner=contours[child]
            ix,iy,iw,ih=cv2.boundingRect(inner)
            ratio=cv2.contourArea(inner)/area
            if .25<ratio<.7 and abs(ix+iw/2-cx)<3 and abs(iy+ih/2-cy)<3:
                shape='end'
        elif parent<0:
            radius=max(w,h)/2
            # Vòng ngoài của end có thể dính vào mũi tên, khiến contour
            # không còn quan hệ cha-con sau khi nắn ảnh chụp.
            ring_hits=0
            for angle in np.linspace(0,2*np.pi,36,endpoint=False):
                px=round(cx+radius*1.5*np.cos(angle))
                py=round(cy+radius*1.5*np.sin(angle))
                if 0<=px<width and 0<=py<height and binary[py,px]:
                    ring_hits+=1
            shape='end' if ring_hits>=18 else 'start'
            if shape=='start' and gray is not None:
                def ring_mean(scale):
                    samples=[]
                    for angle in np.linspace(0,2*np.pi,48,endpoint=False):
                        px=round(cx+radius*scale*np.cos(angle))
                        py=round(cy+radius*scale*np.sin(angle))
                        if 0<=px<width and 0<=py<height:
                            samples.append(int(gray[py,px]))
                    return float(np.mean(samples)) if samples else 255.0
                outer=ring_mean(2.2)
                if outer-min(ring_mean(scale) for scale in (1.4,1.5,1.6,1.7))>20:
                    shape='end'
        if shape:
            nodes.append(dict(id=0,shape=shape,bbox=[x,y,w,h],center=[cx,cy],area=float(area)))
    # A filled initial dot may share its outer contour with the connector.
    # Opening removes thin wires; retain only round blobs outside known nodes.
    if not any(node['shape']=='start' for node in nodes):
        first_symbol_top=min((node['bbox'][1] for node in nodes),default=height*.35)
        kernel=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9))
        blobs=cv2.morphologyEx(binary,cv2.MORPH_OPEN,kernel)
        count,components,stats,_=cv2.connectedComponentsWithStats(blobs,8)
        for label in range(1,count):
            x,y,w,h,pixels=map(int,stats[label])
            if (y<height*.07 or y>=first_symbol_top or pixels<25 or max(w,h)>width*.04 or
                    not .75<w/max(1,h)<1.25 or pixels/(w*h)<.55):
                continue
            cx,cy=x+w//2,y+h//2
            if any(nx<=cx<=nx+nw and ny<=cy<=ny+nh for nx,ny,nw,nh in (n['bbox'] for n in nodes)):
                continue
            patch=np.uint8(components[y:y+h,x:x+w]==label)*255
            outlines,_=cv2.findContours(patch,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
            if not outlines:
                continue
            outline=max(outlines,key=cv2.contourArea)
            perimeter=cv2.arcLength(outline,True)
            if not perimeter or 4*np.pi*cv2.contourArea(outline)/perimeter**2<.7:
                continue
            nodes.append(dict(id=0,shape='start',bbox=[x,y,w,h],center=[cx,cy],area=float(pixels)))
    # Colored overlays and handwritten double borders may create several
    # contours for one symbol. Keep the largest region before filtering loops.
    distinct=[]
    for node in sorted(nodes,key=lambda item:item['area'],reverse=True):
        x,y,w,h=node['bbox']
        duplicate=False
        if node['shape'] not in ('start','end'):
            for other in distinct:
                if other['shape'] in ('start','end'):
                    continue
                ox,oy,ow,oh=other['bbox']
                overlap=max(0,min(x+w,ox+ow)-max(x,ox))*max(0,min(y+h,oy+oh)-max(y,oy))
                if (overlap/max(1,min(w*h,ow*oh))>.6 and
                        max(w,ow)/max(1,min(w,ow))<=1.6 and
                        max(h,oh)/max(1,min(h,oh))<=1.6 and
                        np.hypot(node['center'][0]-other['center'][0],
                                 node['center'][1]-other['center'][1])<.35*max(w,h,ow,oh)):
                    duplicate=True
                    break
        if not duplicate:
            distinct.append(node)
    nodes=distinct
    # A wire loop can enclose a large white region that resembles an oval.
    # It usually overlaps two actual symbols at the wire's endpoints.
    filtered=[]
    for node in nodes:
        x,y,w,h=node['bbox']
        overlaps=0
        for other in nodes:
            if other is node or node['area'] <= other['area']*1.5:
                continue
            ox,oy,ow,oh=other['bbox']
            intersection=max(0,min(x+w,ox+ow)-max(x,ox))*max(0,min(y+h,oy+oh)-max(y,oy))
            if intersection/max(1,min(w*h,ow*oh))>.12:
                overlaps+=1
        if overlaps<2:
            filtered.append(node)
    nodes=filtered
    for node in nodes:
        _,_,w,h=node['bbox']
        fill=node['area']/max(1,w*h)
        aspect=w/max(1,h)
        if node['shape']=='diamond' and aspect>=2.5:
            node['shape']='parallelogram' if fill<.78 else 'rectangle'
            continue
        if node['shape'] not in ('oval','unknown'):
            continue
        if (node['shape']=='oval' and 2.0<=aspect<=3.0 and .55<=fill<=.68 and
                _has_slanted_parallelogram_outline(binary, node['bbox'])):
            node['shape']='parallelogram'
            continue
        # Anti-aliased shadows turn four-corner outlines into many-vertex
        # contours. Their enclosed area still separates box and diamond.
        # A thin connector touching a diamond vertex trims the enclosed
        # contour slightly; the screenshot variant of anhw4 has fill .435.
        if .42<=fill<=.62 and .8<=aspect<=1.9:
            node['shape']='diamond'
        elif .76<=fill<=.86 and 1.2<=aspect<=2.2:
            node['shape']='rectangle'
        elif .64<=fill<.72 and 1.2<=aspect<=2.2:
            node['shape']='parallelogram'
        elif node['shape']=='unknown' and .76<=fill<=.85 and 2.2<aspect<=3.2:
            node['shape']='rectangle'
        elif node['shape']=='unknown' and .82<=fill<=.94 and aspect>=2.5:
            node['shape']='oval'
        elif node['shape']=='unknown' and _has_curved_output_outline(binary,node):
            node['shape']='oval'
    # The image may crop the bottom stroke of boxes that touch its border.
    # Close the border only in a temporary copy used for node proposals.
    if np.count_nonzero(binary[-1])>=4:
        closed=binary.copy()
        cv2.line(closed,(0,height-1),(width-1,height-1),255,2)
        for candidate in detect_nodes(closed,min_area_fraction=.0008):
            x,y,w,h=candidate['bbox']
            if not (y>=height*.92 and y+h>=height-1 and
                    width*.07<=w<width*.6 and height*.03<=h<=height*.12 and
                    w/max(1,h)>=1.5):
                continue
            cx,cy=candidate['center']
            if any(nx<=cx<=nx+nw and ny<=cy<=ny+nh for nx,ny,nw,nh in (n['bbox'] for n in nodes)):
                continue
            candidate['shape']='rectangle'
            nodes.append(candidate)
    nodes.sort(key=lambda n:(n['center'][1],n['center'][0]))
    for i,node in enumerate(nodes):
        node['id']=i
    return nodes


def _has_slanted_parallelogram_outline(binary, bbox):
    """Require two long parallel rims and both straight slanted sides."""
    x,y,w,h=bbox
    crop=binary[y:y+h,x:x+w]
    lines=cv2.HoughLinesP(crop,1,np.pi/180,threshold=max(12,w//10),
                           minLineLength=max(18,w//6),maxLineGap=7)
    if lines is None:
        return False
    top=bottom=left=right=False
    for x1,y1,x2,y2 in lines.reshape(-1,4):
        dx,dy=int(x2)-int(x1),int(y2)-int(y1)
        if abs(dx)>=w*.55 and abs(dy)<=h*.2:
            if max(y1,y2)<h*.32: top=True
            if min(y1,y2)>h*.68: bottom=True
        if abs(dy)>=h*.55 and .18<=abs(dx)/max(1,abs(dy))<=.85:
            if max(x1,x2)<w*.3: left=True
            if min(x1,x2)>w*.7: right=True
    return top and bottom and left and right


def _has_curved_output_outline(binary, node):
    """Accept a broad, closed hand sketch with a straight top and curved base."""
    x,y,w,h=node['bbox']
    fill=node['area']/max(1,w*h)
    if not (2.4<=w/max(1,h)<=3.2 and .43<=fill<=.62 and h>=25):
        return False
    crop=binary[y:y+h,x:x+w]
    contours,_=cv2.findContours(crop,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
    matches=[contour for contour in contours
             if abs(cv2.contourArea(contour)-node['area'])<node['area']*.15]
    if not matches:
        return False
    contour=min(matches,key=lambda item:abs(cv2.contourArea(item)-node['area']))
    hull_area=cv2.contourArea(cv2.convexHull(contour))
    if not (.63<=hull_area/(w*h)<=.8 and
            .65<=node['area']/max(1,hull_area)<=.8):
        return False
    lines=cv2.HoughLinesP(crop,1,np.pi/180,threshold=max(10,w//9),
                           minLineLength=max(18,w//5),maxLineGap=5)
    if lines is None:
        return False
    top=bottom=0
    for x1,y1,x2,y2 in lines.reshape(-1,4):
        if abs(int(y2)-int(y1))>h*.15:
            continue
        length=abs(int(x2)-int(x1))
        if max(y1,y2)<h*.25: top=max(top,length)
        if min(y1,y2)>h*.75: bottom=max(bottom,length)
    return top>=w*.65 and bottom<w*.5


def refine_handdrawn_uml_shapes(binary, nodes):
    """Use straight rim and side evidence when an irregular contour changes type."""
    for node in nodes:
        if node['shape'] not in ('oval','rectangle','parallelogram','diamond','unknown'):
            continue
        x,y,w,h=node['bbox']
        if min(w,h)<20:
            continue
        crop=binary[y:y+h,x:x+w]
        lines=cv2.HoughLinesP(crop,1,np.pi/180,threshold=max(8,round(w*.08)),
                               minLineLength=max(10,round(min(w,h)*.3)),maxLineGap=5)
        if lines is None:
            continue
        top=bottom=left=right=left_slant=right_slant=0.0
        side_slopes={'left':(0.0,None),'right':(0.0,None)}
        for x1,y1,x2,y2 in lines.reshape(-1,4):
            dx,dy=float(x2-x1),float(y2-y1)
            mid_x=(x1+x2)/(2*w)
            mid_y=(y1+y2)/(2*h)
            if abs(dx)>=w*.35 and abs(dy/dx)<.35:
                if mid_y<.35: top=max(top,abs(dx)/w)
                if mid_y>.65: bottom=max(bottom,abs(dx)/w)
            if abs(dy)>=h*.3:
                side='left' if mid_x<.35 else 'right' if mid_x>.65 else None
                if side:
                    amount=abs(dy)/h
                    if (mid_x<.2 or mid_x>.8) and amount>side_slopes[side][0]:
                        side_slopes[side]=(amount,dx/dy)
                    if abs(dx/dy)<=.22:
                        if side=='left':left=max(left,amount)
                        else:right=max(right,amount)
                    else:
                        if side=='left':left_slant=max(left_slant,amount)
                        else:right_slant=max(right_slant,amount)
        aspect=w/h
        left_side=side_slopes['left'][1]
        right_side=side_slopes['right'][1]
        parallel_sides=(left_side is not None and right_side is not None and
                        abs(left_side-right_side)<.22)
        if (aspect>1.4 and top>=.75 and bottom>=.45 and
                ((left>=.45 and right>=.25 and max(left_slant,right_slant)<.55) or
                 parallel_sides)):
            node['shape']='rectangle'
        elif (aspect>1.4 and top>=.7 and bottom>=.65 and
              max(left_slant,right_slant)>=.55):
            node['shape']='parallelogram'
        elif (node['shape'] in ('unknown','parallelogram') and aspect>1.4 and
              max(left_slant,right_slant)<.65 and
              not (top>=.75 and bottom>=.75)):
            node['shape']='oval'
    return nodes


def bridge_short_io_to_end(nodes, binary, graph):
    """Keep a short visible wire from an output box into a terminal oval."""
    height,width=binary.shape
    for upper in nodes:
        if upper['shape']!='parallelogram':
            continue
        ux,uy,uw,uh=upper['bbox']
        for lower in nodes:
            if lower['shape']!='oval' or graph.has_edge(upper['id'],lower['id']):
                continue
            lx,ly,lw,lh=lower['bbox']
            gap=ly-(uy+uh)
            if not (2<=gap<=min(25,height*.04) and
                    lx-uw*.1<=upper['center'][0]<=lx+lw+uw*.1):
                continue
            x=upper['center'][0]
            left=max(0,round(x-max(6,uw*.1)))
            right=min(width,round(x+max(6,uw*.1)))
            strip=binary[uy+uh:ly,left:right]
            if strip.size and float(np.mean(np.any(strip>0,axis=1)))>=.8:
                graph.add_edge(upper['id'],lower['id'],detection='short_io_to_end')
    return graph


def merge_predefined_process_symbols(nodes):
    """Merge the three contour cells of a double-sided process box."""
    rectangles=[node for node in nodes if node['shape']=='rectangle']
    used=set()
    merged=[]
    for middle in rectangles:
        mx,my,mw,mh=middle['bbox']
        if mw<40 or middle['id'] in used:
            continue
        def side(node,left):
            x,y,w,h=node['bbox']
            if node is middle or node['id'] in used:
                return False
            if not (6<=w<=min(25,mw*.25) and abs(y-my)<=4 and abs(h-mh)<=4):
                return False
            return abs(x+w-mx)<=3 if left else abs(x-(mx+mw))<=3
        left=next((node for node in rectangles if side(node,True)),None)
        right=next((node for node in rectangles if side(node,False)),None)
        if left is None or right is None:
            continue
        x=left['bbox'][0]
        end=right['bbox'][0]+right['bbox'][2]
        merged.append(dict(middle,bbox=[x,my,end-x,mh],
                           center=[(x+end)//2,my+mh//2],
                           area=float((end-x)*mh),source='predefined_process'))
        used.update((left['id'],middle['id'],right['id']))
    if not merged:
        return nodes
    result=[node for node in nodes if node['id'] not in used]+merged
    result.sort(key=lambda node:(node['center'][1],node['center'][0]))
    for index,node in enumerate(result):
        node['id']=index
    return result


def reclassify_wide_rectangles(binary, nodes):
    """Use long straight top/bottom strokes to distinguish flat boxes from ovals."""
    for node in nodes:
        if node['shape'] != 'oval':
            continue
        x, y, width, height = node['bbox']
        if height <= 0 or width/height < 3.8:
            continue
        patch = binary[y:y+height, x:x+width] > 0
        band = max(1, height//4)

        def longest_run(rows):
            best = 0
            for row in rows:
                padded = np.pad(row.astype(np.int8), (1, 1))
                changes = np.diff(padded)
                starts = np.flatnonzero(changes == 1)
                ends = np.flatnonzero(changes == -1)
                if len(starts):
                    best = max(best, int(np.max(ends-starts)))
            return best/max(1, width)

        top = longest_run(patch[:band])
        bottom = longest_run(patch[-band:])
        if max(top, bottom) >= .6 and top+bottom >= 1.0:
            node['shape'] = 'rectangle'
    return nodes


def remove_uml_frames(binary):
    """Gỡ đường khung/làn kéo dài gần suốt trang khỏi ảnh dựng cạnh."""
    height,width=binary.shape
    vertical=cv2.morphologyEx(binary,cv2.MORPH_OPEN,
                              cv2.getStructuringElement(cv2.MORPH_RECT,(1,max(1,round(height*.6)))))
    horizontal=cv2.morphologyEx(binary,cv2.MORPH_OPEN,
                                cv2.getStructuringElement(cv2.MORPH_RECT,(max(1,round(width*.6)),1)))
    return cv2.subtract(binary,cv2.bitwise_or(vertical,horizontal))


def bridge_uml_crossings(binary):
    """Nối khe nhỏ còn lại trên dây ngang sau khi gỡ đường chia làn."""
    return cv2.morphologyEx(binary,cv2.MORPH_CLOSE,
                            cv2.getStructuringElement(cv2.MORPH_RECT,(5,1)))


def build_graph(nodes, binary, margin_fraction=0.012, reach_fraction=0.06, min_component_fraction=0.04):
    graph = nx.Graph()
    graph.add_nodes_from((n['id'],dict(shape=n['shape'],center=n['center'])) for n in nodes)
    remaining = binary.copy()
    margin = max(4, round(min(binary.shape)*margin_fraction))
    for n in nodes:
        x,y,w,h=n['bbox']
        cv2.rectangle(remaining,(max(0,x-margin),max(0,y-margin)),(x+w+margin,y+h+margin),0,-1)
    count,labels,stats,_ = cv2.connectedComponentsWithStats(remaining,8)
    reach = max(12, round(min(binary.shape)*reach_fraction))
    for label in range(1,count):
        if stats[label,cv2.CC_STAT_AREA] < min(binary.shape)*min_component_fraction:
            continue
        ys,xs=np.where(labels==label)
        touched=[]
        for n in nodes:
            x,y,w,h=n['bbox']
            dx=np.maximum(np.maximum(x-xs,xs-(x+w)),0)
            dy=np.maximum(np.maximum(y-ys,ys-(y+h)),0)
            if np.min(dx*dx+dy*dy) <= reach*reach:
                touched.append(n)
        if len(touched)==2:
            graph.add_edge(touched[0]['id'],touched[1]['id'])
        elif len(touched)>2:
            # A connected stroke touching several nodes is represented by a
            # minimum spanning tree over the touched node centers.
            candidates=sorted((np.hypot(a['center'][0]-b['center'][0],a['center'][1]-b['center'][1]),
                               a['id'],b['id']) for i,a in enumerate(touched) for b in touched[i+1:])
            parent={n['id']:n['id'] for n in touched}
            def root(node):
                while parent[node]!=node:
                    parent[node]=parent[parent[node]];node=parent[node]
                return node
            for _,a,b in candidates:
                ra,rb=root(a),root(b)
                if ra!=rb:
                    graph.add_edge(a,b);parent[ra]=rb
    return graph


def detect_edge_instances(nodes, binary):
    """Count separate strokes between oval vertices, including self-loops."""
    remaining=binary.copy()
    margin=max(4,round(min(binary.shape)*.012))
    for node in nodes:
        x,y,w,h=node['bbox']
        cv2.rectangle(remaining,(max(0,x-margin),max(0,y-margin)),
                      (x+w+margin,y+h+margin),0,-1)
    count,labels,stats,_=cv2.connectedComponentsWithStats(remaining,8)
    reach=max(12,round(min(binary.shape)*.06))
    instances=[]
    for label in range(1,count):
        x,y,w,h,area=map(int,stats[label])
        # Short horizontal wires shrink much faster in pixel area than tall
        # parallel wires. Keep their components at small export resolutions.
        if area<max(8,round(min(binary.shape)*.1)):
            continue
        ys,xs=np.where(labels==label)
        touched=[]
        for node in nodes:
            bx,by,bw,bh=node['bbox']
            dx=np.maximum(np.maximum(bx-xs,xs-(bx+bw)),0)
            dy=np.maximum(np.maximum(by-ys,ys-(by+bh)),0)
            if np.min(dx*dx+dy*dy)<=reach*reach:
                touched.append(node['id'])
        if len(touched)==2:
            instances.append(dict(source=min(touched),target=max(touched),kind='connector',bbox=[x,y,w,h]))
        elif len(touched)==1 and w>=8 and h>=8:
            instances.append(dict(source=touched[0],target=touched[0],kind='self_loop',bbox=[x,y,w,h]))
    return instances
