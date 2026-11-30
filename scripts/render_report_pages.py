import sys

import pypdfium2 as pdfium

pdf = pdfium.PdfDocument(sys.argv[1])
out_dir = sys.argv[2]
for index in range(len(pdf)):
    image = pdf[index].render(scale=1.9).to_pil()
    image.save(f"{out_dir}/page{index + 1}.png")
print(len(pdf), "pages")
