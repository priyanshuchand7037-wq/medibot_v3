"""Create only synthetic development assets, never patient files."""
from pathlib import Path
from PIL import Image, ImageDraw


def pdf_bytes(lines):
    stream = 'BT /F1 12 Tf 50 740 Td 18 TL\n' + '\n'.join(f'({line}) Tj T*' for line in lines) + '\nET'
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>', b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
               b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
               b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
               f'<< /Length {len(stream)} >>\nstream\n{stream}\nendstream'.encode()]
    out = bytearray(b'%PDF-1.4\n')
    offsets = [0]
    for i, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out.extend(f'{i} 0 obj\n'.encode() + obj + b'\nendobj\n')
    start = len(out)
    out.extend(f'xref\n0 6\n0000000000 65535 f \n'.encode())
    for offset in offsets[1:]:
        out.extend(f'{offset:010d} 00000 n \n'.encode())
    out.extend(f'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{start}\n%%EOF'.encode())
    return bytes(out)


def main():
    root = Path(__file__).resolve().parents[2]
    fixtures = root / 'backend' / 'tests' / 'fixtures'
    fixtures.mkdir(parents=True, exist_ok=True)
    (fixtures / 'synthetic-report.pdf').write_bytes(pdf_bytes([
        'SYNTHETIC DEVELOPMENT FIXTURE - NOT A PATIENT REPORT',
        'Hemoglobin 10.2 g/dL 12.0 - 15.5', 'Platelets 250 10^9/L 150 - 400',
        'Unclear test - enter manually']))
    image = Image.new('RGB', (500, 280), '#f0f5ee')
    draw = ImageDraw.Draw(image)
    draw.text((20, 35), 'SYNTHETIC TEST IMAGE - NOT A SKIN PHOTO', fill='#123b4a')
    draw.rounded_rectangle((175, 90, 325, 230), 25, fill='#d3bba7')
    image.save(fixtures / 'synthetic-image.png')
    icons = root / 'frontend' / 'public' / 'icons'
    icons.mkdir(parents=True, exist_ok=True)
    for size, name in [(192, 'icon-192.png'), (512, 'icon-512.png'), (512, 'maskable-512.png')]:
        image = Image.new('RGB', (size, size), '#16776d')
        draw = ImageDraw.Draw(image)
        points = [(int(x*size), int(y*size)) for x,y in [(.23,.51),(.37,.51),(.44,.33),(.54,.69),(.62,.51),(.77,.51)]]
        draw.line(points, fill='white', width=max(4, size//22), joint='curve')
        image.save(icons / name)
    print('Generated synthetic fixtures and PWA icons.')


if __name__ == '__main__':
    main()
