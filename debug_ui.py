"""Interactive wardrobe and pose controls for a local GodotFox window."""
import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from client import ROOT, ACTIONS, GROUPS, NAMES, SLOT_LABELS, SLOTS, clothing_catalog, shared_player

SLEEVE_CONTROLS = {
    "mass": ("单袖质量 (kg)", .01, 3, .01),
    "stiffness": ("布料刚性", 0, 1, .01),
    "damping": ("运动阻尼", 0, 1, .01),
    "friction": ("手臂接触摩擦", 0, 1, .01),
    "pressure": ("袖筒内压", 0, 1, .01),
    "iterations": ("每步求解次数", 1, 64, 1),
    "gravity": ("重力加速度 (m/s²)", 0, 30, .1),
    "gravity_angle": ("重力方向 (°)", -180, 180, 1),
}


class DebugPanel:
    def __init__(self, root, player):
        self.root = root
        self.player = player
        self.catalog = clothing_catalog()
        self.pending = {}
        self.flush_timer = None
        self.combos = {}
        self.sliders = {}
        self.sleeve_pending = {}
        self.sleeve_vars = {}
        self.notice = tk.StringVar()
        self.playing = tk.StringVar()
        frame = ttk.Frame(root, padding=12)
        frame.pack(fill='both', expand=True)
        transport = ttk.LabelFrame(frame, text='动作播放', padding=8)
        transport.pack(fill='x')
        for col, (name,label) in enumerate(ACTIONS.items()):
            ttk.Button(transport,text=label,command=lambda n=name:self.call(player.play_action,n)).grid(row=0,column=col,sticky='ew')
            transport.columnconfigure(col,weight=1)
        ttk.Button(transport,text='收势',command=lambda:self.call(player.stop_action)).grid(row=1,column=0,sticky='ew')
        self.pause = ttk.Button(transport,command=self.toggle_pause)
        self.pause.grid(row=1,column=1,sticky='ew')
        ttk.Button(transport,text='单步 1/60 秒',command=lambda:self.clock(step=True)).grid(row=1,column=2,sticky='ew')
        self.rate = ttk.Combobox(transport,state='readonly',width=6,values=('0.25×','0.5×','1×','2×'))
        self.rate.grid(row=1,column=3,sticky='ew')
        self.rate.bind('<<ComboboxSelected>>',lambda _:self.clock(speed=float(self.rate.get()[:-1])))
        ttk.Label(transport,textvariable=self.playing).grid(row=2,column=0,columnspan=4,sticky='w',pady=(6,0))
        self.white = tk.BooleanVar()
        self.fox = tk.BooleanVar(value=True)
        for col, (label, var) in enumerate((("显示全身白模", self.white), ("白模显示狐耳与尾巴", self.fox))):
            ttk.Checkbutton(transport,text=label,variable=var,command=self.model_view).grid(row=3,column=2*col,columnspan=2,sticky='w')
        tabs = ttk.Notebook(frame)
        tabs.pack(fill='both',expand=True,pady=10)
        clothes = ttk.Frame(tabs,padding=10)
        tabs.add(clothes,text='换装')
        clothes.columnconfigure(1,weight=1)
        self.appearances = ("jiuhu", "niangaohu")
        ttk.Label(clothes,text="整套外观").grid(row=0,column=0,sticky="w")
        self.appearance = ttk.Combobox(clothes,state="readonly",values=[NAMES[k] for k in self.appearances])
        self.appearance.grid(row=0,column=1,sticky="ew")
        self.appearance.bind("<<ComboboxSelected>>",lambda _:self.call(player.set_appearance,self.appearances[self.appearance.current()]))
        for i,(slot,label) in enumerate(SLOT_LABELS.items(),1):
            ttk.Label(clothes,text=label).grid(row=i,column=0,sticky='w',padx=(0,12),pady=5)
            combo=ttk.Combobox(clothes,state='readonly',width=18)
            combo.grid(row=i,column=1,sticky='ew',pady=5)
            self.combos[slot]=combo
            self.update_choices(slot)
            combo.bind('<<ComboboxSelected>>',lambda _,s=slot:self.wear(s))
            if slot.startswith('sock_'):
                ttk.Button(clothes,text='换 PNG…',command=lambda s=slot:self.sock_png(s)).grid(row=i,column=2,padx=(6,0))
        ttk.Button(clothes,text='载入衣物文件夹…',command=self.open_item).grid(row=7,column=1,sticky='w',pady=12)
        for title,entries in GROUPS.items():
            page=ttk.Frame(tabs,padding=8)
            tabs.add(page,text=title)
            page.columnconfigure(1,weight=1)
            ttk.Label(page,text='拖动即接管该参数；点击「释放」交回动作控制。').grid(row=0,column=0,columnspan=4,sticky='w',pady=(0,6))
            for i,(key,label,lo) in enumerate(entries,1):
                ttk.Label(page,text=label).grid(row=i,column=0,sticky='w')
                var=tk.DoubleVar()
                number=tk.StringVar()
                slider=ttk.Scale(page,from_=lo,to=1,variable=var,command=lambda v,k=key:self.drag(k,float(v)))
                slider.grid(row=i,column=1,sticky='ew',padx=6)
                ttk.Label(page,textvariable=number,width=6,anchor='e').grid(row=i,column=2)
                release=ttk.Button(page,text='释放',width=5,command=lambda k=key:self.release([k]))
                release.grid(row=i,column=3,pady=1)
                self.sliders[key]=(var,number,release)
            ttk.Button(page,text='释放全部手动参数',command=lambda:self.release(self.sliders)).grid(
                row=len(entries)+1,column=0,columnspan=4,sticky='w',pady=7)
        sleeve_page = ttk.Frame(tabs, padding=10)
        tabs.add(sleeve_page, text='酒狐衣袖')
        sleeve_page.columnconfigure(1, weight=1)
        self.sleeve_status = tk.StringVar()
        ttk.Label(sleeve_page, textvariable=self.sleeve_status).grid(row=0, columnspan=2, sticky='w')
        for row, (key, (label, low, high, step)) in enumerate(SLEEVE_CONTROLS.items(), 1):
            ttk.Label(sleeve_page, text=label).grid(row=row, column=0, sticky='w')
            value = tk.DoubleVar()
            self.sleeve_vars[key] = value
            tk.Scale(sleeve_page, orient='horizontal', from_=low, to=high, resolution=step,
                     variable=value, showvalue=False, highlightthickness=0,
                     command=lambda v, k=key: self.drag_sleeve(k, v)).grid(row=row, column=1, sticky='ew')
            ttk.Label(sleeve_page, textvariable=value, width=5, anchor="e").grid(row=row, column=2)
        ttk.Label(sleeve_page, text='重力 0° 向下，+90° 向左。\n修改刚性或求解次数会保留布形，重新起算速度。').grid(row=9, columnspan=3, sticky='w')
        ttk.Button(sleeve_page, text='恢复衣袖默认参数', command=self.reset_sleeves).grid(
            row=10, columnspan=2, sticky='w', pady=6)
        ttk.Label(frame,textvariable=self.notice,wraplength=415).pack(anchor='w')
        self.refresh()

    def model_view(self):
        self.call(self.player.command,'model_view',white=self.white.get(),fox=self.fox.get())

    def update_choices(self,slot):
        self.combos[slot]['values']=[f'{NAMES.get(s,s)} · {s}' for s in self.catalog[slot]]

    def call(self,func,*args,**kwargs):
        try:
            reply=func(*args,**kwargs)
        except (ValueError,OSError) as e:
            self.notice.set(str(e))
            return None
        self.notice.set('')
        return reply

    def wear(self,slot):
        style=list(self.catalog[slot])[self.combos[slot].current()]
        self.call(self.player.wear,slot,style,self.catalog)

    def open_item(self):
        folder=filedialog.askdirectory(parent=self.root,initialdir=ROOT/'examples')
        if folder:
            result=self.call(self.player.load_item,folder)
            if result:
                meta=json.loads((Path(folder)/'item.json').read_text(encoding='utf-8'))
                self.catalog[meta['slot']][meta['style']]=Path(folder)
                self.update_choices(meta['slot'])

    def sock_png(self,slot):
        path=filedialog.askopenfilename(parent=self.root,filetypes=[('透明 PNG','*.png')],initialdir=ROOT/'templates')
        if path:
            style=self.player.command('debug_state')['outfit'][slot]
            self.call(self.player.load_item_png,slot,style,path)

    def drag(self,key,value):
        self.pending[key]=round(value,2)
        self.sliders[key][1].set(f'{value:.2f}')
        if self.flush_timer is None:
            self.flush_timer=self.root.after(25,self.flush)

    def drag_sleeve(self, key, value):
        self.sleeve_pending[key] = float(value)
        if self.flush_timer is None:
            self.flush_timer = self.root.after(25, self.flush)

    def reset_sleeves(self):
        self.sleeve_pending.clear()
        result = self.call(self.player.command, 'tune_sleeves', reset=True)
        if result:
            for key, value in result['sleeves'].items():
                self.sleeve_vars[key].set(round(value, 2))

    def flush(self):
        self.flush_timer=None
        changes,self.pending=self.pending,{}
        if changes:self.call(self.player.set_pose,**changes)
        changes, self.sleeve_pending = self.sleeve_pending, {}
        if changes:
            self.call(self.player.command, 'tune_sleeves', params=changes)

    def release(self,keys):
        for key in keys:self.pending.pop(key,None)
        self.call(self.player.set_pose,**dict.fromkeys(keys))

    def clock(self,**fields):
        self.call(self.player.command,'debug_clock',**fields)

    def toggle_pause(self):
        self.clock(paused=not self.player.command('debug_state')['paused'])

    def refresh(self):
        try:
            state=self.player.command('debug_state')
        except (ValueError,OSError) as e:
            self.notice.set(f'预览窗口连接已关闭。{e}')
            self.root.after(1200,self.root.destroy)
            return
        self.appearance.current(self.appearances.index(state['appearance']))
        self.sleeve_status.set('双袖同步调节，本次运行有效。' if state['outfit']['top'] == 'jiuhu'
                               else '当前上衣使用其他款式，换回酒狐上衣可预览。')
        for key, value in state['sleeves'].items():
            if key not in self.sleeve_pending and abs(self.sleeve_vars[key].get()-value) > 1e-5:
                self.sleeve_vars[key].set(round(value, 2))
        self.white.set(state['white'])
        self.fox.set(state['fox'])
        names=([state['action']] if state['action'] else [])+list(state['tracks'])
        self.playing.set(' / '.join(ACTIONS[n] for n in names) if names else '待机')
        self.pause.configure(text='继续' if state['paused'] else '暂停')
        self.rate.set(f"{state['speed']:g}×")
        for slot,combo in self.combos.items():
            if state['outfit'][slot] not in self.catalog[slot]:
                self.catalog[slot].update(clothing_catalog()[slot])
                self.update_choices(slot)
            index=list(self.catalog[slot]).index(state['outfit'][slot])
            if combo.current()!=index:combo.current(index)
        for key,(var,label,release) in self.sliders.items():
            if key not in self.pending:
                value=state['pose'][key]
                var.set(value)
                label.set(f'{value:.2f}')
            release.state(['!disabled'] if key in state['manual'] else ['disabled'])
        self.root.after(160,self.refresh)


def main():
    root=tk.Tk()
    root.withdraw()
    root.title('酒狐 / 年糕狐 · 调试面板')
    def choose_engine():
        return filedialog.askopenfilename(parent=root,title='选择 Godot 可执行文件',filetypes=[('Godot','*.exe'),('所有文件','*')])
    height=min(960,root.winfo_screenheight()-105)
    width=min(640,round(height*2/3))
    left=max(0,(root.winfo_screenwidth()-width-495)//2)
    try:
        with shared_player((left+480,45,width,height), choose_engine) as player:
            DebugPanel(root,player)
            root.geometry(f'460x{min(height,670)}+{left}+45')
            root.deiconify()
            root.mainloop()
    except (OSError,RuntimeError) as e:
        messagebox.showerror('Godot 启动失败',str(e),parent=root)

if __name__=='__main__':
    main()
