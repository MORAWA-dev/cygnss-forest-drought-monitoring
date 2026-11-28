from pathlib import Path
from qgis.core import *
from qgis.PyQt.QtGui import QColor, QFont

ROOT=Path(__file__).resolve().parent
app=QgsApplication.instance()
if app is None:
    app=QgsApplication([],False)
    app.setPrefixPath('/Applications/QGIS.app/Contents/Resources/qgis',True)
    app.initQgis()
p=QgsProject.instance();p.clear();p.setCrs(QgsCoordinateReferenceSystem('EPSG:4326'))
p.setFilePathStorage(Qgis.FilePathType.Relative)
extent=QgsRectangle(-62.15,-13.15,-54.85,-6.85)
layout=QgsPrintLayout(p);layout.initializeDefaults();layout.setName('Southern Amazon reflectivity and sampling support')
layout.pageCollection().pages()[0].setPageSize('A4',QgsLayoutItemPage.Landscape);layout.renderContext().setDpi(300)
def place(item,x,y,w,h):
    layout.addLayoutItem(item);item.attemptMove(QgsLayoutPoint(x,y));item.attemptResize(QgsLayoutSize(w,h));return item
def label(s,x,y,w,h,size=9,bold=False):
    item=QgsLayoutItemLabel(layout);item.setText(s);f=QFont('Helvetica',size);f.setBold(bold);item.setFont(f);item.setFontColor(QColor('#1c3039'));item.setMargin(0);return place(item,x,y,w,h)
label('CYGNSS reflectivity during the 2023 southern Amazon drought window',10,7,277,12,15,True)
label('August–November 2023 | 0.5° cells | ≥80% WorldCover 2021 tree cover',10,20,277,8,10)
base=QgsVectorLayer(str(ROOT/'drought_grid.gpkg')+'|layername=event_2023_aug_nov','Dense tree-cover cells','ogr');assert base.isValid()
base.renderer().setSymbol(QgsFillSymbol.createSimple({'color':'#d4d4d4','outline_color':'#ffffff','outline_width':'0.1'}));p.addMapLayer(base)
specs=[('reflectivity_db','Adjusted reflectivity (dB)',[(-36,'#442266'),(-32,'#345c8b'),(-28,'#248c83'),(-24,'#e4c94d')]),('reflectivity_anom_db','Reflectivity anomaly (dB)',[(-4,'#2166ac'),(-2,'#92c5de'),(0,'#f7f7f7'),(2,'#f4a582'),(4,'#b2182b')]),('n_obs','QA-passing observations',[(0,'#200c3a'),(40,'#76358b'),(80,'#d66c60'),(140,'#ffeb9a')])]
for i,(field,title,stops) in enumerate(specs):
    x=10+93*i
    layer=QgsRasterLayer(str(ROOT/f'{field}.tif'),title);assert layer.isValid()
    ramp=QgsColorRampShader(stops[0][0],stops[-1][0]);ramp.setColorRampType(QgsColorRampShader.Interpolated);ramp.setColorRampItemList([QgsColorRampShader.ColorRampItem(v,QColor(c),str(v)) for v,c in stops]);shader=QgsRasterShader(stops[0][0],stops[-1][0]);shader.setRasterShaderFunction(ramp);renderer=QgsSingleBandPseudoColorRenderer(layer.dataProvider(),1,shader);renderer.setClassificationMin(stops[0][0]);renderer.setClassificationMax(stops[-1][0]);layer.setRenderer(renderer);p.addMapLayer(layer)
    label(title,x,31,88,8,10,True)
    m=place(QgsLayoutItemMap(layout),x,42,88,88);m.setCrs(p.crs());m.setLayers([layer,base]);m.setKeepLayerSet(True);m.zoomToExtent(extent);m.setFrameEnabled(True)
    grid=m.grid();grid.setEnabled(True);grid.setIntervalX(2);grid.setIntervalY(2);grid.setLineSymbol(QgsLineSymbol.createSimple({'line_color':'#919191','line_width':'0.12','line_style':'dot'}));grid.setAnnotationEnabled(True);grid.setAnnotationPrecision(0)
    grid.setAnnotationDisplay(QgsLayoutItemMapGrid.HideAll,QgsLayoutItemMapGrid.Right)
    if i>0: grid.setAnnotationDisplay(QgsLayoutItemMapGrid.HideAll,QgsLayoutItemMapGrid.Left)
    for j,(v,c) in enumerate(stops):
        sw=QgsLayoutItemShape(layout);sw.setShapeType(QgsLayoutItemShape.Rectangle);sw.setSymbol(QgsFillSymbol.createSimple({'color':c,'outline_style':'no'}));place(sw,x+j*16,143,12,4);label(str(v),x+j*16,148,15,6,8)
    if i==0:
        label('N ↑',x+4,44,14,7,9,True)
        sb=QgsLayoutItemScaleBar(layout);sb.setStyle('Single Box');sb.setLinkedMap(m);sb.applyDefaultSize();sb.setUnits(Qgis.DistanceUnit.Kilometers);sb.setUnitsPerSegment(100);sb.setNumberOfSegments(2);sb.setNumberOfSegmentsLeft(0);sb.setUnitLabel('km');place(sb,x+4,157,60,8)
support=QgsRasterLayer(str(ROOT/'valid_months.tif'),'Valid reflectivity months');assert support.isValid();p.addMapLayer(support)
label('Grey: forest cells lacking sufficient reflectivity support. White: excluded cells outside the dense-tree-cover mask.',10,173,277,8,9)
label('Anomalies relative to 2019–2022 calendar-month climatology; event reflectivity requires ≥2 valid months. Counts include all QA-passing observations.',10,181,277,8,8)
label('Sources: NASA CYGNSS L1 v3.2; ESA WorldCover 2021. WGS 84. Ibrahim Kabore | Independent research pilot, 2026.',10,191,277,8,8)
p.layoutManager().addLayout(layout);p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(extent,p.crs()));p.setFileName(str(ROOT/'southern_amazon_cygnss.qgz'));assert p.write()
exporter=QgsLayoutExporter(layout);im=QgsLayoutExporter.ImageExportSettings();im.dpi=300
assert exporter.exportToImage(str(ROOT/'southern_amazon_cygnss.png'),im)==QgsLayoutExporter.Success
assert exporter.exportToPdf(str(ROOT/'southern_amazon_cygnss.pdf'),QgsLayoutExporter.PdfExportSettings())==QgsLayoutExporter.Success
print('QGIS project and publication layout exported',flush=True)
