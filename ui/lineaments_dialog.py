"""Small asynchronous MIRAGE panel and exact-window raster/curve preview."""
from pathlib import Path

import numpy as np
from qgis.PyQt.QtCore import QPointF
from qgis.PyQt.QtGui import QImage, QPixmap, QPainter, QPen, QColor, QPolygonF
from qgis.PyQt.QtWidgets import (QDialog, QVBoxLayout, QFormLayout, QHBoxLayout,
                                QLabel, QComboBox, QDoubleSpinBox, QSpinBox,
                                QLineEdit, QPushButton, QFileDialog)
from qgis.core import QgsApplication, QgsTask, QgsProject, QgsVectorLayer, QgsRasterLayer, QgsMapLayerProxyModel
from qgis.gui import QgsMapLayerComboBox

from .lineament_text import label
from .host_errors import host_error
from ..terraworkbench_core import lineaments
from ..qgis_plugin.lineaments import execute, input_source, read_source, engine


class LineamentsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(label('title'))
        from .quantities import quantity_help
        self.setToolTip(quantity_help())
        from .i18n import translate
        self.setToolTip(self.toolTip() + "\n" + translate('Worms are XY lines per height, not connected LineStringZ.'))
        self.resize(650, 620)
        self._task = None
        self._disposed = False
        self.preview_window = None
        layout = QVBoxLayout(self)
        self.notice = QLabel(label('warning') + '\n' + translate('Worms are XY lines per height, not connected LineStringZ.'))
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        form = QFormLayout()
        layout.addLayout(form)
        self.input = QgsMapLayerComboBox()
        self.input.setFilters(QgsMapLayerProxyModel.RasterLayer)
        form.addRow(label('input'),self.input)
        self.route = QComboBox()
        for key in ('geomatic','neural'):
            self.route.addItem(label(key),key)
        form.addRow(label('route'),self.route)
        self.method = QComboBox()
        self.route.currentIndexChanged.connect(self._methods)
        self._methods()
        form.addRow(label('method'),self.method)
        self.preparation = QComboBox()
        for key in ('none','rtp','tilt','thdr','dx','dy','dz'):
            self.preparation.addItem(label(key),key)
        form.addRow(label('prepare'),self.preparation)
        self.inclination = QDoubleSpinBox()
        self.inclination.setRange(-90,90)
        self.inclination.setValue(55)
        self.declination = QDoubleSpinBox()
        self.declination.setRange(-360,360)
        form.addRow(label('inclination'),self.inclination)
        form.addRow(label('declination'),self.declination)
        self.threshold = QDoubleSpinBox()
        self.threshold.setRange(0,1)
        self.threshold.setSingleStep(.05)
        self.threshold.setValue(self._profile_threshold())
        self.length = QSpinBox()
        self.length.setRange(2,100000)
        self.length.setValue(4)
        form.addRow(label('threshold'),self.threshold)
        form.addRow(label('length'),self.length)
        self.heights = QLineEdit('0,50,100')
        self.scales = QLineEdit('25,50,100')
        form.addRow(label('heights'),self.heights)
        form.addRow(label('scales'),self.scales)
        self.model = QLineEdit()
        self.output = QLineEdit()
        for key, widget in [('model',self.model),('output',self.output)]:
            row = QHBoxLayout()
            row.addWidget(widget)
            button = QPushButton(label('browse'))
            button.clicked.connect(lambda checked=False,k=key,w=widget:self._browse(k,w))
            row.addWidget(button)
            form.addRow(label(key),row)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        row = QHBoxLayout()
        self.recommend_button = QPushButton(label('recommend'))
        self.preview_button = QPushButton(label('preview'))
        self.run_button = QPushButton(label('run'))
        self.cancel_button = QPushButton(label('cancel'))
        for button in (self.recommend_button,self.preview_button,self.run_button,self.cancel_button):
            row.addWidget(button)
        layout.addLayout(row)
        self.recommend_button.clicked.connect(self.recommend)
        self.preview_button.clicked.connect(lambda:self.start(True))
        self.run_button.clicked.connect(lambda:self.start(False))
        self.cancel_button.clicked.connect(self.cancel)
        self.install_button = QPushButton(label('install'))
        self.install_button.clicked.connect(self.dependencies)
        layout.addWidget(self.install_button)
        self.method.currentIndexChanged.connect(self._method_changed)
        self.preparation.currentIndexChanged.connect(self._controls)
        self._controls()
        try:
            self.status.setText(label('installed').format(version=engine().__version__))
        except lineaments.MirageUnavailable:
            self.status.setText(label('missing'))

    def _methods(self):
        self.method.clear()
        keys = ('onnx',) if self.route.currentData() == 'neural' else ('calibrated','legacy-array','thdr','legacy','worming','wavelets','anisotropy')
        for key in keys:
            self.method.addItem(label(key),key)
        if hasattr(self,'threshold'):
            self.threshold.setValue(.5 if self.route.currentData() == 'neural' else self._profile_threshold())

    def _profile_threshold(self):
        try:
            return float(lineaments.profile_defaults()['threshold'])
        except (lineaments.MirageUnavailable, KeyError):
            return .2

    def _method_changed(self):
        method = self.method.currentData()
        if method == 'calibrated':
            self.threshold.setValue(self._profile_threshold())
        elif method == 'onnx':
            self.threshold.setValue(.5)
        elif method is not None:
            self.threshold.setValue(.2)
        self._controls()

    def _controls(self):
        method = self.method.currentData()
        self.heights.setEnabled(method == 'worming')
        self.scales.setEnabled(method == 'wavelets')
        self.model.setEnabled(method == 'onnx')
        self.threshold.setEnabled(method != 'anisotropy')
        self.length.setEnabled(method != 'anisotropy')
        self.inclination.setEnabled(self.preparation.currentData() == 'rtp')
        self.declination.setEnabled(self.preparation.currentData() == 'rtp')

    def _browse(self,key,widget):
        if key == 'output':
            filename, _ = QFileDialog.getSaveFileName(self,label(key),'','GeoPackage (*.gpkg)')
        else:
            filename, _ = QFileDialog.getOpenFileName(self,label(key),'','JSON (*.json)')
        if filename:
            widget.setText(filename)

    def dependencies(self):
        from .dependency_dialog import open_dependency_dialog
        open_dependency_dialog(self)

    def recommend(self):
        self.start(preview=True, recommendation=True)

    def start(self,preview=False, recommendation=False):
        if self._task is not None:
            return
        try:
            source = input_source(self.input.currentLayer())
            destination = None if preview else self.output.text().strip()
            if not preview and not destination:
                self._browse('output',self.output)
                destination = self.output.text().strip()
                if not destination:
                    return
            parameters = dict(route=self.route.currentData(),method=self.method.currentData(),
                              preparation=self.preparation.currentData(),threshold=self.threshold.value(),
                              minimum_cells=self.length.value(),model=self.model.text().strip() or None,
                              heights=tuple(float(v) for v in self.heights.text().split(',')),
                              scales=tuple(float(v) for v in self.scales.text().split(',')),
                              inclination=self.inclination.value(),declination=self.declination.value())
            raster = None if preview else str(Path(destination).with_suffix('.response.tif'))
            def work(task):
                grid = read_source(source, window=192 if preview else None, cancelled=task.isCanceled)
                if recommendation:
                    plan = engine().recommend(grid.values, grid.geotransform[1], input_kind='unknown',
                                              minimum_length_m=grid.geotransform[1]*parameters['minimum_cells'])
                    if task.isCanceled():
                        raise InterruptedError('MIRAGE processing cancelled.')
                    return plan, None, grid
                result, provenance = execute(grid,destination,raster=raster,preview=preview,cancelled=task.isCanceled,**parameters)
                return result, provenance, grid
            def finished(error,value):
                if self._task is not task:
                    return
                self._task = None
                if self._disposed:
                    return
                self._busy(False)
                if error or value is None:
                    self.status.setText(label('error').format(error=host_error(error) if error else label('cancel')))
                    return
                result,provenance,grid = value
                if recommendation:
                    candidate = next(item for item in result['candidates'] if item['id'] == 'balanced')
                    self.length.setValue(candidate['params']['LTHR'])
                    if self.method.currentData() == 'legacy':
                        self.threshold.setValue(candidate['params']['GTHR']/100)
                    self.heights.setText(','.join(str(round(grid.geotransform[1]*factor,6)) for factor in (0,2,4)))
                    self.scales.setText(','.join(str(round(grid.geotransform[1]*factor,6)) for factor in (1,2,4)))
                    self.status.setText(label('recommend')+'\n'+label('warning'))
                    return
                self.status.setText(label('installed').format(version=provenance['version']))
                if preview:
                    self.show_preview(result,grid)
                else:
                    vector = QgsVectorLayer(destination + '|layername=lineaments', Path(destination).stem, 'ogr')
                    if vector.isValid():
                        from ..qgis_plugin.lineaments import style_lineaments
                        style_lineaments(vector)
                        QgsProject.instance().addMapLayer(vector)
                    response = QgsRasterLayer(raster, Path(raster).stem)
                    if response.isValid():
                        QgsProject.instance().addMapLayer(response)
            task = QgsTask.fromFunction(label('title'),work,on_finished=finished)
            # QGIS can terminate a queued task before fromFunction.run executes;
            # that path does not always invoke the convenience callback.
            task.taskTerminated.connect(lambda:finished(InterruptedError(label('cancel')),None))
            self._task = task
            self._busy(True)
            QgsApplication.taskManager().addTask(self._task)
        except Exception as error:
            self.status.setText(label('error').format(error=host_error(error)))

    def _busy(self,value):
        for widget in (self.run_button,self.preview_button,self.recommend_button):
            widget.setEnabled(not value)
        if value:
            self.status.setText(label('busy'))

    def cancel(self):
        if self._task is not None:
            self._task.cancel()

    def show_preview(self,result,grid):
        values = result.strength
        gray = np.ascontiguousarray(np.clip(values,0,1)*255,dtype=np.uint8)
        ny,nx = gray.shape
        image = QImage(gray.data,nx,ny,nx,QImage.Format_Grayscale8).copy()
        pixmap = QPixmap.fromImage(image)
        painter = QPainter(pixmap)
        painter.setPen(QPen(QColor('red'),1))
        gt = grid.geotransform
        for line in result.lines:
            painter.drawPolyline(QPolygonF([QPointF((x-gt[0])/gt[1],(y-gt[3])/gt[5]) for x,y in line.coords]))
        painter.end()
        if self.preview_window is not None:
            self.preview_window.close()
        self.preview_window = QDialog(self)
        self.preview_window.setWindowTitle(label('preview'))
        layout = QVBoxLayout(self.preview_window)
        image_label = QLabel()
        image_label.setPixmap(pixmap.scaled(nx*3,ny*3))
        layout.addWidget(image_label)
        layout.addWidget(QLabel(label('warning')))
        self.preview_window.show()

    def dispose(self):
        self._disposed = True
        self.cancel()
        self.close()

    def closeEvent(self,event):
        self.cancel()
        super().closeEvent(event)
