def check_hit(self):
    """Lê apenas um pixel e compara com a cor calibrada."""

    region = {
        "left": self.region["left"],
        "top": self.region["top"],
        "width": 1,
        "height": 1
    }

    img = np.array(self.sct.grab(region))

    # BGRA -> RGB
    rgb = cv2.cvtColor(img, cv2.COLOR_BGRA2RGB)[0, 0]

    target = np.array(self.target_color_rgb)

    hit = np.array_equal(rgb, target)

    return hit, tuple(rgb)