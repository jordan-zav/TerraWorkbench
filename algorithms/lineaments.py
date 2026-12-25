"""Processing entry points call only the installed MIRAGE public API."""
from qgis.core import (QgsProcessingAlgorithm, QgsProcessingException,
                       QgsProcessingParameterRasterLayer, QgsProcessingParameterEnum,
                       QgsProcessingParameterNumber, QgsProcessingParameterString,
                       QgsProcessingParameterFile, QgsProcessingParameterFileDestination, QgsVariantUtils)
from ..qgis_plugin.lineaments import execute, read_input
from ..ui.lineament_text import label
from ..ui.processing_labels import optional_description


class LineamentsAlgorithm(QgsProcessingAlgorithm):
    fixed_method = None

    def name(self):
        return 'mirage_'+(self.fixed_method or 'extract')

    def displayName(self):
        return label(self.fixed_method or 'title')

    def group(self):
        return label('title')

    def groupId(self):
        return 'mirage'

    def shortHelpString(self):
        return label('warning')+' '+label('metric')

    def createInstance(self):
        return type(self)()

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterRasterLayer('INPUT', label('input')))
        self.addParameter(QgsProcessingParameterEnum('ROUTE', label('route'), options=[label('geomatic'),label('neural')], defaultValue=0))
        self.methods = ['legacy','thdr','worming','wavelets','anisotropy','onnx','calibrated','legacy-array']
        self.addParameter(QgsProcessingParameterEnum('METHOD',label('method'),options=[label(key) for key in self.methods],defaultValue=self.methods.index(self.fixed_method or 'calibrated')))
        self.preparations = ['none','rtp','tilt','thdr','dx','dy','dz']
        self.addParameter(QgsProcessingParameterEnum('PREPARE',label('prepare'),options=[label(key) for key in self.preparations],defaultValue=0))
        self.addParameter(QgsProcessingParameterNumber('THRESHOLD',label('threshold_auto'),type=QgsProcessingParameterNumber.Type.Double,defaultValue=None,optional=True,minValue=0,maxValue=1))
        for key, name, default, minimum, maximum in [('LENGTH','length',4,2,100000),('INCLINATION','inclination',55,-90,90),('DECLINATION','declination',0,-360,360)]:
            self.addParameter(QgsProcessingParameterNumber(key,label(name),type=QgsProcessingParameterNumber.Type.Double,defaultValue=default,minValue=minimum,maxValue=maximum))
        self.addParameter(QgsProcessingParameterString('HEIGHTS',label('heights'),defaultValue='0,50,100'))
        self.addParameter(QgsProcessingParameterString('SCALES',label('scales'),defaultValue='25,50,100'))
        self.addParameter(QgsProcessingParameterFile('MODEL',optional_description(label('model')),optional=True,extension='json'))
        self.addParameter(QgsProcessingParameterFileDestination('OUTPUT',label('output'),fileFilter='GeoPackage (*.gpkg)'))
        self.addParameter(QgsProcessingParameterFileDestination('RASTER',optional_description(label('raster')),fileFilter='GeoTIFF (*.tif)',optional=True))

    def processAlgorithm(self, parameters, context, feedback):
        grid = read_input(self.parameterAsRasterLayer(parameters,'INPUT',context))
        output = self.parameterAsFileOutput(parameters,'OUTPUT',context)
        raster = self.parameterAsFileOutput(parameters,'RASTER',context) or None
        method = self.fixed_method or self.methods[self.parameterAsEnum(parameters,'METHOD',context)]
        route = ('geomatic','neural')[self.parameterAsEnum(parameters,'ROUTE',context)]
        threshold = self.parameterAsDouble(parameters,'THRESHOLD',context) if not QgsVariantUtils.isNull(parameters.get('THRESHOLD')) else None
        if route == 'neural':
            method = 'onnx'
        if method == 'anisotropy' and raster is None:
            from pathlib import Path
            raster = str(Path(output).with_suffix('.anisotropy.tif'))
        try:
            execute(grid,output,raster=raster,cancelled=feedback.isCanceled,
                    feedback=feedback,tool='terraworkbench:'+self.name(),
                    route=route,
                    method=method,preparation=self.preparations[self.parameterAsEnum(parameters,'PREPARE',context)],
                    threshold=threshold,
                    minimum_cells=int(self.parameterAsDouble(parameters,'LENGTH',context)),
                    inclination=self.parameterAsDouble(parameters,'INCLINATION',context),
                    declination=self.parameterAsDouble(parameters,'DECLINATION',context),
                    heights=tuple(float(v) for v in self.parameterAsString(parameters,'HEIGHTS',context).split(',')),
                    scales=tuple(float(v) for v in self.parameterAsString(parameters,'SCALES',context).split(',')),
                    model=self.parameterAsFile(parameters,'MODEL',context) or None)
        except Exception as error:
            raise QgsProcessingException(label('error').format(error=error)) from error
        self._style_output = output
        return {'OUTPUT':output,'RASTER':raster}


    def postProcessAlgorithm(self, context, feedback):
        # Publication and renderer construction belong to the GUI thread.
        from qgis.core import QgsVectorLayer
        from ..qgis_plugin.lineaments import style_lineaments
        if getattr(self, "_style_output", None):
            layer = QgsVectorLayer(self._style_output + "|layername=lineaments", label('title'), "ogr")
            if layer.isValid():
                style_lineaments(layer)
                from pathlib import Path
                layer.saveNamedStyle(str(Path(self._style_output).with_suffix(".qml")))
        return {}


class WormingAlgorithm(LineamentsAlgorithm):
    fixed_method = 'worming'


class WaveletsAlgorithm(LineamentsAlgorithm):
    fixed_method = 'wavelets'


class AnisotropyAlgorithm(LineamentsAlgorithm):
    fixed_method = 'anisotropy'
