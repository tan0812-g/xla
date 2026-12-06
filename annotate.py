"""Gán nhãn ảnh bằng chuột: python3 annotate.py THU_MUC_ANH."""
from __future__ import annotations

import argparse
import base64
import copy
import json
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

import cv2
import numpy as np

from evaluate import validate_sample
from image_io import read_image
from prepare_dataset import prepare_dataset


class AnnotationEditor:
    def __init__(self, root, folder: Path):
        self.root = root
        self.labels_path, self.data = prepare_dataset(folder)
        self.index = 0
        self.mode = tk.StringVar(value='node')
        self.shape = tk.StringVar(value='oval')
        self.node_label = tk.StringVar()
        self.status = tk.StringVar()
        self.selected = None
        self.dragging = None
        self.drag_moved = False
        self.history = []
        self.scale = 1.0
        self.photo = None
        root.title('Gán nhãn sơ đồ — Đề 41')
        root.geometry('1150x850')
        bar = ttk.Frame(root, padding=8)
        bar.pack(fill='x')
        ttk.Button(bar, text='← Ảnh trước', command=lambda: self.navigate(-1)).pack(side='left')
        ttk.Button(bar, text='Ảnh sau →', command=lambda: self.navigate(1)).pack(side='left', padx=6)
        ttk.Radiobutton(bar, text='Thêm nút', variable=self.mode, value='node', command=self.change_mode).pack(side='left', padx=12)
        ttk.Radiobutton(bar, text='Nối cạnh', variable=self.mode, value='edge', command=self.change_mode).pack(side='left')
        ttk.Radiobutton(bar, text='Chiều mũi tên', variable=self.mode, value='direction', command=self.change_mode).pack(side='left', padx=8)
        ttk.Radiobutton(bar, text='Tên ER', variable=self.mode, value='label', command=self.change_mode).pack(side='left')
        ttk.Entry(bar, textvariable=self.node_label, width=14).pack(side='left', padx=5)
        ttk.Button(bar, text='Lưu tên', command=self.save_node_label).pack(side='left')
        ttk.Combobox(bar, textvariable=self.shape, state='readonly', width=12,
                     values=('oval', 'rectangle', 'diamond', 'parallelogram', 'start', 'end', 'unknown')).pack(side='left', padx=8)
        ttk.Button(bar, text='Hoàn tác', command=self.undo).pack(side='left', padx=8)
        ttk.Button(bar, text='Không có mũi tên', command=self.mark_no_arrows).pack(side='left', padx=5)
        ttk.Button(bar, text='Xác nhận nhãn', command=self.confirm).pack(side='left')
        ttk.Label(root, text='Thêm nút: bấm tâm; kéo chấm để chỉnh vị trí; chuột phải xóa. Nối cạnh: bấm hai nút để thêm/bỏ. Tên ER: chọn nút, nhập tên rồi bấm Lưu tên. Mọi sửa đổi được lưu ngay.', padding=8).pack(fill='x')
        self.canvas = tk.Canvas(root, background='#eee', highlightthickness=0)
        self.canvas.pack(fill='both', expand=True)
        self.canvas.bind('<ButtonPress-1>', self.begin_node_drag)
        self.canvas.bind('<B1-Motion>', self.move_node)
        self.canvas.bind('<ButtonRelease-1>', self.finish_node_drag)
        self.canvas.bind('<Button-2>', self.delete_node)
        self.canvas.bind('<Button-3>', self.delete_node)
        ttk.Label(root, textvariable=self.status, padding=8).pack(fill='x')
        self.load()

    def sample(self):
        return self.data['samples'][self.index]

    def save(self):
        self.labels_path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    def load(self):
        item = self.sample()
        image = read_image(self.labels_path.parent / item['image'])
        h, w = image.shape[:2]
        if [w, h] != item['size']:
            raise ValueError(f'Kích thước ảnh đã thay đổi: {item["image"]}')
        self.scale = min(1050/w, 700/h, 1.0)
        image = cv2.resize(image, (max(1, round(w*self.scale)), max(1, round(h*self.scale))))
        ok, png = cv2.imencode('.png', image)
        if not ok:
            raise ValueError(f'Không hiển thị được ảnh: {item["image"]}')
        self.photo = tk.PhotoImage(data=base64.b64encode(png.tobytes()).decode('ascii'))
        self.selected = None
        self.history.clear()
        self.draw()

    def draw(self):
        item = self.sample()
        self.canvas.delete('all')
        self.canvas.create_image(0, 0, image=self.photo, anchor='nw')
        by_id = {n['id']: n for n in item['nodes']}
        directed = {tuple(edge) for edge in item.get('directed_edges', [])}
        for a, b in item['edges']:
            if a in by_id and b in by_id:
                x1, y1 = by_id[a]['center']; x2, y2 = by_id[b]['center']
                direction=(a,b) if (a,b) in directed else (b,a) if (b,a) in directed else None
                if direction==(b,a):
                    x1,y1,x2,y2=x2,y2,x1,y1
                self.canvas.create_line(x1*self.scale,y1*self.scale,x2*self.scale,y2*self.scale,
                                        fill='#008ac5',width=4,dash=(7,4) if direction is None else (),
                                        arrow=tk.LAST if direction else tk.NONE)
        for node in item['nodes']:
            x, y = (v*self.scale for v in node['center'])
            color = '#ff7a00' if node['id'] == self.selected else '#e83c70'
            self.canvas.create_oval(x-7,y-7,x+7,y+7,fill=color,outline='white',width=2)
            self.canvas.create_text(x+10,y-12,anchor='w',text=f"{node['id']} {node['shape']}",
                                    fill='#1e3351',font=('Arial',12,'bold'))
            if node.get('label'):
                self.canvas.create_text(x+10,y+8,anchor='w',text=node['label'],
                                        fill='#6b2c91',font=('Arial',11,'bold'))
        state = 'đã xác nhận' if item.get('labeled') else 'chưa xác nhận'
        self.status.set(f"Ảnh {self.index+1}/{len(self.data['samples'])}: {item['image']} · {state} · {len(item['nodes'])} nút · {len(item['edges'])} cạnh · {len(item.get('directed_edges', []))} hướng")

    def nearest(self, x, y):
        nodes = self.sample()['nodes']
        if not nodes:
            return None
        best = min(nodes, key=lambda n: (n['center'][0]*self.scale-x)**2 + (n['center'][1]*self.scale-y)**2)
        distance = np.hypot(best['center'][0]*self.scale-x,best['center'][1]*self.scale-y)
        return best['id'] if distance <= 25 else None

    def begin_node_drag(self, event):
        self.dragging = self.nearest(event.x, event.y) if self.mode.get() == 'node' else None
        self.drag_moved = False

    def move_node(self, event):
        if self.dragging is None:
            return
        item = self.sample()
        node = next(n for n in item['nodes'] if n['id'] == self.dragging)
        x = round(event.x / self.scale)
        y = round(event.y / self.scale)
        width, height = item['size']
        node['center'] = [min(max(x, 0), width-1), min(max(y, 0), height-1)]
        self.drag_moved = True
        self.draw()

    def finish_node_drag(self, event):
        moved = self.dragging is not None and self.drag_moved
        if moved:
            item = self.sample()
            item['labeled'] = False
            self.save()
        self.dragging = None
        self.drag_moved = False
        if not moved:
            self.click(event)

    def click(self, event):
        item = self.sample()
        changed = False
        if self.mode.get() == 'label':
            chosen = self.nearest(event.x, event.y)
            if chosen is not None:
                self.selected = chosen
                node = next(n for n in item['nodes'] if n['id'] == chosen)
                self.node_label.set(node.get('label', ''))
        elif self.mode.get() == 'node':
            x, y = round(event.x/self.scale), round(event.y/self.scale)
            w, h = item['size']
            if not (0 <= x < w and 0 <= y < h):
                return
            existing_id = self.nearest(event.x, event.y)
            if existing_id is not None:
                node = next(n for n in item['nodes'] if n['id'] == existing_id)
                if node['shape'] != self.shape.get():
                    self.history.append(copy.deepcopy(item))
                    node['shape'] = self.shape.get()
                    changed = True
            else:
                node_id = max((n['id'] for n in item['nodes']), default=-1) + 1
                self.history.append(copy.deepcopy(item))
                item['nodes'].append({'id': node_id, 'shape': self.shape.get(), 'center': [x, y]})
                changed = True
        else:
            chosen = self.nearest(event.x,event.y)
            if chosen is None:
                return
            if self.selected is None:
                self.selected = chosen
            elif chosen == self.selected:
                self.selected = None
            else:
                source = self.selected
                edge = sorted([source, chosen])
                self.history.append(copy.deepcopy(item))
                if self.mode.get() == 'direction':
                    if edge not in item['edges']:
                        item['edges'].append(edge)
                    directions=item.setdefault('directed_edges',[])
                    directions[:]=[pair for pair in directions if sorted(pair)!=edge]
                    if [source,chosen] not in self.history[-1].get('directed_edges',[]):
                        directions.append([source,chosen])
                elif edge in item['edges']:
                    item['edges'].remove(edge)
                    if 'directed_edges' in item:
                        item['directed_edges'][:]=[pair for pair in item['directed_edges'] if sorted(pair)!=edge]
                else:
                    item['edges'].append(edge)
                self.selected = None
                changed = True
        if changed:
            item['labeled'] = False
            self.save()
        self.draw()

    def save_node_label(self):
        if self.selected is None:
            return
        item = self.sample()
        node = next((n for n in item['nodes'] if n['id'] == self.selected), None)
        if node is None:
            return
        self.history.append(copy.deepcopy(item))
        label = self.node_label.get().strip()
        if label:
            node['label'] = label
        else:
            node.pop('label', None)
        item['labeled'] = False
        self.save()
        self.draw()

    def delete_node(self, event):
        node_id = self.nearest(event.x, event.y)
        if node_id is None:
            return
        item = self.sample()
        self.history.append(copy.deepcopy(item))
        item['nodes'] = [node for node in item['nodes'] if node['id'] != node_id]
        item['edges'] = [edge for edge in item['edges'] if node_id not in edge]
        if 'directed_edges' in item:
            item['directed_edges'] = [edge for edge in item['directed_edges'] if node_id not in edge]
        item['labeled'] = False
        self.selected = None
        self.save()
        self.draw()

    def undo(self):
        if not self.history:
            return
        self.data['samples'][self.index] = self.history.pop()
        self.selected = None
        self.save()
        self.draw()

    def change_mode(self):
        self.selected = None
        self.draw()

    def mark_no_arrows(self):
        item=self.sample()
        if item.get('directed_edges') == []:
            return
        self.history.append(copy.deepcopy(item))
        item['directed_edges']=[]
        item['labeled']=False
        self.selected=None
        self.save()
        self.draw()

    def confirm(self):
        item = self.sample()
        try:
            validate_sample(item)
        except (ValueError, KeyError, TypeError) as exc:
            messagebox.showerror('Nhãn chưa hợp lệ', str(exc))
            return
        self.history.append(copy.deepcopy(item))
        item['labeled'] = True
        self.save()
        self.draw()

    def navigate(self, step):
        next_index = self.index + step
        if 0 <= next_index < len(self.data['samples']):
            self.index = next_index
            self.load()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Gán nhãn tâm ký hiệu và các cạnh bằng chuột.')
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    root = tk.Tk()
    try:
        AnnotationEditor(root, args.folder)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    root.mainloop()
