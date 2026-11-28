"""Synthetic smoke tests; outputs are temporary and never used as research results."""
import json
import ast
import re
from contextlib import contextmanager
from pathlib import Path
import sys
import numpy as np
import pandas as pd

P=Path(sys.argv[2])
BASE=P
P.mkdir(parents=True,exist_ok=True)
for sub in ['data','figures','qgis']: (P/sub).mkdir(exist_ok=True)
ROOT=Path(__file__).parent
WEST,SOUTH,EAST,NORTH,STEP=-62.,-13.,-55.,-7.,.5
def display(*args): pass
def cells(name):
    return ["".join(c['source']) for c in json.loads((ROOT/'notebooks'/name).read_text())['cells'] if c['cell_type']=='code'][1:]
mode=sys.argv[1]
if mode=='acquisition':
    # Replay the provider's dimensions and QA bits with known accepted/rejected rows.
    VARS=['sp_lat','sp_lon','reflectivity_peak','sp_inc_angle','ddm_snr',
          'quality_flags','quality_flags_2','sp_land_valid','pekel_sp_water_percentage_2km','pekel_sp_water_percentage_5km']
    qa_config=dict(fatal_mask=131072,fatal_mask_2=2048,land_valid=1)
    rows=[[-10,300,.01,25,5,1024,0,1,0,0],[-10,300,.01,25,5,131072,0,1,0,0],
          [-10,300,.01,25,5,0,2048,1,0,0],[-10,300,.01,25,5,0,0,0,0,0],
          [-10,300,.01,25,5,0,0,1,4,0],[-10,10,.01,25,5,0,0,1,0,0]]
    frame=pd.DataFrame(rows,columns=VARS)
    from types import SimpleNamespace
    class Dataset:
        sp_lat=SimpleNamespace(values=frame.sp_lat.to_numpy().reshape(-1,1))
        sp_lon=SimpleNamespace(values=frame.sp_lon.to_numpy().reshape(-1,1))
        def __getitem__(self,k): return self
        def isel(self,**kw): return self
        def load(self): return self
        def to_dataframe(self): return frame.copy()
    @contextmanager
    def open_dataset(g): yield Dataset()
    def check_metadata(ds): pass
    def meta(g): return {'GranuleUR':'cyg01.ddmi.synthetic'}
    src="\n".join("".join(c['source']) for c in json.loads((ROOT/'notebooks'/'01_cygnss_acquisition.ipynb').read_text())['cells'] if c['cell_type']=='code' and not "".join(c['source']).startswith('%'))
    fn=next(n for n in ast.parse(src).body if isinstance(n,ast.FunctionDef) and n.name=='screen')
    exec(compile(ast.Module(body=[fn],type_ignores=[]),'<test>','exec'),globals())
    obs,log=screen(None,'2023-09-15')
    assert log['n_aoi']==5 and log['n_pass']==1
    assert obs.reflectivity_db.iloc[0]==-20
    print('Synthetic acquisition QA pipeline passed')
elif mode=='geometry':
    rng=np.random.default_rng(4)
    raw=[];cov=[]
    for ix in (0,4,8,12):
        for iy in (0,4,8):
            cell=f'{ix}_{iy}'
            for date in pd.date_range('2019-01-01','2024-12-01',freq='MS'):
                month=date.strftime('%Y-%m')
                evi=.5+.05*np.sin(date.month*2*np.pi/12)+rng.normal(0,.02)
                cov.append(dict(cell=cell,ix=ix,iy=iy,forest_frac=.95,month=month,
                                ndvi=.7+rng.normal(0,.02),evi=evi,lai=4+rng.normal(0,.3),
                                sm=np.nan,precip_mm=100+rng.normal(0,10),temp_c=26+rng.normal(0,1),
                                vpd_proxy_kpa=1+rng.normal(0,.1)))
                for d in (7,21):
                    for sc in (1,2,3,4):
                        angle=rng.uniform(5,60)
                        raw.append(dict(cell=cell,ix=ix,iy=iy,month=month,date=date.replace(day=d).strftime('%Y-%m-%d'),
                                        spacecraft=sc,sp_inc_angle=angle,ddm_snr=5,
                                        reflectivity_db=-12+.03*(angle-35)+.0005*(angle-35)**2+.4*sc+2*evi+rng.normal(0,.1)))
    pd.DataFrame(raw).to_parquet(P/'data'/'cygnss_observations.parquet',index=False)
    pd.DataFrame(cov).to_csv(P/'data'/'covariates.csv',index=False)
    pd.DataFrame({'granule':['synthetic'],'n_aoi':[len(raw)],'n_pass':[len(raw)]}).to_csv(P/'data'/'cygnss_qc.csv',index=False)
    cs=cells('03_geometry_anomalies.ipynb')
    exec(cs[0].split('fig,axs=')[0],globals())
    exec(cs[1],globals())
    result=pd.read_csv(P/'data'/'panel_anomalies.csv')
    assert len(result)==len(cov) and result.reflectivity_adj_db.notna().all()
    print('Synthetic geometry/anomaly pipeline passed')
elif mode=='model':
    cs=cells('04_model_evaluation.ipynb')
    for c in cs[:2]: exec(c,globals())
    exec(cs[2].split("plot=metrics.query")[0],globals())
    assert set(metrics.split)=={'temporal_test','joint_test'} and len(gains)==4
    assert np.isfinite(metrics.rmse).all()
    print('Synthetic paired model and bootstrap pipeline passed')
elif mode=='map':
    cs=cells('05_maps_and_report.ipynb')
    exec(cs[0].split('fig,axs=')[0],globals())
    exec(cs[1],globals())
    assert (P/'qgis'/'drought_grid.gpkg').exists()
    assert len(list((P/'qgis').glob('*.tif')))==4
    print('Synthetic QGIS export and map pipeline passed')
