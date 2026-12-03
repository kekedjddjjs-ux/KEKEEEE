"""Small PyMuPDF-compatible adapter for the two PDF operations Copito uses."""
from java import jclass, jarray, jbyte
import json

Bridge = jclass('com.copito.ia.PdfBridge')

class Matrix:
    def __init__(self, x, y):
        self.x = float(x)
        self.y = float(y)

class Pixmap:
    def __init__(self, data):
        self.data = data
    def tobytes(self, format):
        if format != 'png':
            raise ValueError('Only PNG is supported')
        return self.data

class Rect:
    def __init__(self, width, height):
        self.width, self.height = width, height

class Page:
    def __init__(self, data):
        self.data = data
        width, height = json.loads(str(Bridge.pageSize(jarray(jbyte)(data))))
        self.rect = Rect(width, height)
    def get_pixmap(self, matrix, alpha=False):
        return Pixmap(bytes(Bridge.render(jarray(jbyte)(self.data), matrix.x, matrix.y)))

class Document:
    def __init__(self, data):
        self.data = data
        self.is_encrypted = False
        self.page = Page(data)
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def __len__(self): return 1
    def __getitem__(self, index):
        if index != 0: raise IndexError(index)
        return self.page

def open(*, stream, filetype):
    if filetype != 'pdf': raise ValueError('Only PDF is supported')
    return Document(stream)
