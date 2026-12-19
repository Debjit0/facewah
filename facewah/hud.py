"""Paint mirrored tracking graphics on a preview copy only."""
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap

ICE = '#64f5ff'
LIME = '#c3ff59'
LIPS = (61,185,40,39,37,0,267,269,270,409,291,375,321,405,314,17,84,181,91,146)


def render(rgb, points, level, fps, height):
    h, w = rgb.shape[:2]
    image = QImage(rgb.data, w, h, rgb.strides[0], QImage.Format_RGB888)
    canvas = QPixmap.fromImage(image.flipped(Qt.Horizontal)).scaledToHeight(
        height*2, Qt.SmoothTransformation)
    p = QPainter(canvas)
    p.scale(canvas.height()/360, canvas.height()/360)
    W, H = 360*w/h, 360
    p.fillRect(QRectF(0,0,W,H), QColor(0,21,36,64))
    font = QFont('Menlo')
    font.setPixelSize(10)
    font.setBold(True)
    p.setFont(font)

    def line(x,y,a,b):
        p.drawLine(QPointF(x,y), QPointF(a,b))

    def label(x,y,text,color):
        width = p.fontMetrics().horizontalAdvance(text)+12
        x = min(max(x,3), W-width-3)
        p.fillRect(QRectF(x,y,width,17), QColor(3,16,25,218))
        p.setPen(QColor(color))
        p.drawText(QPointF(x+6,y+12),text)

    def box(coords, pad, color, title):
        xs, ys = zip(*coords)
        l,r = max(4,min(xs)-pad),min(W-4,max(xs)+pad)
        t,b = max(4,min(ys)-pad),min(H-4,max(ys)+pad)
        if l >= r or t >= b:
            return
        edge = QColor(color)
        edge.setAlpha(145)
        p.setPen(QPen(edge,.8))
        p.drawRect(QRectF(l,t,r-l,b-t))
        p.setPen(QPen(QColor(color),2))
        size = min(16,(r-l)/4,(b-t)/4)
        for x,dx in [(l,size),(r,-size)]:
            for y,dy in [(t,size),(b,-size)]:
                line(x,y,x+dx,y)
                line(x,y,x,y+dy)
        label(l,t-19 if t>44 else t+3,title,color)

    p.setPen(QPen(QColor(90,219,255,28),.6))
    for y in range(0,H,4):
        line(0,y,W,y)
    for x in range(20,int(W),40):
        for y in range(20,H,40):
            line(x-3,y,x+3,y)
            line(x,y-3,x,y+3)
    p.setRenderHint(QPainter.Antialiasing)
    if points:
        xy = [((1-q.x)*W,q.y*H) for q in points]
        box(xy,9,ICE,'FACE / 01')
        p.setPen(QPen(QColor(132,239,255,130),1.5))
        for x,y in xy[::4]:
            p.drawPoint(QPointF(x,y))
        mouth = [xy[i] for i in LIPS]
        box(mouth,7,LIME,'WAH' if level is None else f'WAH {level:03d}%')
        p.setPen(QPen(QColor(LIME),1))
        for a,b in zip(mouth,mouth[1:]+mouth[:1]):
            line(*a,*b)
        p.setPen(QPen(QColor(LIME),3))
        for i in (13,14):
            p.drawPoint(QPointF(*xy[i]))
    label(8,7,'FW / OPTICAL',ICE)
    label(W-83,7,'LOCKED' if points else 'SEARCHING',ICE if points else '#ffbf70')
    label(8,H-25,f'{w}x{h}  {fps:02.0f} FPS',ICE)
    for i in range(24):
        active = level is not None and i*100 < level*24
        p.fillRect(QRectF(W-130+i*5,H-21,3,10), QColor(LIME if active else '#45616a'))
    p.end()
    canvas.setDevicePixelRatio(2)
    return canvas
