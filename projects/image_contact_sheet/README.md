# Image contact-sheet generator

Turn a folder of JPEG, PNG, and WebP images into a PNG grid with filenames below the thumbnails. Practice batch processing, aspect-ratio-preserving resizing, and reporting a bad input while processing the rest.

## Install and run

From the repository root in PowerShell:

```powershell
cd projects/image_contact_sheet
python -m venv .venv
.\.venv\Scripts\python -m pip install .
.\.venv\Scripts\image-contact-sheet "C:\path\to\photos" "$env:TEMP\contact-sheet.png" --columns 3
```

- Images are ordered by filename, ignoring case. The CLI scans the supplied folder only and uses the first frame of animated images.
- Small images stay at their original size. Thumbnails keep their proportions, apply EXIF orientation, and display transparency against white. Long labels are shortened to fit.
- Unreadable supported files are listed on standard error and omitted from the grid. The command exits with status 0 if it writes a sheet, status 1 if it cannot write one, or status 2 for invalid arguments.
- Choose a new output filename in an existing folder. An existing file is protected from overwrite. Each sheet can contain up to 400 readable images.

## Practice and references

Try a folder with a portrait, a panorama, a transparent PNG, and a text file renamed with a `.jpg` extension. Compare the order on the sheet with the warning in the terminal. Then change the column count and predict the number of rows before rerunning with a new output filename.

- Learn why `thumbnail()` preserves aspect ratio and why image loading can fail after opening. [Pillow tutorial](https://pillow.readthedocs.io/en/stable/handbook/tutorial.html) · [Pillow Image reference](https://pillow.readthedocs.io/en/stable/reference/Image.html)
- See how `exif_transpose()` rotates images and `textlength()` helps fit a label. [Pillow ImageOps reference](https://pillow.readthedocs.io/en/stable/reference/ImageOps.html) · [Pillow ImageDraw reference](https://pillow.readthedocs.io/en/stable/reference/ImageDraw.html)
- Watch a walkthrough of opening, saving, and resizing images. Use the linked Pillow documentation for current API details. [Corey Schafer’s Pillow video](https://www.youtube.com/watch?v=6Qs3wObeWwc)

Run the tests in the project directory:

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
```
