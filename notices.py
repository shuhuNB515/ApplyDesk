import importlib.metadata as meta,pathlib,sys
import sysconfig
texts=[(pathlib.Path(sysconfig.get_path('stdlib'))/'LICENSE.txt').read_text()]
for package in ['playwright','greenlet']:
 d=meta.distribution(package)
 for f in d.files:
  if 'license' in f.name.lower() and f.locate().is_file():texts.append(f.locate().read_text(errors='replace'))
pathlib.Path('THIRD_PARTY.txt').write_text('\n\n'.join(dict.fromkeys(texts)))
