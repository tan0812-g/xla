"""Optional local diagram-model hypothesis, separate from geometric recognition.

Requires llama-mtmd-cli and a compatible GGUF vision model. Model output is a
proposal: text and virtual junctions may be invented, and boxes may be wrong.
"""
import argparse
import json
import re
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2
import networkx as nx
import numpy as np

from image_io import read_image, write_image


DEFAULT_MODEL = 'Srinjoy99/tadpole-0.8b-GGUF:Q4_K_M'
BOX = re.compile(r'^@(\d+),(\d+),(\d+),(\d+)$')
QUOTED = re.compile(r'"(?:\\.|[^"\\])*"')


def first_quoted(line):
    match = QUOTED.search(line)
    if match is None:
        return ''
    try:
        return json.loads(match.group())
    except json.JSONDecodeError as exc:
        raise ValueError(f'Nhãn DGM không hợp lệ: {line}') from exc


def parse_dgm(source):
    """Parse the node/edge subset of DGM without trusting free-form model text."""
    diagram_type = None
    nodes = []
    edges = []
    seen = set()
    warnings = []
    for line in source.splitlines():
        line = line.strip()
        if not line or line.startswith(('```', '#')):
            continue
        try:
            fields = shlex.split(line)
        except ValueError as exc:
            raise ValueError(f'DGM có dòng không hợp lệ: {line}') from exc
        if not fields:
            continue
        if fields[0] == 'diagram':
            if len(fields) < 2 or diagram_type is not None:
                raise ValueError('DGM thiếu hoặc lặp khai báo diagram.')
            diagram_type = fields[1]
        elif fields[0] == 'node':
            if len(fields) < 3 or fields[1] in seen:
                raise ValueError(f'DGM có nút thiếu loại hoặc ID lặp: {line}')
            seen.add(fields[1])
            item = {'id':fields[1], 'kind':fields[2], 'label':first_quoted(line)}
            for field in fields[3:]:
                match = BOX.fullmatch(field)
                if match:
                    coords = [int(value) for value in match.groups()]
                    if coords[0] >= coords[2] or coords[1] >= coords[3] or max(coords) > 1000:
                        warnings.append(f'Bỏ qua hộp không hợp lệ của nút {fields[1]}: {field}')
                        continue
                    item['box_1000'] = coords
            nodes.append(item)
        elif fields[0] == 'edge':
            if len(fields) < 3:
                raise ValueError(f'DGM có cạnh thiếu đầu mút: {line}')
            edges.append({'from':fields[1], 'to':fields[2], 'label':first_quoted(line)})
    if diagram_type is None or not nodes:
        raise ValueError('Mô hình không tạo được sơ đồ DGM có nút.')
    for edge in edges:
        if edge['from'] not in seen or edge['to'] not in seen:
            raise ValueError(f'Cạnh DGM trỏ tới nút không tồn tại: {edge}')
    return {'diagram_type':diagram_type, 'nodes':nodes, 'edges':edges,
            'node_count':len(nodes), 'edge_count':len(edges),
            'warnings':['Đầu ra mô hình là giả thuyết; cần kiểm tra ký hiệu, nhãn và hướng cạnh trên ảnh gốc.',
                        *warnings]}


def enclosed_contour_score(gray, bbox):
    """Largest enclosed ink contour area divided by the proposed symbol box."""
    x,y,w,h = bbox
    roi = gray[y:y+h,x:x+w]
    if roi.size == 0:
        return 0.0
    _, binary = cv2.threshold(roi,0,255,cv2.THRESH_BINARY_INV+cv2.THRESH_OTSU)
    contours,_ = cv2.findContours(binary,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
    return max((cv2.contourArea(contour)/roi.size for contour in contours),default=0.0)


def blue_oval_outline_score(image, bbox):
    """Fraction of local blue ink close to an ellipse fitted to the outline."""
    from blue_ink_geometry import blue_ink_mask
    x,y,w,h=bbox
    pad=max(5,round(min(w,h)*.1))
    x0=max(0,x-pad);y0=max(0,y-pad)
    x1=min(image.shape[1],x+w+pad);y1=min(image.shape[0],y+h+pad)
    ink=blue_ink_mask(image[y0:y1,x0:x1])
    ys,xs=np.where(ink>0)
    if len(xs)<max(100,round(w*h*.05)):
        return 0.0
    points=np.stack([xs,ys],axis=1).astype(np.float32)
    (cx,cy),(major,minor),angle=cv2.fitEllipse(points)
    if min(major,minor)<min(w,h)*.45:
        return 0.0
    theta=np.deg2rad(angle)
    dx=points[:,0]-cx;dy=points[:,1]-cy
    u=(dx*np.cos(theta)+dy*np.sin(theta))/(major/2)
    v=(-dx*np.sin(theta)+dy*np.cos(theta))/(minor/2)
    return float(np.mean(np.abs(np.hypot(u,v)-1)<.1))


def blue_corner_ink(image, bbox):
    """Mean blue-ink density near the four corners of a proposed box."""
    from blue_ink_geometry import blue_ink_mask
    x,y,w,h=bbox
    radius=max(6,round(min(w,h)*.12))
    ink=blue_ink_mask(image)
    values=[]
    for cx in (x,x+w):
        for cy in (y,y+h):
            patch=ink[max(0,cy-radius):min(ink.shape[0],cy+radius+1),
                      max(0,cx-radius):min(ink.shape[1],cx+radius+1)]
            values.append(float(np.mean(patch>0)) if patch.size else 0.0)
    return max(values)


def locate_small_start_oval(image, bbox, next_top):
    """Locate a small circular start above a successor overlapped by its model box."""
    x,y,w,h=bbox
    if h<=2*w or y+h<=next_top:
        return None
    pad=max(12,round(w*.25))
    x0=max(0,x-pad);x1=min(image.shape[1],x+w+pad)
    y0=max(0,y-pad);y1=min(image.shape[0],next_top-pad//2)
    if y1-y0<30:
        return None
    gray=cv2.cvtColor(image[y0:y1,x0:x1],cv2.COLOR_BGR2GRAY)
    circles=cv2.HoughCircles(cv2.GaussianBlur(gray,(5,5),1),cv2.HOUGH_GRADIENT,
                              1,minDist=30,param1=80,param2=18,
                              minRadius=max(10,round(w*.14)),
                              maxRadius=max(16,round(w*.45)))
    if circles is None:
        return None
    from blue_ink_geometry import blue_ink_mask
    ink=blue_ink_mask(image)
    for local_x,local_y,radius in circles[0]:
        cx=x0+round(local_x);cy=y0+round(local_y);r=round(radius)
        patch=ink[max(0,cy-r):min(ink.shape[0],cy+r+1),
                  max(0,cx-r):min(ink.shape[1],cx+r+1)]
        if patch.size and np.count_nonzero(patch)>r*2:
            return [cx-r,cy-r,2*r,2*r]
    return None


def correct_bottom_return(gray, graph):
    """Reroute a model's upward process edge only when a lower U wire is visible."""
    corrections = []
    height,width = gray.shape
    for source,target in list(graph.edges()):
        a,b = graph.nodes[source],graph.nodes[target]
        if a['shape'] != 'rectangle' or b['shape'] != 'rectangle' or b['center'][1] >= a['center'][1]-a['bbox'][3]:
            continue
        decisions = [node for node in graph.predecessors(source)
                     if graph.nodes[node]['shape'] == 'diamond' and graph.has_edge(node,target)
                     and abs(graph.nodes[node]['center'][1]-a['center'][1]) < a['bbox'][3]]
        for decision in decisions:
            d=graph.nodes[decision]
            x0=max(0,d['bbox'][0]-d['bbox'][2]); x1=min(width,a['bbox'][0]+a['bbox'][2]+a['bbox'][2]//2)
            y0=min(height,max(d['bbox'][1]+d['bbox'][3],a['bbox'][1]+a['bbox'][3])+int(.01*min(width,height)))
            y1=min(height,y0+int(.05*min(width,height)))
            if x1-x0 < 80 or y1-y0 < 30:
                continue
            roi=gray[y0:y1,x0:x1]
            ink=cv2.adaptiveThreshold(roi,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                       cv2.THRESH_BINARY_INV,31,9)
            horizontal=cv2.morphologyEx(ink,cv2.MORPH_OPEN,
                                       cv2.getStructuringElement(cv2.MORPH_RECT,(25,1)))
            count,_,stats,_=cv2.connectedComponentsWithStats(horizontal,8)
            spans=[(int(s[0]),int(s[0]+s[2])) for s in stats[1:count] if s[2]>=40]
            covered=sum(end-start for start,end in spans)
            if covered < .4*(x1-x0) or len(spans)<2:
                continue
            vertical_top=max(0,min(d['center'][1],a['center'][1])-20)
            vertical_roi=gray[vertical_top:y1,x0:x1]
            vertical_ink=cv2.adaptiveThreshold(vertical_roi,255,
                        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,31,9)
            vertical=cv2.morphologyEx(vertical_ink,cv2.MORPH_OPEN,
                                     cv2.getStructuringElement(cv2.MORPH_RECT,(1,25)))
            count,_,stats,_=cv2.connectedComponentsWithStats(vertical,8)
            left_limit=d['bbox'][0]-x0
            right_limit=a['bbox'][0]+a['bbox'][2]-x0
            left_seen=any(s[3]>=25 and s[0]<left_limit for s in stats[1:count])
            right_seen=any(s[3]>=25 and s[0]>right_limit for s in stats[1:count])
            if not (left_seen and right_seen):
                continue
            graph.remove_edge(source,target)
            graph.add_edge(source,decision,label='',detection='visible_bottom_return')
            corrections.append({'from':source,'old_to':target,'to':decision,
                                'evidence':'bottom_U_wire'})
            break
    return corrections


def has_slanted_side_pair(image, bbox):
    """Require two long, similarly slanted side strokes near a box's edges."""
    x, y, w, h = bbox
    pad = max(5, round(h * .1))
    x0, y0 = max(0, x-pad), max(0, y-pad)
    roi = cv2.cvtColor(image[y0:min(image.shape[0], y+h+pad),
                             x0:min(image.shape[1], x+w+pad)], cv2.COLOR_BGR2GRAY)
    if roi.size == 0:
        return False
    lines = cv2.HoughLinesP(cv2.Canny(roi, 50, 130), 1, np.pi/180,
                            threshold=25, minLineLength=max(20, round(h*.5)),
                            maxLineGap=10)
    if lines is None:
        return False
    sides = set()
    for x1, y1, x2, y2 in lines.reshape(-1, 4):
        angle = abs(np.degrees(np.arctan2(int(y2)-int(y1), int(x2)-int(x1))))
        midpoint = (int(x1)+int(x2))/2 + x0-x
        if 57 <= angle <= 75 and abs(int(y2)-int(y1)) >= h*.5:
            if midpoint < w*.3:
                sides.add('left')
            elif midpoint > w*.7:
                sides.add('right')
    return len(sides) == 2


def derive_symbol_graph(result, image):
    """Map model boxes to symbols; collapse a visually unboxed merge junction."""
    height,width = image.shape[:2]
    gray = cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
    shape_map = {'initial':'oval','final':'oval','terminal':'oval','start':'oval',
                 'end':'oval','decision':'diamond','merge':'diamond',
                 'process':'rectangle','action':'rectangle',
                 'input':'parallelogram','output':'parallelogram','data':'parallelogram'}
    graph = nx.DiGraph()
    for item in result['nodes']:
        box = item.get('box_1000')
        if box is None:
            continue
        x1,y1,x2,y2 = box
        x1,y1 = round(x1*width/1000),round(y1*height/1000)
        x2,y2 = round(x2*width/1000),round(y2*height/1000)
        bbox = [x1,y1,max(1,x2-x1),max(1,y2-y1)]
        graph.add_node(item['id'],kind=item['kind'],shape=shape_map.get(item['kind'],'unknown'),
                       label=item['label'],bbox=bbox,
                       center=[x1+bbox[2]//2,y1+bbox[3]//2])
    for edge in result['edges']:
        if edge['from'] in graph and edge['to'] in graph:
            graph.add_edge(edge['from'],edge['to'],label=edge['label'])
    start_corrections=[]
    for node_id in list(graph.nodes):
        node=graph.nodes[node_id]
        if node['kind'] not in ('initial','start') or graph.out_degree(node_id)!=1:
            continue
        successor=next(graph.successors(node_id))
        proposal=locate_small_start_oval(image,node['bbox'],
                                         graph.nodes[successor]['bbox'][1])
        if proposal is not None:
            node['bbox']=proposal
            node['center']=[proposal[0]+proposal[2]//2,proposal[1]+proposal[3]//2]
            start_corrections.append({'id':node_id,'bbox':proposal})
    unsupported_initials=[]
    for node_id in list(graph.nodes):
        node=graph.nodes[node_id]
        x,y,w,h=node['bbox']
        if (node['kind'] not in ('initial','start') or graph.in_degree(node_id)!=0
                or graph.out_degree(node_id)!=1 or h<=2*w):
            continue
        outline=enclosed_contour_score(gray,node['bbox'])
        ellipse=blue_oval_outline_score(image,node['bbox'])
        if outline<.02 and ellipse<.3:
            graph.remove_node(node_id)
            unsupported_initials.append({'id':node_id,'outline_score':round(outline,3)})
    corrections = correct_bottom_return(gray,graph)
    collapsed = []
    for item in result['nodes']:
        node_id = item['id']
        if node_id not in graph or item['kind'] != 'merge':
            continue
        if graph.in_degree(node_id) < 2 or graph.out_degree(node_id) != 1:
            continue
        score = enclosed_contour_score(gray,graph.nodes[node_id]['bbox'])
        if score >= .08:
            continue
        target = next(graph.successors(node_id))
        for source in list(graph.predecessors(node_id)):
            if source != target:
                graph.add_edge(source,target,label='')
        graph.remove_node(node_id)
        collapsed.append({'id':node_id,'into':target,'outline_score':round(score,4)})
    from blue_ink_geometry import _two_elbow_coverage, blue_ink_mask
    ink_distance=cv2.distanceTransform(255-blue_ink_mask(image),cv2.DIST_L2,3)
    visible_elbows=[]
    for target in list(graph.nodes):
        if graph.nodes[target]['kind']!='merge' or graph.out_degree(target)!=0:
            continue
        for source in list(graph.nodes):
            if source==target or graph.nodes[source]['shape']!='rectangle' or graph.out_degree(source)!=0:
                continue
            coverage=_two_elbow_coverage(ink_distance,graph.nodes[source],graph.nodes[target])
            if coverage>.65:
                graph.add_edge(source,target,label='',detection='visible_two_elbow_wire')
                visible_elbows.append({'from':source,'to':target,'coverage':round(coverage,3)})
    terminal_corrections=[]
    for node_id in graph.nodes:
        node=graph.nodes[node_id]
        if (node['kind']=='merge' and graph.in_degree(node_id)>=2
                and graph.out_degree(node_id)==0):
            score=blue_oval_outline_score(image,node['bbox'])
            small_enclosed=(max(node['bbox'][2:])<min(image.shape[:2])*.04
                            and enclosed_contour_score(gray,node['bbox'])>.08)
            if score>.42 or small_enclosed:
                node['shape']='oval'
                node['kind']='terminal'
                terminal_corrections.append({'id':node_id,'ellipse_ink_score':round(score,3),
                                             'small_enclosed':small_enclosed})
    oval_corrections=[]
    parallelogram_corrections=[]
    for node_id in graph.nodes:
        node=graph.nodes[node_id]
        if node['kind']=='merge' and node['shape']=='diamond':
            x,y,w,h=node['bbox']
            outline=enclosed_contour_score(gray,node['bbox'])
            ellipse=blue_oval_outline_score(image,node['bbox'])
            if w/h>1.4 and .08<=outline<.25 and ellipse>.25:
                node['shape']='oval'
                oval_corrections.append({'id':node_id,'ellipse_ink_score':round(ellipse,3),
                                         'enclosed_score':round(outline,3),
                                         'source_kind':'merge'})
            continue
        if node['shape']!='rectangle':
            continue
        ellipse=blue_oval_outline_score(image,node['bbox'])
        x,y,w,h=node['bbox']
        corners=blue_corner_ink(image,node['bbox']) if ellipse>.25 else 1.0
        oval_evidence=(ellipse>.55 or (ellipse>.25 and w/h>1.4))
        if has_slanted_side_pair(image,node['bbox']):
            node['shape']='parallelogram'
            parallelogram_corrections.append({'id':node_id,'reason':'Hai cạnh bên nghiêng nhìn thấy trên ảnh.'})
        elif oval_evidence and corners<.04:
            node['shape']='oval'
            oval_corrections.append({'id':node_id,'ellipse_ink_score':round(ellipse,3),
                                     'max_corner_ink':round(corners,3)})
    nodes = [dict(id=node_id,**attrs) for node_id,attrs in graph.nodes(data=True)]
    edges = [dict(**{'from':a,'to':b},**attrs) for a,b,attrs in graph.edges(data=True)]
    warnings = []
    if collapsed:
        warnings.append('Đã bỏ nút merge không thấy viền kín; kiểm tra vùng nhập nhánh trên ảnh gốc.')
    if corrections:
        warnings.append('Đã sửa cạnh quay lại theo dây ngang phía dưới; kiểm tra nét mực trong ảnh gốc.')
    if terminal_corrections:
        warnings.append('Đã đổi nút hợp nhánh cuối thành bầu dục theo viền mực xanh; kiểm tra trên ảnh gốc.')
    if oval_corrections:
        warnings.append('Đã đổi khối xử lý có viền cong và góc trống thành bầu dục; kiểm tra trên ảnh gốc.')
    if parallelogram_corrections:
        warnings.append('Đã đổi khối có hai cạnh bên nghiêng thành hình bình hành; kiểm tra trên ảnh gốc.')
    if visible_elbows:
        warnings.append('Đã thêm cung theo đường mực gấp hai góc; kiểm tra trên ảnh gốc.')
    if start_corrections:
        warnings.append('Đã đặt lại hộp bắt đầu theo viền tròn nhỏ trên ảnh; kiểm tra trên ảnh gốc.')
    if unsupported_initials:
        warnings.append('Đã bỏ nút bắt đầu không có viền khép kín trên ảnh; kiểm tra sơ đồ gốc.')
    if len(nodes) != len(result['nodes'])-len(collapsed):
        warnings.append('Một số nút mô hình thiếu hộp và không có trong đồ thị ký hiệu.')
    if len(edges) != len(result['edges'])-len(collapsed):
        warnings.append('Số cung đồ thị ký hiệu khác DGM thô do gộp nút, cạnh lặp hoặc nút thiếu hộp.')
    return {'nodes':nodes,'edges':edges,'node_count':len(nodes),'edge_count':len(edges),
            'collapsed_junctions':collapsed,'return_corrections':corrections,
            'terminal_corrections':terminal_corrections,'warnings':warnings,
            'oval_corrections':oval_corrections,
            'parallelogram_corrections':parallelogram_corrections,
            'visible_elbow_corrections':visible_elbows,
            'start_corrections':start_corrections,
            'unsupported_initials':unsupported_initials,
            'note':'Hộp và loại do mô hình dự đoán. Chỉ bỏ nút merge có ít nhất hai cạnh vào, một cạnh ra và không thấy viền kín trong hộp; phải kiểm tra trên ảnh gốc.'}


def draw_symbol_preview(image, symbol_graph, footer_text='Model hypothesis; links are schematic, not traced ink.'):
    """Show predicted boxes and straight graph links; links are schematic."""
    scale = min(1.0,1600/max(image.shape[:2]))
    canvas = cv2.resize(image,None,fx=scale,fy=scale) if scale < 1 else image.copy()
    by_id = {node['id']:node for node in symbol_graph['nodes']}
    overlay = canvas.copy()
    for edge in symbol_graph['edges']:
        a,b = by_id[edge['from']],by_id[edge['to']]
        p = tuple(round(value*scale) for value in a['center'])
        q = tuple(round(value*scale) for value in b['center'])
        cv2.arrowedLine(overlay,p,q,(255,130,0),3,cv2.LINE_AA,tipLength=.06)
    canvas = cv2.addWeighted(overlay,.38,canvas,.62,0)
    for node in symbol_graph['nodes']:
        x,y,w,h = (round(value*scale) for value in node['bbox'])
        cv2.rectangle(canvas,(x,y),(x+w,y+h),(0,180,0),2,cv2.LINE_AA)
        cv2.putText(canvas,f"{node['id']}:{node['shape']}",(x,max(22,y-5)),
                    cv2.FONT_HERSHEY_SIMPLEX,.55,(0,0,190),2,cv2.LINE_AA)
    footer = np.full((36,canvas.shape[1],3),255,np.uint8)
    cv2.putText(footer,footer_text,
                (8,24),cv2.FONT_HERSHEY_SIMPLEX,.55,(40,40,40),1,cv2.LINE_AA)
    return np.vstack((canvas,footer))


def evaluate_symbol_graph(symbol_graph, labels_path, image_path, *, flow_edges=None):
    """Compare located symbols and arcs with a pre-existing label file."""
    from evaluate import score, score_flow_edges, validate_dataset
    labels_path = Path(labels_path)
    dataset = json.loads(labels_path.read_text(encoding='utf-8'))
    validate_dataset(dataset)
    sample = next((item for item in dataset['samples'] if item['image'] == Path(image_path).name),None)
    if sample is None:
        raise ValueError('Ảnh không có trong file nhãn.')
    if sample['size'] != list(read_image(image_path).shape[1::-1]):
        raise ValueError('Kích thước ảnh không khớp nhãn.')
    tolerance = min(sample['size'])*.02
    edges = [(edge['from'],edge['to']) for edge in symbol_graph['edges']]
    result = score(symbol_graph['nodes'],edges,sample,tolerance)
    if 'flow_edges' in sample:
        predicted_flow = symbol_graph['edges'] if flow_edges is None else flow_edges
        result['flow'] = score_flow_edges(symbol_graph['nodes'], predicted_flow, sample, tolerance)
    result['note'] = ('Điểm trên ảnh có nhãn này. Cần xem ảnh có từng được dùng chỉnh mô hình, '
                      'quy tắc hậu xử lý hoặc ngưỡng hay không trước khi gọi là phép thử độc lập.')
    return result


def recognize(image_path, output_dir, *, model=DEFAULT_MODEL, boxes=False,
              executable='llama-mtmd-cli', labels=None):
    image_path, output_dir = Path(image_path), Path(output_dir)
    if labels is not None and not boxes:
        raise ValueError('--labels cần dùng cùng --boxes để chấm vị trí và cạnh.')
    image = read_image(image_path)  # Fail before downloading a model for a missing image.
    if shutil.which(executable) is None:
        raise ValueError('Cần cài llama.cpp có llama-mtmd-cli trước khi chạy --model.')
    prompt = 'Convert this diagram to DGM with boxes.' if boxes else 'Convert this diagram to DGM.'
    def run_model(model_image):
        command = [executable, '-hf', model, '--jinja', '--image', str(model_image),
                   '-p', prompt, '--temp', '0', '-n', '1536',
                   '--image-min-tokens', '64', '--image-max-tokens', '1225', '-ngl', '99']
        return subprocess.run(command, capture_output=True, text=True, check=False)

    if image_path.suffix.lower() in {'.png','.jpg','.jpeg'}:
        process=run_model(image_path)
    else:
        # llama-mtmd-cli may not decode WebP/HEIC even though OpenCV can.
        with tempfile.TemporaryDirectory(prefix='xla_vlm_input_') as folder:
            model_image=Path(folder)/'input.png'
            write_image(model_image,image)
            process=run_model(model_image)
    if process.returncode:
        detail = '\n'.join(process.stderr.splitlines()[-8:])
        raise RuntimeError(f'Mô hình trả lỗi {process.returncode}: {detail}')
    result = parse_dgm(process.stdout)
    result.update(image=image_path.name, model=model, boxes_requested=boxes,
                  note='Đồ thị này do mô hình dự đoán; các điểm nối không có khung và chữ có thể là suy diễn.')
    if boxes:
        result['symbol_graph'] = derive_symbol_graph(result,image)
    graph = nx.DiGraph()
    for node in result['nodes']:
        graph.add_node(node['id'],kind=node['kind'],label=node['label'])
    for edge in result['edges']:
        graph.add_edge(edge['from'],edge['to'],label=edge['label'])
    output_dir.mkdir(parents=True,exist_ok=True)
    (output_dir/'model_output.dgm').write_text(process.stdout,encoding='utf-8')
    (output_dir/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    nx.write_graphml(graph,output_dir/'graph.graphml')
    if boxes:
        symbols = nx.DiGraph()
        for node in result['symbol_graph']['nodes']:
            symbols.add_node(node['id'],kind=node['kind'],shape=node['shape'],
                             label=node['label'],x=node['center'][0],y=node['center'][1])
        for edge in result['symbol_graph']['edges']:
            symbols.add_edge(edge['from'],edge['to'],label=edge['label'])
        nx.write_graphml(symbols,output_dir/'symbol_graph.graphml')
        (output_dir/'symbol_graph.json').write_text(
            json.dumps(result['symbol_graph'],ensure_ascii=False,indent=2),encoding='utf-8')
        cv2.imwrite(str(output_dir/'symbol_preview.png'),
                    draw_symbol_preview(image,result['symbol_graph']))
        if labels is not None:
            evaluation = evaluate_symbol_graph(result['symbol_graph'],labels,image_path)
            (output_dir/'evaluation.json').write_text(
                json.dumps(evaluation,ensure_ascii=False,indent=2),encoding='utf-8')
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description='Đọc sơ đồ bằng mô hình cục bộ; xuất giả thuyết đồ thị riêng.')
    parser.add_argument('image',type=Path)
    parser.add_argument('--output',type=Path,default=Path('results/vlm_diagram'))
    parser.add_argument('--model',default=DEFAULT_MODEL)
    parser.add_argument('--boxes',action='store_true',help='Yêu cầu mô hình dự đoán hộp; tọa độ có thể sai.')
    parser.add_argument('--labels',type=Path,help='Nhãn đã ghi trước để chấm đồ thị hộp; cần --boxes.')
    args = parser.parse_args(argv)
    result = recognize(args.image,args.output,model=args.model,boxes=args.boxes,labels=args.labels)
    counts = f"DGM thô: {result['node_count']} nút, {result['edge_count']} cung"
    if args.boxes:
        symbols = result['symbol_graph']
        counts += (f"; đồ thị ký hiệu: {symbols['node_count']} nút, "
                   f"{symbols['edge_count']} cung")
    print(f"{counts}. Kiểm tra {args.output/'result.json'}")


if __name__ == '__main__':
    main()
