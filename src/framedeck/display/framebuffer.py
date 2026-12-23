import mmap, os, numpy as np

FBIOGET_VSCREENINFO = 0x4600
FBIOGET_FSCREENINFO = 0x4602

import ctypes


class Bitfield(ctypes.Structure):
    _fields_ = [
        ("offset", ctypes.c_uint32),
        ("length", ctypes.c_uint32),
        ("msb_right", ctypes.c_uint32),
    ]


class VarScreenInfo(ctypes.Structure):
    _fields_ = [
        ("xres", ctypes.c_uint32),
        ("yres", ctypes.c_uint32),
        ("xres_virtual", ctypes.c_uint32),
        ("yres_virtual", ctypes.c_uint32),
        ("xoffset", ctypes.c_uint32),
        ("yoffset", ctypes.c_uint32),
        ("bits_per_pixel", ctypes.c_uint32),
        ("grayscale", ctypes.c_uint32),
        ("red", Bitfield),
        ("green", Bitfield),
        ("blue", Bitfield),
        ("transp", Bitfield),
        ("nonstd", ctypes.c_uint32),
        ("activate", ctypes.c_uint32),
        ("height", ctypes.c_uint32),
        ("width", ctypes.c_uint32),
        ("accel_flags", ctypes.c_uint32),
        ("pixclock", ctypes.c_uint32),
        ("left_margin", ctypes.c_uint32),
        ("right_margin", ctypes.c_uint32),
        ("upper_margin", ctypes.c_uint32),
        ("lower_margin", ctypes.c_uint32),
        ("hsync_len", ctypes.c_uint32),
        ("vsync_len", ctypes.c_uint32),
        ("sync", ctypes.c_uint32),
        ("vmode", ctypes.c_uint32),
        ("rotate", ctypes.c_uint32),
        ("colorspace", ctypes.c_uint32),
        ("reserved", ctypes.c_uint32 * 4),
    ]


class FixScreenInfo(ctypes.Structure):
    _fields_ = [
        ("id", ctypes.c_char * 16),
        ("smem_start", ctypes.c_ulong),
        ("smem_len", ctypes.c_uint32),
        ("type", ctypes.c_uint32),
        ("type_aux", ctypes.c_uint32),
        ("visual", ctypes.c_uint32),
        ("xpanstep", ctypes.c_uint16),
        ("ypanstep", ctypes.c_uint16),
        ("ywrapstep", ctypes.c_uint16),
        ("line_length", ctypes.c_uint32),
        ("mmio_start", ctypes.c_ulong),
        ("mmio_len", ctypes.c_uint32),
        ("accel", ctypes.c_uint32),
        ("capabilities", ctypes.c_uint16),
        ("reserved", ctypes.c_uint16 * 2),
    ]


def region(v, f):
    # The Waveshare ILI9486 driver marks this packed RGB565 layout nonstandard.
    ili9486_layout = (
        f.id == b"fb_ili9486"
        and v.nonstd == 1
        and (v.xres_virtual, v.yres_virtual) == (480, 320)
        and (f.line_length, f.smem_len) == (960, 307200)
    )
    fields = [(x.offset, x.length, x.msb_right) for x in (v.red, v.green, v.blue)]
    if (
        (v.xres, v.yres, v.bits_per_pixel) != (480, 320, 16)
        or fields != [(11, 5, 0), (5, 6, 0), (0, 5, 0)]
        or v.grayscale
        or (v.nonstd and not ili9486_layout)
        or v.transp.length
        or f.type
        or f.visual != 2
    ):
        raise ValueError("expected 480x320 packed truecolor RGB565")
    stride = f.line_length
    start = v.yoffset * stride + 2 * v.xoffset
    if (
        v.xoffset + 480 > v.xres_virtual
        or v.yoffset + 320 > v.yres_virtual
        or stride < 2 * (480 + v.xoffset)
        or start + 319 * stride + 960 > f.smem_len
    ):
        raise ValueError("invalid framebuffer bounds")
    return start, stride


def copy(mapping, frame, start, stride):
    if len(frame) != 307200:
        raise ValueError("wrong frame length")
    if stride == 960:
        mapping[start : start + len(frame)] = frame
    else:
        dst = np.ndarray(
            (320, 960), dtype="u1", buffer=mapping, offset=start, strides=(stride, 1)
        )
        dst[:] = np.frombuffer(frame, "u1").reshape(dst.shape)


class Framebuffer:
    def __init__(self, device):
        import fcntl

        with open(device, "r+b", buffering=0) as file:
            v, f = VarScreenInfo(), FixScreenInfo()
            fcntl.ioctl(file, FBIOGET_VSCREENINFO, v)
            fcntl.ioctl(file, FBIOGET_FSCREENINFO, f)
            self.layout = region(v, f)
            self.mapping = mmap.mmap(file.fileno(), f.smem_len)

    def show(self, frame):
        copy(self.mapping, frame, *self.layout)

    def close(self):
        self.mapping.close()
