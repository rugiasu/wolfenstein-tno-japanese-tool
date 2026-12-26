"""配布用のZIPを作る。手元の公式Python 3.13(python.org配布)から必要な部品だけを runtime に集め、コードと一緒に dist へ固める"""
import sys,os,re,shutil,zipfile,py_compile,hashlib
HERE=os.path.dirname(os.path.abspath(__file__));W=os.path.join(HERE,'dist','TNO_JP_Tool');O=os.path.join(W,'runtime');B=sys.base_prefix
if sys.version_info[:2]!=(3,13):sys.exit('Python 3.13 で実行してください(圧縮結果が変わると、照合に合わなくなります)')
shutil.rmtree(W,ignore_errors=True);os.makedirs(O)
for f in('Start.cmd','gui.py','tno_tool.py','known.json','silence.bin','silence.json','message.txt','README.txt','THIRD_PARTY.txt'):shutil.copy2(os.path.join(HERE,f),W)
shutil.copy2(os.path.join(HERE,'LICENSE'),os.path.join(W,'LICENSE.txt'))
v=f'python{sys.version_info[0]}{sys.version_info[1]}'
for f in('python.exe','pythonw.exe','python3.dll',v+'.dll','vcruntime140.dll','vcruntime140_1.dll'):shutil.copy2(os.path.join(B,f),O)
shutil.copy2(os.path.join(B,'LICENSE.txt'),os.path.join(O,'PYTHON_LICENSE.txt'))
for f in('_ctypes','_hashlib','_multiprocessing','_socket','_bz2','_lzma','_queue','select','unicodedata','_tkinter'):shutil.copy2(os.path.join(B,'DLLs',f+'.pyd'),O)
for f in('libcrypto-3.dll','libffi-8.dll','zlib1.dll','tcl86t.dll','tk86t.dll'):shutil.copy2(os.path.join(B,'DLLs',f),O)
SK={'test','idlelib','turtledemo','ensurepip','site-packages','venv','lib2to3','pydoc_data','sqlite3','__pycache__','unittest','wsgiref','curses','dbm','xmlrpc','asyncio','msilib','distutils','_pyrepl'}
L=os.path.join(B,'Lib');t=os.path.join(HERE,'dist','_tmp.pyc');n=0
with zipfile.ZipFile(os.path.join(O,v+'.zip'),'w',zipfile.ZIP_DEFLATED) as z:
    for r,ds,fs in os.walk(L):
        ds[:]=[d for d in ds if d not in SK]
        for f in fs:
            if f.endswith('.py'):
                q=os.path.relpath(os.path.join(r,f),L).replace('\\','/');py_compile.compile(os.path.join(r,f),t,dfile=q,doraise=True,invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH);z.write(t,q+'c');n+=1
os.remove(t);open(os.path.join(O,v+'._pth'),'w').write(f'{v}.zip\n.\n..\n');
T=os.path.join(O,'tcl');shutil.rmtree(T,ignore_errors=True)
for d in('tcl8.6','tk8.6'):shutil.copytree(os.path.join(B,'tcl',d),os.path.join(T,d),ignore=lambda r,n:[x for x in n if x in('demos','tzdata','msgs','images')])
VER=re.search(r"VER='([^']+)'",open(os.path.join(HERE,'tno_tool.py'),encoding='utf-8').read())[1];Z=os.path.join(HERE,'dist',f'TNO_JP_Tool_v{VER}.zip')
F=[os.path.join(r,f) for r,_,fs in os.walk(W) for f in fs]
with zipfile.ZipFile(Z,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for p in sorted(F):z.write(p,os.path.relpath(p,os.path.join(HERE,'dist')).replace('\\','/'))
print(Z,len(F),'files',hashlib.sha256(open(Z,'rb').read()).hexdigest())
