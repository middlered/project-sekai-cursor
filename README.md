# Project Sekai Cursor
This repository provides a simple download script to retrieve all character cursors from colorfulstage website, along with a conversion script to transform them into png or webp formats.

[All download urls](/download_url.md)
## Usage
- Run `download.py` first, and it will download all assets into `static` and `animated` folder under the working path.
- Then run `convert.py`, and it will unpack all zip files and convert all `.cur` files to `.png`, `.ani` files to `.webp` into `assets` folder.

You need to install [ImageMagick](https://imagemagick.org/) first before running `convert.py`.

There are also pre-processed png and webp files available in the repository.

### Disclaimer
All images, `.cur`, and `.ani` assets belong to SEGA, Colorful Palette, and Crypton Future Media. This project is not affiliated with, endorsed by, or otherwise related to the copyright holders in any way.

This project don't claim any ownership over these materials. Users who clone or fork this repository are solely responsible for their actions. We do not encourage or condone the use of these resources for commercial products or redistribution.

Official distribution page: https://colorfulstage.com/media/download/
