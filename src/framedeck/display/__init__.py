def encode(image):
    import numpy as np

    rgb = np.asarray(image, dtype=np.uint16)
    r, g, b = np.moveaxis(rgb, 2, 0)

    def scale(channel, maximum):
        return (channel * maximum + 127) // 255

    packed = (scale(r, 31) << 11) | (scale(g, 63) << 5) | scale(b, 31)
    return packed.astype("<u2", copy=False).tobytes()
