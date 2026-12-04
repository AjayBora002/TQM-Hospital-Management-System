"""
barcode_qr.py -- Offline Zero-CDN Deterministic Inline SVG Generators
for UHID/UPI QR Matrices and Laboratory Sample Barcodes.
"""
import hashlib
import html


def render_qr_svg(payload_text: str, size: int = 128, label: str = "") -> str:
    """Renders a crisp, deterministic 21x21 QR-style matrix SVG with 3 finder patterns (zero external calls)."""
    modules = 21
    digest = hashlib.sha256((payload_text or "HMS").encode("utf-8")).digest()
    grid = [[0] * modules for _ in range(modules)]

    def _draw_finder(r0: int, c0: int):
        for r in range(7):
            for c in range(7):
                is_edge = r in (0, 6) or c in (0, 6)
                is_core = 2 <= r <= 4 and 2 <= c <= 4
                grid[r0 + r][c0 + c] = 1 if (is_edge or is_core) else 0

    _draw_finder(0, 0)
    _draw_finder(0, modules - 7)
    _draw_finder(modules - 7, 0)

    bit_idx = 0
    for r in range(modules):
        for c in range(modules):
            in_tl = r < 8 and c < 8
            in_tr = r < 8 and c >= modules - 8
            in_bl = r >= modules - 8 and c < 8
            if in_tl or in_tr or in_bl:
                continue
            byte_val = digest[(bit_idx // 8) % len(digest)]
            grid[r][c] = (byte_val >> (bit_idx % 8)) & 1
            bit_idx += 1

    cell = 4
    quiet = 8
    total_px = modules * cell + quiet * 2
    rects = []
    for r in range(modules):
        for c in range(modules):
            if grid[r][c]:
                rects.append(f'<rect x="{quiet + c * cell}" y="{quiet + r * cell}" width="{cell}" height="{cell}"/>')

    aria = html.escape(label or payload_text)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total_px} {total_px}" '
        f'width="{size}" height="{size}" role="img" aria-label="{aria}">'
        f'<rect width="{total_px}" height="{total_px}" fill="#ffffff"/>'
        f'<g fill="#16201F">{"".join(rects)}</g></svg>'
    )


def render_barcode_svg(code: str, width: int = 210, height: int = 52) -> str:
    """Renders a high-contrast Code-128-style inline SVG barcode label with human-readable monospace caption."""
    safe_code = (code or "HMS-00000").strip()
    bars = []
    x = 8
    # Guard start bars
    for w in (2, 1, 1, 2):
        bars.append((x, w))
        x += w + 2

    for ch in safe_code:
        val = ord(ch)
        for shift in (0, 2, 4, 6):
            bw = 1 + ((val >> shift) & 3) % 3
            if x + bw < width - 16:
                bars.append((x, bw))
            x += bw + 1 + ((val >> (shift + 1)) & 1)

    bar_h = height - 18
    rects = "".join(
        f'<rect x="{bx}" y="4" width="{bw}" height="{bar_h}"/>'
        for bx, bw in bars
    )
    esc = html.escape(safe_code)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-label="Barcode {esc}">'
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>'
        f'<g fill="#16201F">{rects}</g>'
        f'<text x="{width // 2}" y="{height - 4}" text-anchor="middle" '
        f'font-family="monospace" font-size="11" font-weight="700" fill="#16201F">{esc}</text>'
        f'</svg>'
    )
