"""Generate source-only notebooks for the CYGNSS Southern Amazon pilot."""
import json
from pathlib import Path

ROOT = Path(__file__).parent
def md(s): return ("markdown", s)
def code(s): return ("code", s)
def nb(name, cells):
    out=[]
    for kind,s in cells:
        s=s.strip()
        cell={"cell_type":kind,"metadata":{},"source":s.splitlines(keepends=True)}
        if kind=="code":
            if not s.startswith("%"): compile(s,name,"exec")
            cell.update(outputs=[],execution_count=None)
        out.append(cell)
    (ROOT/"notebooks"/name).write_text(json.dumps({"cells":out,"metadata":{"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"}},"nbformat":4,"nbformat_minor":0},indent=2))

setup=code("""
from google.colab import drive
drive.mount('/content/drive')
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
BASE=Path('/content/drive/MyDrive/CYGNSS_Forest_Drought_Monitoring')
assert BASE.is_dir(), 'Add the shared project folder shortcut to My Drive before running.'
P=BASE/'expanded_v3'
for sub in ['data','figures','qgis','report','notebooks']:
    (P/sub).mkdir(parents=True,exist_ok=True)
WEST,SOUTH,EAST,NORTH=-62.,-13.,-55.,-7.
STEP=.5
START,END='2019-01-01','2024-12-31'
""")
setup_cov=code(setup[1].replace("P=BASE/'expanded_v3'", "P=BASE"))
nb("01_cygnss_acquisition.ipynb",[
md("""# 01 | NASA CYGNSS L1 v3.2 direct observation processing
Southern Amazon expanded pilot, 2019–2024. Use native Level 1 NetCDF, not a derived soil moisture product. The initial two-day pilot is complete. This version samples eight fixed days per month, up to four spacecraft/day, and reuses the original cache. Expanded outputs are isolated in expanded_v3. This is a sampling design, not continuous daily coverage.

Create a free [Earthdata Login](https://urs.earthdata.nasa.gov/) and approve PO.DAAC access if requested. Consult the [official dataset](https://doi.org/10.5067/CYGNS-L1X32) and [Earthaccess streaming guide](https://earthaccess.readthedocs.io/en/stable/user/howto/stream-data-to-xarray/). Do not store credentials in notebook cells.
"""),code("%pip -q install earthaccess h5netcdf netCDF4 xarray pyarrow"),setup,
code("""
import earthaccess, xarray as xr
import json, re
from contextlib import contextmanager
from datetime import timedelta
auth=earthaccess.login(strategy='interactive',persist=False)
assert auth.authenticated, 'Earthdata login required'
def meta(g):
    return getattr(g,'umm',None) or g['umm']
def granules(day):
    day=pd.Timestamp(day)
    result=earthaccess.search_data(doi='10.5067/CYGNS-L1X32',
        temporal=(str(day.date()),str((day+pd.Timedelta(days=1)).date())),
        bounding_box=(WEST,SOUTH,EAST,NORTH),count=30)
    exact=[]
    for g in result:
        start=meta(g).get('TemporalExtent',{}).get('RangeDateTime',{}).get('BeginningDateTime','')
        if start[:10]==str(day.date()): exact.append(g)
    return sorted(exact,key=lambda g:meta(g)['GranuleUR'])
pilot=granules('2023-09-15')
print('Granules:',len(pilot))
assert pilot, 'No pilot granules; inspect Earthdata search.'
print(meta(pilot[0])['GranuleUR'])
"""),
md("## Inspect the actual variables and verify the confirmed v3.2 quality flags."),
code("""
VARS=['sp_lat','sp_lon','reflectivity_peak','sp_inc_angle','ddm_snr',
      'quality_flags','quality_flags_2','sp_land_valid',
      'pekel_sp_water_percentage_2km','pekel_sp_water_percentage_5km']
def open_one(g):
    handles=earthaccess.open([g])
    assert handles
    return handles[0]
@contextmanager
def open_dataset(g):
    # EarthAccessFile is file-like but does not implement __enter__/__exit__.
    f=open_one(g)
    try:
        with xr.open_dataset(f,engine='h5netcdf',decode_times=False) as ds:
            yield ds
    finally:
        close=getattr(f,'close',None)
        if callable(close): close()
def check_metadata(ds):
    missing=set(VARS)-set(ds.variables)
    if missing: raise ValueError(f'Missing CYGNSS variables: {sorted(missing)}')
    for v in VARS:
        if ds[v].dims != ('sample','ddm'):
            raise ValueError(f'Unexpected dimensions for {v}: {ds[v].dims}')
    if str(ds.reflectivity_peak.attrs.get('units','')).lower()!='linear':
        raise ValueError('Expected linear peak reflectivity')
    for var,name,expected in [('quality_flags','rfi_detected',131072),('quality_flags_2','land_poor_overall_quality',2048)]:
        attrs=ds[var].attrs
        masks=dict(zip(str(attrs['flag_meanings']).split(),attrs['flag_masks']))
        if int(masks.get(name,-1))!=expected: raise ValueError(f'Unexpected {name} mask')
with open_dataset(pilot[0]) as ds:
    print(ds.sizes)
    check_metadata(ds)
    print('Confirmed RFI=131072; land poor quality=2048; reflectivity units=linear')
"""),
md("""**QA configuration confirmed from the actual v3.2 NetCDF metadata.** Reject RFI and land-poor-overall-quality, require land validity=1. Water fractions are percent. Strict pilot thresholds: zero detected water within 2 km and ≤1% within 5 km; incidence ≤60°, SNR ≥2 dB. These are declared pilot thresholds, not official universal thresholds. A lack of observations is a result, not permission to silently relax QA."""),
code("""
# Verified against the user's real granule attributes.
FATAL_FLAG_MASK=131072
FATAL_FLAG_2_MASK=2048
LAND_VALID_VALUE=1
qa_config=dict(fatal_mask=int(FATAL_FLAG_MASK),fatal_mask_2=int(FATAL_FLAG_2_MASK),
               land_valid=int(LAND_VALID_VALUE),min_snr_db=2,max_incidence_deg=60,
               max_water_2km_pct=0,max_water_5km_pct=1)
CACHE=BASE/'data'/'cygnss_chunks_v2'
CACHE.mkdir(parents=True,exist_ok=True)
qa_path=CACHE/'qa_config.json'
if qa_path.exists() and list(CACHE.glob('*.parquet')):
    if json.loads(qa_path.read_text())!=qa_config:
        raise ValueError('QA settings changed. Use a new cache folder rather than mixing observations.')
qa_path.write_text(json.dumps(qa_config,indent=2))
def screen(g,day):
    name=meta(g)['GranuleUR']
    with open_dataset(g) as ds:
        check_metadata(ds)
        # First locate AOI rows; load only scalar variables for matching samples.
        lat=ds.sp_lat.values
        lon=(ds.sp_lon.values+180)%360-180
        loc=(lat>=SOUTH)&(lat<NORTH)&(lon>=WEST)&(lon<EAST)
        rows=np.flatnonzero(loc.any(axis=1))
        # Contiguous slice avoids slow remote fancy indexing. AOI mask is reapplied below.
        sub=ds[VARS].isel(sample=slice(int(rows[0]),int(rows[-1])+1)) if rows.size else ds[VARS].isel(sample=slice(0,0))
        obs=sub.load().to_dataframe().reset_index()
    obs['sp_lon']=((obs.sp_lon+180)%360)-180
    loc=obs.sp_lat.between(SOUTH,NORTH,inclusive='left') & obs.sp_lon.between(WEST,EAST,inclusive='left')
    obs=obs.loc[loc].copy()
    n_aoi=len(obs)
    obs=obs.dropna(subset=VARS)
    obs=obs.loc[np.isfinite(obs[VARS].to_numpy(dtype=float)).all(axis=1)].copy()
    obs=obs.loc[obs.quality_flags.between(0,2147483647)&obs.quality_flags_2.between(0,65535)]
    flags=obs.quality_flags.astype('int64')
    flags2=obs.quality_flags_2.astype('int64')
    keep=((flags & qa_config['fatal_mask'])==0)&((flags2 & qa_config['fatal_mask_2'])==0)
    keep &= obs.sp_land_valid.eq(qa_config['land_valid'])
    keep &= obs.ddm_snr.ge(2)&obs.sp_inc_angle.between(0,60)&obs.reflectivity_peak.gt(0)
    keep &= obs.pekel_sp_water_percentage_2km.between(0,0)&obs.pekel_sp_water_percentage_5km.between(0,1)
    obs=obs.loc[keep].copy()
    obs['reflectivity_db']=10*np.log10(obs.reflectivity_peak)
    match=re.search(r'cyg([0-9]{2})',name,re.I)
    assert match, f'Cannot determine spacecraft ID: {name}'
    obs['spacecraft']=int(match.group(1))
    obs['date']=pd.Timestamp(day).date().isoformat()
    obs['granule']=name
    obs['ix']=np.floor((obs.sp_lon-WEST)/STEP).astype(int)
    obs['iy']=np.floor((obs.sp_lat-SOUTH)/STEP).astype(int)
    obs['cell']=obs.ix.astype(str)+'_'+obs.iy.astype(str)
    return obs,dict(granule=name,date=str(day),n_aoi=n_aoi,n_pass=len(obs))
print('QA ready. The next cell processes the pilot spacecraft and reports coverage.')
"""),
md("## Sampling and resumable processing. Start with the pilot, then set RUN_FULL=True only after inspecting observation counts, ranges and the QA record. Empty chunks are retained. Network failures are logged and retried on rerun."),
code("""
RUN_FULL=True # Initial pilot already reviewed; expanded acquisition is now authorized.
MAX_SPACECRAFT=4
days=['2023-09-15']
if RUN_FULL:
    days=[(m+pd.Timedelta(days=d-1)).date().isoformat()
          for m in pd.date_range(START,END,freq='MS') for d in (1,4,7,11,15,18,21,25)]
print('Scheduled days:', len(days), 'Already cached:', sum((CACHE/f'{day}.complete').exists() for day in days))
schedule=pd.DataFrame({'date':days})
schedule.to_csv(P/'data'/('sample_days.csv' if RUN_FULL else 'pilot_sample_days.csv'),index=False)
logs=[]
for day in days:
    marker=CACHE/f'{day}.complete'
    if marker.exists(): continue
    try:
        gs=granules(day)
        # deterministic date-dependent rotation avoids always selecting same spacecraft.
        if len(gs)>MAX_SPACECRAFT:
            shift=int(pd.Timestamp(day).dayofyear)%len(gs)
            gs=(gs[shift:]+gs[:shift])[:MAX_SPACECRAFT]
        if not gs: raise RuntimeError('No granules on day')
        for g in gs:
            name=meta(g)['GranuleUR']
            safe=re.sub(r'[^A-Za-z0-9_.-]','_',name)
            path=CACHE/f'{day}_{safe}.parquet'
            info=path.with_suffix('.json')
            if path.exists() and info.exists(): continue
            frame,record=screen(g,day)
            frame.to_parquet(path,index=False)
            info.write_text(json.dumps(record))
            print(day,record['n_aoi'],record['n_pass'],flush=True)
        marker.touch()
    except Exception as exc:
        print('RETRY NEEDED',day,type(exc).__name__,str(exc)[:200],flush=True)
"""),
code("""
from collections import Counter
expected=set(days)
complete={f.stem for f in CACHE.glob('*.complete')}
print('Completed scheduled days:',len(expected&complete),'/',len(expected))
assert expected<=complete,'Some scheduled days need retry'
files=[f for f in CACHE.glob('*.parquet') if f.name[:10] in expected]
assert files
raw=pd.concat([pd.read_parquet(f) for f in files],ignore_index=True)
assert len(raw)>0,'No observations passing QA; audit before changing thresholds.'
raw['month']=pd.to_datetime(raw.date).dt.to_period('M').astype(str)
raw.to_parquet(P/'data'/('cygnss_observations.parquet' if RUN_FULL else 'cygnss_pilot.parquet'),index=False)
qc=pd.DataFrame([json.loads(f.read_text()) for f in CACHE.glob('*.json') if f.name[:10] in expected])
qc.to_csv(P/'data'/('cygnss_qc.csv' if RUN_FULL else 'cygnss_pilot_qc.csv'),index=False)
display(qc[['n_aoi','n_pass']].sum())
print('Months:',raw.month.nunique(),'cells:',raw.cell.nunique(),'observations:',len(raw))
fig,axs=plt.subplots(1,2,figsize=(10,4))
scat=axs[0].scatter(raw.sp_lon,raw.sp_lat,s=1,c=raw.reflectivity_db,cmap='viridis');axs[0].set(title='Sampled specular points',xlabel='Longitude (°)',ylabel='Latitude (°)');fig.colorbar(scat,ax=axs[0],label='Reflectivity (dB)')
axs[1].scatter(raw.sp_inc_angle,raw.reflectivity_db,s=1,alpha=.15);axs[1].set(xlabel='Incidence angle (°)',ylabel='Reflectivity (dB)')
fig.tight_layout();fig.savefig(P/'figures'/'01_expanded_geometry.png',dpi=300);plt.show()
if not RUN_FULL:
    print('PILOT COMPLETE. Review counts and plot; then change RUN_FULL=True and rerun the last two cells.')
elif raw.month.nunique()<60:
    print('WARNING: fewer than 60 months with valid observations; review coverage before modeling.')
""")])

nb("02_multisensor_grid.ipynb",[
md("""# 02 | Multisensor grid and QA
Already completed for the original study grid (89 dense forest cells, 6,408 rows). Do not rerun if BASE/data/covariates.csv exists and is valid. Expanded sampling changes only CYGNSS observations.
0.5° geographic cells (~55 km); no claim of matching native footprints. WorldCover 2021 tree-cover fraction ≥80% defines a dense-tree-cover cell, not a temporally stable forest inventory. Optical retrievals are strictly QA screened. SMAP radiometer retrievals can be unreliable or absent in dense forest; report coverage and exclude from the primary model if sparse. VPD is a proxy calculated from monthly mean temperature and dewpoint (not monthly mean instantaneous VPD)."""),setup_cov,
code("""
import ee, json, geopandas as gpd
ee.Authenticate()
ee.Initialize(project=input('Registered Earth Engine project ID: ').strip())
features=[]
for iy in range(round((NORTH-SOUTH)/STEP)):
    for ix in range(round((EAST-WEST)/STEP)):
        x,y=WEST+ix*STEP,SOUTH+iy*STEP
        features.append(ee.Feature(ee.Geometry.Rectangle([x,y,x+STEP,y+STEP],None,False),
            {'cell':f'{ix}_{iy}','ix':ix,'iy':iy,'lon':x+STEP/2,'lat':y+STEP/2}))
grid=ee.FeatureCollection(features)
tree=ee.ImageCollection('ESA/WorldCover/v200').first().select('Map').eq(10).rename('forest_frac').toFloat()
forest=tree.reduceRegions(collection=grid,reducer=ee.Reducer.mean(),scale=500,crs='EPSG:4326',tileScale=4)
props=forest.first().toDictionary().getInfo()
key=next((k for k in ['mean','forest_frac','forest_frac_mean'] if k in props),None)
assert key is not None, f'Unexpected forest properties: {props}'
forest_fc=forest.filter(ee.Filter.gte(key,.8)).map(lambda f:f.set('forest_frac',f.get(key)))
print('Dense tree-cover cells:',forest_fc.size().getInfo())
assert forest_fc.size().getInfo()>0
(P/'qgis'/'forest_grid.geojson').write_text(json.dumps(forest_fc.getInfo()))
fig,ax=plt.subplots(figsize=(10,8));gpd.read_file(P/'qgis'/'forest_grid.geojson').plot(column='forest_frac',legend=True,cmap='YlGn',vmin=.8,vmax=1,ax=ax)
ax.set(title='Dense tree-cover cells: Southern Amazon',xlabel='Longitude (°)',ylabel='Latitude (°)');fig.savefig(P/'figures'/'02_forest_grid.png',dpi=300,bbox_inches='tight')
plt.show()
"""),
code("""
VI=ee.ImageCollection('MODIS/061/MOD13Q1')
LAI=ee.ImageCollection('MODIS/061/MOD15A2H')
SM=ee.ImageCollection('NASA/SMAP/SPL3SMP_E/005').merge(ee.ImageCollection('NASA/SMAP/SPL3SMP_E/006'))
RAIN=ee.ImageCollection('UCSB-CHG/CHIRPS/DAILY')
ERA=ee.ImageCollection('ECMWF/ERA5_LAND/MONTHLY_AGGR')
for name,col in [('VI',VI),('LAI',LAI),('SMAP',SM),('CHIRPS',RAIN),('ERA5',ERA)]:
    print(name,col.first().bandNames().getInfo())
def vi(img):
    return img.select(['NDVI','EVI']).multiply(.0001).updateMask(img.select('SummaryQA').eq(0)).rename(['ndvi','evi'])
def lai(img):
    q=img.select('FparLai_QC')
    v=img.select('Lai_500m')
    good=q.bitwiseAnd(1).eq(0).And(q.bitwiseAnd(24).eq(0)).And(q.rightShift(5).lte(1))
    return v.multiply(.1).updateMask(good).updateMask(v.gte(0).And(v.lte(100))).rename('lai')
def smap(img):
    s=img.select('soil_moisture_am')
    return s.updateMask(img.select('retrieval_qual_flag_am').eq(0)).updateMask(s.gte(0).And(s.lte(1))).rename('sm')
def safe_mean(collection,bands):
    # A fully masked placeholder keeps band names present even if a month has no images.
    empty=ee.Image.constant([0]*len(bands)).rename(bands).toFloat().updateMask(ee.Image.constant(0))
    return ee.ImageCollection([empty]).merge(collection.select(bands).map(lambda x:x.toFloat())).mean()
def monthly(date):
    d=ee.Date(date);end=d.advance(1,'month')
    a=safe_mean(VI.filterDate(d,end).map(vi),['ndvi','evi'])
    b=safe_mean(LAI.filterDate(d,end).map(lai),['lai'])
    s=safe_mean(SM.filterDate(d,end).map(smap),['sm'])
    rain=RAIN.filterDate(d,end).select('precipitation').sum().rename('precip_mm')
    e=ERA.filterDate(d,end).mean()
    t=e.select('temperature_2m').subtract(273.15).rename('temp_c')
    td=e.select('dewpoint_temperature_2m').subtract(273.15)
    def saturation(x): return x.multiply(17.27).divide(x.add(237.3)).exp().multiply(.6108)
    vpd=saturation(t).subtract(saturation(td)).max(0).rename('vpd_proxy_kpa')
    img=a.addBands(b).addBands(s).addBands(rain).addBands(t).addBands(vpd)
    # Moderate common sampling scale; no 10 m resampling of coarse sensor information.
    # Include valid spatial sampling counts for every band; counts are grid samples, not independent observations.
    reducer=ee.Reducer.mean().combine(ee.Reducer.count(),sharedInputs=True)
    return img.reduceRegions(collection=forest_fc,reducer=reducer,scale=2500,crs='EPSG:4326',tileScale=4).map(
        lambda f:ee.Feature(None,f.toDictionary()).set('month',d.format('YYYY-MM')))
test=monthly('2023-09-01').limit(5).getInfo()
display(pd.DataFrame([x['properties'] for x in test['features']]))
"""),
md("Check the pilot climate and optical quantities (NDVI/EVI are unitless; LAI m²/m²; soil moisture m³/m³; precipitation mm/month; VPD kPa). The next cell submits six annual batch tasks; rerun the final cell after all six CSVs appear."),
code("""
START_EXPORTS=True
EXPORT_FOLDER='CYGNSS_Amazon_exports_v2'
export_root=Path('/content/drive/MyDrive')/EXPORT_FOLDER
tasks=[]
existing={s.get('description'):s.get('state') for s in (t.status() for t in ee.batch.Task.list())}
for year in range(2019,2025):
    if not START_EXPORTS: break
    name=f'cygnss_covariates_v2_{year}'
    if (export_root/f'{name}.csv').exists() or existing.get(name) in ['READY','RUNNING','COMPLETED']: continue
    fc=ee.FeatureCollection([monthly(f'{year}-{m:02d}-01') for m in range(1,13)]).flatten()
    task=ee.batch.Export.table.toDrive(collection=fc,description=name,folder=EXPORT_FOLDER,
        fileNamePrefix=name,fileFormat='CSV',selectors=['cell','ix','iy','lon','lat','forest_frac','month']+[f'{v}_{stat}' for v in ['ndvi','evi','lai','sm','precip_mm','temp_c','vpd_proxy_kpa'] for stat in ['mean','count']])
    task.start();tasks.append(task)
print('New tasks:',len(tasks))
"""),
code("""
for t in ee.batch.Task.list():
    s=t.status()
    if s.get('description','').startswith('cygnss_covariates_v2_'): print(s['description'],s['state'],s.get('error_message',''))
"""),
code("""
files=sorted((Path('/content/drive/MyDrive')/EXPORT_FOLDER).glob('cygnss_covariates_v2_*.csv'))
if len(files)!=6:
    print(f'{len(files)}/6 exports available. Wait for Earth Engine, then rerun this cell.')
else:
    cov=pd.concat([pd.read_csv(f,dtype={'cell':str}) for f in files],ignore_index=True)
    variables=['ndvi','evi','lai','sm','precip_mm','temp_c','vpd_proxy_kpa']
    for col in [f'{v}_{s}' for v in variables for s in ['mean','count']]:
        if col not in cov: cov[col]=np.nan
        cov[col]=pd.to_numeric(cov[col],errors='coerce')
    cov=cov.rename(columns={v+'_mean':v for v in variables})
    for v in ['ndvi','evi','lai','sm']:
        cov[v+'_coverage']=cov[v+'_count']/cov.temp_c_count.replace(0,np.nan)
        cov.loc[~cov[v+'_coverage'].ge(.5),v]=np.nan
    assert not cov.duplicated(['cell','month']).any()
    assert cov.month.nunique()==72
    cov.to_csv(P/'data'/'covariates.csv',index=False)
    print(cov.shape)
    display(cov[variables].describe())
    print('Valid fractions:');display(cov.isna().mean().rsub(1))
""")])

nb("03_geometry_anomalies.ipynb",[
md("""# 03 | Geometry correction and seasonal anomalies
Fit angle and spacecraft effects using only pre-2023 observations in training blocks. A cell fixed effect reduces confounding from spatial differences. Apply angle/spacecraft correction to all observations; do not remove spatial levels. This is empirical adjustment, not retrieval of dielectric constant or vegetation water content. Use cell-month medians; retain counts, distinct sampled days, robust spread and uncertainty proxy. No interpolation of missing month/cell combinations.
"""),setup,
code("""
for filename in ['cygnss_observations.parquet']:
    if not (P/'data'/filename).exists():
        raise FileNotFoundError(f'Complete notebooks 01 (full run) and 02 before continuing: missing {filename}')
raw=pd.read_parquet(P/'data'/'cygnss_observations.parquet')
cov=pd.read_csv(BASE/'data'/'covariates.csv',dtype={'cell':str})
assert not cov.duplicated(['cell','month']).any() and cov.month.nunique()==72 and len(cov)==72*cov.cell.nunique(), 'Incomplete original covariate panel; inspect notebook 02.'
forest=cov[['cell','ix','iy','forest_frac']].drop_duplicates('cell')
raw=raw.merge(forest[['cell','forest_frac']],on='cell',how='inner')
raw['month']=pd.to_datetime(raw.month).dt.to_period('M').astype(str)
raw['block']=(raw.ix//4).astype(str)+'_'+(raw.iy//4).astype(str)
# Fixed deterministic 2-degree blocks. Hold-out blocks independent of observed outcomes.
blocks=sorted(((forest.ix//4).astype(str)+'_'+(forest.iy//4).astype(str)).unique())
assert len(blocks)>=6
held=set(blocks[::4])
print('Held blocks:',sorted(held))
train=raw.loc[(raw.month<'2023-01')&(~raw.block.isin(held))].copy()
assert len(train)>100 and train.spacecraft.nunique()>1,'Insufficient training observations for geometry correction'
raw['angle_center']=raw.sp_inc_angle-35
train['angle_center']=train.sp_inc_angle-35
# Within-cell demeaning is algebraically equivalent to fitting cell fixed effects,
# and avoids allocating a large dense cell-dummy design matrix.
train['angle_sq']=train.angle_center**2
spacecraft=sorted(train.spacecraft.unique())
base_sc=spacecraft[0]
for sc in spacecraft[1:]: train[f'sc_{int(sc)}']=train.spacecraft.eq(sc).astype(float)
cols=['angle_center','angle_sq']+[f'sc_{int(sc)}' for sc in spacecraft[1:]]
z=train[['reflectivity_db']+cols]
demeaned=z-z.groupby(train.cell).transform('mean')
coef,_,rank,_=np.linalg.lstsq(demeaned[cols].to_numpy(),demeaned.reflectivity_db.to_numpy(),rcond=None)
assert rank==len(cols),'Geometry design is rank deficient; review spacecraft and cell coverage'
params=dict(zip(cols,coef))
print(params)
sc_effect={int(base_sc):0.,**{int(s):params[f'sc_{int(s)}'] for s in spacecraft[1:]}}
raw['sc_effect']=raw.spacecraft.map(sc_effect)
raw['reflectivity_adj_db']=raw.reflectivity_db-params['angle_center']*raw.angle_center-params['angle_sq']*raw.angle_center**2-raw.sc_effect
raw=raw.dropna(subset=['reflectivity_adj_db'])
fig,axs=plt.subplots(1,2,figsize=(11,4),sharey=True)
for ax,col in zip(axs,['reflectivity_db','reflectivity_adj_db']):
    ax.hexbin(raw.sp_inc_angle,raw[col],gridsize=35,mincnt=1,bins='log');ax.set(xlabel='Incidence angle (°)',title=col)
axs[0].set_ylabel('Reflectivity (dB)');fig.tight_layout();fig.savefig(P/'figures'/'03_geometry_adjustment.png',dpi=300);plt.show()
"""),
code("""
rows=[]
for (cell,month),g in raw.groupby(['cell','month']):
    v=g.reflectivity_adj_db
    rows.append(dict(cell=cell,month=month,reflectivity_db=g.reflectivity_db.median(),
        reflectivity_adj_db=v.median(),n_obs=len(g),n_days=g.date.nunique(),n_spacecraft=g.spacecraft.nunique(),
        iqr_db=v.quantile(.75)-v.quantile(.25),mean_angle=g.sp_inc_angle.mean(),mean_snr=g.ddm_snr.mean()))
agg=pd.DataFrame(rows)
agg['coverage_pass']=(agg.n_obs>=5)&(agg.n_days>=2)
agg.to_csv(P/'data'/'cygnss_monthly_all.csv',index=False)
panel=cov.merge(agg,on=['cell','month'],how='left',validate='one_to_one')
panel.loc[~panel.coverage_pass.eq(True),'reflectivity_adj_db']=np.nan
panel['block']=(panel.ix//4).astype(str)+'_'+(panel.iy//4).astype(str)
panel['held_block']=panel.block.isin(held)
panel['date']=pd.to_datetime(panel.month)
panel['calendar_month']=panel.date.dt.month
variables=['reflectivity_adj_db','ndvi','evi','lai','sm','precip_mm','temp_c','vpd_proxy_kpa']
baseline=panel[panel.date<'2023-01-01']
for v in variables:
    climat=baseline.groupby(['cell','calendar_month'])[v].agg(['mean','count']).reset_index()
    climat.loc[climat['count']<2,'mean']=np.nan
    climat=climat.rename(columns={'mean':v+'_clim','count':v+'_clim_n'})
    panel=panel.merge(climat,on=['cell','calendar_month'],how='left',validate='many_to_one')
    panel[v+'_anom']=panel[v]-panel[v+'_clim']
panel.to_csv(P/'data'/'panel_anomalies.csv',index=False)
print('Valid reflectivity cell-months:',panel.reflectivity_adj_db.notna().sum(),'/',len(panel))
print('Valid reflectivity anomaly cell-months:',panel.reflectivity_adj_db_anom.notna().sum(),'/',len(panel))
display(panel.groupby('date')[['reflectivity_adj_db','evi','sm']].count().describe())
"""),
code("""
fig,axs=plt.subplots(4,1,figsize=(11,10),sharex=True)
for ax,v in zip(axs,['reflectivity_adj_db_anom','evi_anom','precip_mm_anom','vpd_proxy_kpa_anom']):
    g=panel.groupby('date')[v].agg(['median','count'])
    ax.plot(g.index,g['median'],marker='.',ms=3);ax.axhline(0,color='grey',lw=.8);ax.set_ylabel(v)
    ax2=ax.twinx();ax2.plot(g.index,g['count'],color='grey',alpha=.2);ax2.set_ylabel('cells')
fig.tight_layout();fig.savefig(P/'figures'/'03_monthly_anomalies.png',dpi=300);plt.show()
cols=[v+'_anom' for v in variables]
display(panel[cols].corr(min_periods=30))
"""),
md("Checkpoint: verify geometry coefficients, observation coverage and missingness. Anomalies use pre-2023 cell-month climatologies; the held-out cells' historical observations are used only to define their baselines, not for model fitting. Correlations are descriptive and spatially/temporally dependent.")])

nb("04_model_evaluation.ipynb",[
md("""# 04 | Does GNSS-R add predictive information?
Target: next-calendar-month MODIS EVI anomaly, an optical vegetation response proxy, not measured water content. Predictors at month t only. Compare zero-anomaly seasonal baseline, EVI persistence, Ridge regression and Random Forest with and without CYGNSS. Core features use climate and current optical indicators. Optional strict SMAP complete-case sensitivity due to dense forest retrieval gaps. Paired models use exactly the same rows. Training uses 2019–2022 non-held blocks; temporal test uses 2023–2024 non-held blocks; joint test uses 2023–2024 held blocks; no random row split or test hyperparameter tuning. Future target dates define split to avoid crossing cutoff. Historical climatologies from pre-2023 data may exist in held cells, so this is spatial extrapolation conditional on historical climatology, not zero-shot.
"""),setup,
code("""
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error,mean_squared_error,r2_score
panel=pd.read_csv(P/'data'/'panel_anomalies.csv',dtype={'cell':str})
panel['date']=pd.to_datetime(panel.date)
future=panel[['cell','date','evi_anom']].rename(columns={'date':'target_date','evi_anom':'target'})
future['date']=future.target_date-pd.DateOffset(months=1)
d=panel.merge(future,on=['cell','date'],how='inner',validate='one_to_one')
core=['evi_anom','ndvi_anom','lai_anom','precip_mm_anom','temp_c_anom','vpd_proxy_kpa_anom']
gnss=['reflectivity_adj_db_anom']
d['split']=np.where(d.target_date<'2023-01-01',np.where(d.held_block,'excluded','train'),
                   np.where(d.held_block,'joint_test','temporal_test'))
assert (d.target_date>d.date).all()
required=['target','evi_anom','precip_mm_anom','temp_c_anom','vpd_proxy_kpa_anom']+gnss
paired=d.replace([np.inf,-np.inf],np.nan).dropna(subset=required).query("split != 'excluded'").copy()
train_rows=paired[paired.split=='train']
core=[v for v in core if train_rows[v].notna().any()]
print(paired.groupby('split').size())
print('Blocks per split:',paired.groupby('split').block.nunique())
assert (paired.groupby('split').size().reindex(['train','temporal_test','joint_test'],fill_value=0)>=30).all(), 'Insufficient paired coverage; report limitation, expand sampling before modeling.'
"""),
code("""
def score(y,p):
    return dict(rmse=float(np.sqrt(mean_squared_error(y,p))),mae=float(mean_absolute_error(y,p)),r2=float(r2_score(y,p)))
def run(data,features,label):
    tr=data[data.split=='train']
    out=[];preds=[]
    models={'ridge':make_pipeline(SimpleImputer(strategy='median'),StandardScaler(),Ridge(alpha=10)),
            'rf':make_pipeline(SimpleImputer(strategy='median'),RandomForestRegressor(n_estimators=200,min_samples_leaf=10,max_features=.7,random_state=42,n_jobs=-1))}
    for model_name,m in models.items():
        for mode,cols in [('conventional',features),('with_gnss',features+gnss)]:
            m.fit(tr[cols],tr.target)
            for split in ['temporal_test','joint_test']:
                te=data[data.split==split]
                p=m.predict(te[cols])
                out.append(dict(experiment=label,model=model_name,mode=mode,split=split,n=len(te),**score(te.target,p)))
                preds.append(te[['cell','block','date','target_date','target','split']].assign(experiment=label,model=model_name,mode=mode,pred=p))
    for split in ['temporal_test','joint_test']:
        te=data[data.split==split]
        for mode,p in [('seasonal_zero',np.zeros(len(te))),('persistence',te.evi_anom)]:
            out.append(dict(experiment=label,model='baseline',mode=mode,split=split,n=len(te),**score(te.target,p)))
    return pd.DataFrame(out),pd.concat(preds)
metrics,pred=run(paired,core,'core')
sm=paired.dropna(subset=['sm_anom'])
print('SMAP complete-case:',sm.groupby('split').size())
if (sm.groupby('split').size().reindex(['train','temporal_test','joint_test'],fill_value=0)>=30).all():
    extra,extra_pred=run(sm,core+['sm_anom'],'smap_complete_case')
    metrics=pd.concat([metrics,extra],ignore_index=True);pred=pd.concat([pred,extra_pred],ignore_index=True)
else: print('SMAP sensitivity omitted due to sparse recommended-quality retrievals.')
metrics.to_csv(P/'data'/'model_metrics.csv',index=False);pred.to_csv(P/'data'/'model_predictions.csv',index=False)
display(metrics)
"""),
code("""
# Paired bootstrap by spatial block (conditional on observed test months; few blocks = fragile).
rng=np.random.default_rng(42);records=[]
for (exp,model,split),g in pred.groupby(['experiment','model','split']):
    j=g.pivot(index=['cell','block','target_date','target'],columns='mode',values='pred').reset_index()
    j['sq0']=(j.target-j.conventional)**2;j['sq1']=(j.target-j.with_gnss)**2
    groups=[h for _,h in j.groupby('block')]
    delta=np.sqrt(j.sq0.mean())-np.sqrt(j.sq1.mean())
    draws=[]
    if len(groups)>=4:
        for _ in range(500):
            s=pd.concat([groups[i] for i in rng.integers(0,len(groups),len(groups))])
            draws.append(np.sqrt(s.sq0.mean())-np.sqrt(s.sq1.mean()))
    records.append(dict(experiment=exp,model=model,split=split,n=len(j),n_blocks=len(groups),
        rmse_gain=delta,lo=np.quantile(draws,.025) if draws else np.nan,hi=np.quantile(draws,.975) if draws else np.nan))
gains=pd.DataFrame(records);gains.to_csv(P/'data'/'paired_rmse_gain.csv',index=False);display(gains)
plot=metrics.query("experiment=='core'").copy();plot['label']=plot.model+': '+plot['mode']
fig,axs=plt.subplots(1,2,figsize=(12,4),sharey=True)
for ax,(s,g) in zip(axs,plot.groupby('split')):
    ax.barh(g.label,g.rmse);ax.set(title=s,xlabel='EVI anomaly RMSE (lower better)')
fig.tight_layout();fig.savefig(P/'figures'/'04_model_comparison.png',dpi=300);plt.show()
"""),
md("Do not claim incremental useful information unless improvement is consistent on matched test rows. Report negative/uncertain gains honestly, sample sizes and limits of the conditional block bootstrap; no field water-content validation.")])

nb("05_maps_and_report.ipynb",[
md("# 05 | QGIS-ready mapping and audit\nMap sampled reflectivity, coverage and drought-period departures without interpolating unsupported locations; export GeoPackage and GeoTIFF grids. Report actual metrics only."),setup,
code("""
import geopandas as gpd
from shapely.geometry import box
from rasterio.transform import from_origin
import rasterio
panel=pd.read_csv(P/'data'/'panel_anomalies.csv',dtype={'cell':str})
panel['date']=pd.to_datetime(panel.date)
event=panel[panel.date.between('2023-08-01','2023-11-01')]
summary=event.groupby(['cell','ix','iy'],as_index=False).agg(
    reflectivity_db=('reflectivity_adj_db','median'),
    reflectivity_anom_db=('reflectivity_adj_db_anom','median'),
    evi_anom=('evi_anom','median'),n_obs=('n_obs','sum'),valid_months=('reflectivity_adj_db','count'))
summary.loc[summary.valid_months<2,['reflectivity_db','reflectivity_anom_db']]=np.nan
geometry=[box(WEST+x*STEP,SOUTH+y*STEP,WEST+(x+1)*STEP,SOUTH+(y+1)*STEP) for x,y in zip(summary.ix,summary.iy)]
geo=gpd.GeoDataFrame(summary,geometry=geometry,crs='EPSG:4326')
geo.to_file(P/'qgis'/'drought_grid.gpkg',layer='event_2023_aug_nov',driver='GPKG')
for col in ['reflectivity_db','reflectivity_anom_db','n_obs','valid_months']:
    arr=np.full((round((NORTH-SOUTH)/STEP),round((EAST-WEST)/STEP)),-9999,dtype='float32')
    for row in summary.itertuples():
        val=getattr(row,col)
        if np.isfinite(val): arr[arr.shape[0]-1-int(row.iy),int(row.ix)]=val
    with rasterio.open(P/'qgis'/f'{col}.tif','w',driver='GTiff',height=arr.shape[0],width=arr.shape[1],count=1,dtype='float32',crs='EPSG:4326',transform=from_origin(WEST,NORTH,STEP,STEP),nodata=-9999) as dst:
        dst.write(arr,1)
fig,axs=plt.subplots(1,3,figsize=(14,5))
for ax,col,cmap in zip(axs,['reflectivity_db','reflectivity_anom_db','n_obs'],['viridis','RdBu_r','magma']):
    if geo[col].notna().any():
        geo.plot(ax=ax,column=col,cmap=cmap,legend=True,edgecolor='white',linewidth=.2,missing_kwds={'color':'lightgrey'})
    else:
        geo.plot(ax=ax,color='lightgrey',edgecolor='white',linewidth=.2)
        ax.text(.5,.5,'No valid observations',transform=ax.transAxes,ha='center')
    ax.set_title(col);ax.set_xlabel('Longitude');ax.set_ylabel('Latitude')
fig.suptitle('Southern Amazon sampled cells, Aug–Nov 2023');fig.tight_layout();fig.savefig(P/'figures'/'05_drought_maps.png',dpi=300);plt.show()
"""),
code("""
metrics=pd.read_csv(P/'data'/'model_metrics.csv')
gains=pd.read_csv(P/'data'/'paired_rmse_gain.csv')
qc=pd.read_csv(P/'data'/'cygnss_qc.csv')
print('Sampled granules:',len(qc),'AOI observations:',qc.n_aoi.sum(),'QA passed:',qc.n_pass.sum())
print('Panel rows:',len(panel),'valid CYGNSS cell-months:',panel.reflectivity_adj_db.notna().sum())
display(metrics);display(gains)
print('Map outputs:',list((P/'qgis').glob('*.tif')))
"""),
md("Final checkpoint: inspect the map and metrics, then open the GeoPackage/rasters in QGIS. Add a geographic grid, scale, legend, dates, coverage mask and sources. Do not publish a completed project until results are actually validated.")])
