import math
from PIL import Image, ImageDraw


def create_velvetwave_icon(out_path="velvetwave.ico"):
    sizes = [256, 128, 64, 48, 32, 16]
    frames = []

    for s in sizes:
        img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        pad = max(1, s // 16)
        radius = max(4, s // 5)
        draw.rounded_rectangle(
            [pad, pad, s - pad, s - pad],
            radius=radius,
            fill=(24, 18, 42, 255),
            outline=(139, 92, 246, 255),
            width=max(1, s // 32),
        )

        # Ortada dalğa/nota simvolu
        cx, cy = s // 2, s // 2
        r_outer = int(s * 0.28)
        draw.ellipse(
            [cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer],
            outline=(217, 70, 239, 255),
            width=max(1, s // 24),
        )

        # Kiçik mərkəz nöqtə
        r_in = max(2, int(s * 0.10))
        draw.ellipse(
            [cx - r_in, cy - r_in, cx + r_in, cy + r_in],
            fill=(167, 139, 250, 255),
        )
        frames.append(img)

    frames[0].save(
        out_path,
        format="ICO",
        sizes=[(s, s) for s in sizes],
        append_images=frames[1:],
    )
    print(f"Created {out_path}")


if __name__ == "__main__":
    create_velvetwave_icon()