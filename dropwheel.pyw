"""DropWheel: drag a file, press Shift, drop it on a slice of the wheel to convert/edit it.
Inner ring = convert to another format, outer ring = actions.
Output goes next to the original; the original is never changed."""
import sys, re, json, hashlib, urllib.request, math, ctypes, threading, tempfile, random, subprocess, zipfile
from pathlib import Path
from types import SimpleNamespace as NS
from PIL import Image, ImageOps, ImageDraw, ImageFilter

IMG = {'.png', '.jpg', '.jpeg', '.webp', '.bmp', '.gif', '.tif', '.tiff', '.ico'}
VID = {'.mp4', '.mov', '.mkv', '.avi', '.webm', '.m4v', '.wmv', '.flv'}
AUD = {'.mp3', '.wav', '.m4a', '.flac', '.ogg', '.aac', '.wma', '.opus'}


def out_path(src, suffix, ext):
    p, i = src.with_name(f"{src.stem}{suffix}{ext}"), 1
    while p.exists():
        p, i = src.with_name(f"{src.stem}{suffix} ({i}){ext}"), i + 1
    return p


def each(fn):
    """Turn a one-file op into an op over a list of files."""
    return lambda files: [o for f in files for o in fn(f)]


# ---------- images ----------
def flatten(im):
    rgba = im.convert('RGBA')
    bg = Image.new('RGB', im.size, 'white')
    bg.paste(rgba, mask=rgba.split()[3])
    return bg


def save_img(im, dst, compress=False):
    ext = dst.suffix.lower()
    if ext in ('.jpg', '.jpeg', '.pdf', '.bmp') and im.mode not in ('RGB', 'L'):
        im = flatten(im)
    kw = {}
    if compress:
        kw = {'quality': 70, 'optimize': True} if ext in ('.jpg', '.jpeg', '.webp') else {'optimize': True}
    im.save(dst, **kw)  # no exif= passed, so metadata is dropped
    return dst


# shortcut: animated GIFs keep only the first frame; add ImageSequence handling if needed.
def img_convert(ext):
    def f(src):
        with Image.open(src) as im:
            return [save_img(ImageOps.exif_transpose(im), out_path(src, '', ext))]
    return each(f)


def img_edit(suffix, fn, compress=False, ext=None):
    def f(src):
        with Image.open(src) as im:
            return [save_img(fn(ImageOps.exif_transpose(im)), out_path(src, suffix, ext or src.suffix), compress)]
    return each(f)


def square(im):
    s = min(im.size)
    return im.crop(((im.width - s) // 2, (im.height - s) // 2, (im.width + s) // 2, (im.height + s) // 2))


def add_frame(im):
    """Rounded image with a soft shadow on a warm gradient, like a showcase screenshot."""
    im = im.convert('RGBA')
    w, h = im.size
    pad, rad = int(max(w, h) * 0.09), int(min(w, h) * 0.04)
    W, H = w + 2 * pad, h + 2 * pad
    g = Image.linear_gradient('L').resize((W, H)).rotate(-35, expand=False, fillcolor=255)
    bg = Image.composite(Image.new('RGBA', (W, H), (156, 60, 220, 255)), Image.new('RGBA', (W, H), (255, 140, 60, 255)), g)
    mask = Image.new('L', (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), rad, fill=255)
    shadow = Image.new('L', (W, H), 0)
    shadow.paste(mask, (pad, pad + pad // 6))
    bg.paste(Image.new('RGBA', (W, H), (0, 0, 0, 255)), (0, 0), shadow.filter(ImageFilter.GaussianBlur(pad / 3)).point(lambda v: v * 0.45))
    bg.paste(im, (pad, pad), Image.composite(im.split()[3], Image.new('L', (w, h), 0), mask))
    return bg


def images_to_pdf(files):
    ims = [flatten(ImageOps.exif_transpose(Image.open(f))) for f in files]
    dst = out_path(files[0].parent / 'Combined.pdf', '', '.pdf')
    ims[0].save(dst, save_all=True, append_images=ims[1:])
    return [dst]


def img_ops(files, exts):
    ops = [(0, e.strip('.').upper(), img_convert(e)) for e in ('.png', '.jpg', '.webp', '.pdf', '.ico')
           if not (exts == {e} or (e == '.jpg' and exts == {'.jpeg'}))]
    ops += [
        (1, 'Rotate\n90°', img_edit(' rotated', lambda im: im.rotate(-90, expand=True))),
        (1, 'Flip', img_edit(' flipped', ImageOps.mirror)),
        (1, 'Half\nsize', img_edit(' half', lambda im: im.resize((max(1, im.width // 2), max(1, im.height // 2)), Image.LANCZOS))),
        (1, 'Upscale\n2×', img_edit(' 2x', lambda im: im.resize((im.width * 2, im.height * 2), Image.LANCZOS))),
        (1, 'Square\ncrop', img_edit(' square', square)),
        (1, 'Compress', img_edit(' compressed', lambda im: im, compress=True)),
        (1, 'Gray-\nscale', img_edit(' gray', ImageOps.grayscale)),
        (1, 'Add\nframe', img_edit(' framed', add_frame, ext='.png')),
        (1, 'Strip\nmetadata', img_edit(' clean', lambda im: im)),
    ]
    if len(files) > 1:
        ops.append((1, 'One\nPDF', images_to_pdf))
    return ops


# ---------- PDF ----------
def pdf_render(ext):
    def f(src):
        import pymupdf
        outs = []
        with pymupdf.open(src) as doc:
            for i, page in enumerate(doc):
                dst = out_path(src, f"-p{i + 1}" if len(doc) > 1 else '', ext)
                page.get_pixmap(dpi=150).save(dst)
                outs.append(dst)
        return outs
    return each(f)


def pdf_text(src):
    import pymupdf
    with pymupdf.open(src) as doc:
        dst = out_path(src, '', '.txt')
        dst.write_text('\n'.join(p.get_text() for p in doc), encoding='utf-8')
    return [dst]


def pdf_images(src):
    import pymupdf
    outs = []
    with pymupdf.open(src) as doc:
        for x in {img[0] for page in doc for img in page.get_images(full=True)}:
            info = doc.extract_image(x)
            dst = out_path(src, f" img{len(outs) + 1}", '.' + info['ext'])
            dst.write_bytes(info['image'])
            outs.append(dst)
    if not outs:
        raise RuntimeError('no images in PDF')
    return outs


def pdf_save(suffix, change=None, **kw):
    def f(src):
        import pymupdf
        with pymupdf.open(src) as doc:
            if change:
                change(doc)
            dst = out_path(src, suffix, '.pdf')
            doc.save(dst, garbage=4, deflate=True, **kw)
        return [dst]
    return each(f)


def rotate_pages(doc):
    for p in doc:
        p.set_rotation((p.rotation + 90) % 360)


def pdf_split(src):
    import pymupdf
    outs = []
    with pymupdf.open(src) as doc:
        for i in range(len(doc)):
            with pymupdf.open() as one:
                one.insert_pdf(doc, from_page=i, to_page=i)
                dst = out_path(src, f"-p{i + 1}", '.pdf')
                one.save(dst)
                outs.append(dst)
    return outs


def pdf_merge(files):
    import pymupdf
    dst = out_path(files[0].parent / 'Merged.pdf', '', '.pdf')
    with pymupdf.open() as out:
        for f in files:
            with pymupdf.open(f) as d:
                out.insert_pdf(d)
        out.save(dst, garbage=4, deflate=True)
    return [dst]


def pdf_ops(files):
    ops = [(0, 'PNG', pdf_render('.png')), (0, 'JPG', pdf_render('.jpg')), (0, 'TXT', each(pdf_text)),
           (0, 'Images', each(pdf_images)),
           (1, 'Compress', pdf_save(' compressed', clean=True)), (1, 'Rotate\n90°', pdf_save(' rotated', rotate_pages)),
           (1, 'Split\npages', each(pdf_split))]
    if len(files) > 1:
        ops.append((1, 'Merge', pdf_merge))
    return ops


# ---------- video / audio (ffmpeg bundled by imageio-ffmpeg) ----------
def ff(*args):
    import imageio_ffmpeg
    r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-hide_banner', '-loglevel', 'error', *map(str, args)],
                       capture_output=True, text=True, creationflags=0x08000000)  # CREATE_NO_WINDOW
    if r.returncode:
        raise RuntimeError((r.stderr.strip().splitlines() or ['ffmpeg failed'])[-1])


def ff_op(suffix, ext, *opts):
    def f(src):
        dst = out_path(src, suffix, ext or src.suffix)
        ff('-i', src, *opts, dst)
        return [dst]
    return each(f)


H264 = ('-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-preset', 'fast')


def vid_ops(exts):
    ops = [] if exts == {'.mp4'} else [(0, 'MP4', ff_op('', '.mp4', *H264, '-crf', '23', '-c:a', 'aac'))]
    return ops + [
        (0, 'GIF', ff_op('', '.gif', '-vf', 'fps=12,scale=480:-2:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse', '-loop', '0')),
        (0, 'MP3', ff_op('', '.mp3', '-vn', '-q:a', '2')),
        (0, 'Thumb-\nnail', ff_op(' thumb', '.jpg', '-vf', 'thumbnail', '-frames:v', '1')),
        (1, 'Compress', ff_op(' compressed', '.mp4', *H264, '-crf', '28', '-c:a', 'aac', '-b:a', '96k')),
        (1, 'Half\nsize', ff_op(' half', '.mp4', '-vf', 'scale=trunc(iw/4)*2:trunc(ih/4)*2', *H264, '-crf', '23', '-c:a', 'aac')),
        (1, 'Mute', ff_op(' muted', None, '-c', 'copy', '-an')),
    ]


def aud_ops(exts):
    fmts = {'.mp3': ('-q:a', '2'), '.wav': (), '.m4a': ('-c:a', 'aac', '-b:a', '192k'), '.flac': (), '.ogg': ('-c:a', 'libvorbis', '-q:a', '5')}
    ops = [(0, e.strip('.').upper(), ff_op('', e, '-vn', *o)) for e, o in fmts.items() if exts != {e}]
    return ops + [
        (1, 'Compress', ff_op(' compressed', '.mp3', '-vn', '-b:a', '96k')),
        (1, 'Normal-\nize', ff_op(' normalized', None, '-vn', '-af', 'loudnorm')),
        (1, 'Mono', ff_op(' mono', None, '-vn', '-ac', '1')),
    ]


# ---------- any file ----------
def zip_files(files):
    one = files[0]
    stem = (one.name if one.is_dir() else one.stem) if len(files) == 1 else 'Archive'
    dst = out_path(one.parent / f"{stem}.zip", '', '.zip')
    with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in files:
            if f.is_dir():
                for p in f.rglob('*'):
                    if p.is_file():
                        z.write(p, p.relative_to(f.parent))
            else:
                z.write(f, f.name)
    return [dst]


def unzip(src):
    dst = out_path(src, '', '')
    with zipfile.ZipFile(src) as z:
        z.extractall(dst)  # extractall strips absolute paths and '..', so no zip-slip
    return [dst]


def ops_for(files):
    """Returns [(ring, label, fn(files) -> [outputs])]. ring 0 = convert, 1 = actions."""
    if not files:
        return []
    exts = {f.suffix.lower() if f.is_file() else '/' for f in files}
    ops = []
    if exts <= IMG:
        ops = img_ops(files, exts)
    elif exts == {'.pdf'}:
        ops = pdf_ops(files)
    elif exts <= VID:
        ops = vid_ops(exts)
    elif exts <= AUD:
        ops = aud_ops(exts)
    elif exts == {'.zip'}:
        ops = [(0, 'Unzip', each(unzip))]
    return ops + [(1, 'Zip', zip_files)]


def run(op, files):
    done, errs = [], []
    try:
        done = op[2](files)
    except Exception as e:
        errs.append(str(e))
    label = op[1].replace('-\n', '').replace('\n', ' ')
    msg = f"{label}: {len(done)} file(s) created" + (f"\n{errs[0]}" if errs else '')
    return not errs, msg, done


def selftest():
    d = Path(tempfile.mkdtemp())
    png, png2 = d / 'a.png', d / 'b.png'
    Image.new('RGBA', (64, 40), (255, 0, 0, 128)).save(png)
    Image.new('RGB', (30, 50), 'blue').save(png2)
    ff('-f', 'lavfi', '-i', 'testsrc=d=1:s=160x120:r=10', '-f', 'lavfi', '-i', 'sine=d=1', '-shortest', *H264, '-c:a', 'aac', d / 'v.mp4')
    ff('-f', 'lavfi', '-i', 'sine=d=1', d / 's.wav')
    cases = [[png], [png, png2], [d / 'v.mp4'], [d / 's.wav']]
    for files in cases:
        for op in ops_for(files):
            ok, msg, outs = run(op, files)
            assert ok and outs and all(p.exists() for p in outs), (files, msg)
    pdfs = sorted(d.glob('*.pdf'))  # made by the image ops above
    for files in ([pdfs[0]], pdfs[:2], [d / 'a.zip']):
        for op in ops_for(files):
            ok, msg, outs = run(op, files)
            assert ok and outs and all(p.exists() for p in outs), (files, msg)
    assert [o[1] for o in ops_for([d / 'x.unknown'])] == ['Zip']
    print('selftest ok:', len(list(d.rglob('*'))), 'files in', d)


# ---------- updates ----------
VERSION, REPO = '1.0.2', 'PandaDave20/DropWheel'


def newer(a, b):
    n = lambda v: ([int(x) for x in re.findall(r'\d+', v)] + [0, 0, 0])[:3]
    return n(a) > n(b)


def latest_release(api='https://api.github.com'):
    """Newest GitHub release as (version, file name, url, sha256, notes), or None."""
    rq = urllib.request.Request(f'{api}/repos/{REPO}/releases/latest', headers={'User-Agent': 'DropWheel'})
    with urllib.request.urlopen(rq, timeout=10) as r:
        rel = json.load(r)
    for a in rel['assets']:
        m = re.fullmatch(r'sha256:([0-9a-f]{64})', a.get('digest') or '')
        if m and re.search(r'setup.*\.exe$', a['name'], re.I):
            return rel['tag_name'].lstrip('v'), a['name'], a['browser_download_url'], m[1], rel.get('body') or ''


def download_release(info):
    with urllib.request.urlopen(urllib.request.Request(info[2], headers={'User-Agent': 'DropWheel'}), timeout=60) as r:
        data = r.read()
    if hashlib.sha256(data).hexdigest() != info[3]:
        raise ValueError('the downloaded file is not the published one')
    dst = Path(tempfile.mkdtemp(prefix='dropwheel-')) / Path(info[1]).name
    dst.write_bytes(data)
    return dst


# ---------- UI ----------
def out_back(t, s=1.7):
    t -= 1
    return t * t * ((s + 1) * t + s) + 1


def out_cubic(t):
    return 1 - (1 - t) ** 3


def main():
    lock = ctypes.windll.kernel32.CreateMutexW(None, False, 'DropWheel')  # held until exit
    if ctypes.windll.kernel32.GetLastError() == 183:  # already running: a second copy would open two wheels
        return
    from PySide6.QtCore import Qt, QTimer, QRectF, QPointF, QObject, Signal, QElapsedTimer
    from PySide6.QtGui import QPainter, QColor, QPainterPath, QFont, QIcon, QPixmap, QCursor, QPen
    from PySide6.QtWidgets import QApplication, QWidget, QSystemTrayIcon, QMenu, QMessageBox

    ACCENT = [QColor(214, 41, 118), QColor(250, 126, 30)]  # inner ring, outer ring
    OK, ERR = QColor(52, 199, 89), QColor(255, 69, 58)

    def mix(a, b, t):
        return QColor(*(int(x + (y - x) * t) for x, y in zip(a.getRgb(), b.getRgb())))

    class Wheel(QWidget):
        RI, RM, RO = 52, 128, 205  # center, inner ring edge, outer ring edge

        def __init__(s, bus):
            super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
            s.setAttribute(Qt.WA_TranslucentBackground)
            s.setAcceptDrops(True)
            s.resize(2 * s.RO + 70, 2 * s.RO + 70)
            s.bus, s.state, s.job = bus, 'hidden', 0
            s.clock, s.anim = QElapsedTimer(), QTimer(s)
            s.anim.timeout.connect(s.step)

        # ----- lifecycle -----
        def popup(s):
            s.job += 1  # any running job now just reports via notification
            s.ops, s.segs, s.hov, s.hover, s.entered, s.picked = [], [], [], -1, False, -1
            s.state, s.alpha, s.t_open, s.t_c, s.t_done, s.spin, s.bubble = 'open', 1.0, 0.0, 0.0, 0.0, 0.0, False
            p = QCursor.pos()
            s.move(p.x() - s.width() // 2, p.y() - s.height() // 2)
            s.show(); s.raise_()
            s.clock.start(); s.anim.start(16)

        def close_anim(s):
            if s.state != 'hidden':
                s.state = 'closing'

        def finish(s, job, ok):
            if job == s.job and s.state == 'working':
                s.state, s.ok, s.t_done = 'done', ok, 0.0
                s.parts = [NS(a=random.uniform(0, 2 * math.pi), v=random.uniform(70, 150), r=random.uniform(3, 6),
                              c=random.choice([OK, ACCENT[0], ACCENT[1], QColor(90, 160, 255)] if ok else [ERR]))
                           for _ in range(26)]
                return True
            return False

        def step(s):
            dt = min(s.clock.restart() / 1000, 0.05)
            s.t_open += dt / 0.34
            s.spin = (s.spin + dt * 420) % 360
            if s.state in ('working', 'done'):
                s.t_c += dt / 0.3
            if s.state == 'working' and s.t_c > 8:  # ~2.4s: long job, get out of the way
                s.state = 'closing'
            if s.state == 'done':
                s.t_done += dt
                if s.t_done > 1.05:
                    s.state = 'closing'
            if s.state == 'closing':
                s.alpha -= dt / 0.2
                if s.alpha <= 0:
                    s.state = 'hidden'; s.anim.stop(); s.hide()
                    return
            for i in range(len(s.hov)):
                target = 1.0 if i in (s.hover, s.picked) else 0.0
                s.hov[i] += (target - s.hov[i]) * min(1, dt * 16)
            s.update()

        # ----- geometry -----
        def layout(s):
            rings = [[o for o in s.ops if o[0] == r] for r in (0, 1)]
            bands = [(s.RI, s.RM), (s.RM + 3, s.RO)] if all(rings) else [(s.RI, s.RO)] * 2
            s.segs = []
            for (r0, r1), ops in zip(bands, rings):
                for j, o in enumerate(ops):
                    s.segs.append(NS(op=o, r0=r0, r1=r1, a0=j * 360 / len(ops), a1=(j + 1) * 360 / len(ops)))
            s.hov = [0.0] * len(s.segs)

        def seg_at(s, pos):
            dx, dy = pos.x() - s.width() / 2, pos.y() - s.height() / 2
            d, a = math.hypot(dx, dy), math.degrees(math.atan2(dx, -dy)) % 360
            for i, g in enumerate(s.segs):
                if g.r0 <= d <= g.r1 + 8 and g.a0 <= a < g.a1:
                    return i
            return -1

        # ----- drag & drop -----
        def files(s, e):
            return [Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()]

        def copy(s, e):
            e.setDropAction(Qt.CopyAction)  # never Move: Explorer would delete the source file
            e.accept()

        def dragEnterEvent(s, e):
            if s.state == 'open' and e.mimeData().hasUrls():
                if not s.entered:
                    s.ops, s.entered = ops_for(s.files(e)), True
                    s.layout()
                s.copy(e)
            else:
                e.ignore()

        def dragMoveEvent(s, e):
            s.hover = s.seg_at(e.position())
            s.copy(e)

        def dragLeaveEvent(s, e):
            s.hover = -1

        def dropEvent(s, e):
            i, fs = s.seg_at(e.position()), s.files(e)
            s.copy(e)
            if i < 0:
                return s.close_anim()
            s.picked, s.state, s.t_c, s.bubble, job = i, 'working', 0.0, True, s.job
            op = s.segs[i].op
            threading.Thread(target=lambda: s.bus.done.emit(job, *run(op, fs)), daemon=True).start()

        # ----- painting -----
        def seg_path(s, r0, r1, a0, a1):
            outer, inner = QRectF(-r1, -r1, 2 * r1, 2 * r1), QRectF(-r0, -r0, 2 * r0, 2 * r0)
            start, sweep = 90 - a0, -(a1 - a0)
            path = QPainterPath()
            path.arcMoveTo(outer, start); path.arcTo(outer, start, sweep)
            path.arcTo(inner, start + sweep, -sweep); path.closeSubpath()
            return path

        def paintEvent(s, _):
            p = QPainter(s); p.setRenderHint(QPainter.Antialiasing)
            p.translate(s.width() / 2, s.height() / 2)
            tc = out_cubic(min(1, s.t_c))
            k = out_back(min(1, s.t_open)) * (0.9 + 0.1 * s.alpha) + 0.12 * tc
            ring_a = s.alpha * (1 - tc)
            if ring_a > 0.01:
                p.save(); p.scale(k, k); s.draw_wheel(p, ring_a, tc); p.restore()
            if s.bubble:
                s.draw_bubble(p, tc)

        def draw_wheel(s, p, a, tc):
            # soft shadow + plate
            p.setPen(Qt.NoPen)
            for i in range(6):
                p.setOpacity(a * 0.035)
                p.setBrush(QColor(0, 0, 0)); r = s.RO + 8 + i * 4
                p.drawEllipse(QPointF(0, 6), r, r)
            p.setOpacity(a); p.setBrush(QColor(236, 236, 241, 235))
            p.drawEllipse(QPointF(0, 0), s.RO + 6, s.RO + 6)
            n = max(1, len(s.segs))
            for i, g in enumerate(s.segs):
                ai = max(0.0, min(1.0, s.t_open * 1.7 - 0.7 * i / n))  # staggered pop-in
                if ai <= 0:
                    continue
                h, acc = s.hov[i], ACCENT[g.op[0]]
                mid = math.radians((g.a0 + g.a1) / 2)
                push = 7 * h - 22 * (1 - out_cubic(ai))
                p.save()
                p.translate(push * math.sin(mid), -push * math.cos(mid))
                p.setOpacity(a * ai * (1 + tc * 3 if i == s.picked else 1))
                p.setBrush(mix(QColor(255, 255, 255), acc, h))
                p.setPen(QPen(QColor(236, 236, 241), 2.5))
                p.drawPath(s.seg_path(g.r0, g.r1 + 5 * h, g.a0, g.a1))
                rm = (g.r0 + g.r1) / 2
                pt = QPointF(rm * math.sin(mid), -rm * math.cos(mid))
                p.setPen(mix(QColor(55, 55, 62), QColor(255, 255, 255), h))
                big = g.op[0] == 0 and '\n' not in g.op[1]
                p.setFont(QFont('Segoe UI', 10 if big else 8, QFont.Bold if big else QFont.DemiBold))
                p.drawText(QRectF(pt.x() - 40, pt.y() - 20, 80, 40), Qt.AlignCenter, g.op[1])
                p.restore()
            # center
            p.setOpacity(a); p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255))
            p.drawEllipse(QPointF(0, 0), s.RI - 5, s.RI - 5)
            if s.hover >= 0:
                txt, col = s.segs[s.hover].op[1].replace('-\n', '').replace('\n', ' '), ACCENT[s.segs[s.hover].op[0]]
            else:
                txt, col = ('Cancel' if s.segs else 'Drag\nhere'), QColor(120, 120, 128)
            p.setPen(col); p.setFont(QFont('Segoe UI', 8, QFont.Bold))
            p.drawText(QRectF(-s.RI + 8, -s.RI + 8, 2 * s.RI - 16, 2 * s.RI - 16), Qt.AlignCenter | Qt.TextWordWrap, txt)

        def draw_bubble(s, p, tc):
            done = s.state == 'done' or (s.state == 'closing' and s.t_done > 0)
            td = s.t_done
            pop = 1 + 0.18 * math.sin(math.pi * min(1, td / 0.3)) if done else 1
            r = ((s.RI - 5) + (30 - (s.RI - 5)) * tc) * pop
            p.setOpacity(s.alpha)
            if done:  # confetti burst
                for q in s.parts:
                    life = min(1, td / 0.9)
                    dist = q.v * out_cubic(life)
                    p.setOpacity(s.alpha * max(0, 1 - life)); p.setPen(Qt.NoPen); p.setBrush(q.c)
                    p.drawEllipse(QPointF(dist * math.cos(q.a), dist * math.sin(q.a)), q.r * (1 - life * 0.6), q.r * (1 - life * 0.6))
                p.setOpacity(s.alpha)
            for i in range(4):  # shadow
                p.setOpacity(s.alpha * 0.05); p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0))
                p.drawEllipse(QPointF(0, 3), r + 2 + i * 3, r + 2 + i * 3)
            p.setOpacity(s.alpha)
            fill = mix(QColor(255, 255, 255), OK if s.ok else ERR, min(1, td / 0.2)) if done else QColor(255, 255, 255)
            p.setBrush(fill); p.drawEllipse(QPointF(0, 0), r, r)
            if not done:
                acc = ACCENT[s.segs[s.picked].op[0]]
                p.setPen(QPen(acc, 4, Qt.SolidLine, Qt.RoundCap)); p.setBrush(Qt.NoBrush)
                p.drawArc(QRectF(-17, -17, 34, 34), int(-s.spin * 16), 110 * 16)
                return
            pts = [QPointF(-10, 1), QPointF(-3, 8), QPointF(11, -7)] if s.ok else [QPointF(-8, -8), QPointF(8, 8)]
            prog = out_cubic(min(1, max(0, (td - 0.1) / 0.3)))
            p.setPen(QPen(QColor(255, 255, 255), 4.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            s.draw_partial(p, pts, prog)
            if not s.ok:
                s.draw_partial(p, [QPointF(8, -8), QPointF(-8, 8)], prog)

        def draw_partial(s, p, pts, prog):
            lens = [math.dist((a.x(), a.y()), (b.x(), b.y())) for a, b in zip(pts, pts[1:])]
            left = sum(lens) * prog
            path = QPainterPath(pts[0])
            for (a, b), L in zip(zip(pts, pts[1:]), lens):
                if left <= 0:
                    break
                f = min(1, left / L)
                path.lineTo(a + (b - a) * f); left -= L
            p.drawPath(path)

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    pm = QPixmap(32, 32); pm.fill(Qt.transparent)
    qp = QPainter(pm); qp.setRenderHint(QPainter.Antialiasing); qp.setPen(Qt.NoPen)
    qp.setBrush(ACCENT[1]); qp.drawEllipse(1, 1, 30, 30)
    qp.setBrush(ACCENT[0]); qp.drawEllipse(6, 6, 20, 20)
    qp.setBrush(Qt.white); qp.drawEllipse(12, 12, 8, 8); qp.end()
    tray = QSystemTrayIcon(QIcon(pm)); tray.setToolTip('DropWheel: drag a file, then press Shift')
    menu = QMenu(); menu.addAction('Quit DropWheel', app.quit); tray.setContextMenu(menu); tray.show()
    last = []
    tray.messageClicked.connect(lambda: last and subprocess.Popen(['explorer', f'/select,{last[-1]}']))

    class Bus(QObject):
        done = Signal(int, bool, str, list)
    bus = Bus()
    wheel = Wheel(bus)

    def on_done(job, ok, msg, outs):
        last[:] = outs
        if not wheel.finish(job, ok) or not ok:  # animation shows success; notify for errors / long jobs
            tray.showMessage('DropWheel', msg + ('\nClick to show in folder' if outs else ''), QIcon(pm), 4000)
    bus.done.connect(on_done)

    class Upd(QObject):
        found, ready = Signal(tuple), Signal(str, str)
    upd = Upd()

    def check():
        try:
            info = latest_release()
        except Exception:  # offline, or no public release yet
            return
        if info and newer(info[0], VERSION):
            upd.found.emit(info)

    def ask(info):
        box = QMessageBox(QMessageBox.Information, 'DropWheel update', f'A new version is available: {info[0]}')
        box.setInformativeText(f'Your version: {VERSION}\n\n{info[4][:800]}')
        now = box.addButton('Update now', QMessageBox.AcceptRole); box.addButton('Later', QMessageBox.RejectRole)
        box.setWindowFlag(Qt.WindowStaysOnTopHint); box.exec()
        if box.clickedButton() is now:
            def work():
                try:
                    upd.ready.emit(str(download_release(info)), '')
                except Exception as e:
                    upd.ready.emit('', str(e))
            threading.Thread(target=work, daemon=True).start()

    def install(exe, err):
        if err:
            return tray.showMessage('DropWheel', 'The update failed: ' + err, QIcon(pm), 5000)
        subprocess.Popen([exe, '/SILENT', '/NORESTART', '/SP-']); app.quit()
    upd.found.connect(ask); upd.ready.connect(install)
    QTimer.singleShot(15000, lambda: threading.Thread(target=check, daemon=True).start())

    u32 = ctypes.windll.user32
    down = lambda vk: bool(u32.GetAsyncKeyState(vk) & 0x8000)
    st = NS(press=None, shift_at_press=False, up=0)

    def tick():
        if down(0x01):  # left mouse held
            if st.press is None:
                st.press, st.shift_at_press = QCursor.pos(), down(0x10)
            moved = (QCursor.pos() - st.press).manhattanLength() > 12
            # Shift must be pressed *after* the drag started, so shift-click selection doesn't trigger it
            if down(0x10) and not st.shift_at_press and moved and wheel.state != 'open':
                wheel.popup()
            st.up = 0
        else:
            st.press = None
            if wheel.state == 'open':
                st.up += 1
                if st.up > 15:  # give the drop event time to arrive before closing
                    wheel.close_anim()

    t = QTimer(); t.timeout.connect(tick); t.start(30)
    sys.exit(app.exec())


if __name__ == '__main__':
    selftest() if '--selftest' in sys.argv else main()
