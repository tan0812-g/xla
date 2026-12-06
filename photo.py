"""Nắn trang giấy và cân bằng ánh sáng cho ảnh chụp tài liệu."""
import cv2
import numpy as np


def orient_and_crop(image, rotation_degrees=0, crop=None):
    """Rotate clockwise, then crop in the rotated image's pixel coordinates."""
    if rotation_degrees not in (0, 90, 180, 270):
        raise ValueError('Góc xoay phải là 0, 90, 180 hoặc 270 độ theo chiều kim đồng hồ.')
    rotations = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180,
                 270: cv2.ROTATE_90_COUNTERCLOCKWISE}
    result = cv2.rotate(image, rotations[rotation_degrees]) if rotation_degrees else image.copy()
    if crop is not None:
        if len(crop) != 4 or not all(isinstance(value, int) for value in crop):
            raise ValueError('Vùng cắt phải gồm bốn số nguyên x,y,rộng,cao.')
        x, y, width, height = crop
        rows, columns = result.shape[:2]
        if x < 0 or y < 0 or width <= 0 or height <= 0 or x + width > columns or y + height > rows:
            raise ValueError(f'Vùng cắt nằm ngoài ảnh sau xoay ({columns}x{rows}) hoặc có kích thước không hợp lệ.')
        result = result[y:y+height, x:x+width].copy()
    return result


def transform_point_for_crop(point, source_size, rotation_degrees=0, crop=None):
    """Map a source-image point into the rotated and cropped image."""
    x, y = point
    width, height = source_size
    if rotation_degrees == 90:
        x, y = height - 1 - y, x
    elif rotation_degrees == 180:
        x, y = width - 1 - x, height - 1 - y
    elif rotation_degrees == 270:
        x, y = y, width - 1 - x
    elif rotation_degrees != 0:
        raise ValueError('Góc xoay phải là 0, 90, 180 hoặc 270 độ theo chiều kim đồng hồ.')
    if crop is not None:
        x -= crop[0]
        y -= crop[1]
    return [x, y]


def find_faint_blue_top_oval(page):
    """Propose a faint wide oval in the upper margin of a blue-ink diagram."""
    height, width = page.shape[:2]
    hsv = cv2.cvtColor(page, cv2.COLOR_BGR2HSV)
    faint = cv2.inRange(hsv, np.array([108,8,0], np.uint8),
                       np.array([150,255,230], np.uint8))
    upper = faint[:max(1, round(height*.15))]
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT,
                                       (max(7, round(width*.02)|1), max(3, round(height*.005)|1)))
    joined = cv2.morphologyEx(upper, cv2.MORPH_CLOSE, kernel)
    count, _, stats, _ = cv2.connectedComponentsWithStats(joined, 8)
    nearby = cv2.dilate(faint, np.ones((5,5), np.uint8)) > 0
    angles = np.linspace(0, 2*np.pi, 72, endpoint=False)
    best = None
    for label in range(1, count):
        x, y, w, h, area = map(int, stats[label])
        if not (width*.25 <= w <= width*.8 and height*.04 <= h <= height*.15 and
                2.5 <= w/max(h, 1) <= 6 and area > width*height*.002 and
                y >= height*.025):
            continue
        for dx in (0, round(w*.03), round(w*.06)):
            for dy in (0, round(h*.04), round(h*.08)):
                for width_fraction in (.94, .98, 1):
                    for height_fraction in (.6, .7, .8, .9, 1):
                        bx, by = x+dx, y+dy
                        bw, bh = round(w*width_fraction), round(h*height_fraction)
                        xs = np.rint(bx+bw/2+(bw/2-3)*np.cos(angles)).astype(int)
                        ys = np.rint(by+bh/2+(bh/2-3)*np.sin(angles)).astype(int)
                        if xs.min()<0 or ys.min()<0 or xs.max()>=width or ys.max()>=height:
                            continue
                        hits = nearby[ys, xs]
                        half = len(hits)//2
                        quality = (float(hits.mean())+min(float(hits[:half].mean()),
                                                          float(hits[half:].mean())))/2
                        if quality >= .6 and (best is None or quality > best['outline_score']):
                            best = dict(bbox=[bx,by,bw,bh],center=[bx+bw//2,by+bh//2],
                                        outline_score=round(quality,3))
    return best


def detect_ruled_paper(gray):
    """Find a repeated family of long horizontal lines on a phone page."""
    height,width=gray.shape
    if width>900:
        scale=900/width
        gray=cv2.resize(gray,(900,max(1,round(height*scale))),interpolation=cv2.INTER_AREA)
    height,width=gray.shape
    edges=cv2.Canny(cv2.GaussianBlur(gray,(3,3),0),30,100)
    lines=cv2.HoughLines(edges,1,np.pi/180,threshold=max(80,round(width*.35)))
    if lines is None:
        return False
    rhos=sorted(float(rho) for rho,theta in lines[:,0,:]
                if abs(theta-np.pi/2)<np.deg2rad(8))
    distinct=[]
    for rho in rhos:
        if not distinct or rho-distinct[-1]>5:
            distinct.append(rho)
    if len(distinct)<9:
        return False
    gaps=np.diff(distinct)
    pitch=float(np.median(gaps))
    return (height*.015<=pitch<=height*.12 and
            int(np.count_nonzero(abs(gaps-pitch)<=max(2,pitch*.15)))>=8)


def suppress_ruled_lines(gray):
    """Subtract the median row darkness while preserving darker pen strokes.

    This is deliberately opt-in: on some pages the median also includes real
    connector strokes and removing it can erase edges.
    """
    height, width = gray.shape
    small = (cv2.resize(gray, (900, max(1, round(height*900/width))),
                        interpolation=cv2.INTER_AREA) if width > 900 else gray)
    edges = cv2.Canny(cv2.GaussianBlur(small, (3, 3), 0), 30, 100)
    lines = cv2.HoughLines(edges, 1, np.pi/180,
                           threshold=max(80, round(small.shape[1]/3)))
    if lines is None:
        return gray.copy(), False
    angles = [float(theta) for _, theta in lines[:, 0, :]
              if abs(theta-np.pi/2) < np.deg2rad(8)]
    if not angles:
        return gray.copy(), False
    theta = float(np.median(angles))
    x = np.arange(width, dtype=np.float32)[None, :]
    y = np.arange(height, dtype=np.float32)[:, None]
    rows = np.rint(x*np.cos(theta) + y*np.sin(theta)).astype(np.int32)
    rows -= int(rows.min())
    row_count = int(rows.max()) + 1
    left, right = round(width*.16), round(width*.96)
    darkness = 255-gray
    selected_rows = rows[:, left:right].ravel()
    selected_darkness = darkness[:, left:right].ravel()
    histogram = np.bincount(selected_rows*256+selected_darkness,
                            minlength=row_count*256).reshape(row_count, 256)
    cumulative = np.cumsum(histogram, axis=1)
    totals = histogram.sum(axis=1)
    median = (cumulative >= ((totals+1)//2)[:, None]).argmax(axis=1)
    cleaned = 255-np.clip(darkness.astype(np.int16)-median[rows], 0, 255)
    return cleaned.astype(np.uint8), True


def rectify_page(image):
    gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
    height,width=gray.shape
    smooth=cv2.GaussianBlur(gray,(7,7),0)
    _,mask=cv2.threshold(smooth,0,255,cv2.THRESH_BINARY+cv2.THRESH_OTSU)
    edges=cv2.Canny(smooth,30,100)
    edges=cv2.morphologyEx(edges,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))
    candidates=[]
    for source,method in ((mask,'brightness'),(edges,'edges')):
        contours,_=cv2.findContours(source,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            area=cv2.contourArea(contour)
            if area<.25*width*height:
                continue
            perimeter=cv2.arcLength(contour,True)
            polygon=cv2.approxPolyDP(contour,.02*perimeter,True).reshape(-1,2)
            if len(polygon)!=4 or not cv2.isContourConvex(polygon):
                # A page lying on another sheet may have small protrusions
                # along its outer contour. Fit its four long sides instead.
                if method!='edges' or area<.4*width*height:
                    continue
                rectangle=cv2.minAreaRect(contour)
                rect_width,rect_height=rectangle[1]
                if area/max(rect_width*rect_height,1)<.65:
                    continue
                polygon=cv2.boxPoints(rectangle)
            x,y,w,h=cv2.boundingRect(polygon)
            if x<=1 and y<=1 and x+w>=width-1 and y+h>=height-1:
                continue
            # Đường viền trong trang dễ nhầm với mép giấy trên nền sáng.
            if method=='edges' and area<.4*width*height:
                continue
            candidates.append((area,polygon.astype(np.float32),method))
    for _,points,method in sorted(candidates,key=lambda item:item[0],reverse=True):
        # A large closed path inside a notebook can look like a page border.
        # If substantial drawing continues outside it, keep the full photo.
        if cv2.contourArea(points) < .6*width*height:
            region=np.zeros((height,width),np.uint8)
            cv2.fillConvexPoly(region,points.astype(np.int32),255)
            band=np.ones((21,21),np.uint8)
            interior=cv2.erode(region,band)>0
            exterior=cv2.dilate(region,band)==0
            if np.any(interior) and np.any(exterior):
                strokes=cv2.Canny(cv2.GaussianBlur(gray,(3,3),0),30,100)>0
                inside_density=float(np.mean(strokes[interior]))
                outside_density=float(np.mean(strokes[exterior]))
                if outside_density>.04 and outside_density>.4*inside_density:
                    continue
        sums=points.sum(axis=1); differences=points[:,0]-points[:,1]
        corners=np.array([points[np.argmin(sums)],points[np.argmax(differences)],
                          points[np.argmax(sums)],points[np.argmin(differences)]],np.float32)
        top_left,top_right,bottom_right,bottom_left=corners
        out_width=round(max(np.linalg.norm(top_right-top_left),np.linalg.norm(bottom_right-bottom_left)))
        out_height=round(max(np.linalg.norm(bottom_left-top_left),np.linalg.norm(bottom_right-top_right)))
        if min(out_width,out_height)<100:
            continue
        target=np.array([[0,0],[out_width-1,0],[out_width-1,out_height-1],[0,out_height-1]],np.float32)
        matrix=cv2.getPerspectiveTransform(corners,target)
        return cv2.warpPerspective(image,matrix,(out_width,out_height),borderValue=(255,255,255)),corners,method
    return image.copy(),None,None


def prepare_photo(image, max_side=2600, remove_rules=False, blue_ink=False,
                  blue_ink_saturation=14):
    if max_side < 600:
        raise ValueError('Cạnh dài tối đa phải từ 600 pixel trở lên.')
    if blue_ink and remove_rules:
        raise ValueError('--blue-ink và --remove-rules không dùng cùng nhau.')
    if not isinstance(blue_ink_saturation, int) or not 8 <= blue_ink_saturation <= 80:
        raise ValueError('Ngưỡng bão hòa bút xanh phải là số nguyên từ 8 đến 80.')
    page,corners,method=rectify_page(image)
    original_height,original_width=page.shape[:2]
    if max(page.shape[:2])>max_side:
        scale=max_side/max(page.shape[:2])
        page=cv2.resize(page,(max(1,round(original_width*scale)),
                              max(1,round(original_height*scale))),interpolation=cv2.INTER_AREA)
    gray=cv2.cvtColor(page,cv2.COLOR_BGR2GRAY)
    side=min(gray.shape)
    kernel=max(31,round(side*.04)|1)
    background=cv2.GaussianBlur(gray,(kernel,kernel),0)
    background_spread=float(np.quantile(background,.95)-np.quantile(background,.05))
    lighting_corrected=corners is not None or background_spread>50
    corrected=(cv2.divide(gray,background,scale=255)
               if lighting_corrected else gray)
    smooth=cv2.GaussianBlur(corrected,(3,3),0)
    edge_mask=cv2.dilate(cv2.Canny(smooth,30,100),np.ones((5,5),np.uint8))>0
    focus_score=round(float(cv2.Laplacian(smooth,cv2.CV_64F)[edge_mask].var()),1) if edge_mask.sum()>=50 else None
    ruled_paper=detect_ruled_paper(corrected)
    rules_removed=False
    if remove_rules and ruled_paper:
        corrected,rules_removed=suppress_ruled_lines(corrected)
    ink_fraction=None
    faint_oval=None
    if blue_ink:
        hsv=cv2.cvtColor(page,cv2.COLOR_BGR2HSV)
        # Blue/violet ballpoint ink retains chroma where pale notebook rules do not.
        ink=cv2.inRange(hsv,np.array([108,blue_ink_saturation,0],np.uint8),
                       np.array([150,255,230],np.uint8))
        ink_fraction=round(float(np.count_nonzero(ink)/ink.size),4)
        faint_oval=find_faint_blue_top_oval(page)
        corrected=cv2.cvtColor(255-ink,cv2.COLOR_GRAY2BGR)
    else:
        corrected=cv2.cvtColor(corrected,cv2.COLOR_GRAY2BGR)
    return corrected,{'page_rectified':corners is not None,
                      'page_corners':corners.astype(int).tolist() if corners is not None else None,
                      'boundary_method':method,
                      'lighting_corrected':lighting_corrected,
                      'background_spread':round(background_spread,1),
                      'ruled_paper':ruled_paper,
                      'ruled_lines_removed':rules_removed,
                      'blue_ink_selected':blue_ink,
                      'blue_ink_saturation':blue_ink_saturation if blue_ink else None,
                      'blue_ink_pixel_fraction':ink_fraction,
                      'blue_ink_top_oval_proposal':faint_oval,
                      'page_size_before_resize':[original_width,original_height],
                      'resize_scale':[corrected.shape[1]/original_width,corrected.shape[0]/original_height],
                      'focus_score':focus_score,
                      'possibly_blurred':focus_score is not None and focus_score<800,
                      'size':[corrected.shape[1],corrected.shape[0]]}


def draw_page_selection(image,photo_info):
    preview=image.copy()
    corners=photo_info['page_corners']
    if corners is None:
        cv2.putText(preview,'Page boundary not found',(25,45),cv2.FONT_HERSHEY_SIMPLEX,
                    1,(0,0,220),3,cv2.LINE_AA)
    else:
        points=np.array(corners,np.int32)
        cv2.polylines(preview,[points],True,(0,180,0),max(2,round(min(image.shape[:2])*.003)))
        for index,point in enumerate(points):
            xy=tuple(map(int,point))
            cv2.circle(preview,xy,9,(0,0,220),-1)
            cv2.putText(preview,str(index+1),(xy[0]+12,xy[1]-12),
                        cv2.FONT_HERSHEY_SIMPLEX,.8,(0,0,220),2,cv2.LINE_AA)
    return preview
