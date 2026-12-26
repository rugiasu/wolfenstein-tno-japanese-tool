"""日本語化ツールの画面。実際の処理は tno_tool.py が行う"""
import os,sys,time,queue,ctypes,traceback
import multiprocessing as mp
import tno_tool as t
def build():
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    try:ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:pass
    K=t.known();J=[None,None,None]
    w=tk.Tk();w.title('The New Order 国際版 日本語化ツール  v'+t.VER);w.resizable(False,False);k=w.winfo_fpixels('1i')/96;px=lambda n:int(n*k)
    F=('Yu Gothic UI',10);B=('Yu Gothic UI',10,'bold');st=ttk.Style();st.configure('.',font=F);st.configure('Run.TButton',font=('Yu Gothic UI',12,'bold'),padding=px(8))
    f=ttk.Frame(w,padding=px(16));f.grid();f.columnconfigure(0,weight=1)
    ttk.Label(f,text='国際版(英語音声)を下地にして、日本語版から取り出した音声と字幕を入れます。映像やマップは変わりません。').grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,px(12)))
    V={k:tk.StringVar() for k in('game','jp')};M=tk.StringVar(value='a');S={};BT=[];ok={'game':False,'jp':False};voice=[False]
    def judge(key,g):
        """選ばれたフォルダを調べ、(使えるか, 説明) を返す"""
        if not g:return False,'「選択」を押して、フォルダを選んでください'
        if key=='game':
            voice[0]=False
            if t.isgame(g) and not t.same(g,V['jp'].get() or t.HERE) and t.pending(g):return True,'前回の途中で止まったファイルがあります。「実行」を押すと続きを行います'
        n=t.kind(g,K)
        if key=='game':
            if n=='jp':return False,'日本語版のようです。上下が逆ではありませんか?'
            if n=='none':return False,'ゲームのフォルダではないようです(中に base フォルダがある場所を選んでください)'
            if n=='unknown':return False,'対応していない版です。Steamで整合性を確認してから選び直してください'
            try:
                m,voice[0]=t.current(g,K);return True,'国際版を確認しました。今の状態: '+({'c':'元のまま(英語音声 + 英語字幕)'}.get(m) or (t.MODES[m][0] if m else '途中まで日本語です(実行すると続きを行います)'))
            except (t.Stop,OSError) as e:return False,str(e).split('\n')[0]
        if V['game'].get() and os.path.normcase(os.path.realpath(g))==os.path.normcase(os.path.realpath(V['game'].get())):return False,'上と同じフォルダです。日本語版のフォルダを選んでください'
        if n=='ww':return False,'国際版のようです。上下が逆ではありませんか?'
        if n=='none':return False,'ゲームのフォルダではないようです(中に base フォルダがある場所を選んでください)'
        return (True,'日本語版を確認しました') if n=='jp' else (False,'対応していない版です')
    def show(key,g):
        V[key].set(g or '');ok[key],m=judge(key,g);S[key].configure(text=('✓ ' if ok[key] else '● ')+m,foreground='#1a7f37' if ok[key] else '#b42318');refresh()
    def choose(key,title):
        d=filedialog.askdirectory(parent=w,title=title,initialdir=V[key].get() or None,mustexist=True)
        if d:
            g=os.path.normpath(t.top(d));show(key,g)
            if key=='game' and V['jp'].get():show('jp',V['jp'].get()) # 上下を入れ替えたときに判定し直す
    for i,(key,name,sub) in enumerate((('game','適用するゲームフォルダ(国際版・WW)','Steamの国際版。ここに日本語が入ります'),('jp','日本語版のゲームフォルダ','音声と字幕の取り出し元。読むだけで、変えません'))):
        r=1+i*3;ttk.Label(f,text=name,font=B).grid(row=r,column=0,sticky='w');ttk.Label(f,text=sub,foreground='#666').grid(row=r,column=0,sticky='e')
        ttk.Entry(f,textvariable=V[key],state='readonly',width=78).grid(row=r+1,column=0,sticky='we',pady=px(3))
        b=ttk.Button(f,text='選択...',command=lambda key=key,name=name:choose(key,name+'を選んでください'));b.grid(row=r+1,column=1,padx=(px(8),0));BT.append(b);S[key+'_btn']=b
        S[key]=ttk.Label(f,text='');S[key].grid(row=r+2,column=0,columnspan=2,sticky='w',pady=(0,px(12)))
    g=ttk.LabelFrame(f,text='どうしますか',padding=px(10));g.grid(row=10,column=0,columnspan=2,sticky='we');
    for v,x in(('a','日本語音声 + 日本語字幕'),('b','英語音声 + 日本語字幕')):
        b=ttk.Radiobutton(g,text=x,value=v,variable=M,command=lambda:refresh());b.pack(anchor='w',pady=px(2));BT.append(b)
    note=ttk.Label(f,text='',foreground='#b42318',wraplength=px(640),justify='left');note.grid(row=11,column=0,columnspan=2,sticky='w',pady=(px(6),0))
    ttk.Label(f,text='・始める前にゲームを終了し、終わるまで起動しないでください。日本語音声は6分ほどかかります。\n・ゲーム内の言語は「英語」のままにしてください。\n・元に戻すときは、Steamの「ゲームファイルの整合性を確認」を使います。\n・一時ファイルは Start.cmd と同じ場所に作り、終わるとすべて消します。',foreground='#444').grid(row=12,column=0,columnspan=2,sticky='w',pady=(px(4),px(10)))
    z=ttk.Frame(f);z.grid(row=13,column=0,columnspan=2,sticky='we');z.columnconfigure(0,weight=1)
    run=ttk.Button(z,text='実行',style='Run.TButton',command=lambda:stop() if busy[0] else start());run.grid(row=0,column=0,sticky='we')
    bar=ttk.Progressbar(f,maximum=100);bar.grid(row=14,column=0,columnspan=2,sticky='we',pady=(px(10),px(4)));msg=ttk.Label(f,text='',wraplength=px(640),justify='left');msg.grid(row=15,column=0,columnspan=2,sticky='w')
    busy=[False];halt=[False];leave=[False]
    def refresh():
        no=ok['game'] and voice[0] and M.get()=='b';note.configure(text='今は日本語音声が入っています。英語音声にするには、先にSteamの「ゲームファイルの整合性を確認」で国際版に戻してください。' if no else '')
        run.configure(text=('中止しています...' if halt[0] else '中止') if busy[0] else '実行',state='normal' if (not halt[0] if busy[0] else ok['game'] and ok['jp'] and not no) else 'disabled')
        for b in BT:b.configure(state='disabled' if busy[0] else 'normal')
    def stop():
        if busy[0] and not halt[0] and messagebox.askokcancel('中止','作業を中止しますか?\n作りかけのファイルは消します。',parent=w):halt[0]=busy[0];J[1] and J[1].set();refresh()
    def start():
        m=M.get()
        if not messagebox.askokcancel('確認',f'「{t.MODES[m][0]}」を実行します。\n\n変更するフォルダ:\n{V["game"].get()}\n\nゲームは終了していますか?',parent=w):return
        busy[0]=True;halt[0]=False;refresh();msg.configure(text='準備しています...',foreground='#222');bar.configure(value=0)
        J[0]=mp.Queue();J[1]=mp.Event();T0[:]=[time.time(),''];J[2]=mp.Process(target=t.worker,args=(J[0],J[1],V['game'].get(),V['jp'].get(),m),daemon=True);J[2].start()
    T0=[0,'']
    def end(good,x):
        busy[0]=halt[0]=False;bar.configure(value=100 if good else 0);show('game',V['game'].get());msg.configure(text=x,foreground='#1a7f37' if good else '#b42318')
        (messagebox.showinfo if good else messagebox.showerror)('終わりました' if good else '止まりました',x,parent=w)
        if leave[0]:w.destroy()
    def poll():
        e=None
        if busy[0] and J[0]:
            dead=not J[2].is_alive()
            try:
                while True:
                    e=J[0].get_nowait()
                    if e[0]=='end':break
            except queue.Empty:pass
            if e and e[0]=='prog':
                _,i,n,x=e
                if T0[1]!=x:T0[:]=[time.time(),x]
                s=time.time()-T0[0];z=s*(n-i)/i if i and s>8 else 0;bar.configure(value=100*i/n);msg.configure(text=f'{x}... {100*i/n:.0f}%'+(f'   残り 約{z/60:.0f}分' if z>90 else '   残り 1分ほど' if z else ''))
            elif e:end(*e[1:])
            elif dead:end(False,'作業が途中で終わりました。もう一度実行すると、残りだけを行います。')
        try:w.after(200,poll)
        except tk.TclError:pass
    def close():
        if not busy[0]:return w.destroy()
        stop()
        if halt[0]:leave[0]=True # 止まったら閉じる
    w.protocol('WM_DELETE_WINDOW',close)
    if os.path.isdir(t.TEMP) and not t.left():t.cleanup() # 前回の作りかけが残っていれば消す
    try:g0=t.find_game()
    except Exception:g0=None
    show('game',g0);show('jp','');poll();w.ui=dict(S=S,M=M,run=run,msg=msg,bar=bar,V=V,ok=ok,busy=busy,choose=choose,refresh=refresh,start=start,stop=stop,note=note,close=close,fd=filedialog,mb=messagebox);return w
if __name__=='__main__':
    mp.freeze_support()
    try:build().mainloop()
    except Exception:ctypes.windll.user32.MessageBoxW(0,traceback.format_exc()[-1500:],'日本語化ツール',0x10)
