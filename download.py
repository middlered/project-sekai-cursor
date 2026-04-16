import os
import requests
from urllib.parse import unquote
from concurrent.futures import ThreadPoolExecutor, as_completed

# Maximum number of threads
MAX_WORKERS = 8
BASE_URL = "https://colorfulstage.com"

PATHS = [
    "/upload_images/media/Download/ani file-animation-VirtualSinger.zip",
    "/upload_images/media/Download/cur file-static-VirtualSinger.zip",
    "/upload_images/media/Download/Rin Animated Cursor.zip",
    "/upload_images/media/Download/Rin Static Cursor.zip",
    "/upload_images/media/Download/Len Animated Cursor.zip",
    "/upload_images/media/Download/Len Static Cursor.zip",
    "/upload_images/media/Download/Luka Animated Cursor.zip",
    "/upload_images/media/Download/Luka Static Cursor.zip",
    "/upload_images/media/Download/MEIKO Animated Cursor.zip",
    "/upload_images/media/Download/MEIKO Static Cursor.zip",
    "/upload_images/media/Download/KAITO Animated Cursor.zip",
    "/upload_images/media/Download/KAITO Static Cursor.zip",
    "/upload_images/media/Download/Ichika Cursor animation.zip",
    "/upload_images/media/Download/Ichika Cursor static.zip",
    "/upload_images/media/Download/Saki Animated Cursor.zip",
    "/upload_images/media/Download/Saki Static Cursor.zip",
    "/upload_images/media/Download/Honami Animated Cursor.zip",
    "/upload_images/media/Download/Honami Static Cursor.zip",
    "/upload_images/media/Download/Shiho Animated Cursor.zip",
    "/upload_images/media/Download/Shiho Static Cursor.zip",
    "/upload_images/media/Download/Minori Cursor animation.zip",
    "/upload_images/media/Download/Minori Cursor static.zip",
    "/upload_images/media/Download/Haruka Animated Cursor.zip",
    "/upload_images/media/Download/Haruka Static Cursor.zip",
    "/upload_images/media/Download/Airi Animated Cursor.zip",
    "/upload_images/media/Download/Airi Static Cursor.zip",
    "/upload_images/media/Download/Shizuku Animated Cursor.zip",
    "/upload_images/media/Download/Shizuku Static Cursor.zip",
    "/upload_images/media/Download/Kohane Cursor animation.zip",
    "/upload_images/media/Download/Kohane Cursor static.zip",
    "/upload_images/media/Download/An Animated Cursor.zip",
    "/upload_images/media/Download/An Static Cursor.zip",
    "/upload_images/media/Download/Akito Animated Cursor.zip",
    "/upload_images/media/Download/Akito Static Cursor.zip",
    "/upload_images/media/Download/Toya Animated Cursor.zip",
    "/upload_images/media/Download/Toya Static Cursor.zip",
    "/upload_images/media/Download/Tsukasa Cursor animation.zip",
    "/upload_images/media/Download/Tsukasa Cursor static.zip",
    "/upload_images/media/Download/Emu Animated Cursor.zip",
    "/upload_images/media/Download/Emu Static Cursor.zip",
    "/upload_images/media/Download/Nene Animated Cursor.zip",
    "/upload_images/media/Download/Nene Static Cursor.zip",
    "/upload_images/media/Download/Rui Animated Cursor.zip",
    "/upload_images/media/Download/Rui Static Cursor.zip",
    "/upload_images/media/Download/Kanade Cursor animation.zip",
    "/upload_images/media/Download/Kanade Cursor static.zip",
    "/upload_images/media/Download/Mafuyu Animated Cursor.zip",
    "/upload_images/media/Download/Mafuyu Static Cursor.zip",
    "/upload_images/media/Download/Ena Animated Cursor.zip",
    "/upload_images/media/Download/Ena Static Cursor.zip",
    "/upload_images/media/Download/Mizuki Animated Cursor.zip",
    "/upload_images/media/Download/Mizuki Static Cursor.zip",
    "/upload_images/media/Download/ani file-animation-leoneed.zip",
    "/upload_images/media/Download/cur file-static-leoneed.zip",
    "/upload_images/media/Download/ani file-animation-MMJ.zip",
    "/upload_images/media/Download/cur file-static-MMJ.zip",
    "/upload_images/media/Download/ani file-animation-VBS.zip",
    "/upload_images/media/Download/cur file-static-VBS.zip",
    "/upload_images/media/Download/ani file-animation WxS.zip",
    "/upload_images/media/Download/cur file-static-WxS.zip",
    "/upload_images/media/Download/ani file-animation-N25.zip",
    "/upload_images/media/Download/cur file-static-N25.zip"
]

def download_file(path):
    full_url = BASE_URL + path.replace(" ", "%20")
    file_name = unquote(os.path.basename(path))
    
    low_name = file_name.lower()
    subfolder = "animated" if ("ani" in low_name or "animation" in low_name) else "static"
    save_path = os.path.join(subfolder, file_name)

    try:
        response = requests.get(full_url, timeout=20)
        response.raise_for_status()
        with open(save_path, 'wb') as f:
            f.write(response.content)
        return f"SUCCESS: {file_name}"
    except Exception as e:
        return f"FAILED: {file_name} | Error: {e}"

def main():
    # Initialize folders
    for folder in ['animated', 'static']:
        if not os.path.exists(folder):
            os.makedirs(folder)

    print(f"Starting parallel download with {MAX_WORKERS} workers...\n")

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        # Submit all download tasks
        future_to_path = {executor.submit(download_file, path): path for path in PATHS}
        
        # Process results as they complete
        for future in as_completed(future_to_path):
            result = future.result()
            print(result)

if __name__ == "__main__":
    main()
    print("\nAll download tasks completed.")