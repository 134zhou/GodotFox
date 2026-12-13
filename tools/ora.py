"""分层稿（OpenRaster）的读取、合成与原子回写。画布固定 1024 x 1536。"""
from io import BytesIO
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

from PIL import Image

CANVAS = (1024, 1536)


def png(image):
    stream = BytesIO()
    image.save(stream, "PNG")
    return stream.getvalue()


def stacked_layers(data):
    """stack.xml 自上而下书写，这里返回自下而上的绘制顺序。"""
    return list(reversed(ET.fromstring(data).findall("stack/layer")))


def composite(read, layers, visible=None, size=CANVAS, background=None):
    """按绘制顺序把图层叠到画布。read 按 src 取字节，visible 覆盖默认的可见性判据。"""
    page = Image.new("RGBA", size, background or (0, 0, 0, 0))
    for layer in layers:
        if not (visible(layer) if visible else layer.get("visibility") == "visible"):
            continue
        page.alpha_composite(Image.open(BytesIO(read(layer.get("src")))).convert("RGBA"),
                             (int(layer.get("x")), int(layer.get("y"))))
    return page


def merged_reference(path, background, size):
    """取分层稿自带的合成图，叠上视口底色并缩放到视口尺寸。"""
    with ZipFile(path) as archive:
        art = Image.open(BytesIO(archive.read("mergedimage.png"))).convert("RGBA")
    page = Image.new("RGBA", art.size, background + (255,))
    page.alpha_composite(art)
    return page.convert("RGB").resize(size, Image.Resampling.LANCZOS)


def rewrite(path, files, xml):
    """把改过的条目连同重算的合成图与缩略图原子写回同一份 ORA。"""
    files["stack.xml"] = ET.tostring(xml, encoding="utf-8")
    merged = composite(lambda src: files[src], reversed(xml.find("stack")))
    files["mergedimage.png"] = png(merged)
    merged.thumbnail((256, 256))
    files["Thumbnails/thumbnail.png"] = png(merged)
    temp = path.with_suffix(".tmp")
    with ZipFile(temp, "w", ZIP_DEFLATED) as out:
        for name, data in files.items():
            out.writestr(name, data, compress_type=0 if name == "mimetype" else ZIP_DEFLATED)
    temp.replace(path)
