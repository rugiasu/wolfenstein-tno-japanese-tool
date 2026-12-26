"""Wolfenstein: The New Order 国際版(Steam) 日本語化ツール
手元の日本語版から音声・字幕を取り出し、国際版の英語の枠へ入れる。映像・マップ・モデルには触れない。
進め方: 1ファイルずつ、作る -> 読み直して照合 -> 置き換える -> 一時ファイルを消す、を繰り返す。
軽さ: 処理は1本だけ。CPUもディスクも低い優先度で動かす。ファイルを丸ごと読み込まず、少しずつ流す。変えない部分は、そのまま写す。
一時ファイルは Start.cmd と同じ場所の TEMP だけに作り、終わるとフォルダごと消す。ほかには何も残さない。
途中で止まっても、次の実行でどこまで済んだかを見分け、残りだけを行う。
順番: english.streamed を最初に入れる。元の音声の後ろに日本語を足した形なので、残りが元のままでも食い違わない。"""
import sys,os,ctypes,json,struct,zlib,hashlib,re,shutil,subprocess,argparse,time
HERE=os.path.dirname(os.path.abspath(__file__));TEMP=os.path.join(HERE,'作業中_終わると消えます');PART='.作成中'
VER='1.3';AL=4096;APP='201810';BUF=1<<21
MODES={'a':('日本語音声 + 日本語字幕',1,1),'b':('英語音声 + 日本語字幕',0,1),'c':('元の国際版',0,0)} # c は状態の表示だけに使う
RADIO={f'generated/sound/vo/english/fergus/ev/ev_c01_crossbattlefieldmoveout{n}_fergus_radio_vorbis.bsnd':f'generated/sound/vo/english/fergus/ev/ev_c01_crossbattlefieldmoveout{n}_fergus_vorbis.bsnd' for n in(150,151)}
DECL=('vo','tungshell_new')
class Stop(Exception):pass
class Cancel(Exception):pass
STEAM='Steamの「ゲームファイルの整合性を確認」で国際版に戻してから、もう一度実行してください。'
progress=lambda done,total,what:None # 画面側が進み具合(バイト数)を受け取る
cancel=lambda:False                  # 画面側が中止を伝える
def background():
    """このプロセスのCPU・ディスク・メモリの優先度を下げる(Windowsのバックグラウンド動作)"""
    k=ctypes.windll.kernel32;k.GetCurrentProcess.restype=ctypes.c_void_p;k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()),0x00100000)
class Pace:
    """読み書きの合間に休む。続けて使うのは時間の約8割まで"""
    def __init__(s):s.t=time.perf_counter();s.done=s.total=0;s.what='';s.last=0
    def step(s,n=0):
        if cancel():raise Cancel
        s.done+=n;t=time.perf_counter()
        if t-s.t>.1:time.sleep(min(.25*(t-s.t),.2));s.t=time.perf_counter()
        if t-s.last>.3 and s.total:s.last=t;progress(min(s.done,s.total),s.total,s.what)
PACE=Pace()
def sha(b):return hashlib.sha256(b).hexdigest()
def rd(p):
    with open(p,'rb') as f:return f.read()
def fsha(p,step=lambda n:None):
    h=hashlib.sha256()
    with open(p,'rb',0) as f:
        while b:=f.read(BUF):h.update(b);step(len(b))
    return h.hexdigest()
def jload(p):return json.loads(rd(p))
def known():return jload(os.path.join(HERE,'known.json'))
class Out:
    """一時ファイルへ少しずつ書く。ためすぎないよう、64MBごとにディスクへ流す"""
    def __init__(s,n):
        s.n=n;s.q=os.path.join(TEMP,n);os.makedirs(os.path.dirname(s.q),exist_ok=True);s.f=open(s.q+PART,'wb',0);s.buf=[];s.m=s.pos=s.dirty=0
    def write(s,b):
        s.buf.append(b);s.m+=len(b);s.pos+=len(b)
        if s.m>=BUF:s.flush()
    def flush(s):
        if s.m:s.f.write(b''.join(s.buf));s.dirty+=s.m;PACE.step(s.m)
        s.buf=[];s.m=0
        if s.dirty>=1<<26:os.fsync(s.f.fileno());s.dirty=0
    def copy(s,f,a,b):
        """元のファイルの a から b までを、そのまま写す"""
        f.seek(a)
        while a<b:
            d=f.read(min(b-a,BUF))
            if not d:raise Stop('途中でファイルが終わりました: '+s.n)
            s.write(d);a+=len(d)
    def close(s):
        if s.f:s.f.close();s.f=None
    def done(s,goal):
        s.flush();os.fsync(s.f.fileno());s.close()
        if fsha(s.q+PART,PACE.step)!=goal:return False
        os.replace(s.q+PART,s.q);return True # ここから先は「完成品」。置き換えの途中で止まっても、これがあれば直せる
def place(game,n):
    """完成品をゲームのファイルと置き換える"""
    a,b=os.path.join(TEMP,n),os.path.join(game,'base',n)
    try:
        os.replace(a,b);subprocess.run(['icacls',b,'/reset','/q'],creationflags=0x08000000,stdin=subprocess.DEVNULL,capture_output=True) # アクセス権をゲームのフォルダに合わせる
        return
    except OSError as e:
        if e.winerror!=17:raise
    with open(a,'rb',0) as f,open(b,'r+b',0) as g: # 別のドライブなら写す。ここは途中で止めない
        m=0
        while d:=f.read(BUF):
            g.write(d);m+=len(d)
            if m>=1<<26:os.fsync(g.fileno());m=0
        g.truncate();os.fsync(g.fileno())
    if fsha(a)!=fsha(b):raise Stop('ゲームのフォルダへ書いた内容が一致しません: '+n)
    os.remove(a)
def want(mode,n):
    _,voice,text=MODES[mode]
    if n.startswith('chunk0.'):return {(1,1):'a',(0,1):'b',(0,0):'ww'}[voice,text]
    return 'jp' if voice else 'ww'
# ---- chunk ----
def parse(b):
    n,=struct.unpack_from('>I',b,0x24);o=0x28;R=[]
    for _ in range(n):
        i,=struct.unpack_from('>I',b,o);o+=4;s=[]
        for _ in range(3):
            l,=struct.unpack_from('<I',b,o);o+=4;s.append(b[o:o+l].decode('utf-8'));o+=l
        off,sz,zs,nx=struct.unpack_from('>IIII',b,o);o+=16
        x=[b[o+24*k:o+24*k+24] for k in range(nx)];o+=24*nx;R.append((i,*s,off,sz,zs,x,b[o:o+5]));o+=5
    if o!=len(b):raise Stop('目次を最後まで読めません')
    return R
def ser(R,head):
    o=bytearray(head)
    for i,a,b,c,off,s,z,x,t in R:
        o+=struct.pack('>I',i)
        for q in(a,b,c):q=q.encode('utf-8');o+=struct.pack('<I',len(q))+q
        o+=struct.pack('>IIII',off,s,z,len(x))+b''.join(x)+t
    return bytes(o)
def deflate(b):
    o=zlib.compressobj(9,zlib.DEFLATED,-15);d=o.compress(b)+o.flush(zlib.Z_SYNC_FLUSH);return d if len(d)<len(b) else b
def table(b):
    if b[:4]!=b'"VTR':raise Stop('口の動きの形式が違います')
    n,=struct.unpack_from('>I',b,4);return [[b[8+24*i:24+24*i],*struct.unpack_from('>II',b,24+24*i)] for i in range(n)]
def jp_read(jp,K,chunks):
    """日本語版から必要な項目だけを、ファイルの並び順に取り出す(圧縮されたまま持つ)"""
    S={};V={};T={};A=[]
    for c in chunks:
        p=os.path.join(jp,'base',f'chunk{c}.');ib=rd(p+'index');W=[]
        if sha(ib)!=K['jp'][f'chunk{c}.index']:raise Stop(f'日本語版の chunk{c}.index が、このツールの知っている日本語版と違います。日本語版の場所を確かめてください。')
        for x in parse(ib):
            if x[1]=='sample' and x[7][0][:8]==b'japanese' and x[3] not in S:d=S;S[x[3]]=0
            elif x[1]=='voicetrack' and x[3] not in V:d=V;V[x[3]]=0
            elif c==0 and (x[3]=='strings/japanese.lang' or x[3] in[f'generated/decls/swfresource/{n}_japanese.decl' for n in DECL]):d=T
            else:continue
            W.append((x[4],x[6],x[5],d,x[3],x[7][0][16:] if d is S else None))
        W.sort(key=lambda x:x[0]);A.append((p+'resources',W))
    PACE.what='日本語版を読んでいます';PACE.total=sum(len(W) for _,W in A);PACE.done=0
    for p,W in A:
        with open(p,'rb',1<<20) as f:
            for o,z,n,d,k,e in W:
                f.seek(o);b=f.read(z);d[k]=(b,n,e)
                PACE.step(1)
    return S,V,T
def raw(b,n):return b if len(b)==n else zlib.decompressobj(-15).decompress(b)
def do_chunk(c):
    """国際版からも、英語音声 + 日本語字幕の状態からも作れる(字幕は同じ内容で入れ直すだけになる)"""
    G=CX['game'];_,voice,text=MODES[CX['mode']];S,V,T,base,sil,silbase=CX['X'];ib=rd(os.path.join(G,'base',f'chunk{c}.index'));R=parse(ib);N=[];p=os.path.join(G,'base',f'chunk{c}.resources');L=os.path.getsize(p);o=Out(f'chunk{c}.resources');keep=0
    with open(p,'rb',1<<16) as f:
        try:
            read=lambda x:raw((f.seek(x[4]),f.read(x[6]))[1],x[5])
            for k,x in enumerate(R):
                end=R[k+1][4] if k+1<len(R) else L;new=None;ext=x[7]
                if voice and x[1]=='sample' and ext and ext[0][:7]==b'english':
                    n=x[3];hdr=None
                    if n in S or n in RADIO:q=S[RADIO.get(n,n)];s0,s=struct.unpack('>II',q[2]);off=base+s0;hdr=raw(q[0],q[1])[32:74]
                    else:off,s=silbase+sil[n][0],sil[n][1]
                    b=bytearray(read(x));h,=struct.unpack_from('>I',b,28)
                    if hdr is None:hdr=b[h:h+16]+struct.pack('>I',s)+b[h+20:h+42]
                    struct.pack_into('>I',b,24,s);b[h:h+42]=hdr;new=bytes(b);ext=[ext[0][:16]+struct.pack('>II',off,s)]+list(ext[1:])
                elif voice and x[1]=='voicetrack':
                    b=read(x);t=table(b)
                    if t[0][0][:7]!=b'english':raise Stop('口の動きの並びが違います')
                    d=raw(*V[x[3]][:2]);q=table(d);Y=[d[q[0][2]:q[0][2]+q[0][1]]]+[b[u:u+s] for _,s,u in t[1:]];pos=8+24*len(t);h=b[:8]
                    for (n,_,_),y in zip(t,Y):h+=n+struct.pack('>II',len(y),pos);pos+=len(y)
                    new=h+b''.join(Y)
                elif text and c==0 and x[3]=='strings/english.lang':new=raw(*T['strings/japanese.lang'][:2])
                elif text and c==0 and x[1]=='swfresource' and x[2] in DECL:new=raw(*T[f'generated/decls/swfresource/{x[2]}_japanese.decl'][:2])
                if new is None:N.append((*x[:4],o.pos+x[4]-keep,*x[5:]));continue
                o.copy(f,keep,x[4]);keep=end;off=o.pos # 変えない部分は、まとめてそのまま写す
                d=new if x[5]==x[6] and x[1]=='file' else deflate(new);slot=end-x[4];o.write(d)
                if k+1<len(R):o.write(bytes(slot-len(d)) if len(d)<=slot else bytes(-o.pos%16))
                N.append((*x[:4],off,len(new),len(d),ext,x[8]))
            o.copy(f,keep,L);ok=o.done(CX['goal'][o.n])
        finally:o.close()
    if ok:
        i=Out(f'chunk{c}.index')
        try:i.write(ser(N,ib[:40]));ok=i.done(CX['goal'][i.n])
        finally:i.close()
    if not ok:raise wrong(f'chunk{c}.resources')
    return [f'chunk{c}.resources',f'chunk{c}.index'] # 中身が先、目次が後
def wrong(n):
    """作った結果が想定と違ったとき、元のどちらが違うのかを調べて伝える"""
    h=fsha(os.path.join(CX['game'],'base',n),PACE.step)
    if not any(h==x[0] for s,v in CX['known']['out'][n].items() if s in('ww','b') for x in v):return Stop('国際版の中身が想定と違います: '+n+'\n'+STEAM)
    return Stop('日本語版の中身が想定と違います。日本語版の場所を確かめてください: '+n)
# ---- 動画 (Bink 2) ----
class Bik:
    """必要なコマだけを順に読む"""
    def __init__(s,f):
        s.f=f;s.size=os.fstat(f.fileno()).st_size;b=f.read(1<<16);_,s.fr,s.lg,_,s.w,s.h,s.fn,s.fd,s.fl,s.na=struct.unpack('<10I',b[4:44]);o=44+4*(b[:4] in(b'KB2i',b'KB2j',b'KB2k'));s.pre=o
        s.maxp=struct.unpack_from(f'<{s.na}I',b,o);s.rates=[b[o+4*s.na+4*i:][:4] for i in range(s.na)];s.ids=list(struct.unpack_from(f'<{s.na}I',b,o+8*s.na))
        s.tab=o+12*s.na;s.data=s.tab+4*(s.fr+1);s.head=b[:s.tab]
        if s.data>len(b):b+=f.read(s.data-len(b))
        s.off=struct.unpack_from(f'<{s.fr+1}I',b,s.tab)
        if s.data!=s.off[0]&~1 or s.off[-1]&~1!=s.size:raise Stop('動画の形式が違います')
    def frame(s,k,video=True):
        """(音声の一覧, 映像)。映像が要らないときは、音声の所だけを読む"""
        a,e=s.off[k]&~1,s.off[k+1]&~1;s.f.seek(a);b=s.f.read(e-a if video else min(e-a,1<<15));o=0;P=[]
        for _ in range(s.na):
            if o+4>len(b):b+=s.f.read(e-a-len(b))
            n,=struct.unpack_from('<I',b,o)
            if o+4+n>len(b):b+=s.f.read(e-a-len(b))
            P.append(b[o+4:o+4+n]);o+=4+n
        return P,b[o:] if video else b''
def dl(p):return struct.unpack_from('<I',p)[0] if len(p)>=4 else 0
def do_movie(n):
    """映像と目印(キーフレーム)は元のまま、音声だけを差し替える"""
    o=Out(n)
    with open(os.path.join(CX['game'],'base',n),'rb',0) as f,open(os.path.join(CX['jp'],'base',n.replace('_hg.bik','_jp.bik')),'rb',0) as g:
        try:
            w,j=Bik(f),Bik(g);iw,ij=w.ids.index,j.ids.index
            if (w.fr,w.w,w.h,w.fn,w.fd)!=(j.fr,j.w,j.h,j.fn,j.fd):raise Stop('動画の長さや大きさが両版で違います: '+n)
            src={iw(11):('w',iw(0)),iw(12):('w',iw(1)),iw(13):('w',iw(2)),iw(14):('j',ij(7))}
            if 3 in w.ids:src[iw(3)]=('j',ij(7))
            for t,(s,q) in src.items():
                if w.rates[t]!=(w if s=='w' else j).rates[q]:raise Stop('動画の音声形式が違います: '+n)
            mx=[0]*w.na;off=[];big=0;o.write(bytes(w.data))
            for k in range(w.fr):
                a,v=w.frame(k);c,_=j.frame(k,False);A=[(a if src[t][0]=='w' else c)[src[t][1]] if t in src else p for t,p in enumerate(a)];mx=[max(m,dl(p)) for m,p in zip(mx,A)]
                off.append(o.pos|(w.off[k]&1));p0=o.pos
                for p in A:o.write(struct.pack('<I',len(p))+p)
                o.write(v);big=max(big,o.pos-p0)
            off.append(o.pos|(w.off[-1]&1));h=bytearray(w.head);struct.pack_into('<I',h,4,o.pos-8);struct.pack_into('<I',h,12,big);struct.pack_into(f'<{w.na}I',h,w.pre,*[max(a,b) for a,b in zip(w.maxp,mx)])
            o.flush();o.f.seek(0);o.f.write(bytes(h)+struct.pack(f'<{w.fr+1}I',*off));ok=o.done(CX['goal'][n]) # 先頭の一覧は、全部のコマの大きさが決まってから書く
        finally:o.close()
    if not ok:raise wrong(n)
    return [n]
def do_stream(n):
    o=Out(n);pad=lambda:o.write(bytes(-o.pos%AL))
    try:
        for q in(os.path.join(CX['game'],'base',n),os.path.join(CX['jp'],'base','japanese.streamed')):
            with open(q,'rb',0) as f:o.copy(f,0,os.path.getsize(q))
            pad()
        blob=rd(os.path.join(HERE,'silence.bin'))
        for a,s in CX['silsrc']:pad();o.write(blob[a:a+s])
        ok=o.done(CX['goal'][n])
    finally:o.close()
    if not ok:raise wrong(n)
    return [n]
CX={}
# ---- 本体 ----
def running():
    r=subprocess.run(['tasklist','/FO','CSV','/NH'],creationflags=0x08000000,stdin=subprocess.DEVNULL,capture_output=True,text=True,errors='replace').stdout
    return 'wolfneworder' in r.lower()
def manifest(game):return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(game))),f'appmanifest_{APP}.acf')
def guard(game):
    if running():raise Stop('ゲームが起動中です。終了してからもう一度実行してください。')
    m=manifest(game)
    if os.path.exists(m) and not re.search(r'"StateFlags"\s+"4"',rd(m).decode('utf-8','replace')):raise Stop('Steamがこのゲームを更新・確認中です。終わってからもう一度実行してください。')
def same(a,b):return os.path.normcase(os.path.realpath(a))==os.path.normcase(os.path.realpath(b))
def inside(a,b):return os.path.normcase(os.path.realpath(a)+os.sep).startswith(os.path.normcase(os.path.realpath(b)+os.sep))
def left():
    """前回の一時ファイルのうち、完成品だけを答える。作りかけは要らない"""
    return [os.path.relpath(os.path.join(a,x),TEMP).replace('\\','/') for a,_,c in os.walk(TEMP) for x in c if not x.endswith(PART)]
def pending(game):
    """強制終了などで、置き換えが途中になったファイルを答える(完成品が残っているものだけ)"""
    K=known()['out'];r=[]
    st=lambda n,p:next((s for h in[fsha(p) if os.path.exists(p) else None] for s,v in K[n].items() if any(h==x[0] for x in v)),None)
    for n in left():
        if n not in K:continue
        t=st(n,os.path.join(TEMP,n));g=st(n,os.path.join(game,'base',n))
        if not t or t=='ww' or g==t:continue
        o=n.replace('.index','.resources') if n.endswith('.index') else None # 目次は中身の後に入れるので、中身だけ新しいことがある
        if g is None or (o and st(o,os.path.join(game,'base',o))==t):r.append(n)
    return r
def cleanup():shutil.rmtree(TEMP,ignore_errors=True)
def sizes(game,K):
    """大きさで各ファイルの状態を見当づける。どれにも合わなければ止める"""
    r={};bad=[]
    for n,v in K['out'].items():
        p=os.path.join(game,'base',n);s=os.path.getsize(p) if os.path.exists(p) else None
        r[n]={k for k,x in v.items() if any(s==y[1] for y in x)}
        if s is None:bad.append(f'{n} (ファイルがない)')
        elif not r[n]:bad.append(f'{n} (大きさが {s:,}。国際版は {v["ww"][0][1]:,})')
    if bad:raise Stop(f'このツールが知っている国際版と違うファイルが {len(bad)} 個あります。何も変えていません。\n  '+'\n  '.join(bad[:8])+('\n  ほか' if len(bad)>8 else '')+'\nSteamの「ゲームファイルの整合性を確認」を行ってから、もう一度実行してください。それでも同じなら、対応していない版です。')
    return r
def states(game,K):
    """各ファイルの今の状態。大きさで見分け、大きさが同じ目次だけは中身を読む(全部で約40MB)"""
    Z=sizes(game,K);r={}
    for n,z in Z.items():
        if n.endswith('.index'):h=fsha(os.path.join(game,'base',n));r[n]=next((s for s,v in K['out'][n].items() if any(h==x[0] for x in v)),None)
        else:r[n]=next(iter(z)) if len(z)==1 else '同じ' if len({x[0] for k in z for x in K['out'][n][k]})==1 else None # 両版で中身が同じ動画が2つある
    bad=[n for n in r if not r[n]]+[n for n in r if n.endswith('.index') and r[n]!=r[n.replace('.index','.resources')]]
    if bad:raise Stop(f'国際版と違うファイルが {len(set(bad))} 個あります: {bad[0]}\n'+STEAM+'\nそれでも同じなら、対応していない版です。')
    return r
def current(game,K):
    S=states(game,K);return next((m for m in MODES if all(S[n] in(want(m,n),'同じ') for n in S)),None),S['english.streamed']=='jp'
def check(game,K):
    """全ファイルの中身を照合して、どのモードかを答える"""
    H={n:fsha(os.path.join(game,'base',n),PACE.step) for n in K['out']}
    for m in MODES:
        if all(any(H[n]==x[0] for x in K['out'][n].get(want(m,n),[])) for n in H):return m
    return None
def apply(game,jp,mode):
    T=time.time();K=known();B=lambda d,n:os.path.join(d,'base',n);_,voice,text=MODES[mode];hit=0
    if not text:raise Stop('選べない内容です。')
    if not jp:raise Stop('日本語版のフォルダが指定されていません。')
    if same(jp,game):raise Stop('適用するフォルダと日本語版のフォルダが同じです。')
    if kind(game,K)=='jp':raise Stop('適用するフォルダに日本語版が指定されています。日本語版には書き込みません。')
    if inside(HERE,game) or inside(HERE,jp):raise Stop('このツールが、ゲームのフォルダの中に置かれています。別の場所に展開し直してください。')
    guard(game)
    try:os.makedirs(TEMP,exist_ok=True);open(os.path.join(TEMP,'x'+PART),'wb').close()
    except OSError:raise Stop('このツールの場所に書き込めません: '+HERE+'\nデスクトップなど、書き込める場所に展開し直してください。')
    try:
        for d,g,x in((HERE,2,'このツール'),(game,1,'ゲーム')):
            if shutil.disk_usage(d).free<g*2**30:raise Stop(f'空き容量が足りません。{x}のドライブに {g}GB 以上の空きが必要です。')
        cont=0
        while p:=pending(game):cont=1;place(game,min(p,key=lambda n:n.endswith('.index'))) # 前回の途中のファイル。中身が先、目次が後
        for n in left():os.remove(os.path.join(TEMP,n))
        O=K['out'];S=states(game,K);goal={n:want(mode,n) for n in O}
        if any(S[n]!=goal[n] and S[n] not in('ww','b','同じ') for n in O):raise Stop('今は日本語音声が入っています。英語音声にするには、国際版に戻す必要があります。何も変えていません。\n'+STEAM)
        J=[n for n in O if S[n] not in(goal[n],'同じ')]
        if not J:return '前回の続きが終わりました。' if cont else 'すでにこの状態です。変更はありません。'
        for n in J: # 中身を変えずに、書き換えられるかだけ確かめる
            try:open(B(game,n),'r+b').close()
            except OSError:raise Stop('ゲームのファイルを書き換えられません: '+n+'\nほかのソフトが使っていないか、アクセス権があるかを確かめてください。何も変えていません。')
        need=[n.replace('_hg.bik','_jp.bik') for n in J if n.startswith('bink/')]+['japanese.streamed']*voice+[f'chunk{c}.{e}' for c in (range(14) if voice else [0]) for e in('index','resources')];bad=[n for n in need if not os.path.exists(B(jp,n))]
        if bad:raise Stop('日本語版のファイルが足りません: '+bad[0]+'\n何も変えていません。')
        L=O['english.streamed']['ww'][0][1];up=lambda x:x+-x%AL;base=up(L);silbase=up(base+os.path.getsize(B(jp,'japanese.streamed'))) if voice else 0;sil={};pos=0;src=[]
        for n,(o,s,_) in jload(os.path.join(HERE,'silence.json')).items():pos=up(pos);sil[n]=(pos,s);pos+=s;src.append((o,s))
        A=[(do_stream,'english.streamed')]*('english.streamed' in J)+[(do_chunk,c) for c in range(14) if f'chunk{c}.resources' in J]+[(do_movie,n) for n in J if n.startswith('bink/')]
        X=jp_read(jp,K,range(14) if voice else [0]) if any(f is do_chunk for f,_ in A) else ({},{},{})
        CX.update(known=K,game=game,jp=jp,mode=mode,goal={n:O[n][goal[n]][0][0] for n in J},X=(*X,base,sil,silbase),silsrc=src)
        PACE.what='日本語にしています';PACE.done=0;PACE.total=2*sum(O[n][goal[n]][0][1] for n in J);t0=time.time()
        for f,a in A:
            for n in f(a):place(game,n);hit+=1
            if time.time()-t0>10:t0=time.time();guard(game)
        progress(1,1,'日本語にしています');states(game,K);return f'完了しました: {MODES[mode][0]}({len(J)}ファイル、{int(time.time()-T)//60}分{int(time.time()-T)%60}秒)\n一時ファイルはすべて消しました。'
    except Cancel:raise Stop('中止しました。'+('途中まで日本語になっています。\nもう一度実行すると、残りだけを行います。元に戻すには、Steamの「ゲームファイルの整合性を確認」を使ってください。' if hit else '何も変えていません。'))
    except Stop as e:raise Stop(str(e)+('\n途中までのファイルはそのままです。もう一度実行すると、残りだけを行います。' if hit else ''))
    finally:
        if not left() or not pending(game):cleanup() # 置き換えが途中になった完成品だけは、直すために残す
def worker(q,ev,game,jp,mode):
    """画面とは別の、1つだけの作業プロセス"""
    global progress,cancel
    import multiprocessing as mp
    pa=mp.parent_process();background();progress=lambda *a:q.put(('prog',*a));cancel=lambda:ev.is_set() or not pa.is_alive() # 画面が落ちたら、ここも止まる
    try:q.put(('end',True,apply(game,jp,mode)))
    except Stop as e:q.put(('end',False,str(e)))
    except MemoryError:q.put(('end',False,'メモリが足りません。ほかのアプリを閉じてから、もう一度実行してください。'))
    except OSError as e:q.put(('end',False,f'読み書きに失敗しました: {e.filename or ""}\n{e.strerror}\nもう一度実行すると、残りだけを行います。'))
    except Exception:
        import traceback;q.put(('end',False,'思わぬエラーで止まりました。\n'+traceback.format_exc()[-600:]))
# ---- 画面 ----
def find_game():
    """Steamの設定ファイルを読んで、ゲームの場所を探す(読み取りだけ)"""
    import winreg
    R=[]
    for k,s,v in((winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam','SteamPath'),(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\WOW6432Node\Valve\Steam','InstallPath')):
        try:
            with winreg.OpenKey(k,s) as h:R.append(winreg.QueryValueEx(h,v)[0])
        except OSError:pass
    for s in list(R):
        p=os.path.join(s,'steamapps','libraryfolders.vdf')
        if os.path.exists(p):R+=[x.replace('\\\\','\\') for x in re.findall(r'"path"\s+"([^"]+)"',rd(p).decode('utf-8','replace'))]
    for s in R:
        m=os.path.join(s,'steamapps',f'appmanifest_{APP}.acf')
        if os.path.exists(m):
            d=re.search(r'"installdir"\s+"([^"]+)"',rd(m).decode('utf-8','replace'));g=os.path.normpath(os.path.join(s,'steamapps','common',d[1])) if d else ''
            if isgame(g):return g
def top(g):
    """base や、その1つ上のフォルダを選んでも、ゲームのフォルダに直す"""
    g=os.path.abspath(g)
    if os.path.basename(g).lower()=='base':return os.path.dirname(g)
    if not os.path.isdir(os.path.join(g,'base')):
        try:c=[os.path.join(g,x) for x in os.listdir(g) if os.path.exists(os.path.join(g,x,'base','chunk0.index'))]
        except OSError:c=[]
        if len(c)==1:return c[0]
    return g
def kind(g,K):
    """目次のハッシュで、国際版(適用済みも含む) / 日本語版 / 知らない版 / ゲームではない を見分ける"""
    p=os.path.join(g,'base','chunk0.index')
    if not os.path.exists(p):return 'none'
    h=fsha(p)
    if h==K['jp']['chunk0.index']:return 'jp' if os.path.exists(os.path.join(g,'base','japanese.streamed')) else 'unknown'
    if any(h==x[0] for v in K['out']['chunk0.index'].values() for x in v):return 'ww' if os.path.exists(os.path.join(g,'base','english.streamed')) else 'unknown'
    return 'unknown'
def isgame(g):return bool(g) and os.path.exists(os.path.join(g,'base','english.streamed')) and os.path.exists(os.path.join(g,'base','chunk0.index'))
def main():
    global progress
    sys.stdout.reconfigure(encoding='utf-8');progress=lambda i,n,w:print(f'\r  {w} {100*i//n}%  ',end='',flush=True);A=argparse.ArgumentParser();A.add_argument('--game');A.add_argument('--jp');A.add_argument('--mode',choices=['a','b','check','find']);a=A.parse_args()
    if not a.mode:return 'Start.cmd から開いてください。'
    if a.mode=='find':return print(find_game())
    if not isgame(a.game):return '国際版のフォルダを --game で指定してください。'
    background()
    try:print(check(os.path.abspath(a.game),known()) if a.mode=='check' else '\n'+apply(os.path.abspath(a.game),a.jp and os.path.abspath(a.jp),a.mode))
    except Stop as e:return str(e)
if __name__=='__main__':sys.exit(main())
