import pathlib,subprocess,shutil,plistlib,tempfile
from PIL import Image,ImageDraw
P=pathlib.Path
with tempfile.TemporaryDirectory() as temp:
 d=P(temp);a=d/'ApplyDesk.app';p=a/'Contents';r=p/'Resources';r.mkdir(parents=True);(p/'MacOS').mkdir();icons=d/'App.iconset';icons.mkdir()
 subprocess.run(['swiftc','-target','arm64-apple-macos14.0','-O','ApplyDesk.swift','-o',p/'MacOS/ApplyDesk'],check=True)
 import sys
 subprocess.run([sys.executable,'-m','PyInstaller','--clean','--onefile','--noconfirm','--log-level','WARN','--name','desk-service','--distpath',str(p/'MacOS'),'--workpath',str(d/'work'),'--specpath',str(d),'server.py'],check=True)
 for f in 'index.html actions.html boss.html desk.html materials.html notice.html schedule.html LICENSE THIRD_PARTY.txt'.split():shutil.copy(f,r)
 im=Image.new('RGBA',(1024,1024));g=ImageDraw.Draw(im);g.rounded_rectangle((64,64,960,960),200,'#325ef4');g.polygon([(207,484),(816,215),(569,813),(464,558),(688,339),(408,506)],fill='white');g.polygon([(210,688),(378,577),(398,643),(193,793)],fill='#9feaff')
 for n in [16,32,128,256,512]:
  for k in [1,2]:im.resize((n*k,n*k),Image.Resampling.LANCZOS).save(icons/(f'icon_{n}x{n}'+('@2x' if k==2 else '')+'.png'))
 subprocess.run(['iconutil','-c','icns',icons,'-o',r/'App.icns'],check=True)
 (p/'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleName='投简',CFBundleIdentifier='io.github.applydesk.desktop',CFBundleExecutable='ApplyDesk',CFBundleIconFile='App',CFBundlePackageType='APPL',CFBundleShortVersionString='0.5.1',CFBundleVersion='6',NSHighResolutionCapable=True,NSAppTransportSecurity={'NSAllowsLocalNetworking':True})))
 subprocess.run(['codesign','-s','-',a],check=True)
 dest=P('out/ApplyDesk.app');dest.parent.mkdir(exist_ok=True);assert not dest.exists();subprocess.run(['ditto',a,dest],check=True)
