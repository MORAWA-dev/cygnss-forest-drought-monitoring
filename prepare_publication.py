"""Copy only project artifacts and redact account-specific notebook output."""
import json
import shutil
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent
DEST=Path(sys.argv[1])
for folder in ('data','figures','qgis','report','docs','notebooks'):
    shutil.copytree(ROOT/folder,DEST/folder,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.qgz~','*.aux.xml','*.qgd','*.gpkg-wal','*.gpkg-shm'))
for name in ('README.md','build_notebooks.py','test_pipeline.py','test_notebooks.py','prepare_publication.py'):
    shutil.copy2(ROOT/name,DEST/name)
out=DEST/'executed_notebooks';out.mkdir(exist_ok=True)
for path in sorted((ROOT/'executed_notebooks').glob('*.ipynb')):
    nb=json.loads(path.read_text())
    nb['metadata']={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}}
    for c in nb['cells']:
        c['metadata']={}
        if c['cell_type']!='code':continue
        src=''.join(c['source'])
        if any(t in src for t in ('earthaccess.login','ee.Authenticate','drive.mount','ee.batch.Task.list','task.start()')):
            c['outputs']=[]
        else:
            c['outputs']=[o for o in c.get('outputs',[]) if o.get('output_type')!='error']
    (out/path.name).write_text(json.dumps(nb,ensure_ascii=False,indent=1)+'\n')
