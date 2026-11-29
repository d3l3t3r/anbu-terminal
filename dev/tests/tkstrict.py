"""A strict stand-in for tkinter: widgets validate their option names (a wrong option is a TclError in real Tk)."""
import sys, types, itertools

class TclError(Exception): pass

COMMON_BTN = {"activebackground","activeforeground","anchor","background","bg","bd","bitmap","borderwidth","command","compound","cursor",
 "disabledforeground","fg","font","foreground","height","highlightbackground","highlightcolor","highlightthickness","image","justify","overrelief",
 "padx","pady","relief","repeatdelay","repeatinterval","state","takefocus","text","textvariable","underline","width","wraplength"}
OPTS = {
 "Frame": {"background","bg","bd","borderwidth","class","colormap","container","cursor","height","highlightbackground","highlightcolor","highlightthickness","padx","pady","relief","takefocus","visual","width"},
 "Label": {"activebackground","activeforeground","anchor","background","bd","bg","bitmap","borderwidth","compound","cursor","disabledforeground","fg","font","foreground","height","highlightbackground","highlightcolor","highlightthickness","image","justify","padx","pady","relief","state","takefocus","text","textvariable","underline","width","wraplength"},
 "Button": COMMON_BTN | {"default"},
 "Checkbutton": (COMMON_BTN - {"repeatdelay","repeatinterval"}) | {"indicatoron","offrelief","offvalue","onvalue","selectcolor","selectimage","tristateimage","tristatevalue","variable"},
 "Radiobutton": (COMMON_BTN - {"repeatdelay","repeatinterval"}) | {"indicatoron","offrelief","selectcolor","selectimage","tristateimage","tristatevalue","value","variable"},
 "Entry": {"background","bd","bg","borderwidth","cursor","disabledbackground","disabledforeground","exportselection","fg","font","foreground","highlightbackground","highlightcolor","highlightthickness","insertbackground","insertborderwidth","insertofftime","insertontime","insertwidth","invalidcommand","invcmd","justify","readonlybackground","relief","selectbackground","selectborderwidth","selectforeground","show","state","takefocus","textvariable","validate","validatecommand","vcmd","width","xscrollcommand"},
 "Canvas": {"background","bd","bg","borderwidth","closeenough","confine","cursor","height","highlightbackground","highlightcolor","highlightthickness","insertbackground","insertborderwidth","insertofftime","insertontime","insertwidth","offset","relief","scrollregion","selectbackground","selectborderwidth","selectforeground","state","takefocus","width","xscrollcommand","xscrollincrement","yscrollcommand","yscrollincrement"},
 "Scrollbar": {"activebackground","activerelief","background","bd","bg","borderwidth","command","cursor","elementborderwidth","highlightbackground","highlightcolor","highlightthickness","jump","orient","relief","repeatdelay","repeatinterval","takefocus","troughcolor","width"},
 "Text": {"autoseparators","background","bd","bg","blockcursor","borderwidth","cursor","endline","exportselection","fg","font","foreground","height","highlightbackground","highlightcolor","highlightthickness","inactiveselectbackground","insertbackground","insertborderwidth","insertofftime","insertontime","insertunfocussed","insertwidth","maxundo","padx","pady","relief","selectbackground","selectborderwidth","selectforeground","setgrid","spacing1","spacing2","spacing3","startline","state","tabs","tabstyle","takefocus","undo","width","wrap","xscrollcommand","yscrollcommand"},
 "Listbox": {"activestyle","background","bd","bg","borderwidth","cursor","disabledforeground","exportselection","fg","font","foreground","height","highlightbackground","highlightcolor","highlightthickness","justify","listvariable","relief","selectbackground","selectborderwidth","selectforeground","selectmode","setgrid","state","takefocus","width","xscrollcommand","yscrollcommand"},
 "Toplevel": {"background","bd","bg","borderwidth","class","colormap","container","cursor","height","highlightbackground","highlightcolor","highlightthickness","menu","padx","pady","relief","screen","takefocus","use","visual","width"},
 "Tk": {"background","bd","bg","borderwidth","cursor","height","highlightbackground","highlightcolor","highlightthickness","menu","padx","pady","relief","takefocus","width"},
}
PACK={"after","anchor","before","expand","fill","side","ipadx","ipady","padx","pady","in_","in"}
GRID={"column","columnspan","in_","in","ipadx","ipady","padx","pady","row","rowspan","sticky"}
TEXT_TAG={"background","bgstipple","borderwidth","elide","fgstipple","font","foreground","justify","lmargin1","lmargin2","lmargincolor","offset","overstrike","relief","rmargin","selectbackground","selectforeground","spacing1","spacing2","spacing3","tabs","tabstyle","underline","underlinefg","wrap"}
CANVAS_TEXT={"anchor","angle","fill","font","justify","state","tags","text","width","activefill","disabledfill"}
IMG={"anchor","image","state","tags","activeimage","disabledimage"}
_ids=itertools.count(1)
CALLS=[]   # (method, args) of interest for tests

class Var:
    def __init__(self,master=None,value=None,name=None): self.v=value; self.cb=[]
    def get(self): return self.v
    def set(self,v):
        self.v=v
        for c in list(self.cb): c()
    def trace_add(self,mode,fn): self.cb.append(fn); return "t"
class StringVar(Var):
    def __init__(self,master=None,value="",name=None): super().__init__(master,value,name)
class BooleanVar(Var):
    def __init__(self,master=None,value=False,name=None): super().__init__(master,bool(value),name)

class Misc:
    def _validate_opts(self, opts, where):
        allowed=OPTS[self._kind]
        for k in opts:
            if k not in allowed: raise TclError(f'unknown option "-{k}" for {self._kind} {where}')
    def __init__(self, master=None, **kw):
        self.master=master; self._kind=next(c.__name__ for c in type(self).__mro__ if c.__name__ in OPTS)
        self._validate_opts(kw,"constructor"); self._cfg=dict(kw); self._binds={}; self.children=[]; self._after_jobs={}
        self._exists=True; self._packed=None
        if master is not None and hasattr(master,"children"): master.children.append(self)
    def configure(self, cnf=None, **kw):
        if isinstance(cnf,dict): kw={**cnf,**kw}
        if cnf is not None and not isinstance(cnf,dict): return self._cfg.get(cnf)
        self._validate_opts(kw,"configure"); self._cfg.update(kw)
    config=configure
    def __setitem__(self,k,v): self.configure(**{k:v})
    def __getitem__(self,k): return self._cfg.get(k,"normal" if k=="state" else "")
    def cget(self,k): return self[k]
    def bind(self,seq,fn=None,add=None): self._binds.setdefault(seq,[]).append(fn); return "b"
    def unbind(self,*a): pass
    def bind_all(self,seq,fn=None,add=None): return "b"
    def unbind_all(self,seq): pass
    def after(self,ms,fn=None,*a): i=next(_ids); self._after_jobs[i]=(ms,fn,a); return f"after#{i}"
    def after_cancel(self,i): self._after_jobs.pop(int(str(i).split('#')[-1]),None)
    def winfo_exists(self): return self._exists
    def winfo_width(self): return 400
    def winfo_height(self): return 300
    def winfo_reqheight(self): return 300
    def winfo_manager(self): return self._packed[0] if self._packed else ""
    def winfo_toplevel(self):
        w=self
        while getattr(w,"master",None) is not None: w=w.master
        return w
    def winfo_reqwidth(self): return 300
    def winfo_rootx(self): return 100
    def winfo_rooty(self): return 100
    def winfo_x(self): return 50
    def winfo_y(self): return 50
    def winfo_screenwidth(self): return 1920
    def winfo_screenheight(self): return 1080
    def winfo_children(self): return list(self.children)
    def register(self,fn): return f"reg{next(_ids)}"
    def focus_set(self): pass
    focus_force=focus_set
    def lift(self): pass
    def update_idletasks(self): pass
    def destroy(self): self._exists=False
    def clipboard_clear(self): self._clip=""
    def clipboard_append(self,t): self._clip=getattr(self,"_clip","")+t
    def invoke(self):
        cmd=self._cfg.get("command")
        if cmd and self._cfg.get("state","normal")!="disabled": cmd()
    def _geo(self,allowed,kw,name):
        for k in kw:
            if k not in allowed: raise TclError(f'bad option "-{k}" for {name}')
    def pack(self,**kw): self._geo(PACK,kw,"pack"); self._packed=("pack",kw)
    pack_configure=pack
    def pack_forget(self): self._packed=None
    def pack_propagate(self,flag=True): pass
    def grid(self,**kw): self._geo(GRID,kw,"grid"); self._packed=("grid",kw)
    grid_configure=grid
    def grid_forget(self): self._packed=None
    grid_remove=grid_forget
    def grid_propagate(self,flag=True): pass
    def grid_columnconfigure(self,i,**kw):
        for k in kw:
            if k not in {"weight","minsize","pad","uniform"}: raise TclError("bad grid option")
    grid_rowconfigure=grid_columnconfigure
    def place(self,**kw): self._packed=("place",kw)
    def tag_lower(self,*a): pass
class Frame(Misc): pass
class Label(Misc): pass
class Button(Misc): pass
class Checkbutton(Misc): pass
class Radiobutton(Misc): pass
class Entry(Misc):
    def insert(self,i,t): pass
    def delete(self,a,b=None): pass
class Scrollbar(Misc):
    def set(self,*a): pass
class Listbox(Misc):
    def __init__(self,*a,**k): super().__init__(*a,**k); self.items=[]; self.sel=None
    def insert(self,i,t): self.items.append(t)
    def selection_clear(self,a,b=None): self.sel=None
    def selection_set(self,i): self.sel=i
    def curselection(self): return () if self.sel is None else (self.sel,)
    def activate(self,i): pass
    def see(self,i): pass
class Text(Misc):
    def __init__(self,*a,**k): super().__init__(*a,**k); self.content=[]; self.marks={}; self.tags={}
    def insert(self,i,t,*tags): self.content.append((t,tags))
    def tag_configure(self,tag,**kw):
        for k in kw:
            if k not in TEXT_TAG: raise TclError(f'bad text tag option "-{k}"')
        self.tags[tag]=kw
    def mark_set(self,n,i): self.marks[n]=i
    def mark_gravity(self,n,g=None): pass
    def tag_bind(self,tag,seq,fn=None,add=None): self.tags.setdefault(tag+'#binds',{})[seq]=fn
    def yview(self,*a): CALLS.append(("text.yview",a))
    def index(self,i): return "1.0"
    def see(self,i): pass
    def delete(self,a,b=None): self.content=[]
    def get(self,a,b=None): return "".join(t for t,_ in self.content)
    def search(self,pattern,index,nocase=0,stopindex=None,**kw):
        txt="".join(t for t,_ in self.content); i=(txt.lower() if nocase else txt).find(pattern.lower() if nocase else pattern)
        CALLS.append(("text.search",pattern)); return "" if i<0 else f"1.{i}"
    def tag_add(self,tag,a,b=None): CALLS.append(("text.tag_add",tag,a,b))
    def tag_remove(self,tag,a,b=None): pass
class Canvas(Misc):
    def __init__(self,*a,**k): super().__init__(*a,**k); self.items={}; self._bbox={}
    def create_text(self,x,y,**kw):
        for k in kw:
            if k not in CANVAS_TEXT: raise TclError(f'bad canvas text option "-{k}"')
        i=next(_ids); self.items[i]={"type":"text","xy":(x,y),**kw}; return i
    def create_image(self,x,y,**kw):
        for k in kw:
            if k not in IMG: raise TclError(f'bad canvas image option "-{k}"')
        i=next(_ids); self.items[i]={"type":"image",**kw}; return i
    def create_polygon(self,*coords,**kw):
        for k in kw:
            if k not in {"fill","outline","smooth","width","tags","splinesteps","joinstyle","state","stipple","dash"}: raise TclError(f'bad canvas polygon option "-{k}"')
        i=next(_ids); self.items[i]={"type":"polygon","coords":coords,**kw}; return i
    def create_oval(self,x0,y0,x1,y1,**kw):
        for k in kw:
            if k not in {"fill","outline","width","tags","state","stipple","dash"}: raise TclError(f'bad canvas oval option "-{k}"')
        i=next(_ids); self.items[i]={"type":"oval","box":(x0,y0,x1,y1),**kw}; return i
    def create_line(self,*coords,**kw):
        for k in kw:
            if k not in {"fill","width","tags","state","capstyle","joinstyle","smooth","splinesteps","dash","arrow"}: raise TclError(f'bad canvas line option "-{k}"')
        i=next(_ids); self.items[i]={"type":"line","coords":coords,**kw}; return i
    def create_rectangle(self,x0,y0,x1,y1,**kw):
        for k in kw:
            if k not in {"fill","outline","width","tags","state","stipple","dash"}: raise TclError(f'bad canvas rectangle option "-{k}"')
        i=next(_ids); self.items[i]={"type":"rectangle","box":(x0,y0,x1,y1),**kw}; return i
    def create_window(self,xy,**kw): i=next(_ids); self.items[i]={"type":"window",**kw}; return i
    def delete(self,*what):
        for w in what:
            if isinstance(w,int): self.items.pop(w,None)
            else: self.items={k:v for k,v in self.items.items() if w not in (v.get("tags") or "") and v.get("tags")!=w}
    def bbox(self,i):
        it=self.items.get(i)
        if not it: return None
        if it["type"]=="text":
            # rough wrap model: 7 px per char, 16 px per line
            width=it.get("width") or 10**6; cols=max(1,int(width//7)); txt=it.get("text","")
            lines=sum(max(1,-(-len(l)//cols)) for l in txt.split("\n")) if txt else 1
            x,y=it["xy"]; return (int(x),int(y),int(x)+min(len(txt)*7,int(width)),int(y)+16*lines)
        return (0,0,10,10)
    def coords(self,i,*xy): pass
    def move(self,tag,dx,dy): CALLS.append(("canvas.move",tag,dx,dy))
    def tag_raise(self,*a): pass
    def find_withtag(self,tag): return [k for k,v in self.items.items() if v.get('tags') and tag in v['tags']]
    def itemconfigure(self,i,**kw):
        if isinstance(i,str):                      # a tag: every item that carries it (real Tk does the same)
            for v in self.items.values():
                if v.get("tags")==i: v.update(kw)
        else: self.items.get(i,{}).update(kw)
    def yview(self,*a): pass
    def yview_scroll(self,n,what): pass
class Toplevel(Misc):
    def title(self,t=None): self._title=t
    def iconbitmap(self,bitmap=None,default=None): CALLS.append(('iconbitmap',bitmap,default))
    def wm_frame(self): return '0x1a2b3c'
    def geometry(self,g=None): self._geometry=g
    def minsize(self,*a): pass
    def transient(self,m=None): pass
    def protocol(self,n,f): pass
    def wm_overrideredirect(self,f): pass
    def wm_geometry(self,g): pass
    def grab_set(self): pass
class Tk(Toplevel):
    def mainloop(self): pass

def make_modules():
    tk=types.ModuleType("tkinter")
    for n,c in dict(Tk=Tk,Frame=Frame,Label=Label,Button=Button,Checkbutton=Checkbutton,Radiobutton=Radiobutton,Entry=Entry,Scrollbar=Scrollbar,
                    Listbox=Listbox,Text=Text,Canvas=Canvas,Toplevel=Toplevel,StringVar=StringVar,BooleanVar=BooleanVar,TclError=TclError).items(): setattr(tk,n,c)
    mb=types.ModuleType("tkinter.messagebox"); mb.calls=[]
    for n in ("showerror","showwarning","showinfo","askyesno"):
        setattr(mb,n,(lambda name: (lambda *a,**k: (mb.calls.append((name,a)), True)[1]))(n))
    font=types.ModuleType("tkinter.font")
    class Font:
        def __init__(self,*a,**k): pass
        def metrics(self,what=None): return 16
        def measure(self,t): return 7*len(t)
    font.Font=Font; tk.font=font; tk.messagebox=mb
    sys.modules.update({"tkinter":tk,"tkinter.messagebox":mb,"tkinter.font":font})
    return tk,mb
